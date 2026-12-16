"""Savings goal projections and template suggestions."""

from datetime import date
from dateutil.relativedelta import relativedelta

from utils.cash_flow import monthly_surplus_for_goals, summarize_cash_flow
from utils.tax import compute_deductions


GOAL_TEMPLATES = [
    {
        'id': 'vacation',
        'label': 'Vacation',
        'default_name': 'Vacation fund',
        'description': 'Save for a trip without guessing what you can afford.',
    },
    {
        'id': 'tax_reserve',
        'label': 'Quarterly tax reserve',
        'default_name': 'Quarterly tax reserve',
        'description': 'Set aside estimated taxes so April is an export, not a scramble.',
    },
    {
        'id': 'emergency_fund',
        'label': 'Emergency fund',
        'default_name': 'Emergency fund',
        'description': 'Three months of runway based on your recent spending.',
    },
    {
        'id': 'equipment',
        'label': 'Big purchase',
        'default_name': 'Equipment fund',
        'description': 'Laptop, camera, tools — plan the purchase before you swipe.',
    },
]

ALLOWED_TEMPLATES = {t['id'] for t in GOAL_TEMPLATES} | {'custom'}


def _add_months(start, count):
    if count is None:
        return None
    whole = int(count)
    frac = count - whole
    result = start + relativedelta(months=whole)
    if frac > 0:
        result = result + relativedelta(days=int(frac * 30))
    return result


def project_goal(goal, user_id):
    """Attach progress and projection fields to a goal dict."""
    target = float(goal.target_amount)
    saved = float(goal.saved_amount or 0)
    remaining = max(target - saved, 0)
    progress = round(min(saved / target * 100, 100), 1) if target > 0 else 0

    monthly_surplus = monthly_surplus_for_goals(user_id, months=3)
    months_to_target = None
    projected_date = None
    on_track_for_target_date = None

    if remaining <= 0:
        months_to_target = 0
        projected_date = date.today().isoformat()
        on_track_for_target_date = True
    elif monthly_surplus > 0:
        months_to_target = round(remaining / monthly_surplus, 1)
        projected = _add_months(date.today(), months_to_target)
        projected_date = projected.isoformat() if projected else None
        if goal.target_date and projected:
            on_track_for_target_date = projected <= goal.target_date
    else:
        months_to_target = None
        projected_date = None
        on_track_for_target_date = None

    days_to_target = None
    if goal.target_date:
        days_to_target = (goal.target_date - date.today()).days

    return {
        'id': str(goal.id),
        'name': goal.name,
        'template': goal.template,
        'target_amount': target,
        'saved_amount': saved,
        'remaining': round(remaining, 2),
        'progress_percent': progress,
        'target_date': goal.target_date.isoformat() if goal.target_date else None,
        'category': goal.category,
        'monthly_surplus_estimate': monthly_surplus,
        'months_to_target': months_to_target,
        'projected_completion_date': projected_date,
        'on_track_for_target_date': on_track_for_target_date,
        'days_until_target_date': days_to_target,
        'created_at': goal.created_at.isoformat(),
        'updated_at': goal.updated_at.isoformat(),
    }


def template_suggestions(user_id):
    """Return goal templates with optional suggested target amounts."""
    cf = summarize_cash_flow(user_id, months=3)
    avg_out = cf['averages']['monthly_bank_outflow']
    avg_receipt = cf['averages']['monthly_receipt_spending']
    monthly_burn = avg_out if cf['has_bank_data'] else avg_receipt
    monthly_surplus = monthly_surplus_for_goals(user_id, months=3)

    tax_suggestion = None
    try:
        deductions = compute_deductions(user_id, date.today().year)
        est_tax = deductions.get('estimated_tax_savings')
        if est_tax:
            tax_suggestion = round(float(est_tax) / 4, 2)
    except Exception:
        tax_suggestion = None

    emergency_suggestion = round(monthly_burn * 3, 2) if monthly_burn > 0 else None

    suggestions = {
        'vacation': round(monthly_surplus * 3, 2) if monthly_surplus > 0 else None,
        'tax_reserve': tax_suggestion,
        'emergency_fund': emergency_suggestion,
        'equipment': None,
    }

    out = []
    for t in GOAL_TEMPLATES:
        out.append({
            **t,
            'suggested_target_amount': suggestions.get(t['id']),
        })
    return out
