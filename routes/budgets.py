import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id
from sqlalchemy import desc

from models import db, Budget, User, Receipt

# Create blueprint
budgets_bp = Blueprint('budgets', __name__)


@budgets_bp.route('/', methods=['GET'])
@jwt_required()
def get_budgets():
    """
    Get all budgets for current user
    
    Response:
    [
        {
            "id": "...",
            "category": "...",
            "amount": 0.00,
            "spent": 0.00,
            "remaining": 0.00,
            "period": "monthly",
            "percentage_used": 0.0,
            "created_at": "...",
            "updated_at": "..."
        }
    ]
    """
    try:
        user_id = current_business_id()
        
        # Get all budgets for user
        budgets = Budget.query.filter_by(user_id=user_id).order_by(
            desc(Budget.created_at)
        ).all()
        
        return jsonify([b.to_dict() for b in budgets]), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@budgets_bp.route('/', methods=['POST'])
@jwt_required()
def create_budget():
    """
    Create a new budget
    
    Request body:
    {
        "category": "...",
        "amount": 0.00,
        "period": "monthly" // weekly, monthly, quarterly, yearly
    }
    
    Response:
    {
        "message": "Budget created successfully",
        "budget": {...}
    }
    """
    try:
        user_id = current_business_id()
        
        if user_id is None:
            return jsonify({
                'error': 'Unauthorized',
                'message': 'Missing or invalid JWT; user identity not found'
            }), 401
        
        # Ensure UUID type
        try:
            user_uuid = uuid.UUID(str(user_id))
        except Exception:
            return jsonify({
                'error': 'Unauthorized',
                'message': 'Invalid user identity in token'
            }), 401
        
        data = request.get_json()
        
        if not data:
            return jsonify({
                'error': 'Request body is required'
            }), 400
        
        # Validate required fields
        if not data.get('category'):
            return jsonify({
                'error': 'Category is required'
            }), 400
        
        if not data.get('amount') or float(data.get('amount', 0)) <= 0:
            return jsonify({
                'error': 'Amount must be greater than 0'
            }), 400
        
        # Validate period
        allowed_periods = ['weekly', 'monthly', 'quarterly', 'yearly']
        period = data.get('period', 'monthly')
        if period not in allowed_periods:
            return jsonify({
                'error': f'Period must be one of: {", ".join(allowed_periods)}'
            }), 400
        
        # Check if budget already exists for this category and period
        existing = Budget.query.filter_by(
            user_id=user_uuid,
            category=data['category'],
            period=period
        ).first()
        
        if existing:
            return jsonify({
                'error': f'A {period} budget for {data["category"]} already exists'
            }), 400
        
        # Create budget
        budget = Budget(
            user_id=user_uuid,
            category=data['category'],
            amount=float(data['amount']),
            period=period,
            spent=0.0
        )
        
        db.session.add(budget)
        db.session.commit()
        
        return jsonify({
            'message': 'Budget created successfully',
            'budget': budget.to_dict()
        }), 201
        
    except ValueError as e:
        db.session.rollback()
        return jsonify({
            'error': 'Invalid amount format',
            'message': 'Amount must be a valid number'
        }), 400
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@budgets_bp.route('/<budget_id>', methods=['PUT'])
@jwt_required()
def update_budget(budget_id):
    """
    Update an existing budget
    
    Request body:
    {
        "amount": 0.00,
        "period": "monthly"
    }
    
    Response:
    {
        "message": "Budget updated successfully",
        "budget": {...}
    }
    """
    try:
        user_id = current_business_id()
        data = request.get_json()
        
        budget = Budget.query.filter_by(
            id=budget_id,
            user_id=user_id
        ).first()
        
        if not budget:
            return jsonify({
                'error': 'Budget not found'
            }), 404
        
        # Update fields
        if 'amount' in data:
            if float(data['amount']) <= 0:
                return jsonify({
                    'error': 'Amount must be greater than 0'
                }), 400
            budget.amount = float(data['amount'])
        
        if 'period' in data:
            allowed_periods = ['weekly', 'monthly', 'quarterly', 'yearly']
            if data['period'] not in allowed_periods:
                return jsonify({
                    'error': f'Period must be one of: {", ".join(allowed_periods)}'
                }), 400
            budget.period = data['period']
        
        db.session.commit()
        
        return jsonify({
            'message': 'Budget updated successfully',
            'budget': budget.to_dict()
        }), 200
        
    except ValueError as e:
        db.session.rollback()
        return jsonify({
            'error': 'Invalid amount format'
        }), 400
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@budgets_bp.route('/<budget_id>', methods=['DELETE'])
@jwt_required()
def delete_budget(budget_id):
    """
    Delete a budget
    
    Response:
    {
        "message": "Budget deleted successfully"
    }
    """
    try:
        user_id = current_business_id()
        
        budget = Budget.query.filter_by(
            id=budget_id,
            user_id=user_id
        ).first()
        
        if not budget:
            return jsonify({
                'error': 'Budget not found'
            }), 404
        
        db.session.delete(budget)
        db.session.commit()
        
        return jsonify({
            'message': 'Budget deleted successfully'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

