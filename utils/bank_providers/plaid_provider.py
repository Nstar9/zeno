"""Plaid: the United States, Canada, the United Kingdom and much of Europe.

Wraps the existing utils/plaid_client so the rest of Zeno talks to the
provider contract instead of to Plaid directly. Nothing about Plaid's shape
leaks past this file.
"""

from utils.bank_providers.base import (
    BankProvider,
    BankProviderError,
    ConnectionResult,
    ConnectionStart,
    NormalizedTransaction,
    SyncResult,
)

#: Where Plaid can actually reach a bank. Anything outside this list needs a
#: different provider -- India in particular cannot be served by Plaid at all,
#: because data there moves through the RBI Account Aggregator framework.
PLAID_COUNTRIES = frozenset({
    'US', 'CA', 'GB', 'IE', 'FR', 'ES', 'NL', 'DE', 'IT', 'PL',
    'DK', 'NO', 'SE', 'EE', 'LT', 'LV', 'BE', 'AT', 'PT', 'FI',
})


class PlaidProvider(BankProvider):
    id = 'plaid'
    display_name = 'Bank connection'
    countries = PLAID_COUNTRIES
    supports_incremental_sync = True

    def is_configured(self):
        from utils import plaid_client

        return plaid_client.is_configured()

    def begin_connection(self, user_id, **context):
        from utils import plaid_client

        if not self.is_configured():
            raise BankProviderError('Bank connections are not available yet.')
        return ConnectionStart(kind='link_token', value=plaid_client.create_link_token(user_id))

    def complete_connection(self, payload):
        from utils import plaid_client

        public_token = (payload or {}).get('public_token')
        if not public_token:
            raise BankProviderError('Missing public_token.')

        access_token, item_id = plaid_client.exchange_public_token(public_token)
        return ConnectionResult(
            external_item_id=item_id,
            credentials=access_token,
            institution_name=(payload.get('institution_name') or 'Bank'),
        )

    def sync(self, credentials, cursor=None):
        from utils import plaid_client

        result = plaid_client.sync_transactions(credentials, cursor)
        added = [
            NormalizedTransaction(
                external_id=row['plaid_transaction_id'],
                name=row.get('name') or '',
                merchant_name=row.get('merchant_name'),
                # Plaid already uses positive-is-money-out, which is where
                # Zeno's convention came from. No flip.
                amount=float(row['amount']),
                currency=row.get('iso_currency') or 'USD',
                date=row['date'],
                pending=bool(row.get('pending')),
            )
            for row in result['added']
        ]
        return SyncResult(added=added, removed=list(result['removed']), cursor=result['cursor'])
