from datetime import datetime, timedelta, date
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id
from sqlalchemy import func, extract, or_
import uuid

from models import db, Receipt, User
from utils.tax import compute_deductions
from utils.runway import build_runway_summary

stats_bp = Blueprint('stats', __name__)


@stats_bp.route('/monthly', methods=['GET'])
@jwt_required()
def get_monthly_stats():
    """
    Get monthly spending statistics
    
    Query params:
    - year: filter by year (default: current year)
    - months: number of months to show (default: 12)
    """
    try:
        user_id = current_business_id()
        
        # Get parameters
        year = int(request.args.get('year', datetime.now().year))
        months = min(int(request.args.get('months', 12)), 24)  # Max 24 months
        
        # Query monthly totals
        monthly_data = db.session.query(
            extract('month', Receipt.transaction_date).label('month'),
            func.sum(Receipt.amount).label('total'),
            func.count(Receipt.id).label('count')
        ).filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted == False,
            extract('year', Receipt.transaction_date) == year
        ).group_by(
            extract('month', Receipt.transaction_date)
        ).all()
        
        # Format results
        result = []
        for month, total, count in monthly_data:
            result.append({
                'month': int(month),
                'month_name': datetime(year, int(month), 1).strftime('%B'),
                'total': float(total) if total else 0.0,
                'count': count
            })
        
        # Sort by month
        result.sort(key=lambda x: x['month'])
        
        return jsonify({
            'year': year,
            'monthly_stats': result
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@stats_bp.route('/categories', methods=['GET'])
@jwt_required()
def get_category_stats():
    """
    Get spending breakdown by category
    
    Query params:
    - date_from: filter by date (YYYY-MM-DD)
    - date_to: filter by date (YYYY-MM-DD)
    """
    try:
        user_id = current_business_id()
        
        # Base query
        query = db.session.query(
            Receipt.category,
            func.sum(Receipt.amount).label('total'),
            func.count(Receipt.id).label('count')
        ).filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted == False
        )
        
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
        
        # Group by category
        category_data = query.group_by(Receipt.category).all()
        
        # Calculate total
        total_amount = sum(float(total) if total else 0.0 for _, total, _ in category_data)
        
        # Format results
        result = []
        for category, total, count in category_data:
            amount = float(total) if total else 0.0
            percentage = (amount / total_amount * 100) if total_amount > 0 else 0.0
            
            result.append({
                'category': category or 'Uncategorized',
                'total': amount,
                'count': count,
                'percentage': round(percentage, 2)
            })
        
        # Sort by total (highest first)
        result.sort(key=lambda x: x['total'], reverse=True)
        
        return jsonify({
            'categories': result,
            'total_amount': total_amount
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@stats_bp.route('/summary', methods=['GET'])
@jwt_required()
def get_summary():
    """
    Get overall summary statistics
    """
    try:
        user_id = current_business_id()
        
        # Total receipts
        total_receipts = Receipt.query.filter_by(
            user_id=user_id,
            is_deleted=False
        ).count()
        
        # Total spending
        total_spending = db.session.query(
            func.sum(Receipt.amount)
        ).filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted == False
        ).scalar() or 0.0
        
        # This month's spending
        now = datetime.now()
        first_day = datetime(now.year, now.month, 1).date()
        
        month_spending = db.session.query(
            func.sum(Receipt.amount)
        ).filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted == False,
            Receipt.transaction_date >= first_day
        ).scalar() or 0.0
        
        # This month's receipts
        month_receipts = Receipt.query.filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted == False,
            Receipt.transaction_date >= first_day
        ).count()
        
        # Average receipt amount
        avg_amount = total_spending / total_receipts if total_receipts > 0 else 0.0
        
        return jsonify({
            'total_receipts': total_receipts,
            'total_spending': float(total_spending),
            'month_receipts': month_receipts,
            'month_spending': float(month_spending),
            'average_amount': round(avg_amount, 2)
        }), 200

    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@stats_bp.route('/deductions', methods=['GET'])
@jwt_required()
def get_deductions():
    """
    Estimated Schedule C deductions for a tax year.

    Query params:
        year: tax year (default: current year)

    Returns the deductible total (meals at 50%), a per-category breakdown
    with Schedule C line numbers, an estimated tax saving at a disclosed
    assumed rate, and the count of receipts needing review.
    """
    try:
        user_id = current_business_id()

        try:
            year = int(request.args['year']) if request.args.get('year') else None
        except (TypeError, ValueError):
            return jsonify({'error': 'Invalid year'}), 400

        # No year means the current tax year where the business is -- the
        # calendar year in the US, April to March in India.
        result = compute_deductions(user_id, year)

        # needs_review_count now comes from compute_deductions, so the
        # dashboard and the tax estimate cannot disagree about it.
        return jsonify(result), 200

    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@stats_bp.route('/runway', methods=['GET'])
@jwt_required()
def get_runway():
    """Cash runway: burn, discretionary room, tax reserve, and goal progress."""
    try:
        user_id = current_business_id()
        months = request.args.get('months', 3)
        try:
            months = int(months)
        except (TypeError, ValueError):
            months = 3
        return jsonify(build_runway_summary(user_id, months=months)), 200
    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500

@stats_bp.route('/tax-estimate', methods=['GET'])
@jwt_required()
def get_tax_estimate():
    """What to set aside for tax, from real income and real deductions.

    Query params:
        year: tax year (default: current year)

    Returns the working as well as the answer -- income, deductions, net
    profit, the disclosed rate, what is still awaiting review, and the next
    estimated-payment deadline. A number that asks someone to move money has
    to show where it came from.
    """
    from utils.plan_limits import TAX, tier_required_error
    from utils.tax import compute_tax_estimate

    user_id = current_business_id()

    try:
        year = int(request.args['year']) if request.args.get('year') else None
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid year'}), 400

    user = db.session.get(User, uuid.UUID(str(user_id)))
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401

    blocked = tier_required_error(user, 'Estimated tax set-aside', TAX)
    if blocked:
        return jsonify(blocked), 403

    try:
        return jsonify(compute_tax_estimate(user_id, year)), 200
    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@stats_bp.route('/income', methods=['GET'])
@jwt_required()
def get_income():
    """Business income for a tax year, and what still needs a human look."""
    from utils.income import compute_income
    from utils.plan_limits import TAX, tier_required_error

    user_id = current_business_id()

    try:
        year = int(request.args['year']) if request.args.get('year') else None
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid year'}), 400

    user = db.session.get(User, uuid.UUID(str(user_id)))
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401

    blocked = tier_required_error(user, 'Income tracking', TAX)
    if blocked:
        return jsonify(blocked), 403

    try:
        return jsonify(compute_income(user_id, year)), 200
    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@stats_bp.route('/onboarding', methods=['GET'])
@jwt_required()
def get_onboarding():
    """What this customer still needs to do to see something true.

    Free for every plan on purpose: the checklist is how someone finds out
    whether Zeno is worth paying for, so gating it would gate the reason to
    subscribe.
    """
    from utils.onboarding import get_status

    user = db.session.get(User, uuid.UUID(str(current_business_id())))
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401

    try:
        year = int(request.args.get('year', datetime.now().year))
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid year'}), 400

    try:
        return jsonify(get_status(user, year)), 200
    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@stats_bp.route('/upi', methods=['GET'])
@jwt_required()
def get_upi():
    """What UPI costs an Indian merchant, and what it is about to cost.

    Free on every plan. The exemption is a cliff -- under ₹1 lakh received
    in a month nothing is charged, over it every qualifying payment is --
    and a business that cannot see the boundary coming finds out from a
    statement. Telling them is not worth gating.
    """
    from utils.upi import overview, reconcile

    user_id = current_business_id()
    if not user_id:
        return jsonify({'error': 'Unauthorized'}), 401

    try:
        found = overview(uuid.UUID(str(user_id)))
    except (ValueError, TypeError):
        return jsonify({'error': 'Unauthorized'}), 401
    if found is None:
        return jsonify({
            'applies': False,
            'message': 'UPI charges apply to businesses in India.',
        }), 200

    month = request.args.get('month')
    year = request.args.get('year')
    if month and year:
        try:
            found['reconcile'] = reconcile(uuid.UUID(str(user_id)), int(year), int(month))
        except (TypeError, ValueError):
            return jsonify({'error': 'Invalid year or month'}), 400
    return jsonify(found), 200
