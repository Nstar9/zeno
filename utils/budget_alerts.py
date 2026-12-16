"""
Budget alert checking and notification utility
Checks budgets and sends alerts when thresholds are reached
"""
from datetime import datetime, timedelta
from models import db, Budget, Receipt, User
from utils.email_sender import send_budget_alert, send_weekly_summary


def check_budget_alerts(user_id=None):
    """
    Check all budgets and send alerts if thresholds are reached
    
    Args:
        user_id: Optional user ID to check specific user, otherwise checks all users
    """
    try:
        # Get users to check
        if user_id:
            users = [User.query.get(user_id)]
        else:
            users = User.query.all()
        
        alerts_sent = 0
        
        for user in users:
            if not user:
                continue
            
            # Get all budgets for user
            budgets = Budget.query.filter_by(user_id=user.id).all()
            
            for budget in budgets:
                # Calculate percentage used
                percentage_used = (float(budget.spent) / float(budget.amount) * 100) if budget.amount > 0 else 0
                
                # Check if alert should be sent
                # Send alerts at 80%, 90%, and 100%
                should_alert = False
                
                if percentage_used >= 100:
                    should_alert = True
                elif percentage_used >= 90:
                    # Check if we already sent a 90% alert recently (within 24 hours)
                    # For now, we'll send it (in production, you'd track last alert time)
                    should_alert = True
                elif percentage_used >= 80:
                    # Check if we already sent an 80% alert recently
                    should_alert = True
                
                if should_alert:
                    try:
                        send_budget_alert(user, budget, percentage_used)
                        alerts_sent += 1
                        print(f"✅ Sent budget alert to {user.email} for {budget.category} ({percentage_used:.1f}%)")
                    except Exception as e:
                        print(f"❌ Failed to send budget alert to {user.email}: {str(e)}")
        
        return alerts_sent
        
    except Exception as e:
        print(f"❌ Error checking budget alerts: {str(e)}")
        return 0


def generate_weekly_summary(user_id):
    """
    Generate and send weekly spending summary for a user
    
    Args:
        user_id: User ID
    
    Returns:
        bool: True if sent successfully
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return False
        
        # Calculate date range (last 7 days)
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=7)
        
        # Get receipts from last week
        receipts = Receipt.query.filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted == False,
            Receipt.transaction_date >= start_date,
            Receipt.transaction_date <= end_date
        ).all()
        
        # Calculate stats
        total_spent = sum(float(r.amount) if r.amount else 0 for r in receipts)
        receipt_count = len(receipts)
        
        # Find top category
        category_totals = {}
        for receipt in receipts:
            category = receipt.category or 'Other'
            amount = float(receipt.amount) if receipt.amount else 0
            category_totals[category] = category_totals.get(category, 0) + amount
        
        top_category = None
        top_category_amount = 0
        if category_totals:
            top_category = max(category_totals, key=category_totals.get)
            top_category_amount = category_totals[top_category]
        
        # Check budget status
        budgets = Budget.query.filter_by(user_id=user_id).all()
        budget_status = 'on_track'
        
        if budgets:
            total_budget = sum(float(b.amount) for b in budgets)
            total_spent_budget = sum(float(b.spent) for b in budgets)
            
            if total_spent_budget > total_budget:
                budget_status = 'over_budget'
            elif total_spent_budget < total_budget * 0.8:
                budget_status = 'under_budget'
        
        stats = {
            'total_spent': total_spent,
            'receipt_count': receipt_count,
            'top_category': top_category,
            'top_category_amount': top_category_amount,
            'budget_status': budget_status
        }
        
        # Send email
        return send_weekly_summary(user, stats)
        
    except Exception as e:
        print(f"❌ Error generating weekly summary: {str(e)}")
        return False


def send_weekly_summaries():
    """
    Send weekly summaries to all users who have opted in
    This should be called by a scheduled task (cron job, Celery, etc.)
    """
    try:
        users = User.query.all()
        sent_count = 0
        
        for user in users:
            try:
                # In production, check user preferences for email notifications
                # For now, send to all users
                if generate_weekly_summary(user.id):
                    sent_count += 1
            except Exception as e:
                print(f"❌ Failed to send weekly summary to {user.email}: {str(e)}")
        
        return sent_count
        
    except Exception as e:
        print(f"❌ Error sending weekly summaries: {str(e)}")
        return 0

