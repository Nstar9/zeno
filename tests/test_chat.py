"""Tests for Ask Zeno chat and subscription detection."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from models import db, BankConnection, BankTransaction, Receipt
from utils.crypto import encrypt_token
from utils.subscription_detector import detect_subscriptions


def _make_connection(app, user_id):
    with app.app_context():
        c = BankConnection(
            user_id=user_id,
            external_item_id=f'chat-item-{user_id}',
            access_token_encrypted=encrypt_token('access-sandbox-123'),
            institution_name='Chase',
        )
        db.session.add(c)
        db.session.commit()
        return c.id


def _make_txn(app, user_id, connection_id, merchant, amount, txn_date):
    with app.app_context():
        t = BankTransaction(
            user_id=user_id,
            connection_id=connection_id,
            external_transaction_id=f'chat-txn-{db.session.query(BankTransaction).count()}',
            name=merchant.upper(),
            merchant_name=merchant,
            amount=amount,
            date=txn_date,
        )
        db.session.add(t)
        db.session.commit()


def _make_receipt(app, user_id, vendor, amount, txn_date, category='Other'):
    with app.app_context():
        r = Receipt(
            user_id=user_id,
            vendor_name=vendor,
            amount=amount,
            currency='USD',
            transaction_date=txn_date,
            category=category,
            is_verified=True,
            image_url='',
        )
        db.session.add(r)
        db.session.commit()


# ---- subscription detector -------------------------------------------------

def test_detects_monthly_subscription(app, test_user):
    conn = _make_connection(app, test_user)
    for month in (4, 5, 6):
        _make_txn(app, test_user, conn, 'Netflix', 15.49, date(2026, month, 12))

    with app.app_context():
        subs = detect_subscriptions(test_user)

    assert len(subs) == 1
    assert subs[0]['merchant'] == 'Netflix'
    assert subs[0]['cadence'] == 'monthly'
    assert subs[0]['amount'] == 15.49
    assert subs[0]['estimated_yearly'] == round(15.49 * 12, 2)


def test_ignores_irregular_amounts(app, test_user):
    conn = _make_connection(app, test_user)
    # Same merchant monthly but wildly varying amounts = usage, not a subscription
    for month, amount in ((4, 12.50), (5, 89.00), (6, 31.20)):
        _make_txn(app, test_user, conn, 'Uber', amount, date(2026, month, 10))

    with app.app_context():
        subs = detect_subscriptions(test_user)
    assert subs == []


def test_ignores_single_charges(app, test_user):
    conn = _make_connection(app, test_user)
    _make_txn(app, test_user, conn, 'One Off Store', 49.99, date(2026, 6, 1))

    with app.app_context():
        subs = detect_subscriptions(test_user)
    assert subs == []


def test_subscriptions_endpoint(client, app, test_user, auth_headers):
    conn = _make_connection(app, test_user)
    for month in (5, 6, 7):
        _make_txn(app, test_user, conn, 'Spotify', 11.99, date(2026, month, 3))

    res = client.get('/api/bank/subscriptions', headers=auth_headers)
    assert res.status_code == 200
    subs = res.get_json()['subscriptions']
    assert len(subs) == 1
    assert subs[0]['merchant'] == 'Spotify'


def test_subscriptions_requires_auth(client):
    res = client.get('/api/bank/subscriptions')
    assert res.status_code == 401


# ---- chat endpoint -----------------------------------------------------------

def _text_response(text):
    return SimpleNamespace(
        stop_reason='end_turn',
        content=[SimpleNamespace(type='text', text=text)],
    )


def _tool_response(name, tool_input):
    return SimpleNamespace(
        stop_reason='tool_use',
        content=[
            SimpleNamespace(type='text', text='Let me check.'),
            SimpleNamespace(type='tool_use', id='toolu_1', name=name, input=tool_input),
        ],
    )


def test_chat_requires_auth(client):
    res = client.post('/api/chat', json={'message': 'hi'})
    assert res.status_code == 401


def test_chat_requires_message(client, auth_headers):
    res = client.post('/api/chat', json={}, headers=auth_headers)
    assert res.status_code == 400


def test_chat_unconfigured_returns_503(client, app, auth_headers):
    original = app.config.get('CLAUDE_API_KEY')
    app.config['CLAUDE_API_KEY'] = None
    try:
        res = client.post('/api/chat', json={'message': 'hi'}, headers=auth_headers)
        assert res.status_code == 503
    finally:
        app.config['CLAUDE_API_KEY'] = original


def test_chat_plain_answer(client, app, auth_headers, paid_user):
    app.config['CLAUDE_API_KEY'] = 'test-key'
    with patch('routes.chat.anthropic.Anthropic') as MockClient:
        MockClient.return_value.messages.create.return_value = _text_response('Hello there!')
        res = client.post('/api/chat', json={'message': 'hi'}, headers=auth_headers)

    assert res.status_code == 200
    assert res.get_json()['reply'] == 'Hello there!'


def test_chat_runs_tools_against_user_data(client, app, test_user, auth_headers, paid_user):
    """The tool loop executes a real scoped query and feeds it back."""
    _make_receipt(app, test_user, 'Adobe', 54.99, date(2026, 6, 12),
                  category='Software & Subscriptions')
    app.config['CLAUDE_API_KEY'] = 'test-key'

    with patch('routes.chat.anthropic.Anthropic') as MockClient:
        create = MockClient.return_value.messages.create
        create.side_effect = [
            _tool_response('query_receipts', {'vendor': 'Adobe'}),
            _text_response('You spent $54.99 at Adobe.'),
        ]
        res = client.post('/api/chat', json={'message': 'What did I spend at Adobe?'},
                          headers=auth_headers)

    assert res.status_code == 200
    assert res.get_json()['reply'] == 'You spent $54.99 at Adobe.'

    # Second call must include the tool result with the real receipt data
    second_call_messages = create.call_args_list[1].kwargs['messages']
    tool_result_msg = second_call_messages[-1]
    assert tool_result_msg['role'] == 'user'
    assert tool_result_msg['content'][0]['type'] == 'tool_result'
    assert 'Adobe' in tool_result_msg['content'][0]['content']
    assert '54.99' in tool_result_msg['content'][0]['content']


def test_chat_tool_error_is_reported_not_fatal(client, app, auth_headers, paid_user):
    app.config['CLAUDE_API_KEY'] = 'test-key'
    with patch('routes.chat.anthropic.Anthropic') as MockClient:
        create = MockClient.return_value.messages.create
        create.side_effect = [
            _tool_response('query_receipts', {'start_date': 'not-a-date'}),
            _text_response('I hit an issue reading your receipts.'),
        ]
        res = client.post('/api/chat', json={'message': 'spending?'}, headers=auth_headers)

    assert res.status_code == 200
    second_call_messages = create.call_args_list[1].kwargs['messages']
    assert second_call_messages[-1]['content'][0]['is_error'] is True


def test_chat_history_is_passed_through(client, app, auth_headers, paid_user):
    app.config['CLAUDE_API_KEY'] = 'test-key'
    with patch('routes.chat.anthropic.Anthropic') as MockClient:
        create = MockClient.return_value.messages.create
        create.return_value = _text_response('Following up.')
        res = client.post('/api/chat', json={
            'message': 'and in June?',
            'history': [
                {'role': 'user', 'content': 'What did I spend in May?'},
                {'role': 'assistant', 'content': 'You spent $200 in May.'},
            ],
        }, headers=auth_headers)

    assert res.status_code == 200
    sent = create.call_args.kwargs['messages']
    assert [m['role'] for m in sent] == ['user', 'assistant', 'user']
    assert sent[-1]['content'] == 'and in June?'
