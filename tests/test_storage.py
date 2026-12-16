"""The storage layer: keys, safety boundaries, and the backend contract.

MemoryBackend is a real implementation of the interface, not a stub, so these
tests exercise the actual upload path with no credentials and no network. If a
code path passes here it works against Cloud Storage.
"""

import io
import uuid

import pytest

from utils.storage import (
    ALLOWED_CONTENT_TYPES,
    SIGNED_URL_TTL,
    GCSBackend,
    MemoryBackend,
    StorageBackend,
    StorageError,
    build_key,
    delete_receipt,
    get_backend,
    is_safe_key,
    normalize_key,
    reset_backend,
    sign_image_url,
    upload_receipt,
    user_storage_bytes,
)


class FakeUpload(io.BytesIO):
    """Stands in for a Werkzeug FileStorage."""

    def __init__(self, data=b'receipt-bytes', filename='receipt.jpg',
                 content_type='image/jpeg'):
        super().__init__(data)
        self.filename = filename
        self.content_type = content_type


@pytest.fixture
def storage(app):
    with app.app_context():
        reset_backend()
        yield get_backend()
        reset_backend()


# --- keys ------------------------------------------------------------------

def test_key_is_namespaced_to_the_user():
    user_id = uuid.uuid4()
    key = build_key(user_id, 'lunch.jpg')
    assert key.startswith(f'{user_id}/')
    assert key.endswith('.jpg')


def test_key_discards_the_customer_filename():
    """Filenames carry personal information and have no business in a path."""
    key = build_key(uuid.uuid4(), 'my-tax-return-2025-SSN.pdf')
    assert 'tax' not in key
    assert 'SSN' not in key
    assert key.endswith('.pdf')


def test_keys_do_not_collide_for_the_same_filename():
    user_id = uuid.uuid4()
    assert build_key(user_id, 'a.jpg') != build_key(user_id, 'a.jpg')


@pytest.mark.parametrize('filename', [
    None, '', 'noextension', 'weird.exe', 'archive.zip', '../../etc/passwd',
])
def test_unknown_or_hostile_extensions_fall_back_safely(filename):
    key = build_key(uuid.uuid4(), filename)
    assert is_safe_key(key)
    assert key.endswith('.jpg')


@pytest.mark.parametrize('key', [
    '../secrets', 'a/../../b', '/absolute/path', '', None,
    'back\\slash', 'nul\x00byte',
])
def test_unsafe_keys_are_rejected(key):
    """Keys can arrive from stored data, so this is a real boundary."""
    assert is_safe_key(key) is False


# --- normalising what a row holds -----------------------------------------

def test_a_bare_key_passes_through(app):
    with app.app_context():
        key = f'{uuid.uuid4()}/{uuid.uuid4()}.jpg'
        assert normalize_key(key) == key


def test_legacy_s3_url_is_reduced_to_its_key(app):
    with app.app_context():
        app.config['S3_BUCKET_NAME'] = 'zeno-receipts'
        url = 'https://zeno-receipts.s3.us-east-1.amazonaws.com/abc/def.jpg'
        assert normalize_key(url) == 'abc/def.jpg'


def test_legacy_path_style_url_drops_the_bucket_segment(app):
    with app.app_context():
        app.config['S3_BUCKET_NAME'] = 'zeno-receipts'
        url = 'https://s3.us-east-1.amazonaws.com/zeno-receipts/abc/def.jpg'
        assert normalize_key(url) == 'abc/def.jpg'


def test_gcs_url_is_reduced_to_its_key(app):
    with app.app_context():
        app.config['GCS_BUCKET_NAME'] = 'zeno-receipts'
        url = 'https://storage.googleapis.com/zeno-receipts/abc/def.jpg'
        assert normalize_key(url) == 'abc/def.jpg'


@pytest.mark.parametrize('value', [None, '', 'placeholder://manual-entry'])
def test_nothing_to_sign_returns_none(app, value):
    with app.app_context():
        assert normalize_key(value) is None


# --- the backend contract -------------------------------------------------

def test_every_backend_implements_the_whole_interface():
    """The promise made to whoever adds backend number three."""
    required = {'put', 'signed_url', 'delete', 'bytes_under_prefix', 'exists'}
    for backend in (MemoryBackend, GCSBackend):
        assert required <= set(dir(backend))
        assert issubclass(backend, StorageBackend)


def test_tests_never_reach_for_a_cloud(storage):
    assert isinstance(storage, MemoryBackend)
    assert storage.name == 'memory'


def test_gcs_backend_refuses_to_build_without_a_bucket():
    with pytest.raises(StorageError, match='GCS_BUCKET_NAME'):
        GCSBackend(None)


# --- the application-facing calls -----------------------------------------

def test_upload_returns_a_key_not_a_url(app, storage):
    """The database must stay provider-agnostic."""
    user_id = uuid.uuid4()
    with app.app_context():
        key = upload_receipt(FakeUpload(), user_id)

    assert '://' not in key
    assert 'amazonaws' not in key and 'googleapis' not in key
    assert key.startswith(f'{user_id}/')
    assert storage.exists(key)


def test_uploaded_bytes_are_stored_intact(app, storage):
    with app.app_context():
        key = upload_receipt(FakeUpload(data=b'\xff\xd8\xff-jpeg-magic'), uuid.uuid4())
    assert storage.read(key) == b'\xff\xd8\xff-jpeg-magic'


@pytest.mark.parametrize('content_type', sorted(ALLOWED_CONTENT_TYPES))
def test_every_allowed_content_type_uploads(app, storage, content_type):
    with app.app_context():
        assert upload_receipt(FakeUpload(content_type=content_type), uuid.uuid4())


@pytest.mark.parametrize('content_type', [
    'application/zip', 'text/html', 'application/x-msdownload',
])
def test_unsupported_content_types_are_refused(app, storage, content_type):
    with app.app_context():
        with pytest.raises(StorageError, match='unsupported file type'):
            upload_receipt(FakeUpload(content_type=content_type), uuid.uuid4())


def test_signing_produces_a_url_for_a_stored_object(app, storage):
    with app.app_context():
        key = upload_receipt(FakeUpload(), uuid.uuid4())
        signed = sign_image_url(key)
    assert signed != key
    assert str(SIGNED_URL_TTL) in signed


def test_signing_something_unsignable_returns_it_unchanged(app, storage):
    """A broken image link must never break an otherwise-correct response."""
    with app.app_context():
        assert sign_image_url('placeholder://manual') == 'placeholder://manual'
        assert sign_image_url(None) is None
        assert sign_image_url('') == ''


def test_signing_a_missing_object_degrades_instead_of_raising(app, storage):
    with app.app_context():
        missing = f'{uuid.uuid4()}/{uuid.uuid4()}.jpg'
        assert sign_image_url(missing) == missing


def test_delete_removes_the_object(app, storage):
    with app.app_context():
        key = upload_receipt(FakeUpload(), uuid.uuid4())
        assert storage.exists(key)
        delete_receipt(key)
        assert not storage.exists(key)


def test_delete_is_idempotent_and_never_raises(app, storage):
    with app.app_context():
        key = upload_receipt(FakeUpload(), uuid.uuid4())
        delete_receipt(key)
        delete_receipt(key)          # already gone
        delete_receipt(None)         # nothing to do
        delete_receipt('placeholder://x')


def test_storage_usage_counts_only_this_users_objects(app, storage):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    with app.app_context():
        upload_receipt(FakeUpload(data=b'a' * 100), alice)
        upload_receipt(FakeUpload(data=b'a' * 250), alice)
        upload_receipt(FakeUpload(data=b'b' * 999), bob)

        assert user_storage_bytes(alice) == 350
        assert user_storage_bytes(bob) == 999
        assert user_storage_bytes(uuid.uuid4()) == 0


# --- the upload endpoint's failure paths ----------------------------------
#
# These two used to be a single silent fallback that wrote a
# "placeholder://" row: the customer got a receipt with no document behind
# it and no error. In an evidence product that is the worst possible
# outcome, so both paths are now tested.

def _post_receipt(client, auth_headers, filename='receipt.jpg',
                  content_type='image/jpeg', data=b'bytes'):
    return client.post(
        '/api/receipts/upload',
        data={'file': (io.BytesIO(data), filename, content_type)},
        content_type='multipart/form-data',
        headers=auth_headers,
    )


def test_unsupported_file_is_rejected_with_advice(app, client, test_user, auth_headers):
    with app.app_context():
        reset_backend()

    resp = _post_receipt(client, auth_headers, 'malware.exe',
                         'application/x-msdownload')

    assert resp.status_code == 400
    body = resp.get_json()
    assert body['code'] == 'UNSUPPORTED_FILE_TYPE'
    # The message must tell them what to do, not just what failed.
    assert 'PDF' in body['message']


def test_no_receipt_row_is_created_when_the_file_is_rejected(app, client, test_user, auth_headers):
    from models import Receipt

    _post_receipt(client, auth_headers, 'malware.exe', 'application/x-msdownload')

    with app.app_context():
        assert Receipt.query.filter_by(user_id=test_user).count() == 0


def test_storage_outage_returns_503_and_creates_nothing(app, client, test_user, auth_headers, monkeypatch):
    from models import Receipt
    import routes.receipts as receipts_route

    def exploding_upload(file, user_id):
        raise RuntimeError('bucket unreachable')

    monkeypatch.setattr(receipts_route, 'store_receipt_file', exploding_upload)

    resp = _post_receipt(client, auth_headers)

    assert resp.status_code == 503
    body = resp.get_json()
    assert body['code'] == 'STORAGE_UNAVAILABLE'
    # A worried person needs to know their data is safe.
    assert 'still on your' in body['message']

    with app.app_context():
        assert Receipt.query.filter_by(user_id=test_user).count() == 0, \
            'a receipt row must never outlive its evidence'


def test_a_good_upload_stores_a_key_on_the_row(app, client, test_user, auth_headers):
    from models import Receipt

    with app.app_context():
        reset_backend()

    resp = _post_receipt(client, auth_headers)
    assert resp.status_code in (200, 201), resp.get_json()

    with app.app_context():
        receipt = Receipt.query.filter_by(user_id=test_user).first()
        assert receipt is not None
        assert '://' not in receipt.image_url, 'the database stores keys, not URLs'
        assert receipt.image_url.startswith(f'{test_user}/')


def test_the_storage_helper_is_not_shadowed_by_the_view_function():
    """Regression guard.

    routes/receipts.py defines a view function called upload_receipt. A bare
    `from utils.storage import upload_receipt` is silently shadowed by it, and
    every upload then takes the storage-unavailable path -- with no import
    error and no obvious symptom. Keep the alias.
    """
    import routes.receipts as receipts_route
    from utils.storage import upload_receipt as canonical

    assert receipts_route.store_receipt_file is canonical
    # The view function keeps its own name, and is not the storage helper.
    assert receipts_route.upload_receipt is not canonical


def test_the_real_cloud_libraries_import():
    """The backends import their SDKs lazily, which is what lets the rest of
    this file run with no credentials -- but it also means a broken version
    pin passes every test and only fails on a clean install.

    CI caught exactly that: google-cloud-storage needs google-auth>=2.26 and
    the pin said 2.23.4, so `pip install -r requirements.txt` was impossible
    on a fresh machine while the suite stayed green. This asserts the pinned
    versions are actually importable together.
    """
    from google.auth.transport import requests as google_requests  # noqa: F401
    from google.cloud import storage  # noqa: F401
    from google.cloud import tasks_v2  # noqa: F401
    from google.oauth2 import id_token  # noqa: F401
