import os
import pathlib

import click
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from dotenv import load_dotenv
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix

from config import config
from models import db, seed_default_categories

# Load environment variables
load_dotenv()

def create_app(config_name=None):
    # Determine environment
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
    db.init_app(app)

    # Before anything else, so a failure during setup is still reported.
    # Silently does nothing without SENTRY_DSN, which is how local and CI run.
    from utils.observability import init_error_reporting
    init_error_reporting(app)

    # CORS Configuration
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')

    # Build CORS origins list
    cors_origins = [
        "http://localhost:5173",
        "http://localhost:5175",
        "http://localhost:3000",
        "http://localhost:5174",
        "http://localhost:8081",
    ]

    extra = os.environ.get('CORS_EXTRA_ORIGINS', '')
    for origin in extra.split(','):
        origin = origin.strip()
        if origin and origin not in cors_origins:
            cors_origins.append(origin)

    if frontend_url and frontend_url not in cors_origins:
        cors_origins.append(frontend_url)
        # Automatically add www version if it's a production domain (https://)
        if frontend_url.startswith('https://') and not frontend_url.startswith('https://www.'):
            www_url = frontend_url.replace('https://', 'https://www.')
            if www_url not in cors_origins:
                cors_origins.append(www_url)
        # Also add non-www version if www is provided
        elif frontend_url.startswith('https://www.'):
            non_www_url = frontend_url.replace('https://www.', 'https://')
            if non_www_url not in cors_origins:
                cors_origins.append(non_www_url)

    #: One list for both CORS layers below. They drifted once -- a header
    #: allowed by one and overwritten by the other fails every browser
    #: preflight while every server-side test still passes.
    allowed_headers = ["Content-Type", "Authorization", "Accept", "Origin", "X-Requested-With", "X-Request-Token", "X-Share-Token", "X-Invoice-Token", "X-Business", "X-Join-Token"]

    # Initialize CORS
    CORS(app,
         resources={r"/*": {"origins": cors_origins}},
         supports_credentials=True,
         allow_headers=allowed_headers,
         methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
         expose_headers=["Content-Type", "Authorization"],
         max_age=3600
    )

    jwt = JWTManager(app)
    migrate = Migrate(app, db)

    # After-request handler
    @app.after_request
    def after_request(response):
        origin = request.headers.get('Origin')
        if origin in cors_origins:
            response.headers['Access-Control-Allow-Origin'] = origin
        else:
            response.headers['Access-Control-Allow-Origin'] = cors_origins[0]
        response.headers['Access-Control-Allow-Headers'] = ','.join(allowed_headers)
        response.headers['Access-Control-Allow-Methods'] = 'GET,POST,PUT,DELETE,OPTIONS,PATCH'
        response.headers['Access-Control-Allow-Credentials'] = 'true'
        return response

    # Register blueprints
    register_blueprints(app)
    # Register error handlers
    register_error_handlers(app)

    # Schema is owned by Alembic migrations (`flask db upgrade`, run before
    # this app starts - see nixpacks.toml). Nothing here touches the database
    # at import time: any `flask db ...` command also imports this module, and
    # on a fresh database the tables won't exist yet until upgrade actually runs.
    @app.cli.command('seed-categories')
    def seed_categories_command():
        """Seed default expense categories. Run after `flask db upgrade`."""
        seed_default_categories()

    @app.cli.command('eval-extraction')
    @click.option('--source', type=click.Choice(['files', 'db']), default='files', show_default=True,
                  help='Labelled files, or receipts customers corrected or confirmed.')
    @click.option('--corpus', default=None, help='Directory of labelled documents (files source).')
    @click.option('--route', type=click.Choice(['auto', 'fast', 'strong', 'recorded']), default='auto',
                  show_default=True,
                  help='auto reads like production; recorded scores what production already said, with no model calls.')
    @click.option('--limit', default=None, type=int, help='Score at most this many documents.')
    @click.option('--out', default=None, help='Write the full JSON report here.')
    @click.option('--baseline', default=None, help='Compare against an earlier JSON report.')
    def eval_extraction_command(source, corpus, route, limit, out, baseline):
        """Score receipt extraction against the labelled corpus."""
        import json as _json

        from utils.evaluation import (
            compare_reports, evaluate, format_report, harvest_eval_cases, load_corpus,
            load_db_corpus, make_extractor,
        )

        if source == 'db':
            harvested = harvest_eval_cases()
            click.echo(f"Corpus: {harvested['cases']} cases from customers' corrections and confirmations", err=True)
            entries = load_db_corpus(limit=limit)
        else:
            entries = load_corpus(corpus)[:limit] if limit else load_corpus(corpus)

        report = evaluate(
            make_extractor(route),
            entries=entries,
            on_progress=lambda done, total: click.echo(f'  {done}/{total}', err=True)
            if done % 25 == 0 else None,
        )
        click.echo(format_report(report))

        if out:
            pathlib.Path(out).write_text(_json.dumps(report, indent=2))
            click.echo(f'\nFull report written to {out}')

        if baseline:
            previous = _json.loads(pathlib.Path(baseline).read_text())
            delta = compare_reports(previous, report)
            click.echo('\nAgainst baseline:')
            for field, change in sorted(delta['per_field'].items()):
                click.echo(f'  {field:<12}{change * 100:+6.1f} points')
            click.echo(f"  {'every field':<12}{delta['document_accuracy'] * 100:+6.1f} points")
            if delta['regressions']:
                # A mixed result is a decision, not a pass. Exit non-zero so
                # this can gate a model change in CI.
                click.echo(f"\nRegressions: {', '.join(delta['regressions'])}")
                raise SystemExit(1)

    @app.cli.command('harvest-eval-cases')
    @click.option('--include-test', is_flag=True, help='Include test and dev accounts.')
    def harvest_eval_cases_command(include_test):
        """Turn receipts people corrected or confirmed into labelled eval cases."""
        from utils.evaluation import harvest_eval_cases

        result = harvest_eval_cases(include_test=include_test)
        click.echo(f"{result['cases']} cases ({result['corrected']} corrected, "
                   f"{result['confirmed']} confirmed); {result['removed']} removed")

    @app.cli.command('eval-routing')
    @click.option('--source', type=click.Choice(['files', 'db']), default='db', show_default=True)
    @click.option('--corpus', default=None, help='Directory of labelled documents (files source).')
    @click.option('--limit', default=None, type=int, help='Use at most this many documents.')
    def eval_routing_command(source, corpus, limit):
        """Run both models over the corpus; show accuracy and cost at each escalation threshold."""
        from utils.evaluation import (
            evaluate, format_routing_table, harvest_eval_cases, load_corpus, load_db_corpus,
            make_extractor, routing_table,
        )

        if source == 'db':
            harvest_eval_cases()
            entries = load_db_corpus(limit=limit)
        else:
            entries = load_corpus(corpus)[:limit] if limit else load_corpus(corpus)

        fast = evaluate(make_extractor('fast'), entries=entries, keep_results=True)
        strong = evaluate(make_extractor('strong'), entries=entries, keep_results=True)
        click.echo(format_routing_table(routing_table(fast, strong)))

    @app.cli.command('model-costs')
    @click.option('--days', default=30, show_default=True, type=int)
    def model_costs_command(days):
        """What model calls cost, per purpose, from the tokens they used."""
        import json as _json
        from datetime import datetime as _datetime, timedelta as _timedelta

        from utils.model_costs import cost_summary

        click.echo(_json.dumps(cost_summary(since=_datetime.utcnow() - _timedelta(days=days)), indent=2))

    @app.cli.command('close-report')
    @click.option('--days', default=30, show_default=True, type=int,
                  help='Months signed off in this many past days.')
    @click.option('--include-test', is_flag=True, help='Include test and dev accounts.')
    @click.option('--json', 'as_json', is_flag=True, help='Print the raw numbers as JSON.')
    def close_report_command(days, include_test, as_json):
        """Minutes per close, and how every problem got resolved."""
        import json as _json
        from datetime import datetime as _datetime, timedelta as _timedelta

        from utils.close_metrics import close_metrics, format_close_report

        metrics = close_metrics(since=_datetime.utcnow() - _timedelta(days=days),
                                include_test=include_test)
        click.echo(_json.dumps(metrics, indent=2) if as_json else format_close_report(metrics))

    @app.cli.command('safe-upgrade')
    def safe_upgrade_command():
        """
        Bring the database up to the latest migration.

        Existing deployments (e.g. production) had their tables created by the
        old db.create_all() and have never run an Alembic migration, so they
        have no alembic_version row. Running a plain `flask db upgrade` there
        would try to CREATE TABLE on tables that already exist with real data
        and crash. This detects that case, stamps the database at the
        historical revision matching its actual current columns, then upgrades
        normally. On a genuinely fresh database (no tables at all) this is
        equivalent to a plain `flask db upgrade`.
        """
        from sqlalchemy import inspect as sa_inspect
        from flask_migrate import upgrade as migrate_upgrade, stamp as migrate_stamp

        inspector = sa_inspect(db.engine)
        existing_tables = set(inspector.get_table_names())

        if 'alembic_version' not in existing_tables and 'users' in existing_tables:
            user_columns = {c['name'] for c in inspector.get_columns('users')}
            if 'auth_provider' in user_columns:
                revision = 'add_auth_provider_001'
            else:
                image_url_col = next(
                    (c for c in inspector.get_columns('receipts') if c['name'] == 'image_url'), None
                )
                if image_url_col is not None and 'VARCHAR(500)' in str(image_url_col['type']).upper():
                    revision = 'cffeb177ffd4'
                else:
                    revision = '8fc1ecf22c5b'
            print(f'[safe-upgrade] Pre-existing database with no migration history detected. '
                  f'Stamping at {revision} before upgrading.')
            migrate_stamp(revision=revision)

        migrate_upgrade()

    # Root endpoint
    @app.route('/')
    def home():
        return jsonify({
            'message': 'Zeno API - Get Zen About Spending',
            'version': '1.0.0',
            'status': 'running',
            'environment': config_name
        })

    # Health check
    @app.route('/api/health', methods=['GET'])
    def health():
        try:
            db.session.execute(text('SELECT 1'))
            db_status = 'connected'
        except Exception as e:
            db_status = f'error: {str(e)}'
        return jsonify({
            'status': 'healthy',
            'database': db_status,
            'environment': config_name,
            'cors_origins': cors_origins
        })

    return app

def register_blueprints(app):
    """Register all blueprints - NO TRY/EXCEPT to see real errors"""
    
    print("=" * 50)
    print("REGISTERING BLUEPRINTS")
    print("=" * 50)
    
    # Auth routes
    from routes.auth import auth_bp
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    print("✅ Auth blueprint registered")
    
    # Stats routes
    from routes.stats import stats_bp
    app.register_blueprint(stats_bp, url_prefix='/api/stats')
    print("✅ Stats blueprint registered")
    
    # Budgets routes
    from routes.budgets import budgets_bp
    app.register_blueprint(budgets_bp, url_prefix='/api/budgets')
    print("✅ Budgets blueprint registered")

    # Savings goals
    from routes.goals import goals_bp
    app.register_blueprint(goals_bp, url_prefix='/api/goals')
    print("✅ Goals blueprint registered")
    
    # Receipts routes - THE CRITICAL ONE
    from routes.receipts import receipts_bp
    app.register_blueprint(receipts_bp, url_prefix='/api/receipts')
    print("✅ Receipts blueprint registered")
    
    # Exports routes (optional)
    try:
        from routes.exports import exports_bp
        app.register_blueprint(exports_bp, url_prefix='/api/exports')
        print("✅ Exports blueprint registered")
    except ImportError:
        print("⚠️  Exports blueprint not found (optional)")

    # Account privacy routes (data export + account deletion)
    from routes.account import account_bp
    app.register_blueprint(account_bp, url_prefix='/api/account')
    print("✅ Account blueprint registered")
    
    # Email receipts routes
    try:
        from routes.email_receipts import email_receipts_bp
        app.register_blueprint(email_receipts_bp, url_prefix='/api/email-receipts')
        print("✅ Email receipts blueprint registered")
    except ImportError:
        print("⚠️  Email receipts blueprint not found (optional)")
    
    # Duplicates routes
    try:
        from routes.duplicates import duplicates_bp
        app.register_blueprint(duplicates_bp, url_prefix='/api/duplicates')
        print("✅ Duplicates blueprint registered")
    except ImportError:
        print("⚠️  Duplicates blueprint not found (optional)")
    
    # Notifications routes
    try:
        from routes.notifications import notifications_bp
        app.register_blueprint(notifications_bp, url_prefix='/api/notifications')
        print("✅ Notifications blueprint registered")
    except ImportError:
        print("⚠️  Notifications blueprint not found (optional)")

    # Risk scoring routes (fraud/AML)
    from routes.risk import risk_bp
    app.register_blueprint(risk_bp, url_prefix='/api/risk')
    print("✅ Risk blueprint registered")

    # Bank connections + transaction matching (catch feature)
    from routes.bank import bank_bp
    app.register_blueprint(bank_bp, url_prefix='/api/bank')
    print("✅ Bank blueprint registered")

    # Ask Zeno chat
    from routes.chat import chat_bp
    app.register_blueprint(chat_bp, url_prefix='/api/chat')
    print("✅ Chat blueprint registered")

    # Stripe billing (Zeno Pro)
    from routes.billing import billing_bp
    app.register_blueprint(billing_bp, url_prefix='/api/billing')
    print("✅ Billing blueprint registered")

    # Early access waitlist (Area 44)
    from routes.early_access import early_access_bp
    app.register_blueprint(early_access_bp, url_prefix='/api/early-access')
    print("✅ Early access blueprint registered")

    # Founder admin (user list & stats)
    from routes.admin import admin_bp
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    print("✅ Admin blueprint registered")

    # Background worker endpoint. Not under /api: it is called by Cloud Tasks,
    # never by a browser, and importing the handlers is what registers them.
    # Capture every change to a tracked row as an immutable ledger event, in
    # the same transaction as the change itself (utils/ledger).
    from utils.ledger import install as install_ledger
    install_ledger(app, db)

    import utils.receipt_tasks   # noqa: F401  (registers @task handlers)
    import utils.tax_reminders  # noqa: F401
    import utils.agents.closer  # noqa: F401  (the close agents' daily sweep)
    from routes.tasks import tasks_bp
    app.register_blueprint(tasks_bp, url_prefix='/internal/tasks')
    print("✅ Tasks blueprint registered")

    # The monthly close (Zeno Books).
    from routes.close import close_bp
    app.register_blueprint(close_bp, url_prefix='/api/close')
    print("✅ Close blueprint registered")

    # A month's request, answered from the link in a message (no sign-in).
    from routes.close_requests import close_requests_bp
    app.register_blueprint(close_requests_bp, url_prefix='/api/requests')

    # A year of books shared with an accountant: the owner's links, and the
    # no-sign-in view behind them.
    from routes.accountant_shares import accountant_shares_bp
    app.register_blueprint(accountant_shares_bp, url_prefix='/api')

    # Invoices: the income side of the books, and the client's no-sign-in
    # view of one invoice.
    from routes.invoices import invoices_bp, shared_invoice_bp
    app.register_blueprint(invoices_bp, url_prefix='/api/invoices')
    app.register_blueprint(shared_invoice_bp, url_prefix='/api/shared')

    # Staff and accountants acting in a business's books, and the hook that
    # decides whose books a request is in.
    from routes.team import team_bp
    app.register_blueprint(team_bp, url_prefix='/api/team')
    from utils.team import install as install_team
    install_team(app)

    # A closed month refusing a change is a deliberate answer, not a crash.
    # Registered app-wide so a write that trips the lock from any route --
    # including ones with no error handling of their own -- returns 409, and
    # the failed session is rolled back rather than poisoning the next query.
    from utils.close import CloseError, PeriodLockedError

    @app.errorhandler(PeriodLockedError)
    def _period_locked(exc):
        db.session.rollback()
        return jsonify({
            'error': 'Month closed',
            'message': str(exc),
            'code': PeriodLockedError.code,
        }), 409

    from utils.agents.asks import RequestGone

    @app.errorhandler(RequestGone)
    def _request_gone(exc):
        db.session.rollback()
        return jsonify({
            'error': 'Link no longer works',
            'message': str(exc),
            'code': RequestGone.code,
        }), 410

    @app.errorhandler(CloseError)
    def _close_not_allowed(exc):
        db.session.rollback()
        return jsonify({
            'error': 'Not allowed',
            'message': str(exc),
            'code': 'CLOSE_NOT_ALLOWED',
        }), 400
    
    # Referrals routes (commented out until migration is run)
    # try:
    #     from routes.referrals import referrals_bp
    #     app.register_blueprint(referrals_bp, url_prefix='/api/referrals')
    #     print("✅ Referrals blueprint registered")
    # except ImportError:
    #     print("⚠️  Referrals blueprint not found (optional)")
    
    print("=" * 50)
    print("ALL BLUEPRINTS REGISTERED")
    print("=" * 50)

def register_error_handlers(app):
    """Register error handlers"""
    
    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({'error': 'Bad Request', 'message': str(error)}), 400
    
    @app.errorhandler(401)
    def unauthorized(error):
        return jsonify({'error': 'Unauthorized', 'message': 'Authentication required'}), 401
    
    @app.errorhandler(403)
    def forbidden(error):
        return jsonify({'error': 'Forbidden', 'message': 'You do not have permission'}), 403
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Not Found', 'message': 'Resource does not exist'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': 'Unexpected error'}), 500
    
    @app.errorhandler(Exception)
    def handle_exception(error):
        from werkzeug.exceptions import HTTPException

        # A wrong method or an oversized upload is an answer, not a crash.
        # Without this, every 405 and 413 was reported to the client as a 500.
        if isinstance(error, HTTPException):
            return jsonify({'error': error.name, 'message': error.description}), error.code

        app.logger.error(f'Unhandled exception: {str(error)}')
        db.session.rollback()
        if app.config['DEBUG']:
            return jsonify({
                'error': 'Exception',
                'message': str(error),
                'type': type(error).__name__
            }), 500
        return jsonify({'error': 'Internal Server Error'}), 500

# Create app
app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)