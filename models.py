import uuid
from datetime import datetime, timedelta
from sqlalchemy.dialects.postgresql import UUID, JSONB
from flask_sqlalchemy import SQLAlchemy
import bcrypt

# Initialize SQLAlchemy
db = SQLAlchemy()


class User(db.Model):
    """User model with secure password hashing and validation"""
    
    __tablename__ = 'users'
    
    # Primary Key
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # User Information
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=True)  # Nullable for OAuth users
    full_name = db.Column(db.String(255), nullable=True)
    auth_provider = db.Column(db.String(50), nullable=True)  # 'google', 'microsoft', 'email'
    provider_id = db.Column(db.String(255), nullable=True)
    avatar_url = db.Column(db.String(512), nullable=True)
    
    # Subscription Management
    subscription_status = db.Column(
        db.String(50), 
        default='free', 
        nullable=False
    )  # Values: 'free', 'active', 'cancelled', 'expired'
    
    # Which paid tier, once subscription_status is 'active'.
    # Values: 'tax', 'books'. NULL on an active subscription means the retired
    # $8 Pro plan — those users are grandfathered into the tax tier at $8
    # forever. See utils/plan_limits._resolve_tier.
    plan_tier = db.Column(db.String(20), nullable=True)
    plan_interval = db.Column(db.String(20), nullable=True)  # 'monthly' | 'annual'

    trial_ends_at = db.Column(db.DateTime, nullable=True)

    # WhatsApp, for the close agents. A number alone is not permission: Meta
    # requires explicit opt-in before a business may message someone, so
    # nothing is sent unless whatsapp_opt_in_at is set (utils/messaging).
    whatsapp_number = db.Column(db.String(20), nullable=True)
    whatsapp_opt_in_at = db.Column(db.DateTime, nullable=True)

    # A founder-granted pilot ends here (utils/pilots). Only meaningful while
    # subscription_status is 'pilot'; entitlement stops at this moment without
    # anyone having to remember to revoke it.
    pilot_ends_at = db.Column(db.DateTime, nullable=True)

    stripe_customer_id = db.Column(db.String(255), unique=True, nullable=True)
    stripe_subscription_id = db.Column(db.String(255), unique=True, nullable=True)
    
    # Referral System (commented out until migration is run)
    # referral_code = db.Column(db.String(20), unique=True, nullable=True, index=True)  # Unique code for this user
    # referred_by_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=True)  # Who referred this user
    # referral_count = db.Column(db.Integer, default=0, nullable=False)  # How many users this user has referred
    # referral_rewards_claimed = db.Column(db.Integer, default=0, nullable=False)  # How many rewards claimed
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow, 
        nullable=False
    )
    
    # Relationships
    receipts = db.relationship(
        'Receipt', 
        backref='user', 
        lazy='dynamic',  # Only load when accessed
        cascade='all, delete-orphan'  # Delete receipts when user deleted
    )
    
    categories = db.relationship(
        'Category', 
        backref='user', 
        lazy='dynamic',
        cascade='all, delete-orphan'
    )
    
    budgets = db.relationship(
        'Budget',
        backref='user',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    savings_goals = db.relationship(
        'SavingsGoal',
        backref='user',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    risk_events = db.relationship(
        'RiskEvent',
        backref='user',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    risk_cases = db.relationship(
        'RiskCase',
        backref='user',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    # Referral relationships (commented out until migration is run)
    # referred_by = db.relationship('User', remote_side=[id], backref='referrals')
    
    # Indexes for performance
    __table_args__ = (
        db.Index('idx_user_email', 'email'),
        db.Index('idx_user_subscription', 'subscription_status'),
        # db.Index('idx_user_referral_code', 'referral_code'),  # Commented out until migration
    )
    
    def set_password(self, password):
        """Hash password using bcrypt"""
        if not password:
            raise ValueError("Password cannot be empty")
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters")
        
        salt = bcrypt.gensalt()
        self.password_hash = bcrypt.hashpw(
            password.encode('utf-8'), 
            salt
        ).decode('utf-8')
    
    def check_password(self, password):
        """Verify password against hash"""
        if not self.password_hash or not password:
            return False
        return bcrypt.checkpw(
            password.encode('utf-8'),
            self.password_hash.encode('utf-8')
        )
    
    # Referral methods commented out until migration is run
    # def generate_referral_code(self):
    #     """Generate a unique referral code for this user"""
    #     import random
    #     import string
    #     
    #     if self.referral_code:
    #         return self.referral_code
    #     
    #     # Generate 8-character alphanumeric code
    #     while True:
    #         code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    #         # Check if code already exists
    #         if not User.query.filter_by(referral_code=code).first():
    #             self.referral_code = code
    #             return code
    
    # def get_referral_link(self):
    #     """Get the full referral link for this user"""
    #     import os
    #     frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
    #     return f"{frontend_url}/signup?ref={self.referral_code}"
    
    def to_dict(self):
        """Serialize user data (exclude password)"""
        from utils.plan_limits import get_plan_summary
        from utils.staff import is_reviewer

        return {
            'id': str(self.id),
            'email': self.email,
            'full_name': self.full_name,
            'avatar_url': self.avatar_url,
            'auth_provider': self.auth_provider,
            'subscription_status': self.subscription_status,
            'created_at': self.created_at.isoformat(),
            'plan': get_plan_summary(self),
            # Only decides whether the review desk is linked. The close API
            # enforces who may review what on every request regardless.
            'is_reviewer': is_reviewer(self),
        }
    
    def __repr__(self):
        return f'<User {self.email}>'


class Receipt(db.Model):
    """Receipt model with foreign keys and constraints"""

    STATUS_MANUAL = 'manual'
    STATUS_PENDING = 'pending'
    STATUS_PROCESSING = 'processing'
    STATUS_COMPLETE = 'complete'
    STATUS_FAILED = 'failed'
    
    __tablename__ = 'receipts'
    
    # Primary Key
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Foreign Key to User (with index for fast queries)
    user_id = db.Column(
        UUID(as_uuid=True), 
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    
    # Receipt Data
    # Object key, not a provider URL -- see utils/storage.py
    image_url = db.Column(db.String(500), nullable=True)
    vendor_name = db.Column(db.String(255), nullable=True, index=True)
    amount = db.Column(db.Numeric(10, 2), nullable=True)  # Up to 99,999,999.99
    currency = db.Column(db.String(3), default='USD', nullable=False)
    transaction_date = db.Column(db.Date, nullable=True, index=True)
    category = db.Column(db.String(100), nullable=True, index=True)
    notes = db.Column(db.Text, nullable=True)

    # What the document says about tax: the tax charged, the seller's tax
    # registration (a GSTIN in India, a VAT number in Europe) and the invoice
    # number. What GST input credit is claimed from, and what an auditor
    # matches an invoice by.
    tax_amount = db.Column(db.Numeric(10, 2), nullable=True)
    supplier_tax_id = db.Column(db.String(32), nullable=True)
    invoice_number = db.Column(db.String(64), nullable=True)
    
    # AI Extraction Metadata
    extraction_confidence = db.Column(
        db.Numeric(3, 2), 
        nullable=True
    )  # 0.00 to 1.00
    
    is_verified = db.Column(
        db.Boolean, 
        default=False, 
        nullable=False
    )  # User manually verified
    
    # Soft Delete (instead of hard delete)
    # Where this receipt is in the evidence pipeline (utils/tasks.py).
    #
    #   manual      entered by hand; there is nothing to extract
    #   pending     stored, queued, not yet read
    #   processing  a worker has it
    #   complete    extracted, whether or not fields were found
    #   failed      extraction failed after every retry; needs a human
    #
    # A receipt is always usable regardless of status -- the customer can edit
    # any field by hand. Status describes what Zeno has done, not whether the
    # record is valid.
    processing_status = db.Column(
        db.String(20), default='manual', nullable=False, index=True
    )
    processing_error = db.Column(db.Text, nullable=True)
    processed_at = db.Column(db.DateTime, nullable=True)

    is_deleted = db.Column(db.Boolean, default=False, nullable=False)
    deleted_at = db.Column(db.DateTime, nullable=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow, 
        nullable=False
    )
    
    # Indexes for common queries
    __table_args__ = (
        db.Index('idx_receipt_user_date', 'user_id', 'transaction_date'),
        db.Index('idx_receipt_user_category', 'user_id', 'category'),
        db.Index('idx_receipt_amount', 'amount'),
        db.CheckConstraint('amount >= 0', name='check_amount_positive'),
    )
    
    def to_dict(self, include_user=False):
        """Serialize receipt data"""
        data = {
            'id': str(self.id),
            'image_url': self.image_url,
            'processing_status': self.processing_status,
            'processing_error': self.processing_error,
            'vendor_name': self.vendor_name,
            'amount': float(self.amount) if self.amount else None,
            'currency': self.currency,
            'transaction_date': self.transaction_date.isoformat() if self.transaction_date else None,
            'category': self.category,
            'notes': self.notes,
            'tax_amount': float(self.tax_amount) if self.tax_amount is not None else None,
            'supplier_tax_id': self.supplier_tax_id,
            'invoice_number': self.invoice_number,
            'extraction_confidence': float(self.extraction_confidence) if self.extraction_confidence else None,
            'is_verified': self.is_verified,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
        }
        
        if include_user:
            data['user'] = self.user.to_dict()
        
        return data
    
    def soft_delete(self):
        """Mark receipt as deleted instead of removing from DB"""
        self.is_deleted = True
        self.deleted_at = datetime.utcnow()
    
    def __repr__(self):
        return f'<Receipt {self.vendor_name} - ${self.amount}>'


class Category(db.Model):
    """Category model for expense categorization"""
    
    __tablename__ = 'categories'
    
    # Primary Key
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Category Information
    name = db.Column(db.String(100), nullable=False)
    icon = db.Column(db.String(50), nullable=True)  # Emoji or icon name
    
    # Ownership (NULL = system default, UUID = user custom)
    user_id = db.Column(
        UUID(as_uuid=True), 
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=True,
        index=True
    )
    
    is_default = db.Column(
        db.Boolean, 
        default=False, 
        nullable=False
    )  # System-wide categories
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Unique constraint: One category name per user (or global if default)
    __table_args__ = (
        db.UniqueConstraint('name', 'user_id', name='uq_category_name_user'),
        db.Index('idx_category_user', 'user_id'),
        db.Index('idx_category_default', 'is_default'),
    )
    
    def to_dict(self):
        """Serialize category data"""
        return {
            'id': str(self.id),
            'name': self.name,
            'icon': self.icon,
            'is_default': self.is_default,
        }
    
    def __repr__(self):
        return f'<Category {self.name}>'


class Budget(db.Model):
    """Budget model for user spending limits"""
    
    __tablename__ = 'budgets'
    
    # Primary Key
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Foreign Key to User
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    
    # Budget Information
    category = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)  # Budget limit
    period = db.Column(db.String(20), nullable=False, default='monthly')  # weekly, monthly, quarterly, yearly
    
    # Tracking
    spent = db.Column(db.Numeric(10, 2), default=0.0, nullable=False)  # Amount spent so far
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )
    
    # Indexes
    __table_args__ = (
        db.Index('idx_budget_user', 'user_id'),
        db.Index('idx_budget_category', 'category'),
        db.UniqueConstraint('user_id', 'category', 'period', name='uq_budget_user_category_period'),
        db.CheckConstraint('amount >= 0', name='check_budget_amount_positive'),
        db.CheckConstraint('spent >= 0', name='check_budget_spent_positive'),
    )
    
    def to_dict(self):
        """Serialize budget data"""
        remaining = float(self.amount) - float(self.spent) if self.spent else float(self.amount)
        return {
            'id': str(self.id),
            'category': self.category,
            'amount': float(self.amount),
            'spent': float(self.spent) if self.spent else 0.0,
            'remaining': remaining,
            'period': self.period,
            'percentage_used': round((float(self.spent) / float(self.amount) * 100) if self.amount > 0 else 0, 1),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
        }
    
    def __repr__(self):
        return f'<Budget {self.category} - ${self.amount}>'


class SavingsGoal(db.Model):
    """User savings target — vacation, tax reserve, emergency fund, etc."""

    __tablename__ = 'savings_goals'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    name = db.Column(db.String(120), nullable=False)
    template = db.Column(db.String(40), nullable=False, default='custom')
    target_amount = db.Column(db.Numeric(10, 2), nullable=False)
    saved_amount = db.Column(db.Numeric(10, 2), default=0.0, nullable=False)
    target_date = db.Column(db.Date, nullable=True)
    category = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    __table_args__ = (
        db.Index('idx_savings_goal_user', 'user_id'),
        db.CheckConstraint('target_amount > 0', name='check_goal_target_positive'),
        db.CheckConstraint('saved_amount >= 0', name='check_goal_saved_non_negative'),
    )

    def __repr__(self):
        return f'<SavingsGoal {self.name} - ${self.target_amount}>'


class RiskEvent(db.Model):
    """A transaction submitted for fraud/AML risk scoring"""

    __tablename__ = 'risk_events'

    # Primary Key
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Key to User (the account that submitted this event)
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # Caller-supplied identifier, e.g. "evt_1001" (used for idempotent ingestion)
    external_event_id = db.Column(db.String(255), nullable=True)

    customer_id = db.Column(db.String(255), nullable=True, index=True)
    account_id = db.Column(db.String(255), nullable=True, index=True)

    # Transaction Data
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    currency = db.Column(db.String(3), default='USD', nullable=False)
    merchant_category = db.Column(db.String(100), nullable=True, index=True)
    country = db.Column(db.String(2), nullable=True, index=True)  # ISO 3166-1 alpha-2
    channel = db.Column(db.String(50), nullable=True)  # wire, card, crypto, ach, etc.
    device_id = db.Column(db.String(255), nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)  # IPv4 or IPv6

    originator_name = db.Column(db.String(255), nullable=True)
    beneficiary_name = db.Column(db.String(255), nullable=True)
    narrative = db.Column(db.Text, nullable=True)

    occurred_at = db.Column(db.DateTime, nullable=False, index=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    scores = db.relationship(
        'RiskScore',
        backref='event',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    cases = db.relationship(
        'RiskCase',
        backref='event',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    __table_args__ = (
        db.Index('idx_risk_event_user_occurred', 'user_id', 'occurred_at'),
        db.UniqueConstraint(
            'user_id', 'external_event_id',
            name='uq_risk_event_user_external_id'
        ),
        db.CheckConstraint('amount >= 0', name='check_risk_event_amount_positive'),
    )

    def to_dict(self):
        """Serialize risk event data"""
        return {
            'id': str(self.id),
            'external_event_id': self.external_event_id,
            'customer_id': self.customer_id,
            'account_id': self.account_id,
            'amount': float(self.amount),
            'currency': self.currency,
            'merchant_category': self.merchant_category,
            'country': self.country,
            'channel': self.channel,
            'device_id': self.device_id,
            'ip_address': self.ip_address,
            'originator_name': self.originator_name,
            'beneficiary_name': self.beneficiary_name,
            'narrative': self.narrative,
            'occurred_at': self.occurred_at.isoformat(),
            'created_at': self.created_at.isoformat(),
        }

    def __repr__(self):
        return f'<RiskEvent {self.external_event_id or self.id} - ${self.amount}>'


class RiskScore(db.Model):
    """The fraud/AML score computed for a RiskEvent"""

    __tablename__ = 'risk_scores'

    # Primary Key
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Keys
    event_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('risk_events.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # Scores (0.0000 - 1.0000, kept at 4 decimal places so weighted sums aren't truncated)
    fraud_score = db.Column(db.Numeric(5, 4), nullable=False)
    aml_score = db.Column(db.Numeric(5, 4), nullable=False)
    unified_score = db.Column(db.Numeric(5, 4), nullable=False, index=True)

    decision = db.Column(db.String(20), nullable=False, index=True)  # allow, review, block

    # List of {"code": str, "weight": float, "description": str} signal objects
    signals = db.Column(JSONB, nullable=False, default=list)

    # Rule-set version that produced this score, so historical scores stay
    # interpretable even after the scoring logic changes
    scoring_version = db.Column(db.String(20), nullable=False, default='v1')

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.Index('idx_risk_score_user_decision', 'user_id', 'decision'),
        db.CheckConstraint('fraud_score >= 0 AND fraud_score <= 1', name='check_fraud_score_range'),
        db.CheckConstraint('aml_score >= 0 AND aml_score <= 1', name='check_aml_score_range'),
        db.CheckConstraint('unified_score >= 0 AND unified_score <= 1', name='check_unified_score_range'),
        db.CheckConstraint(
            "decision IN ('allow', 'review', 'block')",
            name='check_decision_valid'
        ),
    )

    def to_dict(self):
        """Serialize risk score data"""
        return {
            'id': str(self.id),
            'event_id': str(self.event_id),
            'fraud_score': float(self.fraud_score),
            'aml_score': float(self.aml_score),
            'unified_score': float(self.unified_score),
            'decision': self.decision,
            'signals': self.signals or [],
            'scoring_version': self.scoring_version,
            'created_at': self.created_at.isoformat(),
        }

    def __repr__(self):
        return f'<RiskScore {self.decision} - {self.unified_score}>'


class RiskCase(db.Model):
    """An investigation case opened for a scored RiskEvent that needs analyst review"""

    __tablename__ = 'risk_cases'

    # Primary Key
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Keys
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    event_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('risk_events.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    score_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('risk_scores.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    customer_id = db.Column(db.String(255), nullable=True, index=True)
    status = db.Column(db.String(20), nullable=False, default='open', index=True)  # open, in_review, closed

    # AI-generated (Claude) summary of the case for the analyst
    ai_summary = db.Column(db.Text, nullable=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )
    closed_at = db.Column(db.DateTime, nullable=True)

    # Relationships
    feedback = db.relationship(
        'RiskCaseFeedback',
        backref='case',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    __table_args__ = (
        db.Index('idx_risk_case_user_status', 'user_id', 'status'),
        db.CheckConstraint(
            "status IN ('open', 'in_review', 'closed')",
            name='check_case_status_valid'
        ),
    )

    def to_dict(self, include_event_score=False):
        """Serialize risk case data"""
        data = {
            'id': str(self.id),
            'event_id': str(self.event_id),
            'score_id': str(self.score_id),
            'customer_id': self.customer_id,
            'status': self.status,
            'ai_summary': self.ai_summary,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'closed_at': self.closed_at.isoformat() if self.closed_at else None,
        }

        if include_event_score:
            data['event'] = self.event.to_dict()
            data['score'] = db.session.get(RiskScore, self.score_id).to_dict()

        return data

    def __repr__(self):
        return f'<RiskCase {self.id} - {self.status}>'


class RiskCaseFeedback(db.Model):
    """An analyst's feedback (true/false positive, escalation) on a RiskCase"""

    __tablename__ = 'risk_case_feedback'

    # Primary Key
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Keys
    case_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('risk_cases.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )  # the analyst (Zeno user) who gave this feedback

    action = db.Column(db.String(20), nullable=False)  # true_positive, false_positive, escalate
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.CheckConstraint(
            "action IN ('true_positive', 'false_positive', 'escalate')",
            name='check_feedback_action_valid'
        ),
    )

    def to_dict(self):
        """Serialize analyst feedback data"""
        return {
            'id': str(self.id),
            'case_id': str(self.case_id),
            'action': self.action,
            'notes': self.notes,
            'created_at': self.created_at.isoformat(),
        }

    def __repr__(self):
        return f'<RiskCaseFeedback {self.action} on case {self.case_id}>'


class BankConnection(db.Model):
    """A linked bank/card account via Plaid (one row per Plaid Item)"""

    __tablename__ = 'bank_connections'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # Which provider served this connection (utils/bank_providers).
    # Stored rather than assumed, so a customer can have a Plaid
    # connection and an uploaded statement side by side.
    provider = db.Column(db.String(20), default='plaid', nullable=False, index=True)
    # The provider's own id for this connection. Was plaid_item_id --
    # a vendor name in the schema, the same coupling image_url had.
    external_item_id = db.Column(db.String(255), unique=True, nullable=False)
    # Plaid access token, Fernet-encrypted at rest (see utils/crypto.py)
    access_token_encrypted = db.Column(db.Text, nullable=False)
    institution_name = db.Column(db.String(255), nullable=True)

    # Cursor for Plaid transactions/sync incremental pagination
    sync_cursor = db.Column(db.Text, nullable=True)
    last_synced_at = db.Column(db.DateTime, nullable=True)

    status = db.Column(db.String(50), default='active', nullable=False)  # 'active' | 'error' | 'disconnected'

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    transactions = db.relationship(
        'BankTransaction',
        backref='connection',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    def to_dict(self):
        return {
            'id': str(self.id),
            'institution_name': self.institution_name,
            'status': self.status,
            'last_synced_at': self.last_synced_at.isoformat() if self.last_synced_at else None,
            'created_at': self.created_at.isoformat(),
        }

    def __repr__(self):
        return f'<BankConnection {self.institution_name} ({self.status})>'


class BankTransaction(db.Model):
    """A bank/card charge pulled from Plaid, matched (or not) to a receipt"""

    __tablename__ = 'bank_transactions'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    connection_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('bank_connections.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    provider = db.Column(db.String(20), default='plaid', nullable=False, index=True)
    external_transaction_id = db.Column(db.String(255), unique=True, nullable=False)
    name = db.Column(db.String(255), nullable=True)            # raw description from the bank
    merchant_name = db.Column(db.String(255), nullable=True)   # Plaid's cleaned merchant name
    amount = db.Column(db.Numeric(10, 2), nullable=False)      # positive = money out (Plaid convention)
    iso_currency = db.Column(db.String(3), default='USD', nullable=True)
    date = db.Column(db.Date, nullable=False, index=True)
    pending = db.Column(db.Boolean, default=False, nullable=False)

    # What kind of money movement this is (utils/income.py). Only income
    # counts toward Schedule C; transfers, refunds and payroll are kept out
    # deliberately, because counting them inflates the tax set-aside.
    flow_type = db.Column(db.String(20), nullable=True, index=True)
    flow_confidence = db.Column(db.Numeric(3, 2), nullable=True)
    flow_reason = db.Column(db.String(255), nullable=True)
    # Either rule or user. A user decision is never reclassified by a sync.
    flow_source = db.Column(db.String(10), nullable=True)

    # Matching state
    match_status = db.Column(
        db.String(20), default='unmatched', nullable=False, index=True
    )  # 'unmatched' | 'matched' | 'dismissed'
    matched_receipt_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('receipts.id', ondelete='SET NULL'),
        nullable=True
    )
    match_confidence = db.Column(db.Numeric(3, 2), nullable=True)

    # Whether a deposit has been tied to an invoice (utils/invoices): null
    # until looked at, 'matched' when a payment row points at it, 'none'
    # when the customer said it is not an invoice payment -- which stops
    # Zeno asking again.
    invoice_match_status = db.Column(db.String(10), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    matched_receipt = db.relationship('Receipt', foreign_keys=[matched_receipt_id])

    def to_dict(self):
        return {
            'id': str(self.id),
            'connection_id': str(self.connection_id),
            'name': self.name,
            'merchant_name': self.merchant_name,
            'amount': float(self.amount) if self.amount is not None else None,
            'iso_currency': self.iso_currency,
            'date': self.date.isoformat() if self.date else None,
            'pending': self.pending,
            'flow_type': self.flow_type,
            'flow_confidence': float(self.flow_confidence) if self.flow_confidence is not None else None,
            'flow_reason': self.flow_reason,
            'flow_source': self.flow_source,
            'match_status': self.match_status,
            'matched_receipt_id': str(self.matched_receipt_id) if self.matched_receipt_id else None,
            'match_confidence': float(self.match_confidence) if self.match_confidence is not None else None,
            'invoice_match_status': self.invoice_match_status,
        }

    def __repr__(self):
        return f'<BankTransaction {self.merchant_name or self.name} {self.amount} ({self.match_status})>'


class BankFetch(db.Model):
    """One paid (or free) fetch from a bank provider, for cost accounting.

    An Account Aggregator bills per data session; Plaid per account. Writing
    every fetch down is what makes cost per customer per month a number in
    the admin view instead of a surprise on an invoice.
    """

    __tablename__ = 'bank_fetches'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    connection_id = db.Column(UUID(as_uuid=True), db.ForeignKey('bank_connections.id', ondelete='SET NULL'), nullable=True)
    provider = db.Column(db.String(20), nullable=False, index=True)
    fetched_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    transactions_added = db.Column(db.Integer, nullable=False, default=0)
    cost = db.Column(db.Numeric(10, 4), nullable=False, default=0)
    currency = db.Column(db.String(3), nullable=False, default='USD')
    forced = db.Column(db.Boolean, nullable=False, default=False)
    outcome = db.Column(db.String(20), nullable=False, default='ok')   # ok | pending | error | consent_expired


class ClosePeriod(db.Model):
    """One month of one business's books, on its way to being closed.

    The atom of Zeno Books. A period is opened, its exceptions are worked
    until nothing blocking remains, a reviewer signs it off, and from then on
    the transactions that were reviewed cannot silently change -- that lock is
    enforced at flush time in utils/close, not by convention.

    Status only moves open -> in_review -> closed, or closed -> open through an
    explicit reopen that requires a reason. Every transition is captured by
    the ledger.
    """

    __tablename__ = 'close_periods'

    STATUS_OPEN = 'open'
    STATUS_IN_REVIEW = 'in_review'
    STATUS_CLOSED = 'closed'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    period_start = db.Column(db.Date, nullable=False)
    period_end = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='open', index=True)

    opened_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)
    closed_by = db.Column(db.String(64), nullable=True)
    reopened_count = db.Column(db.Integer, nullable=False, default=0)

    # The numbers as they stood at sign-off. Frozen, so a report on a closed
    # month always shows what was actually reviewed.
    snapshot = db.Column(JSONB, nullable=True)

    exceptions = db.relationship(
        'CloseException', backref='period', lazy='dynamic',
        cascade='all, delete-orphan',
    )

    __table_args__ = (
        db.UniqueConstraint('user_id', 'period_start', name='uq_close_period_user_month'),
    )

    def to_dict(self):
        return {
            'id': str(self.id),
            'user_id': str(self.user_id),
            'period_start': self.period_start.isoformat(),
            'period_end': self.period_end.isoformat(),
            'status': self.status,
            'opened_at': self.opened_at.isoformat() if self.opened_at else None,
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None,
            'closed_at': self.closed_at.isoformat() if self.closed_at else None,
            'closed_by': self.closed_by,
            'reopened_count': self.reopened_count,
            'snapshot': self.snapshot,
        }


class CloseException(db.Model):
    """One thing standing between a month and a clean close.

    Detected from the data, never typed in by hand. An exception ends in one
    of exactly two ways: the underlying data is fixed and detection stops
    seeing it (resolved, automatically), or a person accepts it as it is and
    says why (waived). There is deliberately no manual "mark resolved" -- that
    button would let a close be signed off over a problem nobody fixed.
    """

    __tablename__ = 'close_exceptions'

    STATUS_OPEN = 'open'
    STATUS_RESOLVED = 'resolved'
    STATUS_WAIVED = 'waived'

    SEVERITY_BLOCKING = 'blocking'
    SEVERITY_WARNING = 'warning'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    close_period_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('close_periods.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )

    kind = db.Column(db.String(40), nullable=False)
    severity = db.Column(db.String(20), nullable=False)
    subject_type = db.Column(db.String(40), nullable=False)
    subject_id = db.Column(UUID(as_uuid=True), nullable=False)

    status = db.Column(db.String(20), nullable=False, default='open', index=True)
    message = db.Column(db.String(255), nullable=False)
    detail = db.Column(JSONB, nullable=True)

    resolution_note = db.Column(db.Text, nullable=True)
    resolved_by = db.Column(db.String(64), nullable=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    detected_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        # What makes re-running detection idempotent: the same problem on the
        # same record is one row, however many times it is detected.
        db.UniqueConstraint(
            'close_period_id', 'kind', 'subject_type', 'subject_id',
            name='uq_close_exception_identity',
        ),
    )

    def to_dict(self):
        return {
            'id': str(self.id),
            'close_period_id': str(self.close_period_id),
            'kind': self.kind,
            'severity': self.severity,
            'subject_type': self.subject_type,
            'subject_id': str(self.subject_id),
            'status': self.status,
            'message': self.message,
            'detail': self.detail or {},
            'resolution_note': self.resolution_note,
            'resolved_by': self.resolved_by,
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'detected_at': self.detected_at.isoformat() if self.detected_at else None,
        }


class BusinessProfile(db.Model):
    """What a business tells us about itself: how it is set up, and what it does.

    Decides whether Zeno Books fits (utils/eligibility). Answered by the
    customer, so it is theirs to change; the data can raise a flag, but only
    these answers gate anything.
    """

    __tablename__ = 'business_profiles'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, unique=True,
    )
    entity_type = db.Column(db.String(30), nullable=False)
    country = db.Column(db.String(2), nullable=False)
    primary_currency = db.Column(db.String(3), nullable=False)
    has_employees = db.Column(db.Boolean, nullable=False)
    holds_inventory = db.Column(db.Boolean, nullable=False)
    multiple_currencies = db.Column(db.Boolean, nullable=False)
    # What the business does -- 'profession' or 'business' -- which decides
    # the presumptive tax scheme in India (utils/tax). Optional elsewhere.
    nature = db.Column(db.String(20), nullable=True)
    # The business's own tax registration: a GSTIN in India, a VAT number in
    # Europe. Present means registered.
    tax_registration = db.Column(db.String(32), nullable=True)
    # What goes at the top of an invoice (utils/invoices), and how the
    # business gets paid. The state decides whether GST on a sale is split
    # CGST/SGST (same state) or charged as IGST (another state).
    business_name = db.Column(db.String(255), nullable=True)
    address = db.Column(db.Text, nullable=True)
    state_code = db.Column(db.String(2), nullable=True)
    upi_id = db.Column(db.String(100), nullable=True)
    answered_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            'entity_type': self.entity_type,
            'country': self.country,
            'primary_currency': self.primary_currency,
            'has_employees': self.has_employees,
            'holds_inventory': self.holds_inventory,
            'multiple_currencies': self.multiple_currencies,
            'nature': self.nature,
            'tax_registration': self.tax_registration,
            'business_name': self.business_name,
            'address': self.address,
            'state_code': self.state_code,
            'upi_id': self.upi_id,
            'updated_at': self.updated_at.isoformat() + 'Z' if self.updated_at else None,
        }


class TdsCredit(db.Model):
    """Tax a client withheld and deposited on the customer's behalf (utils/tds).

    One row per entry on Form 26AS, or one typed in by hand. The fingerprint
    makes importing the same certificate twice a no-op.
    """

    __tablename__ = 'tds_credits'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
    )
    # The tax year the credit belongs to, as the calendar year it starts in.
    tax_year = db.Column(db.Integer, nullable=False)
    source = db.Column(db.String(20), nullable=False)
    fingerprint = db.Column(db.String(64), nullable=True, unique=True)
    deductor_name = db.Column(db.String(255), nullable=False)
    deductor_tan = db.Column(db.String(10), nullable=True)
    section = db.Column(db.String(10), nullable=True)
    transaction_date = db.Column(db.Date, nullable=True)
    amount_paid = db.Column(db.Numeric(12, 2), nullable=True)
    tds_deducted = db.Column(db.Numeric(12, 2), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        db.Index('ix_tds_credits_user_year', 'user_id', 'tax_year'),
    )

    def to_dict(self):
        return {
            'id': str(self.id),
            'tax_year': self.tax_year,
            'source': self.source,
            'deductor_name': self.deductor_name,
            'deductor_tan': self.deductor_tan,
            'section': self.section,
            'transaction_date': self.transaction_date.isoformat() if self.transaction_date else None,
            'amount_paid': float(self.amount_paid) if self.amount_paid is not None else None,
            'tds_deducted': float(self.tds_deducted),
        }


class AccountantShare(db.Model):
    """A private link that lets an accountant see one year of a customer's books.

    The token is shown to the customer once and only its hash is kept, so the
    database alone cannot reconstruct a working link. Every link expires, can
    be turned off, and records each time it is used.
    """

    __tablename__ = 'accountant_shares'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    year = db.Column(db.Integer, nullable=False)
    label = db.Column(db.String(120), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(db.DateTime, nullable=True)
    last_viewed_at = db.Column(db.DateTime, nullable=True)

    views = db.relationship(
        'AccountantShareView', backref='share', lazy='dynamic', cascade='all, delete-orphan',
    )


class AccountantShareView(db.Model):
    """One use of a shared link. The visitor is a keyed hash, never an address."""

    __tablename__ = 'accountant_share_views'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    share_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('accountant_shares.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    action = db.Column(db.String(20), nullable=False)
    visitor = db.Column(db.String(16), nullable=False)
    user_agent = db.Column(db.String(160), nullable=True)
    at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)


class StaffRole(db.Model):
    """Someone who works on customers' books for Zeno.

    Founders review everything (utils/admin_access). Everyone else who
    reviews books holds this role, granted with a reason, and sees only the
    customers assigned to them -- a bookkeeper does not need, and should not
    have, every business's finances.
    """

    __tablename__ = 'staff_roles'

    ROLE_REVIEWER = 'reviewer'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    role = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    granted_by = db.Column(db.String(64), nullable=False)
    granted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    revoked_at = db.Column(db.DateTime, nullable=True)
    revoked_by = db.Column(db.String(64), nullable=True)
    revoke_reason = db.Column(db.Text, nullable=True)

    __table_args__ = (
        # One live grant of a role per person; history is kept as revoked rows.
        db.Index('uq_staff_roles_active', 'user_id', 'role', unique=True,
                 postgresql_where=db.text('revoked_at IS NULL')),
    )


class ReviewerAssignment(db.Model):
    """A reviewer's access to one customer's books, from assignment to end."""

    __tablename__ = 'reviewer_assignments'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reviewer_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    customer_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    assigned_by = db.Column(db.String(64), nullable=False)
    assigned_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    ended_at = db.Column(db.DateTime, nullable=True)
    ended_by = db.Column(db.String(64), nullable=True)
    end_reason = db.Column(db.Text, nullable=True)

    __table_args__ = (
        db.Index('uq_reviewer_assignments_active', 'reviewer_id', 'customer_id', unique=True,
                 postgresql_where=db.text('ended_at IS NULL')),
    )


class ModelCall(db.Model):
    """One call to a language model, and the tokens it used.

    Cost per document is the denominator of the whole plan, so it is measured
    from what each call actually consumed rather than estimated. Tokens are
    stored, not dollars: prices change, and a corrected price in
    utils/model_costs re-prices all of history at once.
    """

    __tablename__ = 'model_calls'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=True, index=True,
    )
    purpose = db.Column(db.String(40), nullable=False, index=True)
    subject_type = db.Column(db.String(40), nullable=True)
    subject_id = db.Column(UUID(as_uuid=True), nullable=True, index=True)
    model = db.Column(db.String(80), nullable=False)
    outcome = db.Column(db.String(20), nullable=False, default='ok')
    input_tokens = db.Column(db.Integer, nullable=False, default=0)
    output_tokens = db.Column(db.Integer, nullable=False, default=0)
    latency_ms = db.Column(db.Integer, nullable=False, default=0)
    error = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)


class EvalCase(db.Model):
    """A receipt a person checked, kept as a labelled example.

    Every correction a customer makes is a labelled example we already paid
    for. This row is that example: what the person said the document says,
    and what the model had said. It points at the receipt rather than copying
    the document, so deleting a receipt or an account removes the example too.
    """

    __tablename__ = 'eval_cases'

    SOURCE_CORRECTED = 'corrected'
    SOURCE_CONFIRMED = 'confirmed'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    receipt_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('receipts.id', ondelete='CASCADE'),
        nullable=False, unique=True,
    )
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    source = db.Column(db.String(20), nullable=False)
    expected = db.Column(JSONB, nullable=False)
    recorded_prediction = db.Column(JSONB, nullable=False)
    corrected_fields = db.Column(JSONB, nullable=False, default=list)
    model = db.Column(db.String(80), nullable=True)
    harvested_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class PlanGrant(db.Model):
    """A plan given without billing, for a fixed time, with a reason.

    Pilot customers get Zeno Books before billing exists, so the first real
    closes are run on the real product. The grant is the record of it: who
    gave it, to whom, until when, why -- and, if it ended early or turned
    into a paying subscription, when and why that happened.
    """

    __tablename__ = 'plan_grants'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    tier = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    granted_by = db.Column(db.String(64), nullable=False)
    granted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    ends_at = db.Column(db.DateTime, nullable=False)

    ended_at = db.Column(db.DateTime, nullable=True)
    ended_by = db.Column(db.String(64), nullable=True)
    end_reason = db.Column(db.Text, nullable=True)
    # Why a Books pilot went ahead for a business that does not fit Zeno Books.
    eligibility_override = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            'id': str(self.id),
            'user_id': str(self.user_id),
            'tier': self.tier,
            'eligibility_override': self.eligibility_override,
            'reason': self.reason,
            'granted_by': self.granted_by,
            'granted_at': self.granted_at.isoformat() + 'Z' if self.granted_at else None,
            'ends_at': self.ends_at.isoformat() + 'Z' if self.ends_at else None,
            'ended_at': self.ended_at.isoformat() + 'Z' if self.ended_at else None,
            'ended_by': self.ended_by,
            'end_reason': self.end_reason,
        }


class CloseRequest(db.Model):
    """What Zeno needs from a customer to close one month, and the chase for it.

    One per month. It lists the receipts and answers only the customer can
    supply, reaches them where they are, follows up on a schedule, and stops
    -- when everything is answered, when the month closes, or when the
    customer asks it to.

    The link is a bearer token: whoever holds it can answer this month's
    questions and nothing else. Only its hash is used to find the request; the
    token itself is kept encrypted so a follow-up can repeat the same link
    rather than invalidating the one in yesterday's email.
    """

    __tablename__ = 'close_requests'

    STATUS_OPEN = 'open'            # items are waiting on the customer
    STATUS_SATISFIED = 'satisfied'  # nothing is waiting on the customer
    STATUS_CLOSED = 'closed'        # the month was signed off
    STATUS_EXPIRED = 'expired'      # the link's lifetime ran out

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    close_period_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('close_periods.id', ondelete='CASCADE'),
        nullable=False, unique=True,
    )

    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    token_encrypted = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='open', index=True)

    sends = db.Column(db.Integer, nullable=False, default=0)
    first_sent_at = db.Column(db.DateTime, nullable=True)
    last_sent_at = db.Column(db.DateTime, nullable=True)
    last_channels = db.Column(JSONB, nullable=True)
    # Why the last attempt reached nobody. Shown to the reviewer, because a
    # chase that silently failed looks exactly like a customer ignoring us.
    last_send_error = db.Column(db.String(255), nullable=True)
    reminders_stopped_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    satisfied_at = db.Column(db.DateTime, nullable=True)

    period = db.relationship('ClosePeriod', backref=db.backref('request', uselist=False))
    items = db.relationship(
        'CloseRequestItem', backref='request', lazy='dynamic',
        cascade='all, delete-orphan',
    )


class CloseRequestItem(db.Model):
    """One thing asked of the customer, tied to the exception it would settle.

    The item never decides whether the exception is fixed -- detection does
    that, from the data. An answer that changes the data (a receipt, a
    category) settles the item when detection agrees. An answer that only
    explains ("parking meter, paid cash") stays on record for the reviewer,
    who decides whether it is enough.
    """

    __tablename__ = 'close_request_items'

    STATUS_OPEN = 'open'          # waiting on the customer
    STATUS_ANSWERED = 'answered'  # the customer replied; the exception is still open
    STATUS_SETTLED = 'settled'    # the exception is no longer open

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('close_requests.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    close_exception_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('close_exceptions.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )

    kind = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='open', index=True)
    # Zeno's suggested answer: {value, confidence, source, reason}. A
    # suggestion the customer confirms, never an answer applied for them.
    proposal = db.Column(JSONB, nullable=True)
    response = db.Column(JSONB, nullable=True)
    responded_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    exception = db.relationship('CloseException')

    __table_args__ = (
        db.UniqueConstraint('request_id', 'close_exception_id', name='uq_close_request_item'),
    )


class AgentRun(db.Model):
    """One run of a close agent: what it looked at, did, and handed on.

    The ledger records each change an agent made. This records the run as a
    whole -- including the runs that changed nothing and the ones that failed
    -- so "why did Zeno not chase this customer?" has an answer.
    """

    __tablename__ = 'agent_runs'

    STATUS_OK = 'ok'
    STATUS_FAILED = 'failed'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=True, index=True,
    )
    close_period_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('close_periods.id', ondelete='CASCADE'),
        nullable=True, index=True,
    )
    agent = db.Column(db.String(30), nullable=False)
    trigger = db.Column(db.String(20), nullable=False, default='schedule')
    status = db.Column(db.String(20), nullable=False, default='ok')
    started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    finished_at = db.Column(db.DateTime, nullable=True)
    summary = db.Column(JSONB, nullable=True)
    error = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            'id': str(self.id),
            'agent': self.agent,
            'trigger': self.trigger,
            'status': self.status,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'finished_at': self.finished_at.isoformat() if self.finished_at else None,
            'summary': self.summary or {},
            'error': self.error,
        }


class LedgerEvent(db.Model):
    """One immutable statement about how a number came to be what it is.

    Append-only, and not by convention: a database trigger rejects UPDATE and
    DELETE on this table (migration a3f7e91c5d84). An audit trail that can be
    quietly rewritten is not an audit trail.

    Written by a SQLAlchemy flush hook in the same transaction as the change
    it describes, so the trail cannot disagree with the data. See
    utils/ledger.
    """

    __tablename__ = 'ledger_events'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=True,
        index=True,
    )

    # Polymorphic rather than a foreign key per table: the subject will grow
    # to include monthly closes and accountant packages, and a column per
    # kind would mean a migration each time.
    subject_type = db.Column(db.String(40), nullable=False)
    subject_id = db.Column(UUID(as_uuid=True), nullable=True)

    action = db.Column(db.String(20), nullable=False)   # created | changed | deleted
    field = db.Column(db.String(60), nullable=True)
    old_value = db.Column(db.Text, nullable=True)
    new_value = db.Column(db.Text, nullable=True)

    # The provenance. "A model said so at 0.93" and "the customer corrected
    # it" are different facts, and the difference decides whether a later
    # model run may overwrite the value.
    actor_kind = db.Column(db.String(20), nullable=False)
    actor_id = db.Column(db.String(64), nullable=True)
    reason = db.Column(db.String(255), nullable=True)
    detail = db.Column(JSONB, nullable=True)

    occurred_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        # The query this table exists to serve: the story of one thing.
        db.Index('idx_ledger_subject', 'subject_type', 'subject_id', 'occurred_at'),
        db.Index('idx_ledger_user_time', 'user_id', 'occurred_at'),
    )

    def to_dict(self):
        return {
            'id': str(self.id),
            'subject_type': self.subject_type,
            'subject_id': str(self.subject_id) if self.subject_id else None,
            'action': self.action,
            'field': self.field,
            'old_value': self.old_value,
            'new_value': self.new_value,
            'actor_kind': self.actor_kind,
            'actor_id': self.actor_id,
            'reason': self.reason,
            'detail': self.detail or {},
            'occurred_at': self.occurred_at.isoformat() if self.occurred_at else None,
        }

    def __repr__(self):
        return f'<LedgerEvent {self.subject_type}.{self.field} by {self.actor_kind}>'


class LoginAttempt(db.Model):
    """A failed sign-in, counted per account and per IP.

    Lives in the database rather than in process memory on purpose: Cloud Run
    runs several instances, and an in-process limiter is bypassed by simply
    being routed to a different one. See utils/login_throttle.
    """

    __tablename__ = 'login_attempts'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # An email address or an IP. Never joined to users -- an attempt against a
    # non-existent account must be counted too, or enumeration is free.
    identifier = db.Column(db.String(255), nullable=False)
    kind = db.Column(db.String(20), nullable=False)  # 'account' | 'ip'
    attempted_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.Index('idx_login_attempt_lookup', 'identifier', 'kind', 'attempted_at'),
    )

    def __repr__(self):
        return f'<LoginAttempt {self.kind}:{self.identifier}>'


class SentReminder(db.Model):
    """One row per reminder actually sent.

    The whole point is the unique constraint on reminder_key. The deadline
    sweep runs daily, so without it a customer would be emailed the same
    reminder every day until the deadline passed -- which reads as broken
    software and teaches people to ignore the next one.
    """

    __tablename__ = 'sent_reminders'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    # e.g. "tax:<user_id>:2026-09-15:14"
    reminder_key = db.Column(db.String(255), unique=True, nullable=False, index=True)
    kind = db.Column(db.String(50), nullable=False, index=True)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f'<SentReminder {self.reminder_key}>'


class EarlyAccessLead(db.Model):
    """Waitlist signups (Area 44 and other products)."""

    __tablename__ = 'early_access_leads'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    name = db.Column(db.String(255), nullable=True)
    company = db.Column(db.String(255), nullable=True)
    source = db.Column(db.String(100), nullable=False, default='unknown')
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f'<EarlyAccessLead {self.email} ({self.source})>'


# Helper function to seed default categories
def seed_default_categories():
    """Create default system categories if they don't exist"""
    default_categories = [
        {'name': 'Office Supplies', 'icon': '📎'},
        {'name': 'Travel', 'icon': '✈️'},
        {'name': 'Meals & Entertainment', 'icon': '🍽'},
        {'name': 'Software & Subscriptions', 'icon': '💻'},
        {'name': 'Marketing', 'icon': '📢'},
        {'name': 'Utilities', 'icon': '⚡'},
        {'name': 'Professional Services', 'icon': '👔'},
        {'name': 'Other', 'icon': '📋'},
    ]
    
    for cat_data in default_categories:
        # Check if category already exists
        existing = Category.query.filter_by(
            name=cat_data['name'], 
            is_default=True
        ).first()
        
        if not existing:
            category = Category(
                name=cat_data['name'],
                icon=cat_data['icon'],
                is_default=True,
                user_id=None  # System category
            )
            db.session.add(category)
    
    try:
        db.session.commit()
        print("✅ Default categories seeded successfully")
    except Exception as e:
        db.session.rollback()
        print(f"❌ Error seeding categories: {e}")


class Customer(db.Model):
    """Someone a business invoices. Theirs to keep tidy; Zeno only reads it.

    The tax id is a GSTIN in India and whatever the client gives elsewhere;
    the state decides which GST applies to a sale (utils/invoices).
    """

    __tablename__ = 'customers'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), nullable=True)
    phone = db.Column(db.String(32), nullable=True)
    tax_id = db.Column(db.String(32), nullable=True)
    country = db.Column(db.String(2), nullable=True)
    state_code = db.Column(db.String(2), nullable=True)
    address = db.Column(db.Text, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    invoices = db.relationship('Invoice', backref='customer', lazy='dynamic')

    def to_dict(self):
        return {
            'id': str(self.id),
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'tax_id': self.tax_id,
            'country': self.country,
            'state_code': self.state_code,
            'address': self.address,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() + 'Z' if self.created_at else None,
        }


class Invoice(db.Model):
    """A bill the business sent, and how much of it has come in (utils/invoices).

    Drafts can change freely. Issuing gives the invoice its number -- one
    consecutive series per tax year, because that is what GST asks for --
    and freezes the lines. Money against it is recorded in InvoicePayment,
    by hand or by matching a bank deposit.
    """

    __tablename__ = 'invoices'

    STATUS_DRAFT = 'draft'
    STATUS_ISSUED = 'issued'
    STATUS_PAID = 'paid'
    STATUS_VOID = 'void'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    customer_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('customers.id', ondelete='RESTRICT'),
        nullable=False, index=True,
    )
    status = db.Column(db.String(10), nullable=False, default=STATUS_DRAFT, index=True)
    # Assigned at issue. Drafts have neither a number nor a place in the series.
    number = db.Column(db.String(40), nullable=True)
    series_year = db.Column(db.Integer, nullable=True)
    sequence = db.Column(db.Integer, nullable=True)
    issue_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    currency = db.Column(db.String(3), nullable=False)
    # India: the state supplied to, and whether that makes it an intra-state
    # (CGST + SGST) or inter-state (IGST) supply. 'none' when GST does not apply.
    place_of_supply = db.Column(db.String(2), nullable=True)
    supply_type = db.Column(db.String(6), nullable=False, default='none')
    subtotal = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    tax_total = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    total = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    amount_paid = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    tds_withheld = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    notes = db.Column(db.Text, nullable=True)
    # The public link's token, hashed (utils/invoices explains the rules).
    token_hash = db.Column(db.String(64), nullable=True, unique=True)
    issued_at = db.Column(db.DateTime, nullable=True)
    paid_at = db.Column(db.DateTime, nullable=True)
    voided_at = db.Column(db.DateTime, nullable=True)
    void_reason = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    lines = db.relationship('InvoiceLine', backref='invoice', cascade='all, delete-orphan',
                            order_by='InvoiceLine.position', lazy='selectin')
    payments = db.relationship('InvoicePayment', backref='invoice', cascade='all, delete-orphan',
                               order_by='InvoicePayment.paid_on', lazy='selectin')

    __table_args__ = (
        db.UniqueConstraint('user_id', 'number', name='uq_invoices_user_number'),
        db.Index('ix_invoices_user_status', 'user_id', 'status'),
        db.Index('ix_invoices_user_series', 'user_id', 'series_year', 'sequence'),
    )

    @property
    def outstanding(self):
        return max(float(self.total) - float(self.amount_paid) - float(self.tds_withheld), 0.0)


class InvoiceLine(db.Model):
    """One line of an invoice, with its tax worked out and kept."""

    __tablename__ = 'invoice_lines'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('invoices.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    position = db.Column(db.Integer, nullable=False, default=0)
    description = db.Column(db.String(500), nullable=False)
    # HSN (goods) or SAC (services) code, which GST invoices carry.
    hsn_sac = db.Column(db.String(8), nullable=True)
    quantity = db.Column(db.Numeric(12, 3), nullable=False, default=1)
    unit_price = db.Column(db.Numeric(14, 2), nullable=False)
    tax_rate = db.Column(db.Numeric(5, 2), nullable=False, default=0)   # percent
    taxable_value = db.Column(db.Numeric(14, 2), nullable=False)
    cgst = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    sgst = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    igst = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    tax_amount = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    total = db.Column(db.Numeric(14, 2), nullable=False)

    def to_dict(self):
        return {
            'id': str(self.id),
            'position': self.position,
            'description': self.description,
            'hsn_sac': self.hsn_sac,
            'quantity': float(self.quantity),
            'unit_price': float(self.unit_price),
            'tax_rate': float(self.tax_rate),
            'taxable_value': float(self.taxable_value),
            'cgst': float(self.cgst),
            'sgst': float(self.sgst),
            'igst': float(self.igst),
            'tax_amount': float(self.tax_amount),
            'total': float(self.total),
        }


class InvoicePayment(db.Model):
    """Money received against an invoice.

    Points at the bank deposit when one was matched, so a deposit can be
    tied to at most one payment. TDS withheld is money the client sent to the
    tax department instead of to the business -- it settles the invoice and
    becomes an expected tax credit (utils/tds).
    """

    __tablename__ = 'invoice_payments'

    SOURCE_MANUAL = 'manual'
    SOURCE_RULE = 'rule'
    SOURCE_CUSTOMER = 'customer'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('invoices.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    user_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    tds_withheld = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    paid_on = db.Column(db.Date, nullable=False)
    source = db.Column(db.String(10), nullable=False)
    confidence = db.Column(db.Numeric(3, 2), nullable=True)
    bank_transaction_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('bank_transactions.id', ondelete='SET NULL'),
        nullable=True, unique=True,
    )
    note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    bank_transaction = db.relationship('BankTransaction', foreign_keys=[bank_transaction_id])

    def to_dict(self):
        return {
            'id': str(self.id),
            'invoice_id': str(self.invoice_id),
            'amount': float(self.amount),
            'tds_withheld': float(self.tds_withheld),
            'paid_on': self.paid_on.isoformat() if self.paid_on else None,
            'source': self.source,
            'confidence': float(self.confidence) if self.confidence is not None else None,
            'bank_transaction_id': str(self.bank_transaction_id) if self.bank_transaction_id else None,
            'note': self.note,
        }


class BusinessMember(db.Model):
    """Someone who works in a business's books besides its owner (utils/team).

    The business is the owner's account; a member is another account acting
    in it under a role. Invited by email; the invite link is a token, hashed
    here, that the invited address must sign in with to accept.
    """

    __tablename__ = 'business_members'

    ROLE_STAFF = 'staff'
    ROLE_ACCOUNTANT = 'accountant'
    STATUS_INVITED = 'invited'
    STATUS_ACTIVE = 'active'
    STATUS_REVOKED = 'revoked'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True,
    )
    member_id = db.Column(
        UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'), nullable=True, index=True,
    )
    email = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(10), nullable=False, default=STATUS_INVITED)
    token_hash = db.Column(db.String(64), nullable=True, unique=True)
    invited_by = db.Column(UUID(as_uuid=True), nullable=True)
    invited_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    accepted_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)

    business = db.relationship('User', foreign_keys=[business_id])
    member = db.relationship('User', foreign_keys=[member_id])

    __table_args__ = (
        db.Index('ix_business_members_business_email', 'business_id', 'email'),
    )

    def to_dict(self):
        return {
            'id': str(self.id),
            'email': self.email,
            'role': self.role,
            'status': self.status,
            'name': self.member.full_name if self.member is not None else None,
            'invited_at': self.invited_at.isoformat() + 'Z' if self.invited_at else None,
            'accepted_at': self.accepted_at.isoformat() + 'Z' if self.accepted_at else None,
            'expires_at': self.expires_at.isoformat() + 'Z' if self.expires_at else None,
        }
