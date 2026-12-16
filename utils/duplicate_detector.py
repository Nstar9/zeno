"""
Duplicate receipt detection utility
Detects potential duplicate receipts based on vendor, amount, and date
"""
from datetime import datetime, timedelta
from decimal import Decimal
from models import db, Receipt


def calculate_duplicate_confidence(receipt1, receipt2):
    """
    Calculate confidence score that two receipts are duplicates
    Returns a score from 0.0 to 1.0
    
    Factors:
    - Vendor name match (exact or fuzzy)
    - Amount match (exact or within small tolerance)
    - Date proximity (within 7 days)
    """
    score = 0.0
    
    # Vendor name match (40% weight)
    vendor1 = (receipt1.vendor_name or '').lower().strip()
    vendor2 = (receipt2.vendor_name or '').lower().strip()
    
    if vendor1 and vendor2:
        if vendor1 == vendor2:
            score += 0.4  # Exact match
        elif vendor1 in vendor2 or vendor2 in vendor1:
            score += 0.3  # Partial match
        else:
            # Simple fuzzy match (check if significant words match)
            words1 = set(vendor1.split())
            words2 = set(vendor2.split())
            if len(words1) > 0 and len(words2) > 0:
                common_words = words1.intersection(words2)
                if len(common_words) >= 2:  # At least 2 common words
                    score += 0.25
    
    # Amount match (40% weight)
    amount1 = float(receipt1.amount) if receipt1.amount else 0.0
    amount2 = float(receipt2.amount) if receipt2.amount else 0.0
    
    if amount1 > 0 and amount2 > 0:
        if abs(amount1 - amount2) < 0.01:  # Exact match (within 1 cent)
            score += 0.4
        elif abs(amount1 - amount2) < 1.0:  # Within $1
            score += 0.3
        elif abs(amount1 - amount2) / max(amount1, amount2) < 0.05:  # Within 5%
            score += 0.2
    
    # Date proximity (20% weight)
    if receipt1.transaction_date and receipt2.transaction_date:
        date_diff = abs((receipt1.transaction_date - receipt2.transaction_date).days)
        if date_diff == 0:
            score += 0.2  # Same day
        elif date_diff <= 1:
            score += 0.15  # Within 1 day
        elif date_diff <= 3:
            score += 0.1  # Within 3 days
        elif date_diff <= 7:
            score += 0.05  # Within 7 days
    
    return min(score, 1.0)  # Cap at 1.0


def find_potential_duplicates(receipt, user_id, days_window=7, min_confidence=0.6):
    """
    Find potential duplicate receipts for a given receipt
    
    Args:
        receipt: Receipt object to check for duplicates
        user_id: User UUID
        days_window: Number of days to look back/forward (default: 7)
        min_confidence: Minimum confidence score to consider (default: 0.6)
    
    Returns:
        list: List of dicts with duplicate receipt info and confidence scores
        [
            {
                'receipt': Receipt object,
                'confidence': 0.85,
                'reasons': ['Exact vendor match', 'Same amount', 'Same date']
            }
        ]
    """
    if not receipt.transaction_date:
        return []
    
    # Calculate date range
    start_date = receipt.transaction_date - timedelta(days=days_window)
    end_date = receipt.transaction_date + timedelta(days=days_window)
    
    # Find receipts in date range for same user
    candidates = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.id != receipt.id,  # Exclude self
        Receipt.is_deleted == False,
        Receipt.transaction_date >= start_date,
        Receipt.transaction_date <= end_date
    ).all()
    
    duplicates = []
    
    for candidate in candidates:
        confidence = calculate_duplicate_confidence(receipt, candidate)
        
        if confidence >= min_confidence:
            # Generate reasons for why it's a duplicate
            reasons = []
            
            vendor1 = (receipt.vendor_name or '').lower().strip()
            vendor2 = (candidate.vendor_name or '').lower().strip()
            if vendor1 == vendor2:
                reasons.append('Exact vendor match')
            elif vendor1 and vendor2 and (vendor1 in vendor2 or vendor2 in vendor1):
                reasons.append('Similar vendor name')
            
            amount1 = float(receipt.amount) if receipt.amount else 0.0
            amount2 = float(candidate.amount) if candidate.amount else 0.0
            if amount1 > 0 and amount2 > 0:
                if abs(amount1 - amount2) < 0.01:
                    reasons.append('Exact amount match')
                elif abs(amount1 - amount2) < 1.0:
                    reasons.append('Similar amount')
            
            if receipt.transaction_date == candidate.transaction_date:
                reasons.append('Same date')
            elif abs((receipt.transaction_date - candidate.transaction_date).days) <= 1:
                reasons.append('Same day')
            
            duplicates.append({
                'receipt': candidate,
                'confidence': round(confidence, 2),
                'reasons': reasons
            })
    
    # Sort by confidence (highest first)
    duplicates.sort(key=lambda x: x['confidence'], reverse=True)
    
    return duplicates


def check_for_duplicates_on_upload(receipt, user_id):
    """
    Check for duplicates when a new receipt is uploaded
    Returns duplicate info if found, None otherwise
    """
    duplicates = find_potential_duplicates(receipt, user_id)
    
    if duplicates:
        return duplicates[0]  # Return highest confidence duplicate
    return None

