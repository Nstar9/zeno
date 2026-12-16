"""Who may work on a customer's books.

Three kinds of person touch a customer's month:

  the customer   their own books, and never their own sign-off;
  a founder      every customer (utils/admin_access);
  a reviewer     only the customers assigned to them.

The reviewer rules are about least access. A bookkeeper closing twelve
businesses' months has no reason to be able to open the other ten thousand,
and "they could, but wouldn't" is not a control a customer handing over their
finances should have to accept.

Two rules hold for everyone, founders included:

**Nobody reviews their own books.** The value of a reviewed close is that
someone else looked. A founder running their own business through Zeno is a
customer for that month, not its reviewer.

**Every grant, assignment and removal is on the record** with who did it and
why, so "who could see this customer's books in March?" has an answer.
"""

from datetime import datetime

from utils.admin_access import is_admin

MIN_REASON = 10


class StaffError(Exception):
    """A staff change that is not allowed. Message is safe to show the founder."""


def _reason(raw, what):
    reason = ' '.join(str(raw or '').split())
    if len(reason) < MIN_REASON:
        raise StaffError(f'Say why {what} -- at least a short sentence.')
    return reason


# --------------------------------------------------------------------------
# Questions
# --------------------------------------------------------------------------

def active_reviewer_role(user):
    from models import StaffRole

    if user is None:
        return None
    return StaffRole.query.filter_by(
        user_id=user.id, role=StaffRole.ROLE_REVIEWER, revoked_at=None,
    ).first()


def is_reviewer(user):
    """Founders and granted reviewers: anyone who may use the review desk at all."""
    return bool(user) and (is_admin(user) or active_reviewer_role(user) is not None)


def assigned_customer_ids(user):
    from models import ReviewerAssignment

    if user is None:
        return set()
    return {
        a.customer_id for a in ReviewerAssignment.query.filter_by(
            reviewer_id=user.id, ended_at=None,
        ).all()
    }


def can_review(user, customer_id):
    """May this person act as reviewer on this customer's books?"""
    if user is None or customer_id is None or user.id == customer_id:
        return False
    if is_admin(user):
        return True
    if active_reviewer_role(user) is None:
        return False
    return customer_id in assigned_customer_ids(user)


def reviewable_customer_ids(user):
    """None means every customer (a founder); otherwise the set this person may review."""
    if is_admin(user):
        return None
    if active_reviewer_role(user) is None:
        return set()
    return assigned_customer_ids(user)


# --------------------------------------------------------------------------
# Changes
# --------------------------------------------------------------------------

def grant_reviewer(user, reason, granted_by, now=None):
    from models import db, StaffRole

    reason = _reason(reason, 'this person is becoming a reviewer')
    if is_admin(user):
        raise StaffError('Founders already review every customer.')
    if active_reviewer_role(user) is not None:
        raise StaffError('This person is already a reviewer.')

    role = StaffRole(user_id=user.id, role=StaffRole.ROLE_REVIEWER, reason=reason,
                     granted_by=str(granted_by), granted_at=now or datetime.utcnow())
    db.session.add(role)
    db.session.commit()
    return role


def revoke_reviewer(user, reason, revoked_by, now=None):
    """Remove the role and every assignment with it, in one change."""
    from models import db, ReviewerAssignment

    now = now or datetime.utcnow()
    reason = _reason(reason, 'this reviewer is being removed')
    role = active_reviewer_role(user)
    if role is None:
        raise StaffError('This person is not a reviewer.')

    role.revoked_at = now
    role.revoked_by = str(revoked_by)
    role.revoke_reason = reason
    for assignment in ReviewerAssignment.query.filter_by(reviewer_id=user.id, ended_at=None).all():
        assignment.ended_at = now
        assignment.ended_by = str(revoked_by)
        assignment.end_reason = f'Reviewer role removed: {reason}'
    db.session.commit()
    return role


def assign_customer(reviewer, customer, assigned_by, now=None):
    from models import db, ReviewerAssignment
    from utils.plan_limits import BOOKS, has_tier

    if active_reviewer_role(reviewer) is None:
        raise StaffError('Make this person a reviewer first.')
    if reviewer.id == customer.id:
        raise StaffError('Nobody reviews their own books.')
    if not has_tier(customer, BOOKS):
        raise StaffError('Only Zeno Books customers have months to review.')
    if customer.id in assigned_customer_ids(reviewer):
        raise StaffError('This customer is already assigned to this reviewer.')

    assignment = ReviewerAssignment(reviewer_id=reviewer.id, customer_id=customer.id,
                                    assigned_by=str(assigned_by), assigned_at=now or datetime.utcnow())
    db.session.add(assignment)
    db.session.commit()
    return assignment


def unassign_customer(reviewer, customer, reason, ended_by, now=None):
    from models import db, ReviewerAssignment

    reason = _reason(reason, 'this assignment is ending')
    assignment = ReviewerAssignment.query.filter_by(
        reviewer_id=reviewer.id, customer_id=customer.id, ended_at=None,
    ).first()
    if assignment is None:
        raise StaffError('This customer is not assigned to this reviewer.')

    assignment.ended_at = now or datetime.utcnow()
    assignment.ended_by = str(ended_by)
    assignment.end_reason = reason
    db.session.commit()
    return assignment


def staff_directory():
    """Every live reviewer and the customers assigned to them, for the founder."""
    from models import ReviewerAssignment, StaffRole, User

    roles = StaffRole.query.filter_by(role=StaffRole.ROLE_REVIEWER, revoked_at=None).all()
    people = {u.id: u for u in User.query.filter(User.id.in_([r.user_id for r in roles])).all()} if roles else {}
    assignments = ReviewerAssignment.query.filter(
        ReviewerAssignment.reviewer_id.in_([r.user_id for r in roles]),
        ReviewerAssignment.ended_at.is_(None),
    ).all() if roles else []
    customers = {
        u.id: u for u in User.query.filter(User.id.in_({a.customer_id for a in assignments})).all()
    } if assignments else {}

    directory = []
    for role in roles:
        person = people.get(role.user_id)
        directory.append({
            'user_id': str(role.user_id),
            'email': getattr(person, 'email', None),
            'full_name': getattr(person, 'full_name', None),
            'granted_at': role.granted_at.isoformat() + 'Z',
            'reason': role.reason,
            'customers': [
                {'user_id': str(a.customer_id), 'email': getattr(customers.get(a.customer_id), 'email', None),
                 'assigned_at': a.assigned_at.isoformat() + 'Z'}
                for a in assignments if a.reviewer_id == role.user_id
            ],
        })
    return directory
