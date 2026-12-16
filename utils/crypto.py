"""Symmetric encryption for secrets at rest (Plaid access tokens).

Uses Fernet (AES-128-CBC + HMAC). The key is derived from PLAID_TOKEN_KEY
if set (a urlsafe base64 32-byte key), otherwise from the app SECRET_KEY —
so no extra config is required, but a dedicated key can be rotated in
independently of session secrets.
"""
import base64
import hashlib
import os

from cryptography.fernet import Fernet
from flask import current_app


def _fernet():
    explicit = os.environ.get('PLAID_TOKEN_KEY')
    if explicit:
        return Fernet(explicit)
    secret = current_app.config['SECRET_KEY']
    derived = base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest())
    return Fernet(derived)


def encrypt_token(plaintext):
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_token(ciphertext):
    return _fernet().decrypt(ciphertext.encode()).decode()
