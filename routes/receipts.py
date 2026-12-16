import os
from datetime import datetime
import uuid
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id
from werkzeug.utils import secure_filename
from sqlalchemy import desc

from models import db, Receipt, User
from utils.plan_limits import check_fair_use

# utils.storage imports no cloud SDK at module load, so this always works --
# no fallback stub that would quietly write placeholder rows into a financial
# ledger. Backend selection is config (STORAGE_BACKEND).
from utils.storage import (
    ALLOWED_EXTENSIONS,
    StorageError,
    delete_receipt,
    sign_image_url,
)
# Aliased: the view function below is also called upload_receipt, and a bare
# import is silently shadowed by it.
from utils.storage import upload_receipt as store_receipt_file
from utils.receipt_tasks import queue_extraction
from utils.close import PeriodLockedError

from utils.pii import mask_card_numbers


def _sign_receipt_dict(receipt_dict):
    """Swap a receipt dict's stored (private) image_url for a short-lived signed
    URL the browser can actually load. Safe to call on any receipt dict."""
    if isinstance(receipt_dict, dict) and receipt_dict.get('image_url'):
        receipt_dict['image_url'] = sign_image_url(receipt_dict['image_url'])
    return receipt_dict

try:
    from utils.ai_extractor import extract_receipt_data
except ImportError:
    def extract_receipt_data(image_url):
        print(f"[AI FALLBACK] Dummy extraction for {image_url}")
        return {
            'vendor': 'Uploaded Receipt',
            'amount': 25.99,
            'currency': 'USD',
            'date': datetime.now().strftime('%Y-%m-%d'),
            'category': 'Other',
            'confidence': 0.8
        }

try:
    from utils.duplicate_detector import check_for_duplicates_on_upload
except ImportError:
    def check_for_duplicates_on_upload(receipt, user_id):
        return None

# Create blueprint
receipts_bp = Blueprint('receipts', __name__)

# Allowed file extensions

def allowed_file(filename):
    # Delegates to utils.storage.ALLOWED_EXTENSIONS so there is exactly one
    # answer to "what can Zeno read?", shared by the route and the backend.
    return (
        bool(filename)
        and '.' in filename
        and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
    )

@receipts_bp.route('/upload', methods=['POST', 'OPTIONS'])
@jwt_required(optional=True)  # Make optional for OPTIONS
def upload_receipt():
    """
    Upload receipt and extract data with AI
    
    Request: multipart/form-data
    - file: file (image)  [Fixed for frontend]
    - notes: string (optional)
    """
    # Handle OPTIONS preflight
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        # Get current user
        user_id = current_business_id()
        
        if not user_id:
            return jsonify({
                'error': 'Unauthorized',
                'message': 'Authentication required'
            }), 401
        
        user = User.query.get(uuid.UUID(str(user_id)))  # Ensure UUID
        
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404

        # Scanning is never sold — it is the front door, not the product.
        # The only ceiling is fair use: an abuse control, not a paywall.
        fair_use = check_fair_use(user)
        if fair_use:
            return jsonify(fair_use), 429

        # Fixed: Check for 'file' (common frontend key)
        if 'file' not in request.files:
            print(f"[upload] No 'file' in FormData. Available keys: {list(request.files.keys())}")
            print(f"[upload] Form data keys: {list(request.form.keys())}")
            return jsonify({
                'error': 'No receipt file provided',
                'message': 'Please ensure you are uploading a file'
            }), 400
        
        file = request.files['file']
        
        # Check if file is selected
        if file.filename == '':
            return jsonify({
                'error': 'No file selected'
            }), 400
        
        # Validate file type
        if not allowed_file(file.filename):
            return jsonify({
                'error': 'Unsupported file',
                'message': (
                    'Zeno reads photos and PDFs of receipts — JPEG, PNG, WebP, '
                    'HEIC or PDF. Try a photo of the receipt instead.'
                ),
                'code': 'UNSUPPORTED_FILE_TYPE',
            }), 400
        
        # Get optional notes (strip any card numbers before they touch the DB)
        notes = mask_card_numbers(request.form.get('notes', '').strip())
        print(f"[upload] Processing {file.filename} for user {user_id}")
        
        # Store the evidence. This must succeed before a row exists.
        #
        # This used to fall back to a "placeholder://" row when storage
        # failed, which meant the customer got a receipt with no document
        # behind it and no error -- in a product whose whole value is the
        # evidence trail. We would rather ask them to try again than keep a
        # record we cannot prove.
        try:
            image_url = store_receipt_file(file, user_id)
        except StorageError as e:
            # Content-type rejection: the customer can act on this.
            current_app.logger.info(f'rejected upload for user {user_id}: {e}')
            return jsonify({
                'error': 'Unsupported file',
                'message': (
                    'Zeno reads photos and PDFs of receipts — JPEG, PNG, WebP, '
                    'HEIC or PDF. Try a photo of the receipt instead.'
                ),
                'code': 'UNSUPPORTED_FILE_TYPE',
            }), 400
        except Exception as e:
            # Storage itself is unavailable. Nothing was saved, nothing was
            # charged, and their receipt is still on their phone.
            current_app.logger.error(f'storage unavailable on upload: {e}')
            return jsonify({
                'error': 'Could not save your receipt',
                'message': (
                    'We could not store your receipt just now, so nothing was '
                    'saved and nothing was lost — your file is still on your '
                    'device. Please try again in a moment.'
                ),
                'code': 'STORAGE_UNAVAILABLE',
            }), 503
        
        # Extraction happens in the background (utils/receipt_tasks.py).
        # It used to run here, inside the request: the customer watched a
        # spinner for seconds while a server thread was held for a model
        # call, which caps one instance at roughly ten uploads a second and
        # lets a slow model response make login slow too.
        # Create the row in a pending state. Fields stay empty until the
        # worker fills them -- an empty row that says "reading this" is more
        # honest than a row invented with "Receipt Upload" and $0.00, which
        # is what this used to write when extraction failed.
        receipt = Receipt(
            user_id=uuid.UUID(str(user_id)),
            image_url=image_url,
            processing_status=Receipt.STATUS_PENDING,
            currency='USD',
            is_verified=False,
            notes=notes or '',
        )

        # Save to database
        db.session.add(receipt)
        db.session.commit()

        # Queue AFTER the commit. A worker that arrives before the row is
        # visible would find nothing and treat it as a deleted receipt.
        queue_extraction(receipt.id)
        
        # Check for duplicates
        duplicate_info = None
        try:
            duplicate = check_for_duplicates_on_upload(receipt, uuid.UUID(str(user_id)))
            if duplicate:
                duplicate_info = {
                    'receipt_id': str(duplicate['receipt'].id),
                    'confidence': duplicate['confidence'],
                    'reasons': duplicate['reasons'],
                    'duplicate_receipt': duplicate['receipt'].to_dict()
                }
                print(f"⚠️ Potential duplicate detected: {duplicate_info['confidence']*100}% confidence")
        except Exception as e:
            print(f"⚠️ Duplicate detection error: {str(e)}")
            # Don't fail the upload if duplicate detection fails
        
        # Response with fallback if to_dict missing
        receipt_dict = getattr(receipt, 'to_dict', lambda: {
            'id': str(receipt.id),
            'vendor_name': receipt.vendor_name,
            'amount': receipt.amount,
            'transaction_date': receipt.transaction_date.isoformat() if receipt.transaction_date else None,
            'category': receipt.category,
            'notes': receipt.notes,
            'image_url': receipt.image_url
        })()
        _sign_receipt_dict(receipt_dict)

        response_data = {
            # The receipt is stored; reading it is still in flight. The client
            # shows the row immediately in its pending state and fills it in
            # when processing_status reaches 'complete'.
            'message': 'Receipt saved. Reading it now…',
            'receipt': receipt_dict,
            'processing_status': receipt.processing_status,
        }
        
        if duplicate_info:
            response_data['duplicate_warning'] = duplicate_info
        
        return jsonify(response_data), 201
        
    except Exception as e:
        print(f"❌ Upload error: {str(e)}")
        import traceback
        traceback.print_exc()
        db.session.rollback()
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

@receipts_bp.route('/', methods=['POST', 'OPTIONS'])
@jwt_required(optional=True)  # Make optional for OPTIONS
def create_receipt():
    """
    Manually create receipt without image (Add Expense)
    """
    # Handle OPTIONS preflight
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        user_id = current_business_id()
        
        if not user_id:
            return jsonify({
                'error': 'Unauthorized',
                'message': 'Authentication required'
            }), 401
        
        print(f"[create_receipt] User ID: {user_id}")
        
        # Ensure UUID type for DB operations
        try:
            user_uuid = uuid.UUID(str(user_id))
        except Exception as e:
            print(f"❌ Invalid UUID: {e}")
            return jsonify({
                'error': 'Unauthorized',
                'message': 'Invalid user identity in token'
            }), 401
        
        data = request.get_json()
        print(f"[create_receipt] Request data: {data}")
        
        if not data:
            return jsonify({
                'error': 'Request body is required'
            }), 400
        
        # Flexible mapping: Accept 'vendor' or 'vendor_name', 'date' or 'transaction_date'
        vendor_name = mask_card_numbers((data.get('vendor') or data.get('vendor_name', '')).strip())
        amount_str = data.get('amount')
        transaction_date_str = data.get('date') or data.get('transaction_date', '')
        category = data.get('category', 'Other')
        notes = mask_card_numbers(data.get('notes', '').strip())
        
        # Validate
        if not vendor_name:
            print("[create_receipt] Missing vendor")
            return jsonify({
                'error': 'Vendor name is required'
            }), 400
        
        if not amount_str or float(amount_str) <= 0:
            print("[create_receipt] Invalid amount")
            return jsonify({
                'error': 'Amount is required and must be >0'
            }), 400
        
        # Parse transaction date
        transaction_date = datetime.now().date()
        if transaction_date_str:
            try:
                transaction_date = datetime.strptime(transaction_date_str, '%Y-%m-%d').date()
                print(f"[create_receipt] Parsed date: {transaction_date}")
            except Exception as e:
                print(f"⚠️ Date parse error: {e}, using today")
        
        # Create receipt
        receipt = Receipt(
            user_id=user_uuid,
            vendor_name=vendor_name,
            amount=float(amount_str),
            currency=data.get('currency', 'USD'),
            transaction_date=transaction_date,
            category=category,
            notes=notes,
            is_verified=True,  # Manually entered = verified
            image_url=''  # Empty string for manual entries (no image)
        )
        
        print(f"[create_receipt] Created receipt: {vendor_name}, ${float(amount_str)}")
        
        # Save to database
        db.session.add(receipt)
        db.session.commit()
        
        print(f"✅ Receipt created: {receipt.id}")
        
        # Check for duplicates
        duplicate_info = None
        try:
            duplicate = check_for_duplicates_on_upload(receipt, user_uuid)
            if duplicate:
                duplicate_info = {
                    'receipt_id': str(duplicate['receipt'].id),
                    'confidence': duplicate['confidence'],
                    'reasons': duplicate['reasons'],
                    'duplicate_receipt': duplicate['receipt'].to_dict()
                }
                print(f"⚠️ Potential duplicate detected: {duplicate_info['confidence']*100}% confidence")
        except Exception as e:
            print(f"⚠️ Duplicate detection error: {str(e)}")
            # Don't fail the creation if duplicate detection fails
        
        # Response with fallback if to_dict missing
        receipt_dict = getattr(receipt, 'to_dict', lambda: {
            'id': str(receipt.id),
            'vendor_name': receipt.vendor_name,
            'amount': receipt.amount,
            'transaction_date': receipt.transaction_date.isoformat() if receipt.transaction_date else None,
            'category': receipt.category,
            'notes': receipt.notes
        })()
        
        response_data = {
            'message': 'Expense added successfully',
            'receipt': receipt_dict
        }
        
        if duplicate_info:
            response_data['duplicate_warning'] = duplicate_info
        
        return jsonify(response_data), 201
        
    except ValueError as e:
        print(f"❌ ValueError: {e}")
        return jsonify({
            'error': 'Invalid amount format',
            'message': 'Amount must be a valid number'
        }), 400
        
    except Exception as e:
        print(f"❌ Error creating receipt: {str(e)}")
        import traceback
        traceback.print_exc()
        db.session.rollback()
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

@receipts_bp.route('/', methods=['GET', 'OPTIONS'])
@jwt_required(optional=True)  # Make optional for OPTIONS
def get_receipts():
    """
    Get all receipts for current user
    
    Query params:
    - category: filter by category
    - date_from: filter by date (YYYY-MM-DD)
    - date_to: filter by date (YYYY-MM-DD)
    - limit: number of results (default: 50)
    - offset: pagination offset (default: 0)
    """
    # Handle OPTIONS preflight
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        user_id = current_business_id()
        
        if not user_id:
            return jsonify({
                'error': 'Unauthorized',
                'message': 'Authentication required'
            }), 401
        
        # Base query (exclude soft-deleted; use UUID)
        query = Receipt.query.filter_by(
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        )
        
        # Filter by category
        category = request.args.get('category')
        if category:
            query = query.filter_by(category=category)
        
        # Filter by date range
        date_from = request.args.get('date_from')
        if date_from:
            try:
                date_from = datetime.strptime(date_from, '%Y-%m-%d').date()
                query = query.filter(Receipt.transaction_date >= date_from)
            except:
                pass
        
        date_to = request.args.get('date_to')
        if date_to:
            try:
                date_to = datetime.strptime(date_to, '%Y-%m-%d').date()
                query = query.filter(Receipt.transaction_date <= date_to)
            except:
                pass
        
        # Pagination
        limit = min(int(request.args.get('limit', 50)), 100)  # Max 100
        offset = int(request.args.get('offset', 0))
        
        # Get total count
        total = query.count()
        
        # Get receipts (most recent first)
        receipts = query.order_by(
            desc(Receipt.transaction_date),
            desc(Receipt.created_at)
        ).limit(limit).offset(offset).all()
        
        print(f"✅ Found {len(receipts)} receipts for user {user_id}")
        
        # Response with fallback
        receipts_list = []
        for r in receipts:
            receipts_list.append(_sign_receipt_dict(getattr(r, 'to_dict', lambda: {
                'id': str(r.id),
                'vendor_name': r.vendor_name,
                'amount': r.amount,
                'transaction_date': r.transaction_date.isoformat() if r.transaction_date else None,
                'category': r.category,
                'notes': r.notes,
                'image_url': r.image_url
            })()))
        
        return jsonify({
            'receipts': receipts_list,
            'total': total,
            'limit': limit,
            'offset': offset
        }), 200
        
    except Exception as e:
        print(f"❌ Error getting receipts: {str(e)}")
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

@receipts_bp.route('/<receipt_id>', methods=['GET', 'OPTIONS'])
@jwt_required(optional=True)
def get_receipt(receipt_id):
    """Get single receipt by ID"""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        user_id = current_business_id()
        
        if not user_id:
            return jsonify({
                'error': 'Unauthorized'
            }), 401
        
        receipt = Receipt.query.filter_by(
            id=uuid.UUID(receipt_id) if receipt_id else None,  # Ensure UUID if string
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        ).first()
        
        if not receipt:
            return jsonify({
                'error': 'Receipt not found'
            }), 404
        
        receipt_dict = getattr(receipt, 'to_dict', lambda: {
            'id': str(receipt.id),
            'vendor_name': receipt.vendor_name,
            'amount': receipt.amount,
            'transaction_date': receipt.transaction_date.isoformat() if receipt.transaction_date else None,
            'category': receipt.category,
            'notes': receipt.notes,
            'image_url': receipt.image_url
        })()
        _sign_receipt_dict(receipt_dict)

        return jsonify({
            'receipt': receipt_dict
        }), 200
        
    except Exception as e:
        print(f"❌ Get receipt error: {str(e)}")
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

@receipts_bp.route('/<receipt_id>', methods=['PUT', 'OPTIONS'])
@jwt_required(optional=True)
def update_receipt(receipt_id):
    """Update receipt data"""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        user_id = current_business_id()
        
        if not user_id:
            return jsonify({
                'error': 'Unauthorized'
            }), 401
        
        data = request.get_json()
        
        receipt = Receipt.query.filter_by(
            id=uuid.UUID(receipt_id),
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        ).first()
        
        if not receipt:
            return jsonify({
                'error': 'Receipt not found'
            }), 404
        
        # Update fields (flexible keys)
        if data.get('vendor_name') or data.get('vendor'):
            receipt.vendor_name = mask_card_numbers(data.get('vendor_name') or data.get('vendor'))
        
        if data.get('amount'):
            receipt.amount = float(data['amount'])
        
        if data.get('currency'):
            receipt.currency = data['currency']
        
        if data.get('transaction_date') or data.get('date'):
            date_str = data.get('transaction_date') or data.get('date')
            try:
                receipt.transaction_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except:
                return jsonify({
                    'error': 'Invalid date format. Use YYYY-MM-DD'
                }), 400
        
        if data.get('category'):
            receipt.category = data['category']
        
        if data.get('notes'):
            receipt.notes = mask_card_numbers(data['notes'])

        if data.get('is_verified') is not None:
            receipt.is_verified = bool(data['is_verified'])
        
        db.session.commit()
        
        receipt_dict = getattr(receipt, 'to_dict', lambda: {
            'id': str(receipt.id),
            'vendor_name': receipt.vendor_name,
            'amount': receipt.amount,
            'transaction_date': receipt.transaction_date.isoformat() if receipt.transaction_date else None,
            'category': receipt.category,
            'notes': receipt.notes
        })()
        _sign_receipt_dict(receipt_dict)

        return jsonify({
            'message': 'Receipt updated successfully',
            'receipt': receipt_dict
        }), 200
        
    except PeriodLockedError as e:
        # Checked before the generic handler below, which would otherwise turn
        # a deliberate refusal into a 500 that looks like a crash.
        db.session.rollback()
        return jsonify({
            'error': 'Month closed',
            'message': str(e),
            'code': PeriodLockedError.code,
        }), 409
    except Exception as e:
        db.session.rollback()
        print(f"❌ Update error: {str(e)}")
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

@receipts_bp.route('/<receipt_id>', methods=['DELETE', 'OPTIONS'])
@jwt_required(optional=True)
def delete_receipt(receipt_id):
    """Soft delete receipt"""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        user_id = current_business_id()
        
        if not user_id:
            return jsonify({
                'error': 'Unauthorized'
            }), 401
        
        receipt = Receipt.query.filter_by(
            id=uuid.UUID(receipt_id),
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        ).first()
        
        if not receipt:
            return jsonify({
                'error': 'Receipt not found'
            }), 404
        
        # Soft delete
        if hasattr(receipt, 'soft_delete'):
            receipt.soft_delete()
        else:
            receipt.is_deleted = True
        
        db.session.commit()
        
        # Optionally delete from S3
        if receipt.image_url and not receipt.image_url.startswith('placeholder'):
            try:
                delete_receipt(receipt.image_url)
                print(f"✅ Deleted from S3: {receipt.image_url}")
            except Exception as e:
                print(f"⚠️ S3 delete failed: {e}")
        
        return jsonify({
            'message': 'Receipt deleted successfully'
        }), 200
        
    except PeriodLockedError as e:
        # Checked before the generic handler below, which would otherwise turn
        # a deliberate refusal into a 500 that looks like a crash.
        db.session.rollback()
        return jsonify({
            'error': 'Month closed',
            'message': str(e),
            'code': PeriodLockedError.code,
        }), 409
    except Exception as e:
        db.session.rollback()
        print(f"❌ Delete error: {str(e)}")
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@receipts_bp.route('/<receipt_id>/history', methods=['GET'])
@jwt_required()
def receipt_history(receipt_id):
    """Why does Zeno think this?

    The question an accountant asks three months later, and the one a customer
    asks the moment a number looks wrong. Answers it per field: who decided,
    when, what it said before, and on what basis.
    """
    from utils.ledger import explain, history_for

    try:
        user_id = uuid.UUID(str(current_business_id()))
        receipt = Receipt.query.filter_by(
            id=uuid.UUID(str(receipt_id)), user_id=user_id
        ).first()
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid receipt id'}), 400

    if not receipt:
        return jsonify({'error': 'Receipt not found'}), 404

    return jsonify({
        'receipt_id': str(receipt.id),
        'explanation': explain('receipt', receipt.id),
        'events': [e.to_dict() for e in history_for('receipt', receipt.id)],
    }), 200
