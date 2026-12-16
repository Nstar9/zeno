"""
Duplicate receipt management routes
"""
import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id
from models import db, Receipt
from utils.duplicate_detector import find_potential_duplicates

duplicates_bp = Blueprint('duplicates', __name__)


@duplicates_bp.route('/check/<receipt_id>', methods=['GET'])
@jwt_required()
def check_duplicates(receipt_id):
    """
    Check for potential duplicates of a specific receipt
    
    Returns:
    {
        "duplicates": [
            {
                "receipt": {...},
                "confidence": 0.85,
                "reasons": ["Exact vendor match", "Same amount"]
            }
        ]
    }
    """
    try:
        user_id = current_business_id()
        
        receipt = Receipt.query.filter_by(
            id=uuid.UUID(receipt_id),
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        ).first()
        
        if not receipt:
            return jsonify({
                'error': 'Receipt not found'
            }), 404
        
        duplicates = find_potential_duplicates(receipt, uuid.UUID(str(user_id)))
        
        # Convert to dict format
        duplicates_list = []
        for dup in duplicates:
            duplicates_list.append({
                'receipt': dup['receipt'].to_dict(),
                'confidence': dup['confidence'],
                'reasons': dup['reasons']
            })
        
        return jsonify({
            'duplicates': duplicates_list
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@duplicates_bp.route('/merge', methods=['POST'])
@jwt_required()
def merge_duplicates():
    """
    Merge two duplicate receipts
    Keeps the primary receipt and merges data from the duplicate
    
    Request body:
    {
        "primary_receipt_id": "...",
        "duplicate_receipt_id": "...",
        "keep_image_from": "primary" | "duplicate"
    }
    """
    try:
        user_id = current_business_id()
        data = request.get_json()
        
        primary_id = data.get('primary_receipt_id')
        duplicate_id = data.get('duplicate_receipt_id')
        keep_image = data.get('keep_image_from', 'primary')
        
        if not primary_id or not duplicate_id:
            return jsonify({
                'error': 'Both primary_receipt_id and duplicate_receipt_id are required'
            }), 400
        
        # Get receipts
        primary = Receipt.query.filter_by(
            id=uuid.UUID(primary_id),
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        ).first()
        
        duplicate = Receipt.query.filter_by(
            id=uuid.UUID(duplicate_id),
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        ).first()
        
        if not primary or not duplicate:
            return jsonify({
                'error': 'One or both receipts not found'
            }), 404
        
        # Merge data (keep primary, but update if duplicate has better data)
        if not primary.notes and duplicate.notes:
            primary.notes = duplicate.notes
        elif duplicate.notes:
            primary.notes = f"{primary.notes}\n\nMerged from duplicate: {duplicate.notes}"
        
        # Keep image based on preference
        if keep_image == 'duplicate' and duplicate.image_url:
            # Delete old image from S3 if needed
            if primary.image_url and primary.image_url != duplicate.image_url:
                try:
                    from utils.storage import delete_receipt
                    delete_receipt(primary.image_url)
                except:
                    pass
            primary.image_url = duplicate.image_url
        
        # Soft delete the duplicate
        duplicate.soft_delete()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Receipts merged successfully',
            'receipt': primary.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@duplicates_bp.route('/dismiss', methods=['POST'])
@jwt_required()
def dismiss_duplicate():
    """
    Dismiss a duplicate warning (mark as not a duplicate)
    This is just for user preference - doesn't delete anything
    
    Request body:
    {
        "receipt_id": "...",
        "dismissed_receipt_id": "..."
    }
    """
    try:
        user_id = current_business_id()
        data = request.get_json()
        
        receipt_id = data.get('receipt_id')
        dismissed_id = data.get('dismissed_receipt_id')
        
        if not receipt_id or not dismissed_id:
            return jsonify({
                'error': 'Both receipt_id and dismissed_receipt_id are required'
            }), 400
        
        # Verify receipts exist and belong to user
        receipt = Receipt.query.filter_by(
            id=uuid.UUID(receipt_id),
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        ).first()
        
        dismissed = Receipt.query.filter_by(
            id=uuid.UUID(dismissed_id),
            user_id=uuid.UUID(str(user_id)),
            is_deleted=False
        ).first()
        
        if not receipt or not dismissed:
            return jsonify({
                'error': 'One or both receipts not found'
            }), 404
        
        # For now, just return success
        # In the future, you could store this in a "dismissed_duplicates" table
        # to prevent showing the same warning again
        
        return jsonify({
            'message': 'Duplicate warning dismissed'
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

