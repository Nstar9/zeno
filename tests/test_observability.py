"""Error reporting must not become a data leak.

Zeno holds receipts, bank tokens and tax positions. Sentry's defaults would
ship request bodies, cookies and headers to a third party -- which for this
application means uploaded receipt contents, JWTs and Plaid tokens landing in
someone else's database. These tests guard the scrubber.
"""

import pytest

from utils.observability import SCRUB_KEYS, _scrub, init_error_reporting


def test_request_bodies_are_never_sent():
    """There is no version of an uploaded receipt we want in an error tracker."""
    event = _scrub({'request': {'data': {'password': 'hunter2', 'amount': 42}}}, None)
    assert 'data' not in event['request']


def test_cookies_are_never_sent():
    event = _scrub({'request': {'cookies': {'session': 'abc123'}}}, None)
    assert 'cookies' not in event['request']


@pytest.mark.parametrize('header', [
    'Authorization', 'authorization', 'Cookie', 'X-Api-Key', 'X-Stripe-Signature',
])
def test_sensitive_headers_are_scrubbed(header):
    event = _scrub({'request': {'headers': {header: 'Bearer supersecret'}}}, None)
    assert event['request']['headers'][header] == '[scrubbed]'
    assert 'supersecret' not in str(event)


def test_ordinary_headers_survive():
    """Scrubbing everything would make the tool useless."""
    event = _scrub({'request': {'headers': {'User-Agent': 'curl/8', 'Accept': '*/*'}}}, None)
    assert event['request']['headers']['User-Agent'] == 'curl/8'


def test_a_secret_in_a_query_string_is_scrubbed():
    event = _scrub({'request': {'query_string': 'token=abc123&year=2026'}}, None)
    assert event['request']['query_string'] == '[scrubbed]'
    assert 'abc123' not in str(event)


def test_an_innocent_query_string_survives():
    event = _scrub({'request': {'query_string': 'year=2026&page=2'}}, None)
    assert event['request']['query_string'] == 'year=2026&page=2'


def test_the_denylist_covers_what_this_app_actually_holds():
    """A generic denylist would miss the fields specific to Zeno."""
    for key in ('access_token_encrypted', 'public_token', 'link_token',
                'plaid_token', 'account_number', 'routing_number', 'card_number'):
        assert key in SCRUB_KEYS, f'{key} must never reach an error tracker'


def test_scrubbing_survives_a_sparse_event():
    """Sentry events are not uniform; the scrubber must not be the thing that
    crashes while reporting a crash."""
    for event in ({}, {'request': {}}, {'request': {'headers': None}}, {'extra': {}}):
        assert _scrub(dict(event), None) is not None


def test_error_reporting_is_optional(app, monkeypatch):
    """Local development and CI have no DSN, and Zeno must run identically."""
    monkeypatch.delenv('SENTRY_DSN', raising=False)
    assert init_error_reporting(app) is False
