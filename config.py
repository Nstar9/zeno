import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    """Base configuration with common settings"""

    # Flask Core
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'

    # Database Configuration with Connection Pooling
    # Fix Railway's DATABASE_URL format (postgres:// -> postgresql://)
    database_url = os.environ.get('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/zeno_dev')
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    SQLALCHEMY_DATABASE_URI = database_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Connection Pool Settings (Critical for Production)
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 10,          # Number of connections to maintain
        'pool_recycle': 3600,     # Recycle connections after 1 hour
        'pool_pre_ping': True,    # Verify connections before using
        'max_overflow': 20,       # Extra connections if pool is full
        'pool_timeout': 30,       # Timeout waiting for connection
    }
    
    # JWT Configuration
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'dev-jwt-secret'
    JWT_TOKEN_LOCATION = ['headers']
    JWT_HEADER_TYPE = 'Bearer'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=90)
    
    # AWS S3 Configuration
    AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID')
    AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY')
    AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')
    S3_BUCKET_NAME = os.environ.get('S3_BUCKET_NAME')

    # Object storage. 'gcs' in production, 'memory' for tests and local work
    # (utils/storage.py). Credentials on GCS come from Application Default
    # Credentials -- the Cloud Run service account -- so no key file exists.
    STORAGE_BACKEND = os.environ.get('STORAGE_BACKEND', 'gcs')
    GCS_BUCKET_NAME = os.environ.get('GCS_BUCKET_NAME')

    # Background work (utils/tasks.py). 'cloud_tasks' in production,
    # 'inline' for tests and local development.
    TASK_BACKEND = os.environ.get('TASK_BACKEND', 'cloud_tasks')
    TASKS_PROJECT = os.environ.get('TASKS_PROJECT')
    TASKS_LOCATION = os.environ.get('TASKS_LOCATION', 'us-central1')
    TASKS_QUEUE = os.environ.get('TASKS_QUEUE', 'zeno-evidence')
    TASKS_WORKER_URL = os.environ.get('TASKS_WORKER_URL')
    TASKS_SERVICE_ACCOUNT = os.environ.get('TASKS_SERVICE_ACCOUNT')
    # Never false in production: without it, anyone who learns the worker URL
    # can drive the pipeline.
    TASKS_REQUIRE_AUTH = os.environ.get('TASKS_REQUIRE_AUTH', 'true').lower() != 'false'
    
    # Claude API
    CLAUDE_API_KEY = os.environ.get('CLAUDE_API_KEY')

    # Stripe (Zeno Pro billing)
    STRIPE_SECRET_KEY = os.environ.get('STRIPE_SECRET_KEY')
    STRIPE_PUBLISHABLE_KEY = os.environ.get('STRIPE_PUBLISHABLE_KEY')
    STRIPE_WEBHOOK_SECRET = os.environ.get('STRIPE_WEBHOOK_SECRET')
    # Retired $8 Pro price. No new checkouts use it; kept so the webhook can
    # recognise the grandfathered cohort's subscriptions.
    STRIPE_PRO_PRICE_ID = os.environ.get('STRIPE_PRO_PRICE_ID')
    # Zeno Tax — $29/mo, $290/yr
    STRIPE_TAX_PRICE_ID = os.environ.get('STRIPE_TAX_PRICE_ID')
    STRIPE_TAX_ANNUAL_PRICE_ID = os.environ.get('STRIPE_TAX_ANNUAL_PRICE_ID')
    # Zeno Books — $199/mo, $1990/yr
    STRIPE_BOOKS_PRICE_ID = os.environ.get('STRIPE_BOOKS_PRICE_ID')
    STRIPE_BOOKS_ANNUAL_PRICE_ID = os.environ.get('STRIPE_BOOKS_ANNUAL_PRICE_ID')
    FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:5173')

    # Inbound receipt email (Resend/SendGrid webhook at /api/email-receipts/webhook)
    RECEIPT_EMAIL_DOMAIN = os.environ.get('RECEIPT_EMAIL_DOMAIN', 'receipts.example.com')
    RECEIPT_EMAIL_INBOUND_ENABLED = os.environ.get('RECEIPT_EMAIL_INBOUND_ENABLED', '').lower() in ('1', 'true', 'yes')

    # Comma-separated emails allowed into /api/admin. Empty means nobody.
    ADMIN_EMAILS = os.environ.get('ADMIN_EMAILS', '')
    
    # File Upload Settings
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif', 'pdf'}
    
    # CORS Settings
    CORS_ORIGINS = ['http://localhost:3000', 'http://localhost:5173']  # React dev servers


class DevelopmentConfig(Config):
    """Development environment configuration"""
    DEBUG = True
    TESTING = False


class ProductionConfig(Config):
    """Production environment configuration"""
    DEBUG = False
    TESTING = False
    
    # Connection pool sized for Cloud Run, not for a long-lived VM.
    #
    # The arithmetic that matters: every gunicorn worker process holds its own
    # pool, and Cloud Run multiplies instances under load. At the old
    # pool_size=20 / max_overflow=40, two workers on ten instances would try to
    # open 1,200 connections against a Postgres that allows 100 -- surfacing as
    # random 500s exactly when traffic is highest.
    #
    # 2 workers x (5 + 5) = 20 per instance. With max-instances=6 that is a
    # ceiling of 120, and Cloud Run reaches that only under sustained load. Raise
    # the instance tier before raising these.
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 5,
        'max_overflow': 5,
        'pool_recycle': 1800,
        'pool_pre_ping': True,   # Cloud SQL drops idle connections
        'pool_timeout': 30,
    }
    
    # Production CORS: add your own domains with FRONTEND_URL / CORS_EXTRA_ORIGINS.
    CORS_ORIGINS = [
        'http://localhost:5173',
        'http://localhost:5175',
        'http://localhost:3000',
        'http://localhost:5174',
    ]


class TestingConfig(Config):
    """Testing environment configuration"""
    TESTING = True

    # Storage never touches a cloud in tests. utils.storage.MemoryBackend is
    # a real implementation of the interface, so the upload path is genuinely
    # exercised rather than mocked away.
    STORAGE_BACKEND = 'memory'

    # Tasks run in-process in tests: the handler executes for real, its
    # exceptions propagate, and the database sees the same writes. No queue,
    # no worker, no credentials.
    TASK_BACKEND = 'inline'
    TASKS_REQUIRE_AUTH = False

    # Models use Postgres-specific types (UUID, JSONB) so tests run against a
    # real Postgres database, not SQLite, to avoid masking dialect-specific bugs.
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'TEST_DATABASE_URL',
        'postgresql://postgres:postgres@localhost:5432/zeno_test'
    )


# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}