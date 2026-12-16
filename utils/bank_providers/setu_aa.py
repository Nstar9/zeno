"""India: bank data through the RBI Account Aggregator framework, via Setu.

There is no scraping route into an Indian bank and no Plaid. Financial data
moves through licensed Account Aggregators, and Zeno acts as a Financial
Information User (FIU) under an agreement with one. Setu fronts that: the
customer gives an explicit, time-bound consent on the AA's own page, and
Zeno fetches statements against it.

Three things differ from Plaid in kind, and the provider contract carries
each of them rather than hiding them:

**Consent, not a token.** `begin_connection` returns a redirect to the AA's
approval page; `complete_connection` succeeds only once the consent is
ACTIVE. A consent expires (and can be revoked or paused by the customer at
the AA), so `sync` raises `ConsentExpired` and the connection is marked for
renewal instead of failing silently forever.

**Pay per fetch.** Every data session costs money, so this provider sets a
`min_sync_interval` (once a day unless the customer asks) and a
`fetch_cost` the sync path records against the customer. Cost per customer
per month is then visible in the admin view rather than on an invoice.

**Asynchronous data.** A fetch is a *session*: created, then ready a moment
later. `sync` creates one and polls briefly; a session still pending is
reported as "nothing yet" rather than an error, and the next sync finds it.

Sign convention: the AA reports DEBIT/CREDIT; Zeno stores positive as money
out. Configured through SETU_AA_CLIENT_ID / SETU_AA_CLIENT_SECRET (and
SETU_AA_BASE_URL, which defaults to Setu's sandbox).
"""

import json
import os
import re
import time
from datetime import date, datetime, timedelta

from utils.bank_providers.base import (
    BankProvider,
    BankProviderError,
    ConnectionResult,
    ConnectionStart,
    ConsentExpired,
    NormalizedTransaction,
    SyncResult,
)

SANDBOX_URL = 'https://fiu-uat.setu.co'
DEFAULT_HANDLE = 'onemoney'
#: How long a consent asks for. A year of statements is what a close needs;
#: the customer sees and approves the term on the AA's page.
CONSENT_MONTHS = 12
#: How far back the first fetch looks.
HISTORY_DAYS = 365
#: A pending session is polled this many times, this far apart.
POLL_ATTEMPTS = 6
POLL_SECONDS = 1.5

ACTIVE = 'ACTIVE'
PENDING = 'PENDING'
COMPLETED = 'COMPLETED'


class ConsentPending(BankProviderError):
    """The customer has not approved the consent yet."""


class SetuHTTP:
    """The few calls the provider makes, with the auth headers Setu wants."""

    def __init__(self, base_url, client_id, client_secret, product_instance_id=None, timeout=20):
        self.base_url = base_url.rstrip('/')
        self.headers = {'x-client-id': client_id, 'x-client-secret': client_secret,
                        'Content-Type': 'application/json'}
        if product_instance_id:
            self.headers['x-product-instance-id'] = product_instance_id
        self.timeout = timeout

    def _call(self, method, path, body=None):
        import requests

        try:
            response = requests.request(method, f'{self.base_url}{path}', headers=self.headers,
                                        json=body, timeout=self.timeout)
        except requests.RequestException:
            raise BankProviderError('The Account Aggregator could not be reached. Try again in a minute.')
        if response.status_code >= 400:
            raise BankProviderError(f'The Account Aggregator refused the request ({response.status_code}).')
        try:
            return response.json()
        except ValueError:
            raise BankProviderError('The Account Aggregator sent something Zeno could not read.')

    def post(self, path, body):
        return self._call('POST', path, body)

    def get(self, path):
        return self._call('GET', path)


def _parse_when(value):
    if not value:
        return None
    text = str(value).strip()
    for fmt in ('%Y-%m-%dT%H:%M:%S.%fZ', '%Y-%m-%dT%H:%M:%SZ', '%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S.%f%z',
                '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.replace(tzinfo=None)
        except ValueError:
            continue
    return None


def _money(value):
    try:
        return float(str(value).replace(',', ''))
    except (TypeError, ValueError):
        return None


class SetuAAProvider(BankProvider):
    id = 'setu_aa'
    display_name = 'Account Aggregator'
    countries = frozenset({'IN'})
    supports_incremental_sync = True
    #: Every fetch is billed; once a day is plenty for a monthly close.
    min_sync_interval = timedelta(days=1)
    fetch_currency = 'INR'

    def __init__(self, http=None, sleep=time.sleep):
        self._http = http
        self._sleep = sleep

    # -- configuration ------------------------------------------------------

    @staticmethod
    def _setting(key, default=None):
        return os.environ.get(key) or default

    def is_configured(self):
        return bool(self._http) or bool(self._setting('SETU_AA_CLIENT_ID') and self._setting('SETU_AA_CLIENT_SECRET'))

    @property
    def fetch_cost(self):
        try:
            return float(self._setting('SETU_AA_FETCH_COST_INR', '0') or 0)
        except ValueError:
            return 0.0

    @property
    def http(self):
        if self._http is None:
            if not self.is_configured():
                raise BankProviderError('Bank connections through the Account Aggregator are not available yet.')
            self._http = SetuHTTP(
                self._setting('SETU_AA_BASE_URL', SANDBOX_URL),
                self._setting('SETU_AA_CLIENT_ID'), self._setting('SETU_AA_CLIENT_SECRET'),
                self._setting('SETU_AA_PRODUCT_INSTANCE_ID'),
            )
        return self._http

    # -- connecting ---------------------------------------------------------

    @staticmethod
    def vua_for(mobile, handle=None):
        """The customer's AA address: their mobile number at the aggregator."""
        digits = re.sub(r'\D', '', str(mobile or ''))
        if digits.startswith('91') and len(digits) == 12:
            digits = digits[2:]
        if len(digits) != 10:
            raise BankProviderError('Enter the 10-digit mobile number your bank accounts are registered with.')
        return f'{digits}@{handle or DEFAULT_HANDLE}'

    def begin_connection(self, user_id, **context):
        vua = context.get('vua') or self.vua_for(context.get('mobile'), self._setting('SETU_AA_HANDLE'))
        today = datetime.utcnow().date()
        body = {
            'consentDuration': {'unit': 'MONTH', 'value': CONSENT_MONTHS},
            'vua': vua,
            'dataRange': {
                'from': (today - timedelta(days=HISTORY_DAYS)).isoformat() + 'T00:00:00Z',
                'to': (today + timedelta(days=30 * CONSENT_MONTHS)).isoformat() + 'T00:00:00Z',
            },
            'context': [],
            'consentTypes': ['TRANSACTIONS', 'PROFILE', 'SUMMARY'],
            'fiTypes': ['DEPOSIT'],
            'purpose': {'code': '101', 'text': 'Bookkeeping and tax estimate'},
            'redirectUrl': context.get('redirect_url') or self._setting('SETU_AA_REDIRECT_URL') or '',
        }
        consent = self.http.post('/consents', body)
        consent_id = consent.get('id')
        url = consent.get('url')
        if not consent_id or not url:
            raise BankProviderError('The Account Aggregator did not start a consent. Try again.')
        return ConnectionStart(kind='redirect', value=url, extra={'consent_id': consent_id, 'vua': vua})

    def complete_connection(self, payload):
        consent_id = (payload or {}).get('consent_id')
        if not consent_id:
            raise BankProviderError('Missing consent_id.')
        consent = self.http.get(f'/consents/{consent_id}')
        status = str(consent.get('status') or '').upper()
        if status == PENDING:
            raise ConsentPending('Approve the request on the Account Aggregator page, then come back here.')
        if status != ACTIVE:
            raise BankProviderError(f'The consent was not approved ({status.lower() or "unknown"}). Start again when you are ready.')
        detail = consent.get('detail') or consent
        expires = _parse_when((detail.get('consentExpiry') or detail.get('expiry')
                               or (detail.get('consentDuration') and None)))
        if expires is None:
            expires = datetime.utcnow() + timedelta(days=30 * CONSENT_MONTHS)
        fips = detail.get('fips') or consent.get('fips') or []
        names = sorted({(f.get('name') or f.get('fipId') or '').strip() for f in fips if isinstance(f, dict)} - {''})
        credentials = json.dumps({
            'consent_id': consent_id,
            'expires_at': expires.isoformat(),
            'from': (datetime.utcnow().date() - timedelta(days=HISTORY_DAYS)).isoformat(),
        })
        return ConnectionResult(
            external_item_id=f'setu:{consent_id}',
            credentials=credentials,
            institution_name=', '.join(names) if names else 'Account Aggregator',
        )

    # -- fetching -----------------------------------------------------------

    def sync(self, credentials, cursor=None):
        try:
            creds = json.loads(credentials)
        except (TypeError, ValueError):
            raise BankProviderError('This connection is missing its consent. Connect the bank again.')
        expires = _parse_when(creds.get('expires_at'))
        if expires is not None and expires <= datetime.utcnow():
            raise ConsentExpired('Your consent for this bank has expired. Approve it again to keep syncing.')

        state = json.loads(cursor) if cursor else {}
        today = datetime.utcnow().date()
        # Start a few days before the last fetch: a bank posts value dates late.
        start = date.fromisoformat(state['fetched_to']) - timedelta(days=5) if state.get('fetched_to') \
            else date.fromisoformat(creds.get('from') or (today - timedelta(days=HISTORY_DAYS)).isoformat())

        session_id = state.get('pending_session')
        if not session_id:
            session = self.http.post('/sessions', {
                'consentId': creds['consent_id'],
                'dataRange': {'from': start.isoformat() + 'T00:00:00Z', 'to': today.isoformat() + 'T23:59:59Z'},
                'format': 'json',
            })
            session_id = session.get('id')
            if not session_id:
                raise BankProviderError('The Account Aggregator did not start a data session. Try again.')

        data = None
        for attempt in range(POLL_ATTEMPTS):
            session = self.http.get(f'/sessions/{session_id}')
            status = str(session.get('status') or '').upper()
            if status == COMPLETED:
                data = session
                break
            if status in ('FAILED', 'EXPIRED', 'REJECTED'):
                if 'consent' in json.dumps(session).lower() and status != 'FAILED':
                    raise ConsentExpired('Your consent for this bank is no longer active. Approve it again to keep syncing.')
                raise BankProviderError('The bank did not return data this time. Try again later.')
            if attempt < POLL_ATTEMPTS - 1:
                self._sleep(POLL_SECONDS)
        if data is None:
            # Not an error: the data is on its way. Remember the session so the
            # next sync collects it instead of paying for another.
            return SyncResult(added=[], cursor=json.dumps({**state, 'pending_session': session_id}))

        added = self.parse_session(data, creds['consent_id'])
        return SyncResult(added=added, cursor=json.dumps({'fetched_to': today.isoformat()}))

    @staticmethod
    def parse_session(session, consent_id):
        """Every transaction in a completed session, in Zeno's shape."""
        from utils.bank_providers.statement import payee_from_narration

        found = []
        seen = set()
        for fip in session.get('fips') or session.get('payload') or []:
            for account in fip.get('accounts') or []:
                data = account.get('data') or account
                account_ref = (account.get('linkRefNumber') or account.get('maskedAccNumber')
                               or (data.get('Profile') or {}).get('Holders', {}).get('Holder', [{}])[0].get('name', '')
                               or 'acct')
                txns = ((data.get('Transactions') or {}).get('Transaction')) or data.get('transactions') or []
                for t in txns:
                    txn_id = t.get('txnId') or t.get('transactionId') or t.get('reference')
                    when = _parse_when(t.get('valueDate') or t.get('transactionTimestamp'))
                    amount = _money(t.get('amount'))
                    if amount is None or when is None:
                        continue
                    kind = str(t.get('type') or '').upper()
                    signed = amount if kind == 'DEBIT' else -amount
                    narration = (t.get('narration') or t.get('reference') or '').strip()
                    external_id = f'setu:{consent_id}:{account_ref}:{txn_id or f"{when.date()}:{signed}:{narration[:40]}"}'
                    if external_id in seen:
                        continue
                    seen.add(external_id)
                    found.append(NormalizedTransaction(
                        external_id=external_id[:255],
                        name=narration or ('Debit' if kind == 'DEBIT' else 'Credit'),
                        merchant_name=payee_from_narration(narration) if narration else None,
                        amount=round(signed, 2),
                        currency='INR',
                        date=when.date(),
                        pending=str(t.get('status') or '').upper() == 'PENDING',
                    ))
        return found
