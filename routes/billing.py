"""Stripe billing for Zeno subscriptions.

Two paid tiers, monthly or annual:

    Zeno Tax    $29/mo   $290/yr
    Zeno Books  $199/mo  $1990/yr

Anyone already subscribed — including the retired $8 Pro cohort — changes
plan through the Stripe Customer Portal, never through a second Checkout
session. Checkout is for free users only. That rule is what stops a
tax -> books upgrade from quietly creating two live subscriptions.
"""

import os
import uuid

import stripe
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

from models import db, User
from utils.plan_limits import (
    BOOKS,
    INTERVALS,
    PRICING,
    TAX,
    TIER_NAMES,
    get_plan_summary,
    is_paid,
    is_pilot,
    plan_tier,
)

billing_bp = Blueprint('billing', __name__)


#: (tier, interval) -> the config key holding that Stripe Price ID.
PRICE_CONFIG_KEYS = {
    (TAX, 'monthly'): 'STRIPE_TAX_PRICE_ID',
    (TAX, 'annual'): 'STRIPE_TAX_ANNUAL_PRICE_ID',
    (BOOKS, 'monthly'): 'STRIPE_BOOKS_PRICE_ID',
    (BOOKS, 'annual'): 'STRIPE_BOOKS_ANNUAL_PRICE_ID',
}


def _price_id(tier, interval):
    key = PRICE_CONFIG_KEYS.get((tier, interval))
    return current_app.config.get(key) if key else None


def _tier_for_price(price_id):
    """Reverse a Stripe Price ID to (tier, interval).

    The legacy $8 price deliberately maps to nothing: those users keep
    plan_tier NULL so they stay resolved as grandfathered Pro at $8.
    """
    if not price_id:
        return None, None
    for (tier, interval), key in PRICE_CONFIG_KEYS.items():
        if current_app.config.get(key) == price_id:
            return tier, interval
    return None, None


def _available_plans():
    """Tiers with a Stripe price configured, for the pricing page."""
    plans = {}
    for (tier, interval) in PRICE_CONFIG_KEYS:
        if _price_id(tier, interval):
            plans.setdefault(tier, []).append(interval)
    return {t: sorted(v) for t, v in plans.items()}


def _stripe_configured():
    return bool(current_app.config.get('STRIPE_SECRET_KEY') and _available_plans())


def _frontend_url():
    return os.environ.get('FRONTEND_URL', 'https://zeno.example.com').rstrip('/')


def _get_user():
    user_id = get_jwt_identity()
    if not user_id:
        return None, (jsonify({'error': 'Unauthorized'}), 401)
    try:
        user = db.session.get(User, uuid.UUID(str(user_id)))
    except (ValueError, TypeError):
        return None, (jsonify({'error': 'Unauthorized'}), 401)
    if not user:
        return None, (jsonify({'error': 'User not found'}), 404)
    return user, None


@billing_bp.route('/status', methods=['GET', 'OPTIONS'])
@jwt_required()
def billing_status():
    if request.method == 'OPTIONS':
        return '', 200

    user, err = _get_user()
    if err:
        return err

    summary = get_plan_summary(user)
    summary['stripe_configured'] = _stripe_configured()
    summary['available_plans'] = _available_plans()
    # Checkout starts a NEW subscription, so it is only for free users.
    # Existing subscribers change plan in the Stripe portal.
    # A pilot has no subscription yet, so paying for one is a checkout too.
    summary['checkout_available'] = _stripe_configured() and (not is_paid(user) or is_pilot(user))
    summary['portal_available'] = bool(user.stripe_customer_id)
    return jsonify(summary), 200


@billing_bp.route('/checkout', methods=['POST', 'OPTIONS'])
@jwt_required()
def create_checkout_session():
    """Start Stripe Checkout.

    Body: {"plan": "tax"|"books", "interval": "monthly"|"annual"}
    Defaults to the tax tier, monthly.
    """
    if request.method == 'OPTIONS':
        return '', 200

    if not _stripe_configured():
        return jsonify({
            'error': 'Billing not configured',
            'message': (
                'Stripe is not set up on this server yet. Add STRIPE_SECRET_KEY '
                'and the plan price IDs (STRIPE_TAX_PRICE_ID, '
                'STRIPE_BOOKS_PRICE_ID, and the _ANNUAL_ variants) in Railway.'
            ),
            'code': 'STRIPE_NOT_CONFIGURED',
        }), 503

    user, err = _get_user()
    if err:
        return err

    if is_paid(user) and not is_pilot(user):
        # Upgrades, downgrades and interval switches all go through the
        # portal. A second Checkout would leave two live subscriptions on
        # the same customer and bill them twice.
        return jsonify({
            'error': 'Already subscribed',
            'message': (
                f'You are on {TIER_NAMES[plan_tier(user)]}. '
                'Change or cancel your plan from Settings -> Manage billing.'
            ),
            'code': 'USE_PORTAL',
            'current_tier': plan_tier(user),
        }), 400

    body = request.get_json(silent=True) or {}
    tier = str(body.get('plan') or TAX).strip().lower()
    interval = str(body.get('interval') or 'monthly').strip().lower()

    if tier not in (TAX, BOOKS) or interval not in INTERVALS:
        return jsonify({
            'error': 'Unknown plan',
            'message': "plan must be 'tax' or 'books'; interval 'monthly' or 'annual'.",
            'code': 'UNKNOWN_PLAN',
        }), 400

    if tier == BOOKS:
        # Decided by the business's own answers, never by noisy data: a
        # refusal at checkout has to be one the customer recognises as true.
        from utils.eligibility import books_fit

        fit = books_fit(user, observe_data=False)
        if not fit['eligible']:
            return jsonify({
                'error': 'Zeno Books is not a fit yet',
                'message': fit['reasons'][0]['message'],
                'reasons': fit['reasons'],
                'code': 'NOT_ELIGIBLE',
                'next': '/books',
            }), 403

    price_id = _price_id(tier, interval)
    if not price_id:
        return jsonify({
            'error': 'Plan unavailable',
            'message': (
                f'{TIER_NAMES[tier]} ({interval}) is not available for '
                'checkout yet. Contact support@zeno.example.com.'
            ),
            'code': 'PLAN_UNAVAILABLE',
        }), 503

    stripe.api_key = current_app.config['STRIPE_SECRET_KEY']
    frontend = _frontend_url()

    session_kwargs = {
        'mode': 'subscription',
        'line_items': [{'price': price_id, 'quantity': 1}],
        'success_url': f'{frontend}/settings?billing=success',
        'cancel_url': f'{frontend}/pricing?billing=cancelled',
        'client_reference_id': str(user.id),
        'metadata': {
            'user_id': str(user.id),
            'plan_tier': tier,
            'plan_interval': interval,
        },
        'subscription_data': {
            'metadata': {
                'user_id': str(user.id),
                'plan_tier': tier,
                'plan_interval': interval,
            }
        },
        'allow_promotion_codes': True,
    }

    if user.stripe_customer_id:
        session_kwargs['customer'] = user.stripe_customer_id
    else:
        session_kwargs['customer_email'] = user.email

    try:
        session = stripe.checkout.Session.create(**session_kwargs)
    except stripe.error.StripeError as e:
        current_app.logger.error(f'Stripe checkout error: {e}')
        return jsonify({
            'error': 'Checkout failed',
            'message': 'Could not start checkout. Please try again or contact support@zeno.example.com.',
        }), 502

    return jsonify({'url': session.url}), 200


@billing_bp.route('/portal', methods=['POST', 'OPTIONS'])
@jwt_required()
def create_portal_session():
    """Stripe Customer Portal — manage subscription / payment method."""
    if request.method == 'OPTIONS':
        return '', 200

    if not current_app.config.get('STRIPE_SECRET_KEY'):
        return jsonify({'error': 'Billing not configured'}), 503

    user, err = _get_user()
    if err:
        return err

    if not user.stripe_customer_id:
        return jsonify({
            'error': 'No subscription',
            'message': 'No billing account found for this user.',
        }), 400

    stripe.api_key = current_app.config['STRIPE_SECRET_KEY']
    frontend = _frontend_url()

    try:
        session = stripe.billing_portal.Session.create(
            customer=user.stripe_customer_id,
            return_url=f'{frontend}/settings',
        )
    except stripe.error.StripeError as e:
        current_app.logger.error(f'Stripe portal error: {e}')
        return jsonify({'error': 'Portal unavailable'}), 502

    return jsonify({'url': session.url}), 200


@billing_bp.route('/webhook', methods=['POST'])
def stripe_webhook():
    """Stripe webhook — activates Pro after successful checkout."""
    webhook_secret = current_app.config.get('STRIPE_WEBHOOK_SECRET')
    if not webhook_secret or not current_app.config.get('STRIPE_SECRET_KEY'):
        return jsonify({'error': 'Webhook not configured'}), 503

    payload = request.get_data()
    sig_header = request.headers.get('Stripe-Signature', '')

    stripe.api_key = current_app.config['STRIPE_SECRET_KEY']

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
    except ValueError:
        return jsonify({'error': 'Invalid payload'}), 400
    except stripe.error.SignatureVerificationError:
        return jsonify({'error': 'Invalid signature'}), 400

    event_type = event['type']
    data = event['data']['object']

    if event_type == 'checkout.session.completed':
        _handle_checkout_completed(data)
    elif event_type in ('customer.subscription.deleted', 'customer.subscription.paused'):
        _handle_subscription_ended(data)
    elif event_type == 'customer.subscription.updated':
        _handle_subscription_updated(data)

    return jsonify({'received': True}), 200


def _user_from_metadata(metadata):
    user_id = (metadata or {}).get('user_id')
    if not user_id:
        return None
    try:
        return db.session.get(User, uuid.UUID(str(user_id)))
    except (ValueError, TypeError):
        return None


def _handle_checkout_completed(session):
    user = _user_from_metadata(session.get('metadata'))
    if not user and session.get('client_reference_id'):
        try:
            user = db.session.get(User, uuid.UUID(str(session['client_reference_id'])))
        except (ValueError, TypeError):
            user = None

    if not user:
        current_app.logger.warning('checkout.session.completed: no user matched')
        return

    metadata = session.get('metadata') or {}
    tier = (metadata.get('plan_tier') or '').strip().lower()
    interval = (metadata.get('plan_interval') or '').strip().lower()

    # A pilot who pays becomes a customer, and the pilot ends on the record.
    from utils.pilots import convert_pilot
    convert_pilot(user)

    user.subscription_status = 'active'
    if tier in (TAX, BOOKS):
        user.plan_tier = tier
    if interval in INTERVALS:
        user.plan_interval = interval
    if session.get('customer'):
        user.stripe_customer_id = session['customer']
    if session.get('subscription'):
        user.stripe_subscription_id = session['subscription']
    db.session.commit()
    current_app.logger.info(
        f'{TIER_NAMES.get(tier or TAX)} activated for user {user.id}'
    )


def _handle_subscription_ended(subscription):
    user = _user_from_stripe_customer(subscription.get('customer'))
    if not user:
        return
    user.subscription_status = 'free'
    user.stripe_subscription_id = None
    user.plan_tier = None
    user.plan_interval = None
    db.session.commit()


def _subscription_price_id(subscription):
    items = ((subscription.get('items') or {}).get('data') or [])
    if not items:
        return None
    return (items[0].get('price') or {}).get('id')


def _handle_subscription_updated(subscription):
    user = _user_from_stripe_customer(subscription.get('customer'))
    if not user:
        return
    status = subscription.get('status')
    if status in ('active', 'trialing'):
        user.subscription_status = 'active'
        user.stripe_subscription_id = subscription.get('id')

        # A plan change made in the Stripe portal arrives here. An unknown
        # price (including the retired $8 Pro price) leaves plan_tier alone,
        # so grandfathered users stay grandfathered.
        tier, interval = _tier_for_price(_subscription_price_id(subscription))
        if tier:
            user.plan_tier = tier
            user.plan_interval = interval
    elif status in ('canceled', 'unpaid', 'past_due', 'incomplete_expired'):
        user.subscription_status = 'free'
        user.plan_tier = None
        user.plan_interval = None
    db.session.commit()


def _user_from_stripe_customer(customer_id):
    if not customer_id:
        return None
    return User.query.filter_by(stripe_customer_id=customer_id).first()
