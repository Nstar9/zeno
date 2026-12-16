"""Plan tiers for Zeno.

Three tiers. The short version:

    free   Unlimited scanning and tracking. This is the front door, not a
           trial. A user with a full account is the raw material the
           deduction finder needs — capping their scans starves our own pitch.
    tax    $29/mo. Deduction finder, quarterly estimates, bank sync, email
           forwarding, Ask Zeno, accountant package.
    books  $199/mo. Everything in tax plus a reviewed monthly close.

The rule we gate on: **outcomes, not effort.** What your books are worth,
what you owe, and what your accountant can use are paid. How many times you
pressed "scan" is not, and never will be again.

Scanning is fair-use, not literally infinite. The ceilings below are an
abuse and cost control — a real independent business will never reach them.
Hitting one returns HTTP 429 and a route to support, never an upsell. If a
future change makes a fair-use ceiling feel like a paywall, the change is
wrong.

Grandfathering: users who bought the old $8 Pro plan have
subscription_status == 'active' with no plan_tier set. They resolve to the
tax tier and keep everything, permanently, at $8. See _resolve_tier.
"""

FREE = 'free'
TAX = 'tax'
BOOKS = 'books'

#: Tiers in order. A user at a given tier has everything at or below it.
TIER_RANK = {FREE: 0, TAX: 1, BOOKS: 2}

TIER_NAMES = {FREE: 'Free', TAX: 'Zeno Tax', BOOKS: 'Zeno Books'}

#: USD. Annual is priced at ten months — a tax product should be sold
#: annually, because the customer's problem is annual and it removes the
#: April-to-January churn window.
PRICING = {
    TAX: {'monthly': 29, 'annual': 290},
    BOOKS: {'monthly': 199, 'annual': 1990},
}

#: Price per market, never a global price converted. ₹29 x 84 is not a
#: considered price; ₹499 is. A business's market is where it told us it is
#: registered (BusinessProfile.country); everyone else sees US pricing.
PRICING_BY_MARKET = {
    'US': {'currency': 'USD', 'symbol': '$', 'plans': PRICING},
    'IN': {'currency': 'INR', 'symbol': '₹', 'plans': {
        TAX: {'monthly': 499, 'annual': 4990},
        BOOKS: {'monthly': 1499, 'annual': 14990},
    }},
}
DEFAULT_MARKET = 'US'


def market_for(user):
    """The market a user is priced in."""
    from models import BusinessProfile

    if user is None or getattr(user, 'id', None) is None:
        return DEFAULT_MARKET
    profile = BusinessProfile.query.filter_by(user_id=user.id).first()
    country = (getattr(profile, 'country', None) or '').upper()
    return country if country in PRICING_BY_MARKET else DEFAULT_MARKET


def pricing_for(user):
    return PRICING_BY_MARKET[market_for(user)]

#: What the legacy Pro cohort pays. Never raised on them.
LEGACY_PRO_PRICE_MONTHLY = 8

#: Stripe subscription statuses we treat as paid.
ACTIVE_STATUSES = frozenset({'active', 'trialing'})

#: A founder-granted pilot (utils/pilots): entitled to a tier until
#: pilot_ends_at, with no billing behind it. Deliberately not one of the
#: ACTIVE_STATUSES -- a pilot is not a paying customer and no revenue number
#: may count one.
PILOT_STATUS = 'pilot'

INTERVALS = frozenset({'monthly', 'annual'})


def _resolve_tier(user):
    """The tier a user is actually entitled to right now."""
    if user is None:
        return FREE

    status = getattr(user, 'subscription_status', None)
    if status == PILOT_STATUS:
        from datetime import datetime

        ends = getattr(user, 'pilot_ends_at', None)
        tier = (getattr(user, 'plan_tier', None) or '').strip().lower()
        # No end date means no pilot: every pilot ends, by construction.
        if ends is not None and ends > datetime.utcnow() and tier in TIER_RANK and tier != FREE:
            return tier
        return FREE

    if status not in ACTIVE_STATUSES:
        return FREE

    tier = (getattr(user, 'plan_tier', None) or '').strip().lower()
    if tier in TIER_RANK and tier != FREE:
        return tier

    # Paying, but no tier recorded: the legacy $8 Pro cohort. They keep every
    # feature they had, which is now everything in the tax tier.
    return TAX


def plan_tier(user):
    """Public alias for the resolved tier: 'free', 'tax' or 'books'."""
    return _resolve_tier(user)


def has_tier(user, required):
    """True if the user is entitled to `required` or anything above it."""
    return TIER_RANK[_resolve_tier(user)] >= TIER_RANK[required]


def is_paid(user):
    return _resolve_tier(user) != FREE


def is_pilot(user):
    """Entitled through a founder-granted pilot that has not ended."""
    return (
        getattr(user, 'subscription_status', None) == PILOT_STATUS
        and _resolve_tier(user) != FREE
    )


def is_legacy_pro(user):
    """Paying, but on the retired $8 plan (no plan_tier recorded)."""
    return (
        getattr(user, 'subscription_status', None) in ACTIVE_STATUSES
        and not (getattr(user, 'plan_tier', None) or '').strip()
    )


def is_pro(user):
    """Back-compat alias. Old "Pro" == today's tax tier or better."""
    return has_tier(user, TAX)


def tier_required_error(user, feature_label='This feature', required=TAX):
    """403 payload for a feature the user's tier does not cover, else None."""
    if has_tier(user, required):
        return None
    market = pricing_for(user)
    return {
        'error': f'{TIER_NAMES[required]} feature',
        'message': (
            f'{feature_label} is included with {TIER_NAMES[required]} '
            f'({market["symbol"]}{market["plans"][required]["monthly"]}/mo).'
        ),
        'code': 'PLAN_REQUIRED',
        'required_tier': required,
        'current_tier': _resolve_tier(user),
        'upgrade_url': '/pricing',
    }


def pro_required_error(user, feature_label='This feature'):
    """Back-compat wrapper for callers that predate the three-tier model."""
    return tier_required_error(user, feature_label, TAX)


#: Fair-use scan ceilings. Deliberately far above real usage: a busy
#: freelancer files perhaps 40 receipts a month. These exist to stop scripted
#: abuse and runaway AI cost, and they are NEVER an upgrade prompt.
FAIR_USE_MONTHLY_SCANS = {FREE: 300, TAX: 1500, BOOKS: 5000}
FAIR_USE_HOURLY_SCANS = {FREE: 60, TAX: 200, BOOKS: 400}

SUPPORT_EMAIL = 'support@zeno.example.com'


def _scan_count_since(user_id, since):
    """AI-backed receipt uploads for a user since `since`."""
    from models import Receipt

    return (
        Receipt.query.filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted.is_(False),
            Receipt.image_url.isnot(None),
            Receipt.image_url != '',
            ~Receipt.image_url.like('placeholder://%'),
            Receipt.created_at >= since,
        ).count()
    )


def ai_scans_used(user_id):
    """AI-backed receipt uploads this calendar month (UTC).

    Scans are not sold, so this no longer gates on price. We still count it,
    because the fair-use decision is only safe while AI cost per free account
    stays well under the value of a converted account (Operating Note,
    "How we know it is working"). Surfaced in /api/admin.
    """
    from datetime import datetime

    now = datetime.utcnow()
    return _scan_count_since(user_id, datetime(now.year, now.month, 1))


def check_fair_use(user):
    """429 payload if a user is scanning at implausible volume, else None.

    This is rate limiting, not entitlement. The response deliberately carries
    no upgrade_url and no plan name: a customer who trips this needs a human,
    not a checkout page.
    """
    from datetime import datetime, timedelta

    if user is None:
        return None

    tier = _resolve_tier(user)
    now = datetime.utcnow()

    hourly_limit = FAIR_USE_HOURLY_SCANS[tier]
    if _scan_count_since(user.id, now - timedelta(hours=1)) >= hourly_limit:
        return {
            'error': 'Too many scans right now',
            'message': (
                f'Zeno accepts up to {hourly_limit} AI scans an hour. Try again '
                f'shortly, or email {SUPPORT_EMAIL} if you have a large backlog '
                'to import — we will help you move it.'
            ),
            'code': 'FAIR_USE_LIMIT',
            'window': 'hour',
            'limit': hourly_limit,
            'retry_after_seconds': 900,
            'support_email': SUPPORT_EMAIL,
        }

    monthly_limit = FAIR_USE_MONTHLY_SCANS[tier]
    if ai_scans_used(user.id) >= monthly_limit:
        return {
            'error': 'Unusual scan volume',
            'message': (
                f'This account has scanned more than {monthly_limit} receipts '
                f'this month, which is well beyond normal use. Email '
                f'{SUPPORT_EMAIL} and we will raise the limit for you.'
            ),
            'code': 'FAIR_USE_LIMIT',
            'window': 'month',
            'limit': monthly_limit,
            'support_email': SUPPORT_EMAIL,
        }

    return None


def get_plan_summary(user):
    """Plan state for /api/billing/status, /api/account and User.to_dict."""
    tier = _resolve_tier(user)
    legacy = is_legacy_pro(user)
    pilot = is_pilot(user)
    market_code = market_for(user)
    market = PRICING_BY_MARKET[market_code]

    summary = {
        'tier': tier,
        'tier_name': TIER_NAMES[tier],
        'is_paid': tier != FREE,
        'is_legacy_pro': legacy,
        'is_pilot': pilot,
        'pilot_ends_at': user.pilot_ends_at.isoformat() + 'Z' if pilot else None,
        'interval': (getattr(user, 'plan_interval', None) or None) if tier != FREE else None,
        'market': market_code,
        'currency': market['currency'],
        'currency_symbol': market['symbol'],
        'prices': market['plans'],
        'prices_by_market': {code: m['plans'] for code, m in PRICING_BY_MARKET.items()},
        # Scanning is never sold. ai_scans_limit stays null so clients render
        # "unlimited"; the fair-use ceiling is a rate limit, not an entitlement,
        # and is reported separately for admin/monitoring only.
        'ai_scans_used': ai_scans_used(user.id) if user is not None else 0,
        'ai_scans_limit': None,
        'ai_scans_remaining': None,
        'fair_use_monthly_scans': FAIR_USE_MONTHLY_SCANS[tier],
    }

    if legacy:
        summary['price_monthly'] = LEGACY_PRO_PRICE_MONTHLY
        summary['legacy_note'] = (
            'You are on the original Zeno Pro plan at $8/mo. It keeps every '
            'Zeno Tax feature at that price for as long as you stay subscribed.'
        )
    elif pilot:
        ends = user.pilot_ends_at
        summary['price_monthly'] = 0
        summary['plan_note'] = (
            f'{TIER_NAMES[tier]} pilot until {ends.strftime("%B")} {ends.day}, {ends.year}. '
            'There is no charge.'
        )
    elif tier != FREE:
        summary['price_monthly'] = market['plans'][tier]['monthly']
    else:
        summary['price_monthly'] = 0

    return summary
