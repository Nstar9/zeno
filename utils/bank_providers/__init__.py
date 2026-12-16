"""Bank connectivity providers, routed by country.

Adding a country is adding a provider here -- the same shape as adding a tax
jurisdiction in utils/tax.py. Nothing outside this package knows which
provider served a connection.

Built: plaid (US/CA/UK/EU), setu_aa (India, as an FIU through Setu's
Account Aggregator; hidden until SETU_AA_CLIENT_ID/SECRET are set), file.

Planned, not yet built:
    truelayer  Deeper UK/EU coverage where Plaid is thin.
    basiq      Australia, via the Consumer Data Right.
    belvo      Latin America.
"""

from utils.bank_providers.base import (  # noqa: F401
    BankProvider,
    BankProviderError,
    ConsentExpired,
    ConnectionResult,
    ConnectionStart,
    NormalizedTransaction,
    SyncResult,
)
from utils.bank_providers.file_provider import FileProvider
from utils.bank_providers.plaid_provider import PlaidProvider
from utils.bank_providers.setu_aa import SetuAAProvider

#: Order matters: the first provider that serves a country and is configured
#: wins, so aggregators come before the file fallback.
_PROVIDERS = (PlaidProvider(), SetuAAProvider(), FileProvider())

_BY_ID = {p.id: p for p in _PROVIDERS}


def get_provider(provider_id):
    provider = _BY_ID.get((provider_id or '').strip().lower())
    if provider is None:
        raise BankProviderError(f'Unknown bank provider: {provider_id!r}')
    return provider


def all_providers():
    return list(_PROVIDERS)


def providers_for_country(country_code):
    """Every provider that can serve this country, best first.

    A provider that is not configured is left out rather than offered and
    then failing -- from the customer's side a missing API key would just
    look like a broken bank connection.
    """
    return [
        p for p in _PROVIDERS
        if p.serves_country(country_code) and p.is_configured()
    ]


def default_provider_for_country(country_code):
    """What to offer someone in this country, or None if nothing serves it.

    File upload has no country restriction, so this only returns None when
    even that has been removed -- which is the honest answer, not a crash.
    """
    options = providers_for_country(country_code)
    return options[0] if options else None
