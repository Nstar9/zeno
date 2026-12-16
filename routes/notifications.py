"""
Notification and alert management routes
"""
import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id
from models import db, User, Budget
from utils.budget_alerts import check_budget_alerts, generate_weekly_summary

notifications_bp = Blueprint('notifications', __name__)


@notifications_bp.route('/budget-alerts/check', methods=['POST'])
@jwt_required()
def check_alerts():
    """
    Manually trigger budget alert check for current user
    Useful for testing or on-demand checks
    """
    try:
        user_id = current_business_id()
        
        alerts_sent = check_budget_alerts(user_id=uuid.UUID(str(user_id)))
        
        return jsonify({
            'message': 'Budget alerts checked',
            'alerts_sent': alerts_sent
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@notifications_bp.route('/weekly-summary', methods=['POST'])
@jwt_required()
def send_weekly_summary():
    """
    Manually trigger weekly summary email for current user
    """
    try:
        user_id = current_business_id()
        
        success = generate_weekly_summary(uuid.UUID(str(user_id)))
        
        if success:
            return jsonify({
                'message': 'Weekly summary sent successfully'
            }), 200
        else:
            return jsonify({
                'error': 'Failed to send weekly summary'
            }), 500
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@notifications_bp.route('/preferences', methods=['GET'])
@jwt_required()
def get_notification_preferences():
    """
    Get user's notification preferences
    For now, returns default preferences
    In production, you'd store these in the database
    """
    try:
        user_id = current_business_id()
        user = User.query.get(uuid.UUID(str(user_id)))
        
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        # Default preferences (in production, store in User model or separate table)
        preferences = {
            'budget_alerts_enabled': True,
            'budget_alert_thresholds': [80, 90, 100],  # Percentage thresholds
            'weekly_summary_enabled': True,
            'email_notifications_enabled': True
        }
        
        return jsonify({
            'preferences': preferences
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@notifications_bp.route('/preferences', methods=['PUT'])
@jwt_required()
def update_notification_preferences():
    """
    Update user's notification preferences
    For now, just returns success
    In production, you'd save these to the database
    """
    try:
        user_id = current_business_id()
        data = request.get_json()
        
        user = User.query.get(uuid.UUID(str(user_id)))
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        # In production, save preferences to database
        # For now, just validate and return success
        
        preferences = {
            'budget_alerts_enabled': data.get('budget_alerts_enabled', True),
            'budget_alert_thresholds': data.get('budget_alert_thresholds', [80, 90, 100]),
            'weekly_summary_enabled': data.get('weekly_summary_enabled', True),
            'email_notifications_enabled': data.get('email_notifications_enabled', True)
        }
        
        return jsonify({
            'message': 'Preferences updated successfully',
            'preferences': preferences
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

