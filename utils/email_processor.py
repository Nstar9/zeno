"""
Email receipt processing utility
Handles incoming emails with receipt attachments and processes them
"""
import os
import uuid
import email
import base64
from datetime import datetime
from io import BytesIO
from flask import current_app
from models import db, Receipt, User
from utils.storage import upload_receipt
from utils.ai_extractor import extract_receipt_data
from utils.plan_limits import TIER_NAMES, TAX, check_fair_use, has_tier


def _extract_addresses(header_value):
    """Parse one or more addresses from an RFC822 header value."""
    if not header_value:
        return []
    addrs = []
    for part in str(header_value).split(','):
        part = part.strip().lower()
        if not part:
            continue
        if '<' in part and '>' in part:
            part = part.split('<', 1)[1].split('>', 1)[0].strip()
        if '@' in part:
            addrs.append(part)
    return addrs


def _user_from_forwarding_local(local_part):
    if not local_part.startswith('user-'):
        return None
    user_id_hash = local_part.replace('user-', '', 1)
    for u in User.query.all():
        if str(u.id).replace('-', '')[:8] == user_id_hash:
            return u
    return None


def generate_email_address(user_id):
    """
    Generate a unique email address for a user to forward receipts to
    Format: user-{user_id_hash}@receipts.zeno.example.com
    """
    # Use first 8 chars of UUID for shorter email
    user_id_str = str(user_id).replace('-', '')[:8]
    domain = os.environ.get('RECEIPT_EMAIL_DOMAIN', 'receipts.zeno.example.com')
    return f"user-{user_id_str}@{domain}"


def parse_email_content(email_data):
    """
    Parse email content and extract attachments
    
    Args:
        email_data: Raw email data (string or bytes)
    
    Returns:
        dict: {
            'from': email address,
            'subject': subject,
            'attachments': [{'filename': str, 'content': bytes, 'content_type': str}]
        }
    """
    try:
        # Parse email
        msg = email.message_from_bytes(email_data) if isinstance(email_data, bytes) else email.message_from_string(email_data)
        
        # Extract basic info
        from_addr = msg.get('From', '')
        subject = msg.get('Subject', '')
        to_addrs = []
        for header in ('To', 'Delivered-To', 'X-Original-To', 'Envelope-To', 'Cc'):
            to_addrs.extend(_extract_addresses(msg.get(header, '')))
        
        # Extract attachments
        attachments = []
        
        for part in msg.walk():
            content_disposition = part.get('Content-Disposition', '')
            
            # Check if this is an attachment
            if 'attachment' in content_disposition or part.get_content_type().startswith('image/'):
                filename = part.get_filename()
                if filename:
                    # Decode attachment content
                    payload = part.get_payload(decode=True)
                    if payload:
                        attachments.append({
                            'filename': filename,
                            'content': payload,
                            'content_type': part.get_content_type()
                        })
        
        return {
            'from': from_addr,
            'to': to_addrs,
            'subject': subject,
            'attachments': attachments
        }
    except Exception as e:
        raise Exception(f"Failed to parse email: {str(e)}")


def find_user_from_email(from_addr, to_addrs=None):
    """
    Find user from forwarding address (To) or sender email (From).
    """
    for addr in to_addrs or []:
        if '@' not in addr:
            continue
        local_part = addr.split('@', 1)[0]
        user = _user_from_forwarding_local(local_part)
        if user:
            return user

    # Normalize sender email
    from_addr = (from_addr or '').lower().strip()
    if '<' in from_addr and '>' in from_addr:
        from_addr = from_addr.split('<', 1)[1].split('>', 1)[0]

    user = User.query.filter_by(email=from_addr).first()
    if user:
        return user

    return _user_from_forwarding_local(from_addr.split('@', 1)[0]) if '@' in from_addr else None


def process_email_receipt(email_data, user_id=None):
    """
    Process an incoming email with receipt attachments
    
    Args:
        email_data: Raw email data
        user_id: Optional user ID (if not provided, will try to find from email)
    
    Returns:
        dict: {
            'processed': int,  # Number of receipts processed
            'receipts': [receipt_dicts],
            'errors': [error_messages]
        }
    """
    results = {
        'processed': 0,
        'receipts': [],
        'errors': []
    }
    
    try:
        # Parse email
        email_info = parse_email_content(email_data)
        
        # Find user if not provided
        if not user_id:
            user = find_user_from_email(email_info['from'], email_info.get('to'))
            if not user:
                results['errors'].append(f"Could not find user for email: {email_info['from']}")
                return results
            user_id = user.id
        else:
            user = User.query.get(uuid.UUID(str(user_id)))
            if not user:
                results['errors'].append(f"User not found: {user_id}")
                return results
        
        if not has_tier(user, TAX):
            results['errors'].append(
                f'Email receipt forwarding is included with {TIER_NAMES[TAX]}. '
                'Upgrade at zeno.example.com/pricing'
            )
            return results

        # Process each attachment
        for attachment in email_info['attachments']:
            try:
                fair_use = check_fair_use(user)
                if fair_use:
                    results['errors'].append(fair_use['message'])
                    break

                # Check if it's an image or PDF
                content_type = attachment['content_type']
                filename = attachment['filename']
                
                if not (content_type.startswith('image/') or content_type == 'application/pdf'):
                    results['errors'].append(f"Skipping {filename}: not an image or PDF")
                    continue
                
                # Create a file-like object for S3 upload
                # The uploader expects a file with filename and content_type attributes
                class FileWrapper:
                    def __init__(self, content, filename, content_type):
                        self.content = BytesIO(content)
                        self.filename = filename
                        self.content_type = content_type
                    
                    def read(self):
                        return self.content.read()
                    
                    def seek(self, pos):
                        return self.content.seek(pos)
                
                file_obj = FileWrapper(attachment['content'], filename, content_type)
                
                # Upload to S3
                image_url = upload_receipt(file_obj, user_id)
                
                # Extract data with AI
                extracted_data = extract_receipt_data(image_url)
                
                # Create receipt record
                receipt = Receipt(
                    user_id=user_id,
                    image_url=image_url,
                    notes=f"Received via email: {email_info['subject']}"
                )
                
                # Populate from AI extraction
                if extracted_data:
                    receipt.vendor_name = extracted_data.get('vendor', 'Email Receipt')
                    receipt.amount = extracted_data.get('amount', 0.0)
                    receipt.currency = extracted_data.get('currency', 'USD')
                    
                    # Parse date
                    date_str = extracted_data.get('date') or datetime.now().strftime('%Y-%m-%d')
                    try:
                        receipt.transaction_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                    except:
                        receipt.transaction_date = datetime.now().date()
                    
                    receipt.category = extracted_data.get('category', 'Other')
                    receipt.extraction_confidence = extracted_data.get('confidence', 0.0)
                    receipt.is_verified = False
                else:
                    # Default values if AI extraction fails
                    receipt.vendor_name = 'Email Receipt'
                    receipt.amount = 0.0
                    receipt.currency = 'USD'
                    receipt.transaction_date = datetime.now().date()
                    receipt.category = 'Other'
                    receipt.extraction_confidence = 0.0
                    receipt.is_verified = False
                
                # Save to database
                db.session.add(receipt)
                db.session.commit()
                
                results['processed'] += 1
                results['receipts'].append(receipt.to_dict())
                
            except Exception as e:
                error_msg = f"Error processing attachment {attachment.get('filename', 'unknown')}: {str(e)}"
                results['errors'].append(error_msg)
                print(f"❌ {error_msg}")
                db.session.rollback()
                continue
        
        return results
        
    except Exception as e:
        results['errors'].append(f"Failed to process email: {str(e)}")
        return results

