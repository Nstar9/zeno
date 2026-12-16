import re
import json
import base64
import secrets
import uuid
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, redirect, url_for
from flask_jwt_extended import (
    create_access_token, 
    create_refresh_token,
    jwt_required, 
    get_jwt_identity,
    get_jwt
)
from sqlalchemy.exc import IntegrityError
from models import db, User
from utils import login_throttle
import os
import requests
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
import jwt as pyjwt

# Create blueprint
auth_bp = Blueprint('auth', __name__)


def _apply_oauth_profile(user, *, provider, provider_id=None, name=None, picture=None):
    """Persist OAuth identity on login/signup."""
    user.auth_provider = provider
    if provider_id:
        user.provider_id = provider_id
    if name:
        user.full_name = name
    if picture:
        user.avatar_url = picture


def _google_client_ids():
    """All Google OAuth client IDs allowed to sign in (web + iOS + Android)."""
    ids = []
    for key in (
        'GOOGLE_CLIENT_ID',
        'GOOGLE_WEB_CLIENT_ID',
        'GOOGLE_IOS_CLIENT_ID',
        'GOOGLE_ANDROID_CLIENT_ID',
    ):
        val = (os.environ.get(key) or '').strip()
        if val and val not in ids:
            ids.append(val)
    for part in (os.environ.get('GOOGLE_CLIENT_IDS') or '').split(','):
        part = part.strip()
        if part and part not in ids:
            ids.append(part)
    return ids


#: Google's signing certificates change rarely (roughly daily) and are the
#: same for everyone. Fetching them on every sign-in added a TLS handshake
#: and a round trip to the one screen where waiting is most expensive.
_CERT_TTL = timedelta(hours=1)
_GOOGLE_TIMEOUT = 8          # seconds; a hung call must not hold a worker
_ISSUERS = ('accounts.google.com', 'https://accounts.google.com')


class _CachingGoogleRequest(google_requests.Request):
    """A google-auth transport that reuses one connection and caches certs.

    google-auth refetches the certificate set on every verification. With
    several client IDs configured that used to mean several fetches per
    sign-in. This keeps them for an hour, which is well inside Google's own
    cache headers, and reuses the TCP connection for the rest.
    """

    _cache = {}

    def __call__(self, url, method='GET', body=None, headers=None, timeout=_GOOGLE_TIMEOUT, **kwargs):
        cached = self._cache.get(url) if method == 'GET' and not body else None
        if cached and cached[0] > datetime.utcnow():
            return cached[1]
        response = super().__call__(url, method=method, body=body, headers=headers,
                                    timeout=timeout or _GOOGLE_TIMEOUT, **kwargs)
        if method == 'GET' and not body and getattr(response, 'status', 0) == 200:
            self._cache[url] = (datetime.utcnow() + _CERT_TTL, response)
        return response


_google_session = requests.Session()
_google_request = _CachingGoogleRequest(session=_google_session)


def _verify_google_id_token(id_token_str):
    """Verify a Google ID token from web or mobile clients.

    One verification, not one per client ID. The signature, issuer and
    expiry are checked by google-auth; the audience is checked here against
    every client we issue tokens for (web, iOS, Android), because a token
    minted for another app must never sign someone in.
    """
    client_ids = _google_client_ids()
    if not client_ids:
        raise ValueError('Google Sign-In is not configured')

    idinfo = id_token.verify_oauth2_token(id_token_str, _google_request, audience=None)

    if idinfo.get('iss') not in _ISSUERS:
        raise ValueError('Google token has an unexpected issuer')
    if idinfo.get('aud') not in client_ids:
        raise ValueError('Google token was issued for a different application')
    return idinfo


def _auth_tokens_response(user, message='Login successful'):
    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))
    return jsonify({
        'message': message,
        'user': user.to_dict(),
        'access_token': access_token,
        'refresh_token': refresh_token,
    }), 200


def _login_or_register_google(idinfo):
    """Find or create user from verified Google ID token payload."""
    email = (idinfo.get('email') or '').lower()
    name = idinfo.get('name') or ''
    google_id = idinfo.get('sub')
    picture = idinfo.get('picture')

    if not email:
        return jsonify({
            'error': 'OAuth Error',
            'message': 'Google did not provide an email address.',
        }), 400

    user = User.query.filter_by(email=email).first()
    if user:
        if user.auth_provider and user.auth_provider != 'google':
            return jsonify({
                'error': 'Email Exists',
                'message': 'This email is registered with a different sign-in method.',
            }), 409
        _apply_oauth_profile(
            user, provider='google', provider_id=google_id, name=name, picture=picture
        )
        db.session.commit()
    else:
        user = User(
            email=email,
            full_name=name or None,
            subscription_status='free',
        )
        user.set_password(secrets.token_urlsafe(32))
        _apply_oauth_profile(
            user, provider='google', provider_id=google_id, name=name, picture=picture
        )
        db.session.add(user)
        db.session.commit()

    return _auth_tokens_response(user, 'Google Sign-In successful')


def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_password(password):
    """
    Validate password strength
    - At least 8 characters
    - Contains at least one letter
    - Contains at least one number
    """
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    
    if not re.search(r'[a-zA-Z]', password):
        return False, "Password must contain at least one letter"
    
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number"
    
    return True, None


@auth_bp.route('/signup', methods=['POST'])
def signup():
    """
    User signup endpoint
    
    Request body:
    {
        "email": "user@example.com",
        "password": "SecurePass123",
        "full_name": "John Doe" (optional)
    }
    """
    try:
        # Validate critical environment variables
        import os
        if not os.environ.get('JWT_SECRET_KEY'):
            print("WARNING: JWT_SECRET_KEY not set!")
            return jsonify({
                'error': 'Configuration Error',
                'message': 'Server configuration error. Please contact support.'
            }), 500
        
        # Get request data
        data = request.get_json()
        
        if not data:
            return jsonify({
                'error': 'Bad Request',
                'message': 'Request body is required'
            }), 400
        
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        full_name = data.get('full_name', '').strip()
        
        # Validate required fields
        if not email:
            return jsonify({
                'error': 'Validation Error',
                'message': 'Email is required'
            }), 400
        
        if not password:
            return jsonify({
                'error': 'Validation Error',
                'message': 'Password is required'
            }), 400
        
        # Validate email format
        if not validate_email(email):
            return jsonify({
                'error': 'Validation Error',
                'message': 'Invalid email format'
            }), 400
        
        # Validate password strength
        is_valid, error_message = validate_password(password)
        if not is_valid:
            return jsonify({
                'error': 'Validation Error',
                'message': error_message
            }), 400
        
        # Check if user already exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return jsonify({
                'error': 'Conflict',
                'message': 'An account with this email already exists'
            }), 409
        
        # Create new user
        user = User(
            email=email,
            full_name=full_name if full_name else None,
            subscription_status='free',
        )
        
        # Hash password
        user.set_password(password)
        
        # Save to database
        db.session.add(user)
        db.session.commit()
        
        # Generate JWT tokens
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))
        
        return jsonify({
            'message': 'Account created successfully',
            'user': user.to_dict(),
            'access_token': access_token,
            'refresh_token': refresh_token
        }), 201
        
    except IntegrityError as e:
        db.session.rollback()
        print(f"IntegrityError during signup: {str(e)}")
        return jsonify({
            'error': 'Database Error',
            'message': 'An account with this email already exists'
        }), 409
        
    except Exception as e:
        db.session.rollback()
        error_msg = str(e)
        print(f"Error during signup: {error_msg}")
        print(f"Error type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        
        # Provide more specific error messages
        if 'password' in error_msg.lower() or 'hash' in error_msg.lower():
            return jsonify({
                'error': 'Password Error',
                'message': 'Failed to process password. Please try again.'
            }), 500
        elif 'database' in error_msg.lower() or 'connection' in error_msg.lower():
            return jsonify({
                'error': 'Database Error',
                'message': 'Database connection error. Please try again in a moment.'
            }), 500
        elif 'token' in error_msg.lower() or 'jwt' in error_msg.lower():
            return jsonify({
                'error': 'Authentication Error',
                'message': 'Failed to generate authentication token. Please try again.'
            }), 500
        else:
            return jsonify({
                'error': 'Internal Server Error',
                'message': f'An unexpected error occurred: {error_msg[:100]}'
            }), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    """
    User login endpoint
    
    Request body:
    {
        "email": "user@example.com",
        "password": "SecurePass123"
    }
    """
    try:
        # Get request data
        data = request.get_json()
        
        if not data:
            return jsonify({
                'error': 'Bad Request',
                'message': 'Request body is required'
            }), 400
        
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        
        # Validate required fields
        if not email or not password:
            return jsonify({
                'error': 'Validation Error',
                'message': 'Email and password are required'
            }), 400

        # Brute-force check happens before we touch the password, so a locked
        # account costs an attacker a cheap 429 rather than a bcrypt verify.
        ip_address = request.headers.get('X-Forwarded-For', request.remote_addr or '').split(',')[0].strip()
        throttled = login_throttle.check(email, ip_address)
        if throttled:
            return jsonify(throttled), 429

        # Find user by email
        user = User.query.filter_by(email=email).first()
        
        if not user:
            # Counted even though the account does not exist -- otherwise an
            # attacker can enumerate addresses for free by watching which
            # attempts get throttled.
            login_throttle.record_failure(email, ip_address)
            return jsonify({
                'error': 'Authentication Failed',
                'message': 'Invalid email or password'
            }), 401
        
        # Verify password
        if not user.check_password(password):
            login_throttle.record_failure(email, ip_address)
            return jsonify({
                'error': 'Authentication Failed',
                'message': 'Invalid email or password'
            }), 401

        login_throttle.clear(email, ip_address)

        # Generate JWT tokens
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))
        
        return jsonify({
            'message': 'Login successful',
            'user': user.to_dict(),
            'access_token': access_token,
            'refresh_token': refresh_token
        }), 200
        
    except Exception as e:
        error_msg = str(e)
        print(f"Error during login: {error_msg}")
        print(f"Error type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        
        # Provide more specific error messages
        if 'database' in error_msg.lower() or 'connection' in error_msg.lower():
            return jsonify({
                'error': 'Database Error',
                'message': 'Database connection error. Please try again in a moment.'
            }), 500
        elif 'token' in error_msg.lower() or 'jwt' in error_msg.lower():
            return jsonify({
                'error': 'Authentication Error',
                'message': 'Failed to generate authentication token. Please try again.'
            }), 500
        else:
            return jsonify({
                'error': 'Internal Server Error',
                'message': f'An unexpected error occurred: {error_msg[:100]}'
            }), 500


def _google_auth_url():
    """Where to send someone to sign in with Google, or None if unconfigured."""
    client_id = os.environ.get('GOOGLE_CLIENT_ID')
    if not client_id:
        return None
    redirect_uri = os.environ.get(
        'GOOGLE_REDIRECT_URI',
        f"{request.scheme}://{request.host}/api/auth/google/callback"
    )
    # Encoded here rather than left to the browser, so the URL handed to a
    # client and the URL we redirect to are byte-for-byte the same one.
    from urllib.parse import urlencode

    return 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode({
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': 'openid email profile',
        'access_type': 'offline',
    })


@auth_bp.route('/google/url', methods=['GET'])
def google_auth_url():
    """The Google sign-in URL, so a client can send the browser straight there.

    Navigating to /api/auth/google first means the person waits for this
    service before Google even opens -- and on a cold instance that is the
    slowest moment in the product. A client that asks for this URL while the
    sign-in page is loading turns that wait into no wait at all, and warms
    this service for the callback that follows.
    """
    url = _google_auth_url()
    if not url:
        return jsonify({
            'error': 'OAuth Not Configured',
            'message': 'Google Sign-In is not currently available. Please sign up with email instead.',
        }), 503
    return jsonify({'url': url}), 200


@auth_bp.route('/google', methods=['GET'])
def google_login():
    """
    Google OAuth login endpoint
    Redirects to Google OAuth or returns error if not configured
    """
    url = _google_auth_url()
    if not url:
        # Return error JSON for frontend to handle
        return jsonify({
            'error': 'OAuth Not Configured',
            'message': 'Google Sign-In is not currently available. Please sign up with email instead.'
        }), 503

    return redirect(url)


@auth_bp.route('/google/callback', methods=['GET'])
def google_callback():
    """
    Google OAuth callback endpoint
    Handles the OAuth callback and creates/logs in user
    """
    code = request.args.get('code')
    error = request.args.get('error')
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
    
    if error:
        return redirect(f"{frontend_url}/signup?error=oauth_cancelled")
    
    if not code:
        return redirect(f"{frontend_url}/signup?error=oauth_failed")
    
    try:
        google_client_id = os.environ.get('GOOGLE_CLIENT_ID')
        google_client_secret = os.environ.get('GOOGLE_CLIENT_SECRET')
        
        if not google_client_id or not google_client_secret:
            return redirect(f"{frontend_url}/signup?error=oauth_not_configured")
        
        # Exchange authorization code for tokens
        token_url = 'https://oauth2.googleapis.com/token'
        redirect_uri = os.environ.get(
            'GOOGLE_REDIRECT_URI',
            f"{request.scheme}://{request.host}/api/auth/google/callback"
        )
        
        token_data = {
            'code': code,
            'client_id': google_client_id,
            'client_secret': google_client_secret,
            'redirect_uri': redirect_uri,
            'grant_type': 'authorization_code'
        }
        
        token_response = requests.post(token_url, data=token_data, timeout=_GOOGLE_TIMEOUT)
        token_response.raise_for_status()
        tokens = token_response.json()
        
        id_token_str = tokens.get('id_token')
        if not id_token_str:
            return redirect(f"{frontend_url}/signup?error=oauth_failed")
        
        # Verify and decode the ID token
        try:
            idinfo = _verify_google_id_token(id_token_str)
        except Exception as verify_err:
            print(f"Google token verification error: {type(verify_err).__name__}: {str(verify_err)}")
            return redirect(f"{frontend_url}/signup?error=oauth_verification_failed")
        
        # Extract user information
        email = idinfo.get('email', '').lower()
        name = idinfo.get('name', '')
        google_id = idinfo.get('sub')
        picture = idinfo.get('picture')
        
        if not email:
            return redirect(f"{frontend_url}/signup?error=oauth_no_email")
        
        # Check if user exists
        user = User.query.filter_by(email=email).first()
        
        if user:
            if user.auth_provider and user.auth_provider != 'google':
                return redirect(f"{frontend_url}/signup?error=email_exists")
            _apply_oauth_profile(user, provider='google', provider_id=google_id, name=name, picture=picture)
            db.session.commit()
        else:
            user = User(
                email=email,
                full_name=name if name else None,
                subscription_status='free',
            )
            user.set_password(secrets.token_urlsafe(32))
            _apply_oauth_profile(user, provider='google', provider_id=google_id, name=name, picture=picture)
            db.session.add(user)
            db.session.commit()
        
        # Generate JWT tokens
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))
        
        # Redirect to frontend with tokens
        return redirect(
            f"{frontend_url}/auth/callback?"
            f"access_token={access_token}&"
            f"refresh_token={refresh_token}&"
            f"user_id={user.id}"
        )
        
    except requests.exceptions.RequestException as e:
        print(f"Google OAuth error: {str(e)}")
        return redirect(f"{frontend_url}/signup?error=oauth_request_failed")
    except Exception as e:
        print(f"Google OAuth error: {str(e)}")
        db.session.rollback()
        return redirect(f"{frontend_url}/signup?error=oauth_server_error")


@auth_bp.route('/google/mobile', methods=['POST'])
def google_mobile():
    """Mobile Google Sign-In — exchange ID token for Zeno JWT session."""
    try:
        data = request.get_json(silent=True) or {}
        id_token_str = (data.get('id_token') or '').strip()
        if not id_token_str:
            return jsonify({
                'error': 'Bad Request',
                'message': 'id_token is required',
            }), 400

        try:
            idinfo = _verify_google_id_token(id_token_str)
        except Exception as verify_err:
            print(f"Google mobile token error: {verify_err}")
            return jsonify({
                'error': 'Token Verification Failed',
                'message': 'Invalid Google sign-in token',
            }), 401

        result = _login_or_register_google(idinfo)
        if isinstance(result, tuple) and result[1] != 200:
            return result
        return result

    except Exception as e:
        db.session.rollback()
        print(f"Google mobile OAuth error: {e}")
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'Google Sign-In failed',
        }), 500


@auth_bp.route('/apple', methods=['GET'])
def apple_login():
    """
    Apple OAuth login endpoint
    Note: Apple Sign-In requires JavaScript implementation on frontend
    This endpoint is for validation/fallback
    """
    apple_client_id = os.environ.get('APPLE_CLIENT_ID')
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
    
    if not apple_client_id:
        return jsonify({
            'error': 'OAuth Not Configured',
            'message': 'Apple Sign-In is not currently available. Please sign up with email instead.'
        }), 503
    
    # Apple Sign-In is typically handled client-side with Apple's JS SDK
    # The frontend should call /apple/callback directly with the identity token
    return jsonify({
        'error': 'Use Apple Sign-In Button',
        'message': 'Please use the Apple Sign-In button on the frontend. It will call /apple/callback with the identity token.'
    }), 400


@auth_bp.route('/apple/callback', methods=['POST'])
def apple_callback():
    """
    Apple OAuth callback endpoint
    Receives identity token from frontend after Apple Sign-In
    """
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
    
    try:
        data = request.get_json()
        if not data:
            return jsonify({
                'error': 'Bad Request',
                'message': 'Request body is required'
            }), 400
        
        identity_token = data.get('identity_token')
        authorization_code = data.get('authorization_code')  # Optional
        
        if not identity_token:
            return jsonify({
                'error': 'Bad Request',
                'message': 'Identity token is required'
            }), 400
        
        # Get Apple configuration
        apple_client_id = os.environ.get('APPLE_CLIENT_ID')
        apple_team_id = os.environ.get('APPLE_TEAM_ID')
        apple_key_id = os.environ.get('APPLE_KEY_ID')
        apple_private_key = os.environ.get('APPLE_PRIVATE_KEY')
        
        if not all([apple_client_id, apple_team_id, apple_key_id, apple_private_key]):
            return jsonify({
                'error': 'OAuth Not Configured',
                'message': 'Apple Sign-In is not fully configured. Please use email signup.'
            }), 503
        
        # Verify and decode the Apple identity token
        try:
            # Apple's public keys URL
            apple_keys_url = 'https://appleid.apple.com/auth/keys'
            keys_response = requests.get(apple_keys_url)
            keys_response.raise_for_status()
            apple_keys = keys_response.json()
            
            # Decode token header to get key ID
            unverified_header = pyjwt.get_unverified_header(identity_token)
            kid = unverified_header.get('kid')
            
            # Find the matching key and convert to PEM format
            public_key = None
            for key in apple_keys.get('keys', []):
                if key['kid'] == kid:
                    # Convert JWK to PEM format
                    from cryptography.hazmat.primitives.asymmetric import rsa
                    from cryptography.hazmat.primitives import serialization
                    import base64
                    
                    # Extract modulus and exponent
                    n = base64.urlsafe_b64decode(key['n'] + '==')
                    e = base64.urlsafe_b64decode(key['e'] + '==')
                    
                    # Convert to integers
                    modulus = int.from_bytes(n, 'big')
                    exponent = int.from_bytes(e, 'big')
                    
                    # Create RSA public key
                    public_key_obj = rsa.RSAPublicNumbers(exponent, modulus).public_key()
                    public_key = public_key_obj.public_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PublicFormat.SubjectPublicKeyInfo
                    )
                    break
            
            if not public_key:
                return jsonify({
                    'error': 'Token Verification Failed',
                    'message': 'Could not verify Apple token'
                }), 401
            
            # Verify and decode the token
            decoded_token = pyjwt.decode(
                identity_token,
                public_key,
                algorithms=['RS256'],
                audience=apple_client_id,
                issuer='https://appleid.apple.com'
            )
            
        except Exception as e:
            print(f"Apple token verification error: {str(e)}")
            return jsonify({
                'error': 'Token Verification Failed',
                'message': 'Invalid Apple identity token'
            }), 401
        
        # Extract user information
        email = decoded_token.get('email', '').lower()
        apple_id = decoded_token.get('sub')
        email_verified = decoded_token.get('email_verified', False)
        
        # Apple may not provide email in token if user previously signed in
        # In that case, email might be in the original request
        if not email and 'email' in data:
            email = data.get('email', '').lower()
        
        if not email:
            return jsonify({
                'error': 'Email Required',
                'message': 'Email is required but not provided by Apple'
            }), 400
        
        # Check if user exists
        user = User.query.filter_by(email=email).first()
        
        if user:
            # User exists - log them in
            # Check auth_provider if column exists
            if hasattr(user, 'auth_provider'):
                if user.auth_provider != 'apple' and user.auth_provider:
                    # User exists with different auth provider
                    return jsonify({
                        'error': 'Email Exists',
                        'message': 'An account with this email already exists with a different sign-in method'
                    }), 409
                
                # Update provider info if needed
                if not user.auth_provider:
                    user.auth_provider = 'apple'
                    if hasattr(user, 'provider_id'):
                        user.provider_id = apple_id
            else:
                # Database doesn't have auth_provider column yet
                pass
            
            db.session.commit()
        else:
            # Create new user
            full_name = data.get('full_name')  # From frontend if provided
            user = User(
                email=email,
                full_name=full_name if full_name else None,
                subscription_status='free',
            )
            # Only set auth_provider if column exists
            if hasattr(user, 'auth_provider'):
                user.auth_provider = 'apple'
            if hasattr(user, 'provider_id'):
                user.provider_id = apple_id
            db.session.add(user)
            db.session.commit()
        
        # Generate JWT tokens
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))
        
        return jsonify({
            'message': 'Apple Sign-In successful',
            'user': user.to_dict(),
            'access_token': access_token,
            'refresh_token': refresh_token
        }), 200
        
    except Exception as e:
        print(f"Apple OAuth error: {str(e)}")
        db.session.rollback()
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred during Apple Sign-In'
        }), 500


@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """
    Refresh access token using refresh token
    
    Headers:
    Authorization: Bearer <refresh_token>
    """
    try:
        # Get user ID from refresh token
        user_id = get_jwt_identity()
        
        # Verify user exists
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'error': 'Authentication Failed',
                'message': 'User not found'
            }), 401
        
        # Generate new access token
        access_token = create_access_token(identity=str(user.id))
        
        return jsonify({
            'access_token': access_token
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred'
        }), 500


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_current_user():
    """
    Get current authenticated user
    
    Headers:
    Authorization: Bearer <access_token>
    """
    try:
        user_id = get_jwt_identity()
        if not user_id:
            return jsonify({'error': 'Unauthorized', 'message': 'Authentication required'}), 401

        try:
            user = db.session.get(User, uuid.UUID(str(user_id)))
        except (ValueError, TypeError):
            user = None
        
        if not user:
            return jsonify({
                'error': 'Not Found',
                'message': 'User not found'
            }), 404
        
        from utils.team import memberships_for

        return jsonify({
            'user': {**user.to_dict(), 'memberships': memberships_for(user)}
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected error occurred'
        }), 500


@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """
    Logout user (client should delete tokens)
    
    Headers:
    Authorization: Bearer <access_token>
    """
    # In a production app, you'd add the token to a blacklist here
    # For now, we'll just return success
    # The client should delete the tokens from storage
    
    return jsonify({
        'message': 'Logout successful'
    }), 200


@auth_bp.route('/microsoft', methods=['GET'])
def microsoft_login():
    client_id = os.environ.get('MICROSOFT_CLIENT_ID')
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')

    if not client_id:
        return redirect(f"{frontend_url}/login?error=microsoft_not_configured")

    redirect_uri = os.environ.get(
        'MICROSOFT_REDIRECT_URI',
        f"{request.scheme}://{request.host}/api/auth/microsoft/callback"
    )
    auth_url = (
        f"https://login.microsoftonline.com/common/oauth2/v2.0/authorize?"
        f"client_id={client_id}&"
        f"redirect_uri={redirect_uri}&"
        f"response_type=code&"
        f"scope=openid+email+profile&"
        f"response_mode=query"
    )
    return redirect(auth_url)


@auth_bp.route('/microsoft/callback', methods=['GET'])
def microsoft_callback():
    code = request.args.get('code')
    error = request.args.get('error')
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')

    if error or not code:
        return redirect(f"{frontend_url}/login?error=microsoft_cancelled")

    try:
        client_id = os.environ.get('MICROSOFT_CLIENT_ID')
        client_secret = os.environ.get('MICROSOFT_CLIENT_SECRET')

        if not client_id or not client_secret:
            return redirect(f"{frontend_url}/login?error=microsoft_not_configured")

        redirect_uri = os.environ.get(
            'MICROSOFT_REDIRECT_URI',
            f"{request.scheme}://{request.host}/api/auth/microsoft/callback"
        )

        token_resp = requests.post(
            'https://login.microsoftonline.com/common/oauth2/v2.0/token',
            data={
                'code': code,
                'client_id': client_id,
                'client_secret': client_secret,
                'redirect_uri': redirect_uri,
                'grant_type': 'authorization_code',
                'scope': 'openid email profile',
            }
        )
        if token_resp.status_code != 200:
            print(f"Microsoft token exchange failed: {token_resp.status_code} {token_resp.text}")
            return redirect(f"{frontend_url}/login?error=microsoft_request_failed")
        tokens = token_resp.json()

        # The id_token already carries email/name from the openid scopes —
        # decode it directly instead of calling Graph (which needs User.Read).
        email = ''
        name = ''
        id_token_str = tokens.get('id_token')
        if id_token_str:
            claims = pyjwt.decode(id_token_str, options={"verify_signature": False})
            email = (claims.get('email') or claims.get('preferred_username') or '').lower()
            name = claims.get('name', '')

        # Fall back to Microsoft Graph only if the id_token lacked an email.
        if not email and tokens.get('access_token'):
            try:
                profile_resp = requests.get(
                    'https://graph.microsoft.com/v1.0/me',
                    headers={'Authorization': f"Bearer {tokens['access_token']}"},
                    params={'$select': 'displayName,mail,userPrincipalName'}
                )
                if profile_resp.status_code == 200:
                    profile = profile_resp.json()
                    email = (profile.get('mail') or profile.get('userPrincipalName', '')).lower()
                    name = name or profile.get('displayName', '')
                else:
                    print(f"Microsoft Graph /me failed: {profile_resp.status_code} {profile_resp.text}")
            except requests.exceptions.RequestException as ge:
                print(f"Microsoft Graph fallback error: {ge}")

        if not email:
            return redirect(f"{frontend_url}/login?error=microsoft_no_email")

        user = User.query.filter_by(email=email).first()
        if user:
            if name:
                user.full_name = name
            user.auth_provider = user.auth_provider or 'microsoft'
            db.session.commit()
        else:
            user = User(
                email=email,
                full_name=name or None,
                subscription_status='free',
                auth_provider='microsoft',
            )
            user.set_password(secrets.token_urlsafe(32))
            db.session.add(user)
            db.session.commit()

        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))

        return redirect(
            f"{frontend_url}/auth/callback?"
            f"access_token={access_token}&"
            f"refresh_token={refresh_token}&"
            f"user_id={user.id}"
        )

    except requests.exceptions.RequestException as e:
        print(f"Microsoft OAuth error: {str(e)}")
        return redirect(f"{frontend_url}/login?error=microsoft_request_failed")
    except Exception as e:
        print(f"Microsoft OAuth error: {str(e)}")
        db.session.rollback()
        return redirect(f"{frontend_url}/login?error=microsoft_server_error")
