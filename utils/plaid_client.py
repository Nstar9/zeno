"""Thin wrapper around the Plaid API for the catch feature.

All Plaid SDK usage lives here so routes and the matcher never touch the
SDK directly — tests mock these three functions, and a future provider
swap (e.g. Teller, Finicity) only changes this file.

Config comes from the environment:
    PLAID_CLIENT_ID, PLAID_SECRET, PLAID_ENV ('sandbox' | 'production')
"""
import os
from datetime import datetime

import plaid
from plaid.api import plaid_api
from plaid.model.country_code import CountryCode
from plaid.model.item_public_token_exchange_request import ItemPublicTokenExchangeRequest
from plaid.model.link_token_create_request import LinkTokenCreateRequest
from plaid.model.link_token_create_request_user import LinkTokenCreateRequestUser
from plaid.model.products import Products
from plaid.model.transactions_sync_request import TransactionsSyncRequest


def is_configured():
    return bool(os.environ.get('PLAID_CLIENT_ID') and os.environ.get('PLAID_SECRET'))


def _client():
    env = (os.environ.get('PLAID_ENV') or 'sandbox').lower()
    host = plaid.Environment.Production if env == 'production' else plaid.Environment.Sandbox
    configuration = plaid.Configuration(
        host=host,
        api_key={
            'clientId': os.environ['PLAID_CLIENT_ID'],
            'secret': os.environ['PLAID_SECRET'],
        },
    )
    return plaid_api.PlaidApi(plaid.ApiClient(configuration))


def create_link_token(user_id):
    """Create a Link token the frontend uses to open Plaid's bank picker."""
    request = LinkTokenCreateRequest(
        user=LinkTokenCreateRequestUser(client_user_id=str(user_id)),
        client_name='Zeno',
        products=[Products('transactions')],
        country_codes=[CountryCode('US')],
        language='en',
    )
    response = _client().link_token_create(request)
    return response['link_token']


def exchange_public_token(public_token):
    """Swap the public token from Link for a permanent access token.

    Returns (access_token, item_id).
    """
    response = _client().item_public_token_exchange(
        ItemPublicTokenExchangeRequest(public_token=public_token)
    )
    return response['access_token'], response['item_id']


def sync_transactions(access_token, cursor=None):
    """Pull incremental transaction updates via /transactions/sync.

    Returns a dict:
        added:    list of plain-dict transactions
        removed:  list of plaid_transaction_ids deleted upstream
        cursor:   new cursor to persist for the next sync
    Follows has_more pagination until the update stream is drained.
    """
    client = _client()
    added, removed = [], []
    has_more = True
    while has_more:
        kwargs = {'access_token': access_token}
        if cursor:
            kwargs['cursor'] = cursor
        response = client.transactions_sync(TransactionsSyncRequest(**kwargs))
        for txn in response['added']:
            added.append({
                'plaid_transaction_id': txn['transaction_id'],
                'name': txn['name'],
                'merchant_name': txn.get('merchant_name'),
                'amount': float(txn['amount']),
                'iso_currency': txn.get('iso_currency_code') or 'USD',
                'date': txn['date'] if not isinstance(txn['date'], str)
                        else datetime.strptime(txn['date'], '%Y-%m-%d').date(),
                'pending': bool(txn.get('pending', False)),
            })
        removed.extend(r['transaction_id'] for r in response['removed'])
        cursor = response['next_cursor']
        has_more = response['has_more']
    return {'added': added, 'removed': removed, 'cursor': cursor}
