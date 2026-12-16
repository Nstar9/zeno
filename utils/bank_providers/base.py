"""The contract every bank connection implements.

Bank connectivity is a jurisdiction layer, exactly like tax. No single
aggregator covers the world: Plaid reaches the US, Canada, the UK and much of
Europe; India's data moves through the RBI Account Aggregator framework and
cannot be reached any other way; Australia has the CDR; Latin America has its
own providers. QuickBooks and Xero both run several aggregators at once and
route by institution, and both keep file import underneath as the floor that
covers whatever the aggregators cannot reach.

So this module defines one contract and lets providers differ behind it. The
application never learns which one served a connection, and the database
stores no provider-specific field names -- the same rule that got storage off
S3-shaped columns.

Sign convention: **positive means money leaving the account.** This is Plaid's
convention and the one `utils/income.py` already reasons about. Every provider
normalises to it, because a provider that reports the opposite sign would
silently turn a customer's expenses into income.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date as date_cls
from typing import Optional


class BankProviderError(Exception):
    """A provider could not do what was asked. Message is customer-safe."""


class ConsentExpired(BankProviderError):
    """The customer's permission for this connection has lapsed and must be given again.

    Plaid access tokens do not do this; Account Aggregator consents are
    time-bound by design. The sync path marks the connection for renewal.
    """


@dataclass(frozen=True)
class NormalizedTransaction:
    """One transaction, in Zeno's shape rather than a vendor's.

    `external_id` must be stable for the same transaction across syncs, or
    every sync re-imports the whole history as duplicates.
    """

    external_id: str
    name: str
    amount: float                      # positive = money out
    date: date_cls
    currency: str = 'USD'
    merchant_name: Optional[str] = None
    pending: bool = False

    def as_row(self):
        """The dict shape BankTransaction is constructed from."""
        return {
            'external_transaction_id': self.external_id,
            'name': self.name[:255] if self.name else None,
            'merchant_name': self.merchant_name[:255] if self.merchant_name else None,
            'amount': round(self.amount, 2),
            'iso_currency': (self.currency or 'USD')[:3].upper(),
            'date': self.date,
            'pending': self.pending,
        }


@dataclass(frozen=True)
class ConnectionStart:
    """What the client needs to begin connecting.

    Providers differ enough here that a single "return a token" signature
    would be a lie: Plaid hands back a Link token for its own widget, an
    Account Aggregator hands back a consent-approval URL to redirect to, and
    file import has nothing to connect to at all. `kind` tells the client
    which of those it is holding.
    """

    kind: str                          # 'link_token' | 'redirect' | 'upload'
    value: Optional[str] = None
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ConnectionResult:
    """A finished connection, ready to persist.

    `credentials` is whatever the provider needs to sync later -- a Plaid
    access token, an AA consent handle, an OAuth refresh token. The caller
    encrypts it; providers never touch the database.
    """

    external_item_id: str
    credentials: str
    institution_name: str


@dataclass(frozen=True)
class SyncResult:
    added: list
    removed: list = field(default_factory=list)
    cursor: Optional[str] = None


class BankProvider(ABC):
    """One way of getting a customer's transactions into Zeno."""

    #: Stable identifier, stored on the connection row. Never rename one of
    #: these: existing rows point at it.
    id: str = 'abstract'
    display_name: str = 'Abstract'

    #: ISO-3166-1 alpha-2 codes this provider can serve. Empty means "any",
    #: which only file import can honestly claim.
    countries: frozenset = frozenset()

    #: False for providers where data arrives by upload rather than polling.
    supports_incremental_sync: bool = True

    #: How long to wait between fetches unless the customer asks. None means
    #: polling is free (Plaid bills per account, not per fetch).
    min_sync_interval = None

    #: What one fetch costs, in the provider's billing currency. Recorded per
    #: fetch so the cost per customer per month is visible.
    fetch_cost: float = 0.0
    fetch_currency: str = 'USD'

    @abstractmethod
    def is_configured(self):
        """True when this provider has the credentials it needs to run.

        An unconfigured provider is hidden from customers rather than offered
        and then failing, which is what a missing API key would otherwise
        look like from the outside.
        """

    @abstractmethod
    def begin_connection(self, user_id, **context):
        """Start the connect flow. Returns ConnectionStart."""

    @abstractmethod
    def complete_connection(self, payload):
        """Finish the connect flow. Returns ConnectionResult."""

    @abstractmethod
    def sync(self, credentials, cursor=None):
        """Fetch new transactions. Returns SyncResult."""

    def serves_country(self, country_code):
        if not self.countries:
            return True
        return (country_code or '').upper() in self.countries
