"""Error reporting.

Zeno holds receipts, bank connections and tax positions, so what gets sent to
an error tracker matters as much as the tracking itself. The default Sentry
configuration would ship request bodies, headers and cookies -- which for this
application means uploaded receipt data, JWTs, and Plaid tokens landing in a
third-party service.

Everything here is about sending enough to debug and nothing that would
embarrass us in a breach: no request bodies, no PII by default, and an
explicit scrub of the fields we know are sensitive.
"""

import os

#: Header and body keys that must never leave the process. Sentry's own
#: default denylist covers some of these; we are explicit because the cost of
#: being wrong is a credential in someone else's database.
SCRUB_KEYS = frozenset({
    'authorization', 'cookie', 'set-cookie', 'x-api-key',
    'password', 'password_hash', 'token', 'access_token', 'refresh_token',
    'id_token', 'client_secret', 'secret', 'api_key',
    'access_token_encrypted', 'public_token', 'link_token',
    'plaid_token', 'stripe_signature', 'x-stripe-signature',
    'card', 'card_number', 'account_number', 'routing_number',
})


def _scrub(event, _hint):
    """Strip anything sensitive before the event leaves the process."""
    request = event.get('request') or {}

    # Request bodies can contain an entire receipt, a Plaid public token, or a
    # password. There is no version of this we want in an error tracker.
    request.pop('data', None)
    request.pop('cookies', None)

    headers = request.get('headers') or {}
    for key in list(headers):
        if key.lower() in SCRUB_KEYS:
            headers[key] = '[scrubbed]'

    # Query strings should never carry secrets, but if one ever does, this
    # stops it rather than discovering it later.
    if isinstance(request.get('query_string'), str):
        for key in SCRUB_KEYS:
            if key in request['query_string'].lower():
                request['query_string'] = '[scrubbed]'
                break

    for extra in ('extra', 'contexts'):
        section = event.get(extra) or {}
        for key in list(section):
            if key.lower() in SCRUB_KEYS:
                section[key] = '[scrubbed]'

    return event


def init_error_reporting(app):
    """Wire up Sentry when a DSN is configured. Silent no-op otherwise.

    Deliberately optional: local development and CI have no DSN, and Zeno must
    run identically without one.
    """
    dsn = os.environ.get('SENTRY_DSN')
    if not dsn:
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.flask import FlaskIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
    except ImportError:
        app.logger.warning('SENTRY_DSN is set but sentry-sdk is not installed')
        return False

    sentry_sdk.init(
        dsn=dsn,
        environment=os.environ.get('FLASK_ENV', 'production'),
        release=os.environ.get('GIT_SHA') or None,
        integrations=[FlaskIntegration(), SqlalchemyIntegration()],

        # No personally identifying data by default. We can still identify a
        # user by their id, which is set per-request below and is enough to
        # investigate without storing anyone's email in a third-party tool.
        send_default_pii=False,
        max_request_body_size='never',

        # A small trace sample: enough to see a slow endpoint, not enough to
        # cost real money or drown the useful signal.
        traces_sample_rate=float(os.environ.get('SENTRY_TRACES_SAMPLE_RATE', '0.05')),

        before_send=_scrub,
        before_send_transaction=_scrub,
    )

    _tag_requests(app)
    app.logger.info('error reporting enabled')
    return True


def _tag_requests(app):
    """Attach the authenticated user's id -- and nothing else about them."""
    import sentry_sdk
    from flask import request

    @app.before_request
    def _identify():
        try:
            from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

            verify_jwt_in_request(optional=True)
            user_id = get_jwt_identity()
        except Exception:
            user_id = None

        scope = sentry_sdk.get_current_scope()
        # An opaque id is enough to find every event for one customer. An
        # email address would not add anything a support conversation cannot.
        scope.set_user({'id': str(user_id)} if user_id else None)
        scope.set_tag('endpoint', request.endpoint or 'unknown')
