import uuid
from datetime import datetime

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id
from sqlalchemy import desc

from models import db, SavingsGoal
from utils.goal_helpers import (
    ALLOWED_TEMPLATES,
    project_goal,
    template_suggestions,
)

goals_bp = Blueprint('goals', __name__)


def _parse_date(value):
    if not value:
        return None
    return datetime.strptime(value, '%Y-%m-%d').date()


def _user_uuid(user_id):
    return uuid.UUID(str(user_id))


@goals_bp.route('/templates', methods=['GET'])
@jwt_required()
def get_templates():
    try:
        user_id = _user_uuid(current_business_id())
        return jsonify({
            'templates': template_suggestions(user_id),
        }), 200
    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@goals_bp.route('/', methods=['GET'])
@jwt_required()
def list_goals():
    try:
        user_id = _user_uuid(current_business_id())
        goals = SavingsGoal.query.filter_by(user_id=user_id).order_by(
            desc(SavingsGoal.created_at)
        ).all()
        return jsonify([project_goal(g, user_id) for g in goals]), 200
    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@goals_bp.route('/', methods=['POST'])
@jwt_required()
def create_goal():
    try:
        user_id = _user_uuid(current_business_id())
        data = request.get_json() or {}

        name = (data.get('name') or '').strip()
        if not name:
            return jsonify({'error': 'Name is required'}), 400

        target = data.get('target_amount')
        if not target or float(target) <= 0:
            return jsonify({'error': 'Target amount must be greater than 0'}), 400

        template = data.get('template') or 'custom'
        if template not in ALLOWED_TEMPLATES:
            return jsonify({'error': f'Template must be one of: {", ".join(sorted(ALLOWED_TEMPLATES))}'}), 400

        saved = float(data.get('saved_amount') or 0)
        if saved < 0:
            return jsonify({'error': 'Saved amount cannot be negative'}), 400

        goal = SavingsGoal(
            user_id=user_id,
            name=name,
            template=template,
            target_amount=float(target),
            saved_amount=saved,
            target_date=_parse_date(data.get('target_date')),
            category=(data.get('category') or '').strip() or None,
        )
        db.session.add(goal)
        db.session.commit()
        return jsonify({
            'message': 'Goal created successfully',
            'goal': project_goal(goal, user_id),
        }), 201
    except ValueError:
        db.session.rollback()
        return jsonify({'error': 'Invalid date format — use YYYY-MM-DD'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@goals_bp.route('/<goal_id>', methods=['PUT'])
@jwt_required()
def update_goal(goal_id):
    try:
        user_id = _user_uuid(current_business_id())
        data = request.get_json() or {}

        goal = SavingsGoal.query.filter_by(id=goal_id, user_id=user_id).first()
        if not goal:
            return jsonify({'error': 'Goal not found'}), 404

        if 'name' in data:
            name = (data.get('name') or '').strip()
            if not name:
                return jsonify({'error': 'Name cannot be empty'}), 400
            goal.name = name

        if 'target_amount' in data:
            target = float(data['target_amount'])
            if target <= 0:
                return jsonify({'error': 'Target amount must be greater than 0'}), 400
            goal.target_amount = target

        if 'saved_amount' in data:
            saved = float(data['saved_amount'])
            if saved < 0:
                return jsonify({'error': 'Saved amount cannot be negative'}), 400
            goal.saved_amount = saved

        if 'target_date' in data:
            goal.target_date = _parse_date(data.get('target_date'))

        if 'category' in data:
            goal.category = (data.get('category') or '').strip() or None

        db.session.commit()
        return jsonify({
            'message': 'Goal updated successfully',
            'goal': project_goal(goal, user_id),
        }), 200
    except ValueError:
        db.session.rollback()
        return jsonify({'error': 'Invalid date or amount format'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@goals_bp.route('/<goal_id>', methods=['DELETE'])
@jwt_required()
def delete_goal(goal_id):
    try:
        user_id = _user_uuid(current_business_id())
        goal = SavingsGoal.query.filter_by(id=goal_id, user_id=user_id).first()
        if not goal:
            return jsonify({'error': 'Goal not found'}), 404
        db.session.delete(goal)
        db.session.commit()
        return jsonify({'message': 'Goal deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500
