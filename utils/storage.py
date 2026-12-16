"""Object storage for receipt evidence.

One interface, swappable backends. The application never learns which cloud
it is talking to, and the database never stores a provider URL — only an
object key.

    gcs      Google Cloud Storage. Production.
    memory   In-process dictionary. Tests and local development, so the whole
             storage path is exercised with no credentials and no network.

Receipts are personal financial documents. Every object is private, and
readers get a short-lived signed URL — never a public link.
"""

import io
import os
import re
import uuid
from abc import ABC, abstractmethod
from urllib.parse import urlparse, unquote

from flask import current_app
from werkzeug.utils import secure_filename

#: How long a signed receipt link stays valid. Short enough that a leaked URL
#: stops working quickly, long enough to load a dashboard.
SIGNED_URL_TTL = 3600

#: What we accept as receipt evidence. Anything else is rejected at upload
#: rather than discovered later by the extractor.
ALLOWED_EXTENSIONS = frozenset({'jpg', 'jpeg', 'png', 'webp', 'heic', 'heif', 'pdf'})
ALLOWED_CONTENT_TYPES = frozenset({
    'image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif',
    'application/pdf',
})

DEFAULT_EXTENSION = 'jpg'
DEFAULT_CONTENT_TYPE = 'application/octet-stream'

#: A legitimate key is "<user-uuid>/<uuid>.<ext>". Anything with traversal,
#: a leading slash, a backslash or a control character is refused — keys can
#: arrive from stored data, so this is a real boundary, not a formality.
_SAFE_KEY = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._\-/]{0,512}$')


class StorageError(Exception):
    """Raised when an object cannot be stored or removed."""


# --------------------------------------------------------------------------
# Keys
# --------------------------------------------------------------------------

def build_key(user_id, filename):
    """A collision-free, guess-resistant key namespaced to one user.

    The original filename is deliberately discarded except for its extension:
    customer filenames carry personal information ("tax-return-2025.pdf") and
    have no business appearing in an object path.
    """
    ext = DEFAULT_EXTENSION
    if filename:
        cleaned = secure_filename(filename)
        if '.' in cleaned:
            candidate = cleaned.rsplit('.', 1)[-1].lower()
            if candidate in ALLOWED_EXTENSIONS:
                ext = candidate
    return f"{user_id}/{uuid.uuid4()}.{ext}"


def is_safe_key(key):
    if not key or '..' in key or key.startswith('/'):
        return False
    return bool(_SAFE_KEY.match(key))


def normalize_key(stored_value):
    """Return an object key from whatever a row happens to hold.

    New rows store bare keys. Rows written before the storage migration hold a
    full provider URL, and rows with a `placeholder://` value hold nothing at
    all. Returns None when there is no signable object, so callers can pass
    the value through untouched.
    """
    if not stored_value or stored_value.startswith('placeholder'):
        return None

    if '://' not in stored_value:
        return stored_value if is_safe_key(stored_value) else None

    # Legacy provider URL. Take the path, and drop a leading bucket segment
    # for the path-style form (https://host/bucket/key).
    key = unquote(urlparse(stored_value).path.lstrip('/'))
    for config_key in ('GCS_BUCKET_NAME', 'S3_BUCKET_NAME'):
        bucket = current_app.config.get(config_key)
        if bucket and key.startswith(f"{bucket}/"):
            key = key[len(bucket) + 1:]
            break

    return key if is_safe_key(key) else None


# --------------------------------------------------------------------------
# Backends
# --------------------------------------------------------------------------

class StorageBackend(ABC):
    name = 'abstract'

    @abstractmethod
    def put(self, fileobj, key, content_type):
        """Store an object privately. Overwrites are not expected — keys are
        unique per upload — but must not raise if they happen."""

    @abstractmethod
    def signed_url(self, key, expires_in):
        """A short-lived read URL for a private object."""

    @abstractmethod
    def delete(self, key):
        """Remove an object. Must not raise if it is already gone."""

    @abstractmethod
    def bytes_under_prefix(self, prefix):
        """Total size of every object under a key prefix."""

    @abstractmethod
    def exists(self, key):
        ...


class MemoryBackend(StorageBackend):
    """In-process storage. Used by tests and local development.

    Deliberately a real implementation of the contract rather than a stub:
    if a code path works against this, it works against Cloud Storage, which
    is what lets the whole upload flow be tested with no credentials.
    """

    name = 'memory'

    def __init__(self):
        self._objects = {}

    def put(self, fileobj, key, content_type):
        fileobj.seek(0)
        self._objects[key] = {'data': fileobj.read(), 'content_type': content_type}

    def signed_url(self, key, expires_in):
        if key not in self._objects:
            raise StorageError(f'no such object: {key}')
        return f'memory://{key}?expires_in={expires_in}'

    def delete(self, key):
        self._objects.pop(key, None)

    def bytes_under_prefix(self, prefix):
        return sum(
            len(obj['data']) for k, obj in self._objects.items() if k.startswith(prefix)
        )

    def exists(self, key):
        return key in self._objects

    # Test helper, not part of the interface.
    def read(self, key):
        return self._objects[key]['data']


class GCSBackend(StorageBackend):
    """Google Cloud Storage.

    Credentials come from Application Default Credentials — the Cloud Run
    service account. No key file exists anywhere.
    """

    name = 'gcs'

    def __init__(self, bucket_name):
        if not bucket_name:
            raise StorageError('GCS_BUCKET_NAME is not configured')
        self.bucket_name = bucket_name
        self._client = None

    def _bucket(self):
        if self._client is None:
            # Imported lazily so neither the test suite nor CI needs the
            # google-cloud-storage dependency resolved at import time.
            import google.auth
            from google.cloud import storage

            # The cloud-platform scope is requested explicitly because Cloud
            # Run's default credentials do not carry it, and signing a V4 URL
            # goes through the IAM credentials API, which requires it. Without
            # this, uploads succeed and every signed URL fails with
            # ACCESS_TOKEN_SCOPE_INSUFFICIENT -- so images silently break while
            # everything else looks healthy.
            credentials, _ = google.auth.default(
                scopes=['https://www.googleapis.com/auth/cloud-platform']
            )
            self._client = storage.Client(credentials=credentials)
        return self._client.bucket(self.bucket_name)

    def put(self, fileobj, key, content_type):
        fileobj.seek(0)
        blob = self._bucket().blob(key)
        # Objects are private: the bucket uses uniform bucket-level access
        # with public access prevention, so there is no ACL to get wrong.
        blob.upload_from_file(fileobj, content_type=content_type, rewind=True)

    def signed_url(self, key, expires_in):
        """A V4 signed URL, signed with or without a local private key.

        This is the part of Cloud Storage that surprises people. On Cloud Run
        the service account has no downloadable private key, so signing
        locally is impossible and `generate_signed_url` raises. The fix is to
        sign through the IAM credentials API by passing the service account
        email and a fresh access token — which requires that service account
        to hold `roles/iam.serviceAccountTokenCreator` on itself.

        We try local signing first (which is what a key-bearing credential in
        local development does) and fall back to IAM signing. If the
        token-creator role is missing, this raises a permission error and
        every receipt image breaks while uploads keep working — an odd
        symptom that is worth recognising quickly.
        """
        from datetime import timedelta

        blob = self._bucket().blob(key)
        options = {
            'version': 'v4',
            'expiration': timedelta(seconds=expires_in),
            'method': 'GET',
        }

        try:
            return blob.generate_signed_url(**options)
        except Exception:
            import google.auth.transport.requests

            credentials = self._client._credentials
            credentials.refresh(google.auth.transport.requests.Request())
            return blob.generate_signed_url(
                service_account_email=credentials.service_account_email,
                access_token=credentials.token,
                **options,
            )

    def delete(self, key):
        from google.cloud.exceptions import NotFound

        try:
            self._bucket().blob(key).delete()
        except NotFound:
            pass  # already gone is the desired end state

    def bytes_under_prefix(self, prefix):
        self._bucket()  # ensure the client exists
        return sum(
            blob.size or 0
            for blob in self._client.list_blobs(self.bucket_name, prefix=prefix)
        )

    def exists(self, key):
        return self._bucket().blob(key).exists()


# --------------------------------------------------------------------------
# Backend selection
# --------------------------------------------------------------------------

def _build_backend(app):
    backend = (app.config.get('STORAGE_BACKEND') or 'gcs').strip().lower()
    if backend == 'memory':
        return MemoryBackend()
    if backend == 'gcs':
        return GCSBackend(app.config.get('GCS_BUCKET_NAME'))
    raise StorageError(f'unknown STORAGE_BACKEND: {backend!r}')


def get_backend():
    """The configured backend, built once per application."""
    app = current_app._get_current_object()
    if not hasattr(app, '_zeno_storage'):
        app._zeno_storage = _build_backend(app)
    return app._zeno_storage


def reset_backend():
    """Drop the cached backend. Tests use this to isolate storage state."""
    app = current_app._get_current_object()
    if hasattr(app, '_zeno_storage'):
        del app._zeno_storage


# --------------------------------------------------------------------------
# What the application calls
# --------------------------------------------------------------------------

def upload_receipt(file, user_id):
    """Store a receipt and return its object key.

    Returns a key, never a URL. The database is provider-agnostic.
    """
    content_type = (getattr(file, 'content_type', None) or '').lower().split(';')[0]
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise StorageError(f'unsupported file type: {content_type}')

    key = build_key(user_id, getattr(file, 'filename', None))
    try:
        get_backend().put(file, key, content_type or DEFAULT_CONTENT_TYPE)
    except StorageError:
        raise
    except Exception as exc:
        raise StorageError(f'could not store receipt: {exc}') from exc
    return key


def sign_image_url(stored_value, expires_in=SIGNED_URL_TTL):
    """A short-lived readable URL for a stored receipt.

    Returns the input unchanged when there is nothing to sign, or when signing
    fails — a broken image link must never take down an API response that is
    otherwise correct.
    """
    key = normalize_key(stored_value)
    if not key:
        return stored_value
    try:
        return get_backend().signed_url(key, expires_in)
    except Exception as exc:
        current_app.logger.warning(f'failed to sign {key}: {exc}')
        return stored_value


def delete_receipt(stored_value):
    """Remove a stored receipt. Never raises: deletion is best-effort and the
    caller is usually already committing a database change."""
    key = normalize_key(stored_value)
    if not key:
        return
    try:
        get_backend().delete(key)
    except Exception as exc:
        current_app.logger.warning(f'failed to delete {key}: {exc}')


def user_storage_bytes(user_id):
    """Bytes this user is storing. Every object lives under "<user_id>/"."""
    try:
        return get_backend().bytes_under_prefix(f'{user_id}/')
    except Exception as exc:
        current_app.logger.warning(f'failed to measure storage for {user_id}: {exc}')
        return 0
