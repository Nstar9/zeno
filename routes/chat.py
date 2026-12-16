"""Ask Zeno: chat over the user's own books.

POST /api/chat runs a Claude tool-use loop where every tool queries only
the authenticated user's data — receipts, bank transactions, deductions,
and detected subscriptions. The model never sees another user's rows and
never gets raw SQL access; each tool is a fixed, scoped query.
"""

import json
import uuid
from datetime import datetime, date

import anthropic
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id
from sqlalchemy import func

from models import db, Receipt, BankTransaction, Budget, SavingsGoal, User
from utils.tax import compute_deductions
from utils.subscription_detector import detect_subscriptions
from utils.plan_limits import TAX, tier_required_error
from utils.cash_flow import summarize_cash_flow
from utils.goal_helpers import project_goal as project_savings_goal

chat_bp = Blueprint('chat', __name__)

CHAT_MODEL = 'claude-opus-4-8'
MAX_TOOL_ROUNDS = 6
MAX_HISTORY_MESSAGES = 20

SYSTEM_PROMPT = """You are Zeno, the AI copilot inside Zeno \
(zeno.example.com) for small and medium business owners. You answer questions about \
the user's own books: receipts, bank charges, spending, budgets, savings goals, cash flow, \
subscriptions, and estimated tax deductions.

Rules:
- Always use the tools to get real numbers. Never invent amounts, dates, or vendors.
- Use plain, short sentences. No jargon. Format money like $1,234.56.
- When a question spans time ("this year", "in June"), pass explicit dates to the tools.
- Deduction figures are estimates for planning, not tax advice. Say so briefly when \
you give them, and suggest a tax professional for filing decisions.
- For affordability questions (vacation, big purchases, runway), use get_cash_flow_summary \
and get_budget_status. Frame answers as planning estimates based on recent bank activity \
and logged expenses — not financial advice.
- For savings goal questions, use get_goals — it includes progress and projected completion \
based on recent monthly surplus.
- If the tools return no data for a question, say so plainly and suggest what the \
user can do (upload receipts, connect a bank, set budgets).
- Keep answers focused. Lead with the number or answer, then one or two lines of context.
- Today's date is {today}."""

TOOLS = [
    {
        'name': 'query_receipts',
        'description': (
            'Search the user\'s receipts. Returns matching receipts (vendor, amount, '
            'date, category) plus their count and total. Use for questions about '
            'specific purchases, vendors, or itemized lists.'
        ),
        'input_schema': {
            'type': 'object',
            'properties': {
                'start_date': {'type': 'string', 'description': 'ISO date, inclusive'},
                'end_date': {'type': 'string', 'description': 'ISO date, inclusive'},
                'category': {'type': 'string', 'description': 'Exact category name, e.g. "Travel"'},
                'vendor': {'type': 'string', 'description': 'Vendor name, partial match'},
                'limit': {'type': 'integer', 'description': 'Max receipts to return (default 25, max 50)'},
            },
        },
    },
    {
        'name': 'get_spending_summary',
        'description': (
            'Aggregate receipt spending grouped by category, month, or vendor over a '
            'date range. Use for "how much did I spend on X", trends, and comparisons.'
        ),
        'input_schema': {
            'type': 'object',
            'properties': {
                'start_date': {'type': 'string', 'description': 'ISO date, inclusive'},
                'end_date': {'type': 'string', 'description': 'ISO date, inclusive'},
                'group_by': {'type': 'string', 'enum': ['category', 'month', 'vendor']},
            },
            'required': ['group_by'],
        },
    },
    {
        'name': 'get_deductions',
        'description': (
            'Estimated Schedule C tax deductions for a year: total expenses, deductible '
            'total (meals at 50%), estimated tax savings, and per-category breakdown '
            'with Schedule C lines. Use for any tax or deduction question.'
        ),
        'input_schema': {
            'type': 'object',
            'properties': {
                'year': {'type': 'integer', 'description': 'Tax year (default: current year)'},
            },
        },
    },
    {
        'name': 'query_bank_transactions',
        'description': (
            'The user\'s synced bank/card charges from connected banks. Filter by match '
            'status: "unmatched" charges have no receipt yet, "matched" are linked to a '
            'receipt, "dismissed" were marked as not needing one. Use for questions '
            'about bank activity or charges missing receipts.'
        ),
        'input_schema': {
            'type': 'object',
            'properties': {
                'status': {'type': 'string', 'enum': ['unmatched', 'matched', 'dismissed']},
                'start_date': {'type': 'string', 'description': 'ISO date, inclusive'},
                'end_date': {'type': 'string', 'description': 'ISO date, inclusive'},
                'limit': {'type': 'integer', 'description': 'Max transactions (default 25, max 50)'},
            },
        },
    },
    {
        'name': 'get_subscriptions',
        'description': (
            'Recurring charges detected in the user\'s bank activity: merchant, cadence '
            '(weekly/monthly/yearly), amount, and estimated yearly cost. Use for questions '
            'about subscriptions or recurring spending.'
        ),
        'input_schema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'get_cash_flow_summary',
        'description': (
            'Monthly cash in/out from connected bank accounts plus receipt-based business '
            'spending. Returns per-month inflows, outflows, net, and averages. Use for '
            'burn rate, runway, vacation affordability, and "can I afford X" planning.'
        ),
        'input_schema': {
            'type': 'object',
            'properties': {
                'months': {
                    'type': 'integer',
                    'description': 'Lookback window in months (default 3, max 12)',
                },
            },
        },
    },
    {
        'name': 'get_budget_status',
        'description': (
            'All category budgets for the user: limit, spent, remaining, and percent used. '
            'Use for budget headroom and spending-limit questions.'
        ),
        'input_schema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'get_goals',
        'description': (
            'User savings goals (vacation, tax reserve, emergency fund, etc.) with progress, '
            'remaining amount, and projected completion based on recent cash-flow surplus. '
            'Use for goal tracking and "when will I reach X" questions.'
        ),
        'input_schema': {'type': 'object', 'properties': {}},
    },
]


def _parse_date(value):
    return datetime.strptime(value, '%Y-%m-%d').date() if value else None


def _run_query_receipts(user_id, args):
    q = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted == False,  # noqa: E712
    )
    start = _parse_date(args.get('start_date'))
    end = _parse_date(args.get('end_date'))
    if start:
        q = q.filter(Receipt.transaction_date >= start)
    if end:
        q = q.filter(Receipt.transaction_date <= end)
    if args.get('category'):
        q = q.filter(Receipt.category == args['category'])
    if args.get('vendor'):
        q = q.filter(Receipt.vendor_name.ilike(f"%{args['vendor']}%"))

    limit = min(int(args.get('limit') or 25), 50)
    total = q.with_entities(func.coalesce(func.sum(Receipt.amount), 0)).scalar()
    count = q.count()
    receipts = q.order_by(Receipt.transaction_date.desc()).limit(limit).all()
    return {
        'count': count,
        'total': float(total),
        'receipts': [
            {
                'vendor': r.vendor_name,
                'amount': float(r.amount) if r.amount is not None else None,
                'date': r.transaction_date.isoformat() if r.transaction_date else None,
                'category': r.category,
            }
            for r in receipts
        ],
    }


def _run_spending_summary(user_id, args):
    group_by = args['group_by']
    if group_by == 'category':
        group_col = Receipt.category
    elif group_by == 'vendor':
        group_col = Receipt.vendor_name
    else:
        group_col = func.to_char(Receipt.transaction_date, 'YYYY-MM') \
            if db.engine.dialect.name == 'postgresql' \
            else func.strftime('%Y-%m', Receipt.transaction_date)

    q = db.session.query(
        group_col, func.sum(Receipt.amount), func.count(Receipt.id)
    ).filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted == False,  # noqa: E712
        Receipt.amount.isnot(None),
    )
    start = _parse_date(args.get('start_date'))
    end = _parse_date(args.get('end_date'))
    if start:
        q = q.filter(Receipt.transaction_date >= start)
    if end:
        q = q.filter(Receipt.transaction_date <= end)

    rows = q.group_by(group_col).all()
    groups = [
        {'group': g or 'Uncategorized', 'total': float(s or 0), 'receipts': c}
        for g, s, c in rows
    ]
    groups.sort(key=lambda x: x['total'], reverse=True)
    return {'group_by': group_by, 'groups': groups,
            'total': round(sum(g['total'] for g in groups), 2)}


def _run_cash_flow_summary(user_id, args):
    months = min(max(int(args.get('months') or 3), 1), 12)
    return summarize_cash_flow(user_id, months=months)


def _run_budget_status(user_id, args):
    budgets = Budget.query.filter_by(user_id=user_id).order_by(Budget.category).all()
    items = [b.to_dict() for b in budgets]
    over = [b for b in items if b.get('percentage_used', 0) >= 100]
    return {
        'count': len(items),
        'budgets': items,
        'over_budget_categories': [b['category'] for b in over],
    }


def _run_goals(user_id, args):
    goals = SavingsGoal.query.filter_by(user_id=user_id).order_by(SavingsGoal.name).all()
    projected = [project_savings_goal(g, user_id) for g in goals]
    return {'count': len(projected), 'goals': projected}


def _run_bank_transactions(user_id, args):
    q = BankTransaction.query.filter(BankTransaction.user_id == user_id)
    if args.get('status'):
        q = q.filter(BankTransaction.match_status == args['status'])
    start = _parse_date(args.get('start_date'))
    end = _parse_date(args.get('end_date'))
    if start:
        q = q.filter(BankTransaction.date >= start)
    if end:
        q = q.filter(BankTransaction.date <= end)

    limit = min(int(args.get('limit') or 25), 50)
    count = q.count()
    txns = q.order_by(BankTransaction.date.desc()).limit(limit).all()
    return {
        'count': count,
        'transactions': [
            {
                'merchant': t.merchant_name or t.name,
                'amount': float(t.amount),
                'date': t.date.isoformat(),
                'status': t.match_status,
            }
            for t in txns
        ],
    }


def _execute_tool(user_id, name, args):
    if name == 'query_receipts':
        return _run_query_receipts(user_id, args)
    if name == 'get_spending_summary':
        return _run_spending_summary(user_id, args)
    if name == 'get_deductions':
        year = int(args.get('year') or date.today().year)
        return compute_deductions(user_id, year)
    if name == 'query_bank_transactions':
        return _run_bank_transactions(user_id, args)
    if name == 'get_subscriptions':
        return {'subscriptions': detect_subscriptions(user_id)}
    if name == 'get_cash_flow_summary':
        return _run_cash_flow_summary(user_id, args)
    if name == 'get_budget_status':
        return _run_budget_status(user_id, args)
    if name == 'get_goals':
        return _run_goals(user_id, args)
    raise ValueError(f'Unknown tool: {name}')


@chat_bp.route('', methods=['POST'])
@chat_bp.route('/', methods=['POST'])
@jwt_required()
def chat():
    """Answer a question about the user's books via a Claude tool loop.

    Body: {message: str, history: [{role: 'user'|'assistant', content: str}]}
    Returns: {reply: str}
    """
    data = request.get_json(silent=True) or {}
    message = (data.get('message') or '').strip()
    if not message:
        return jsonify({'error': 'message is required'}), 400
    if len(message) > 2000:
        return jsonify({'error': 'message is too long (max 2000 characters)'}), 400

    api_key = current_app.config.get('CLAUDE_API_KEY')
    if not api_key:
        return jsonify({'error': 'Ask Zeno is not configured on this server'}), 503

    user_id = current_business_id()
    try:
        user = db.session.get(User, uuid.UUID(str(user_id)))
    except (ValueError, TypeError):
        user = None
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    pro_err = tier_required_error(user, 'Ask Zeno AI assistant', TAX)
    if pro_err:
        return jsonify(pro_err), 403

    # Rebuild conversation from plain-text history (tool exchanges are
    # per-request and never stored client-side).
    messages = []
    for entry in (data.get('history') or [])[-MAX_HISTORY_MESSAGES:]:
        role = entry.get('role')
        content = (entry.get('content') or '').strip()
        if role in ('user', 'assistant') and content:
            messages.append({'role': role, 'content': content})
    messages.append({'role': 'user', 'content': message})

    client = anthropic.Anthropic(api_key=api_key)
    system = SYSTEM_PROMPT.format(today=date.today().isoformat())

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            response = client.messages.create(
                model=CHAT_MODEL,
                max_tokens=2048,
                system=system,
                tools=TOOLS,
                messages=messages,
            )

            if response.stop_reason == 'refusal':
                return jsonify({'reply': "I can't help with that one. Ask me "
                                         'about your spending, receipts, or taxes.'}), 200

            if response.stop_reason != 'tool_use':
                reply = ''.join(
                    b.text for b in response.content if b.type == 'text'
                ).strip()
                return jsonify({'reply': reply or 'I came up empty on that one — try rephrasing?'}), 200

            # Execute every requested tool, return all results in one message
            messages.append({'role': 'assistant', 'content': response.content})
            tool_results = []
            for block in response.content:
                if block.type != 'tool_use':
                    continue
                try:
                    result = _execute_tool(user_id, block.name, block.input or {})
                    tool_results.append({
                        'type': 'tool_result',
                        'tool_use_id': block.id,
                        'content': json.dumps(result, default=str),
                    })
                except Exception as tool_error:
                    current_app.logger.warning('Chat tool %s failed: %s', block.name, tool_error)
                    tool_results.append({
                        'type': 'tool_result',
                        'tool_use_id': block.id,
                        'content': f'Error: {tool_error}',
                        'is_error': True,
                    })
            messages.append({'role': 'user', 'content': tool_results})

        return jsonify({'reply': 'That question took too many steps to answer. '
                                 'Try asking something more specific.'}), 200

    except anthropic.RateLimitError:
        return jsonify({'error': 'Ask Zeno is busy right now. Try again in a minute.'}), 429
    except anthropic.APIStatusError as e:
        current_app.logger.error('Chat API error %s: %s', e.status_code, e.message)
        return jsonify({'error': 'Ask Zeno hit a problem. Try again shortly.'}), 502
    except anthropic.APIConnectionError:
        return jsonify({'error': 'Could not reach the AI service. Try again shortly.'}), 502
