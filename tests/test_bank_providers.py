"""The bank provider layer and the statement parser.

Two classes of failure matter here, and neither is a crash.

A **misread date** moves a transaction into a different month and, four times
a year, a different tax quarter -- a wrong number on the page that tells
someone what to pay. The parser refuses to guess when the data cannot settle
day/month order.

A **flipped sign** turns every expense into income and roughly doubles a
customer's tax estimate. Zeno uses Plaid's convention throughout: positive
means money leaving the account.
"""

from datetime import date

import pytest

from utils.bank_providers import (
    BankProviderError,
    FileProvider,
    PlaidProvider,
    all_providers,
    default_provider_for_country,
    get_provider,
    providers_for_country,
)
from utils.bank_providers.base import BankProvider, NormalizedTransaction
from utils.bank_providers.statement import parse_statement


# --- the registry ----------------------------------------------------------

def test_every_provider_implements_the_whole_contract():
    """The promise made to whoever adds Setu for India."""
    required = {'is_configured', 'begin_connection', 'complete_connection', 'sync'}
    for provider in all_providers():
        assert isinstance(provider, BankProvider)
        assert required <= set(dir(provider))
        assert provider.id and provider.display_name


def test_provider_ids_are_unique_and_stable():
    ids = [p.id for p in all_providers()]
    assert len(ids) == len(set(ids))
    # Connection rows point at these strings; renaming one strands them.
    assert 'plaid' in ids and 'file' in ids


@pytest.mark.parametrize('country', ['US', 'CA', 'GB', 'FR', 'ES', 'NL'])
def test_plaid_serves_the_countries_it_covers(country):
    assert PlaidProvider().serves_country(country)


@pytest.mark.parametrize('country', ['IN', 'AU', 'BR', 'JP', 'ZA', 'SG'])
def test_plaid_does_not_pretend_to_serve_the_rest(country):
    """India above all: data there moves through the RBI Account Aggregator
    framework and there is no scraping route. Claiming coverage would mean
    offering a bank picker that can never find the customer's bank."""
    assert not PlaidProvider().serves_country(country)


@pytest.mark.parametrize('country', ['US', 'IN', 'AU', 'BR', 'JP', 'KE', 'VN'])
def test_file_import_serves_everywhere(country):
    """The floor tier. It is the only one that can honestly claim this."""
    assert FileProvider().serves_country(country)


def test_a_country_plaid_cannot_reach_still_has_an_option(monkeypatch):
    monkeypatch.setenv('PLAID_CLIENT_ID', 'x')
    monkeypatch.setenv('PLAID_SECRET', 'y')
    options = providers_for_country('IN')
    assert [p.id for p in options] == ['file']
    assert default_provider_for_country('IN').id == 'file'


def test_aggregators_are_offered_before_the_fallback(monkeypatch):
    monkeypatch.setenv('PLAID_CLIENT_ID', 'x')
    monkeypatch.setenv('PLAID_SECRET', 'y')
    assert default_provider_for_country('US').id == 'plaid'


def test_an_unconfigured_provider_is_hidden_rather_than_offered(monkeypatch):
    """A missing API key would otherwise look like a broken bank connection."""
    monkeypatch.delenv('PLAID_CLIENT_ID', raising=False)
    monkeypatch.delenv('PLAID_SECRET', raising=False)
    assert [p.id for p in providers_for_country('US')] == ['file']


def test_unknown_provider_is_refused():
    with pytest.raises(BankProviderError, match='Unknown bank provider'):
        get_provider('monzo-direct')


# --- statement parsing: shape ---------------------------------------------

SIMPLE = (
    "Date,Description,Amount\n"
    "2026-03-04,BLUE BOTTLE COFFEE,-12.50\n"
    "2026-03-05,STRIPE TRANSFER,2400.00\n"
)


def test_a_plain_statement_parses():
    result = parse_statement(SIMPLE)
    assert len(result.transactions) == 2
    coffee, stripe = result.transactions
    assert coffee.name == 'BLUE BOTTLE COFFEE'
    assert coffee.date == date(2026, 3, 4)


def test_the_sign_convention_matches_the_rest_of_zeno():
    """Positive is money out. Backwards here turns expenses into income and
    doubles someone's tax estimate."""
    coffee, stripe = parse_statement(SIMPLE).transactions
    assert coffee.amount == 12.50, 'a debit must be positive'
    assert stripe.amount == -2400.00, 'a deposit must be negative'


def test_separate_debit_and_credit_columns():
    csv = (
        "Date,Narrative,Debit,Credit\n"
        "2026-03-04,COFFEE,12.50,\n"
        "2026-03-05,CLIENT PAYMENT,,2400.00\n"
    )
    debit, credit = parse_statement(csv).transactions
    assert debit.amount == 12.50
    assert credit.amount == -2400.00


def test_a_preamble_above_the_table_is_skipped():
    """Banks routinely put an account summary above the transactions."""
    csv = (
        "Account Statement\n"
        "Account Number,****4242\n"
        "Period,01 Mar 2026 to 31 Mar 2026\n"
        "\n"
        "Date,Description,Amount\n"
        "2026-03-04,COFFEE,-12.50\n"
    )
    result = parse_statement(csv)
    assert len(result.transactions) == 1
    assert result.transactions[0].name == 'COFFEE'


@pytest.mark.parametrize('amount,expected', [
    ('"-1,234.56"', 1234.56),      # thousands separator, quoted as CSV requires
    ('"(1,234.56)"', 1234.56),     # accounting parentheses for negative
    ('"-$1,234.56"', 1234.56),     # currency symbol
    ('-1234.56', 1234.56),         # plain
    ('"1.234,56"', -1234.56),      # European decimal comma
])
def test_money_formats_from_around_the_world(amount, expected):
    csv = f"Date,Description,Amount\n2026-03-04,THING,{amount}\n"
    assert parse_statement(csv).transactions[0].amount == expected


def test_semicolon_delimited_files_work():
    """The European CSV default."""
    csv = "Date;Description;Amount\n2026-03-04;COFFEE;-12,50\n"
    assert parse_statement(csv).transactions[0].amount == 12.50


def test_a_windows_encoded_file_is_readable():
    content = "Date,Description,Amount\n2026-03-04,CAFÉ MÜLLER,-12.50\n".encode('cp1252')
    assert 'CAF' in parse_statement(content).transactions[0].name


# --- statement parsing: dates, the dangerous part -------------------------

def test_day_first_dates_are_detected_from_the_data():
    """A value above 12 in the first position proves the order."""
    csv = (
        "Date,Description,Amount\n"
        "25/03/2026,COFFEE,-12.50\n"
        "04/03/2026,LUNCH,-9.00\n"
    )
    result = parse_statement(csv)
    assert result.transactions[0].date == date(2026, 3, 25)
    assert result.transactions[1].date == date(2026, 3, 4)
    assert 'DD/MM/YYYY' in ' '.join(result.assumptions)


def test_month_first_dates_are_detected_from_the_data():
    csv = (
        "Date,Description,Amount\n"
        "03/25/2026,COFFEE,-12.50\n"
        "03/04/2026,LUNCH,-9.00\n"
    )
    result = parse_statement(csv)
    assert result.transactions[0].date == date(2026, 3, 25)
    assert 'MM/DD/YYYY' in ' '.join(result.assumptions)


def test_a_genuinely_ambiguous_file_is_refused_not_guessed():
    """The single most important test in this file.

    03/04/2026 is 3 April in most of the world and 4 March in the US. When
    every date in the file is under 13, nothing in the data can settle it --
    and a wrong guess moves transactions into the wrong tax quarter. Refusing
    and asking is the only honest answer.
    """
    csv = (
        "Date,Description,Amount\n"
        "03/04/2026,COFFEE,-12.50\n"
        "05/06/2026,LUNCH,-9.00\n"
    )
    with pytest.raises(BankProviderError, match='day/month or month/day'):
        parse_statement(csv)


def test_an_explicit_format_resolves_the_ambiguity():
    csv = "Date,Description,Amount\n03/04/2026,COFFEE,-12.50\n"
    result = parse_statement(csv, date_format='MM/DD/YYYY')
    assert result.transactions[0].date == date(2026, 3, 4)

    result = parse_statement(csv, date_format='DD/MM/YYYY')
    assert result.transactions[0].date == date(2026, 4, 3)


def test_iso_dates_need_no_assumption():
    result = parse_statement(SIMPLE)
    assert result.date_format_label == 'YYYY-MM-DD'
    assert not any('read as' in a for a in result.assumptions)


def test_written_month_names_parse():
    csv = "Date,Description,Amount\n04 Mar 2026,COFFEE,-12.50\n"
    assert parse_statement(csv).transactions[0].date == date(2026, 3, 4)


# --- statement parsing: failure and honesty --------------------------------

def test_every_assumption_is_reported():
    """So a customer can catch a misread before it reaches their tax estimate."""
    csv = "Date,Description,Amount\n25/03/2026,COFFEE,-12.50\n"
    result = parse_statement(csv)
    assert result.assumptions
    assert any('money out' in a for a in result.assumptions)


def test_a_file_with_no_recognisable_columns_says_what_to_do():
    with pytest.raises(BankProviderError, match='column headings'):
        parse_statement("some notes\nmore notes\n")


def test_an_empty_file_is_refused():
    with pytest.raises(BankProviderError, match='empty'):
        parse_statement("")


def test_unreadable_rows_are_counted_not_silently_dropped():
    csv = (
        "Date,Description,Amount\n"
        "2026-03-04,COFFEE,-12.50\n"
        "not-a-date,BROKEN,-1.00\n"
        "2026-03-06,LUNCH,\n"
    )
    result = parse_statement(csv)
    assert len(result.transactions) == 1
    assert result.skipped_rows == 2


def test_reimporting_the_same_statement_does_not_duplicate():
    """Ids are derived from row content, so a second upload of the same file
    produces the same ids and the caller skips them."""
    first = parse_statement(SIMPLE, source_id='conn-1').transactions
    second = parse_statement(SIMPLE, source_id='conn-1').transactions
    assert [t.external_id for t in first] == [t.external_id for t in second]


def test_two_identical_charges_on_one_day_are_kept_apart():
    """Two identical coffees is not a duplicate -- it is two coffees."""
    csv = (
        "Date,Description,Amount\n"
        "2026-03-04,COFFEE,-4.50\n"
        "2026-03-04,COFFEE,-4.50\n"
    )
    ids = [t.external_id for t in parse_statement(csv).transactions]
    assert len(set(ids)) == 2


def test_the_same_file_under_different_connections_gets_different_ids():
    a = parse_statement(SIMPLE, source_id='conn-a').transactions[0]
    b = parse_statement(SIMPLE, source_id='conn-b').transactions[0]
    assert a.external_id != b.external_id


# --- the normalised shape --------------------------------------------------

def test_a_transaction_maps_onto_the_database_row():
    row = NormalizedTransaction(
        external_id='x', name='COFFEE', amount=12.5, date=date(2026, 3, 4),
        currency='gbp',
    ).as_row()
    assert row['external_transaction_id'] == 'x'
    assert row['iso_currency'] == 'GBP'
    assert 'plaid' not in ' '.join(row.keys()), 'no vendor name in the schema'


def test_file_provider_never_claims_incremental_sync():
    """There is nothing to poll; pretending otherwise would have the sync job
    silently no-op forever."""
    assert FileProvider().supports_incremental_sync is False
    assert FileProvider().sync('', None).added == []


def test_one_broken_row_does_not_make_the_file_unreadable():
    """Regression guard. Requiring every date to parse meant a single footer
    line or manual annotation made an entire year of transactions
    unreadable -- the parser rejected the file rather than the row."""
    csv = "Date,Description,Amount\n" + "".join(
        f"2026-03-{day:02d},THING {day},-{day}.00\n" for day in range(1, 21)
    ) + "*** end of statement ***,,\n"
    result = parse_statement(csv)
    assert len(result.transactions) == 20
    assert result.skipped_rows == 1
