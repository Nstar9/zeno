"""Signing in with Google: correctness, and the waiting.

Sign-in is the one screen where a slow answer costs a customer, so two of
these tests are about time rather than behaviour: Google's certificates are
fetched once and kept, and the sign-in URL can be had without a redirect
through this service. The rest hold the thing that must never slip -- a
token minted for another application cannot sign anyone in.
"""

import json
from datetime import datetime, timedelta
from urllib.parse import quote

import pytest

from models import db, User
from routes import auth as auth_routes


class FakeResponse:
    def __init__(self, data, status=200):
        self.status_code = status
        self.headers = {}
        self._data = data

    @property
    def content(self):
        return json.dumps(self._data).encode()

    def json(self):
        return self._data


class FakeSession:
    """Counts what actually leaves the machine."""

    def __init__(self):
        self.calls = 0

    def request(self, method, url, data=None, headers=None, timeout=None, **kwargs):
        self.calls += 1
        return FakeResponse({'kid-1': 'a-certificate'})

    def close(self):
        pass


@pytest.fixture
def certs_cleared():
    auth_routes._CachingGoogleRequest._cache.clear()
    yield
    auth_routes._CachingGoogleRequest._cache.clear()


CERTS = 'https://www.googleapis.com/oauth2/v1/certs'


def test_googles_certificates_are_fetched_once_and_kept(certs_cleared):
    session = FakeSession()
    request = auth_routes._CachingGoogleRequest(session=session)

    first = request(CERTS)
    second = request(CERTS)
    assert session.calls == 1                 # the second answer came from memory
    assert second is first

    # An hour later it is fetched again rather than trusted forever.
    auth_routes._CachingGoogleRequest._cache[CERTS] = (
        datetime.utcnow() - timedelta(seconds=1), first,
    )
    request(CERTS)
    assert session.calls == 2

    # A POST is never served from the cache.
    request('https://oauth2.googleapis.com/token', method='POST', body=b'x')
    assert session.calls == 3


def test_a_token_is_verified_once_whatever_client_it_came_from(monkeypatch):
    """It used to verify once per configured client ID, fetching certs each time."""
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'web.apps.googleusercontent.com')
    monkeypatch.setenv('GOOGLE_IOS_CLIENT_ID', 'ios.apps.googleusercontent.com')
    monkeypatch.setenv('GOOGLE_ANDROID_CLIENT_ID', 'android.apps.googleusercontent.com')

    seen = []

    def fake_verify(token, request, audience=None):
        seen.append(audience)
        return {'iss': 'https://accounts.google.com', 'aud': 'ios.apps.googleusercontent.com',
                'email': 'someone@example.com', 'sub': '12345', 'name': 'Someone'}

    monkeypatch.setattr(auth_routes.id_token, 'verify_oauth2_token', fake_verify)

    info = auth_routes._verify_google_id_token('a-token')
    assert info['email'] == 'someone@example.com'
    # One verification, and the audience is checked here rather than by trying
    # each client ID in turn.
    assert seen == [None]


@pytest.mark.parametrize('idinfo, complaint', [
    ({'iss': 'https://accounts.google.com', 'aud': 'someone-elses.apps.googleusercontent.com'},
     'different application'),
    ({'iss': 'https://evil.example.com', 'aud': 'web.apps.googleusercontent.com'},
     'unexpected issuer'),
])
def test_a_token_for_another_app_or_issuer_is_refused(monkeypatch, idinfo, complaint):
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'web.apps.googleusercontent.com')
    monkeypatch.delenv('GOOGLE_IOS_CLIENT_ID', raising=False)
    monkeypatch.delenv('GOOGLE_ANDROID_CLIENT_ID', raising=False)
    monkeypatch.delenv('GOOGLE_CLIENT_IDS', raising=False)
    monkeypatch.setattr(auth_routes.id_token, 'verify_oauth2_token',
                        lambda token, request, audience=None: dict(idinfo))

    with pytest.raises(ValueError, match=complaint):
        auth_routes._verify_google_id_token('a-token')


def test_the_sign_in_url_can_be_had_without_a_redirect_through_us(client, monkeypatch):
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'web.apps.googleusercontent.com')
    monkeypatch.setenv('GOOGLE_REDIRECT_URI', 'https://api.example.com/api/auth/google/callback')

    res = client.get('/api/auth/google/url')
    assert res.status_code == 200
    url = res.get_json()['url']
    assert url.startswith('https://accounts.google.com/o/oauth2/v2/auth?')
    assert 'client_id=web.apps.googleusercontent.com' in url
    assert quote('https://api.example.com/api/auth/google/callback', safe='') in url

    # The redirect endpoint the browser used to be sent to agrees with it.
    redirected = client.get('/api/auth/google')
    assert redirected.status_code == 302 and redirected.headers['Location'] == url


def test_without_google_configured_both_say_so_rather_than_failing(client, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_ID', raising=False)
    assert client.get('/api/auth/google/url').status_code == 503
    assert client.get('/api/auth/google').status_code == 503


def test_a_verified_google_user_is_created_once_and_reused(app, monkeypatch):
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'web.apps.googleusercontent.com')
    idinfo = {'iss': 'https://accounts.google.com', 'aud': 'web.apps.googleusercontent.com',
              'email': 'New.Person@Example.com', 'sub': 'g-1', 'name': 'New Person'}

    with app.app_context():
        auth_routes._login_or_register_google(dict(idinfo))
        auth_routes._login_or_register_google(dict(idinfo))
        users = User.query.filter_by(email='new.person@example.com').all()
        assert len(users) == 1 and users[0].auth_provider == 'google'

        # An address already held with a password is not taken over.
        existing = User(email='has.password@example.com', full_name='Has Password')
        existing.set_password('TestPassword123')
        existing.auth_provider = 'email'
        db.session.add(existing)
        db.session.commit()
        _body, status = auth_routes._login_or_register_google(
            {**idinfo, 'email': 'has.password@example.com'}
        )
        assert status == 409
