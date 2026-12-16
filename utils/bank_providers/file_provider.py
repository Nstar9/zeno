"""Statement upload: the floor, everywhere, forever.

Not a substitute for an aggregator and not a stopgap. QuickBooks and Xero both
ship file import permanently, because no set of aggregators reaches every
institution -- the small credit union, the business account behind a corporate
portal, the bank in a country nobody has integrated yet. It is the tier that
makes "we support your bank" true rather than nearly true.

It is also the only provider that can honestly claim to serve every country,
which is why `countries` is empty.
"""

from utils.bank_providers.base import (
    BankProvider,
    BankProviderError,
    ConnectionResult,
    ConnectionStart,
    SyncResult,
)


class FileProvider(BankProvider):
    id = 'file'
    display_name = 'Statement upload'
    countries = frozenset()          # empty == anywhere
    supports_incremental_sync = False

    def is_configured(self):
        return True                  # nothing to configure; always available

    def begin_connection(self, user_id, **context):
        return ConnectionStart(
            kind='upload',
            extra={
                'accepts': ['text/csv', 'application/vnd.ms-excel', 'text/plain'],
                'guidance': (
                    'Export your transactions as CSV from your bank and upload '
                    'it here. Most banks call this "download transactions" or '
                    '"export statement".'
                ),
            },
        )

    def complete_connection(self, payload):
        """A named place to file uploaded statements from one account.

        There is no third party to authenticate with, so "connecting" just
        records which account the customer is uploading for -- which is what
        lets a second upload months later land against the same account
        rather than looking like a new one.
        """
        label = ((payload or {}).get('institution_name') or '').strip() or 'Uploaded statements'
        account_id = (payload or {}).get('account_id') or label.lower().replace(' ', '-')
        return ConnectionResult(
            external_item_id=f'file:{account_id}',
            credentials='',            # nothing secret to keep
            institution_name=label[:255],
        )

    def sync(self, credentials, cursor=None):
        """Nothing to poll. Data arrives through import_statement instead."""
        return SyncResult(added=[], removed=[], cursor=cursor)

    def import_statement(self, content, date_format=None, source_id='', currency='USD', day_first=None):
        """Parse an uploaded statement into transactions."""
        from utils.bank_providers.statement import parse_statement

        if not content:
            raise BankProviderError('That file is empty.')

        result = parse_statement(content, date_format=date_format, source_id=source_id,
                                 currency=currency, day_first=day_first)
        return SyncResult(added=result.transactions, removed=[], cursor=None), result
