import os

os.environ['FLASK_ENV'] = 'testing'
os.environ.setdefault(
    'TEST_DATABASE_URL',
    'postgresql://postgres:postgres@localhost:5432/zeno_test'
)

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from models import db, User

@pytest.fixture(scope='session')
def app():
    flask_app = create_app('testing')
    with flask_app.app_context():
        db.create_all()
        # create_all builds tables from the models but knows nothing about DDL
        # that lives in migrations. The ledger's append-only trigger is exactly
        # that, and it is the single property the audit trail rests on -- so it
        # is applied here too, from the same definition the migration uses.
        from utils.ledger import APPEND_ONLY_DDL
        db.session.execute(db.text(APPEND_ONLY_DDL))
        db.session.commit()
    yield flask_app
    with flask_app.app_context():
        db.drop_all()


@pytest.fixture(autouse=True)
def _clean_db(app):
    """Wipe test users after every test. risk_* rows cascade-delete via the
    users FK (ON DELETE CASCADE), so deleting users is sufficient."""
    yield
    with app.app_context():
        db.session.execute(db.text('DELETE FROM users'))
        db.session.commit()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def test_user(app):
    with app.app_context():
        user = User(email='risk-test-user@example.com', full_name='Risk Test User')
        user.set_password('TestPassword123')
        db.session.add(user)
        db.session.commit()
        db.session.refresh(user)
        user_id = user.id
    return user_id


@pytest.fixture
def auth_headers(app, test_user):
    with app.app_context():
        token = create_access_token(identity=str(test_user))
    return {'Authorization': f'Bearer {token}'}


@pytest.fixture
def paid_user(app, test_user):
    """Upgrade the test user to the Zeno Tax tier.

    Bank sync, Ask Zeno, email forwarding and the formatted exports are all
    paid features, so any test exercising them needs
    this. Scanning and tracking are free and never need it.
    """
    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status = 'active'
        user.plan_tier = 'tax'
        db.session.commit()
    return test_user
