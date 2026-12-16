"""
Referral program routes
Handles referral code generation, tracking, and rewards
"""
import uuid
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, User
from datetime import datetime, timedelta

referrals_bp = Blueprint('referrals', __name__)


@referrals_bp.route('/code', methods=['GET'])
@jwt_required()
def get_referral_code():
    """
    Get or generate referral code for current user
    
    Returns:
    {
        "referral_code": "ABC12345",
        "referral_link": "https://...",
        "referral_count": 2,
        "referrals_needed": 1,  // For next reward
        "rewards_claimed": 0
    }
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(uuid.UUID(str(user_id)))
        
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        # Check if referral columns exist (migration required)
        if not hasattr(user, 'referral_code'):
            return jsonify({
                'error': 'Referral system not available',
                'message': 'Database migration required. Please run the migration to enable referral features.'
            }), 503
        
        # Generate referral code if doesn't exist
        if not user.referral_code:
            user.generate_referral_code()
            db.session.commit()
        
        # Get referral link
        import os
        frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
        referral_link = f"{frontend_url}/signup?ref={user.referral_code}"
        
        # Calculate referrals needed for next reward (3 referrals = 1 reward)
        referrals_needed = max(0, 3 - (user.referral_count % 3))
        
        return jsonify({
            'referral_code': user.referral_code,
            'referral_link': referral_link,
            'referral_count': user.referral_count,
            'referrals_needed': referrals_needed,
            'rewards_claimed': user.referral_rewards_claimed,
            'next_reward_at': user.referral_count + referrals_needed
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@referrals_bp.route('/stats', methods=['GET'])
@jwt_required()
def get_referral_stats():
    """
    Get detailed referral statistics
    
    Returns:
    {
        "total_referrals": 5,
        "active_referrals": 3,  // Users who are still active
        "rewards_earned": 1,
        "rewards_available": 1,  // Rewards not yet claimed
        "referral_code": "...",
        "referral_link": "..."
    }
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(uuid.UUID(str(user_id)))
        
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        # Check if referral columns exist (migration required)
        if not hasattr(user, 'referral_code'):
            return jsonify({
                'error': 'Referral system not available',
                'message': 'Database migration required. Please run the migration to enable referral features.'
            }), 503
        
        # Get all users referred by this user
        referrals = User.query.filter_by(referred_by_id=user.id).all()
        
        # Count active referrals (users with subscription_status != 'expired')
        active_referrals = [r for r in referrals if r.subscription_status != 'expired']
        
        # Calculate rewards
        total_rewards_earned = user.referral_count // 3
        rewards_available = total_rewards_earned - user.referral_rewards_claimed
        
        import os
        frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
        referral_link = f"{frontend_url}/signup?ref={user.referral_code}" if user.referral_code else None
        
        return jsonify({
            'total_referrals': user.referral_count,
            'active_referrals': len(active_referrals),
            'rewards_earned': total_rewards_earned,
            'rewards_available': max(0, rewards_available),
            'rewards_claimed': user.referral_rewards_claimed,
            'referral_code': user.referral_code,
            'referral_link': referral_link,
            'referrals': [{
                'email': r.email,
                'created_at': r.created_at.isoformat(),
                'subscription_status': r.subscription_status
            } for r in referrals[:10]]  # Last 10 referrals
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@referrals_bp.route('/claim-reward', methods=['POST'])
@jwt_required()
def claim_referral_reward():
    """
    Claim a referral reward (1 month free subscription)
    Requires 3 referrals per reward
    """
    try:
        user_id = get_jwt_identity()
        user = User.query.get(uuid.UUID(str(user_id)))
        
        if not user:
            return jsonify({
                'error': 'User not found'
            }), 404
        
        # Check if referral columns exist (migration required)
        if not hasattr(user, 'referral_code'):
            return jsonify({
                'error': 'Referral system not available',
                'message': 'Database migration required. Please run the migration to enable referral features.'
            }), 503
        
        # Calculate available rewards
        total_rewards_earned = user.referral_count // 3
        rewards_available = total_rewards_earned - user.referral_rewards_claimed
        
        if rewards_available <= 0:
            return jsonify({
                'error': 'No rewards available',
                'message': f'You need {3 - (user.referral_count % 3)} more referrals to earn your next reward'
            }), 400
        
        # Claim reward: Extend trial or subscription by 1 month
        if user.subscription_status == 'trial':
            # Extend trial
            if user.trial_ends_at:
                user.trial_ends_at = user.trial_ends_at + timedelta(days=30)
            else:
                user.trial_ends_at = datetime.utcnow() + timedelta(days=30)
        elif user.subscription_status == 'active':
            # In production, you'd extend the paid subscription
            # For now, we'll just extend trial_ends_at as a placeholder
            if user.trial_ends_at:
                user.trial_ends_at = user.trial_ends_at + timedelta(days=30)
            else:
                user.trial_ends_at = datetime.utcnow() + timedelta(days=30)
        
        # Increment rewards claimed
        user.referral_rewards_claimed += 1
        
        db.session.commit()
        
        return jsonify({
            'message': 'Reward claimed successfully! Your subscription has been extended by 1 month.',
            'rewards_claimed': user.referral_rewards_claimed,
            'rewards_available': rewards_available - 1,
            'trial_ends_at': user.trial_ends_at.isoformat() if user.trial_ends_at else None
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


def process_referral_signup(new_user, referral_code):
    """
    Process referral when a new user signs up with a referral code
    
    Args:
        new_user: New User object
        referral_code: Referral code string
    
    Returns:
        bool: True if referral was processed successfully
    """
    try:
        if not referral_code:
            return False
        
        # Check if referral columns exist (migration required)
        if not hasattr(new_user, 'referred_by_id'):
            print("⚠️ Referral system not available - migration required")
            return False
        
        # Find referring user
        referring_user = User.query.filter_by(referral_code=referral_code).first()
        if not referring_user:
            return False
        
        # Don't allow self-referral
        if referring_user.id == new_user.id:
            return False
        
        # Set referral relationship
        new_user.referred_by_id = referring_user.id
        
        # Increment referral count
        referring_user.referral_count += 1
        
        # Check if referring user earned a reward (every 3 referrals)
        if referring_user.referral_count % 3 == 0:
            # Auto-claim reward (or notify user)
            # For now, we'll just increment - user can claim manually
            pass
        
        db.session.commit()
        return True
        
    except Exception as e:
        print(f"❌ Error processing referral: {str(e)}")
        db.session.rollback()
        return False

