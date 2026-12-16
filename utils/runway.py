"""Cash runway summary for dashboard and analytics."""

from datetime import date

from models import SavingsGoal
from utils.cash_flow import summarize_cash_flow, monthly_surplus_for_goals
from utils.goal_helpers import project_goal
from utils.tax import compute_deductions


def build_runway_summary(user_id, months=3):
    """Single payload for dashboard/analytics cash-runway cards."""
    cf = summarize_cash_flow(user_id, months=months)
    avg = cf['averages']

    monthly_burn = avg['monthly_receipt_spending']
    if cf['has_bank_data'] and avg['monthly_bank_outflow'] > 0:
        monthly_burn = avg['monthly_bank_outflow']

    monthly_inflow = avg['monthly_bank_inflow'] if cf['has_bank_data'] else 0.0
    monthly_net = avg['monthly_bank_net'] if cf['has_bank_data'] else 0.0

    discretionary = monthly_surplus_for_goals(user_id, months=months)

    year = date.today().year
    deductions = compute_deductions(user_id, year)
    tax_savings = float(deductions.get('estimated_tax_savings') or 0)
    quarterly_tax_reserve = round(tax_savings / 4, 2) if tax_savings > 0 else 0.0

    goals = SavingsGoal.query.filter_by(user_id=user_id).all()
    projected = [project_goal(g, user_id) for g in goals]
    total_target = sum(g['target_amount'] for g in projected)
    total_saved = sum(g['saved_amount'] for g in projected)
    active_goals = [g for g in projected if g['progress_percent'] < 100]

    runway_months = None
    if monthly_burn > 0 and discretionary > 0:
        runway_months = round(discretionary / monthly_burn, 1)

    return {
        'has_bank_data': cf['has_bank_data'],
        'months_analyzed': months,
        'monthly_burn': round(monthly_burn, 2),
        'monthly_business_spend': round(avg['monthly_receipt_spending'], 2),
        'monthly_inflow': round(monthly_inflow, 2),
        'monthly_net': round(monthly_net, 2),
        'discretionary_room': round(discretionary, 2),
        'quarterly_tax_reserve': quarterly_tax_reserve,
        'estimated_annual_tax_savings': round(tax_savings, 2),
        'runway_months': runway_months,
        'goals': {
            'count': len(projected),
            'active_count': len(active_goals),
            'total_saved': round(total_saved, 2),
            'total_target': round(total_target, 2),
            'overall_progress_percent': round(
                min(total_saved / total_target * 100, 100), 1
            ) if total_target > 0 else 0,
            'items': projected[:5],
        },
        'note': cf.get('note'),
    }
