"""
Email sending utility
Handles sending emails for notifications, alerts, etc.
"""
import os
from flask import current_app, url_for
from datetime import datetime, timedelta


def send_email(to_email, subject, html_body, text_body=None):
    """
    Send an email using the configured email service
    
    Args:
        to_email: Recipient email address
        subject: Email subject
        html_body: HTML email body
        text_body: Plain text email body (optional)
    
    Returns:
        bool: True if sent successfully, False otherwise
    """
    try:
        # Try to use Resend (modern, simple)
        api_key = os.environ.get('RESEND_API_KEY')
        if api_key:
            return send_via_resend(to_email, subject, html_body, text_body)
        
        # Fallback to SendGrid
        sendgrid_key = os.environ.get('SENDGRID_API_KEY')
        if sendgrid_key:
            return send_via_sendgrid(to_email, subject, html_body, text_body)
        
        # Fallback to AWS SES
        aws_region = os.environ.get('AWS_REGION')
        if aws_region:
            return send_via_ses(to_email, subject, html_body, text_body)
        
        # No email service configured - log and return False
        print(f"⚠️ No email service configured. Would send to {to_email}: {subject}")
        return False
        
    except Exception as e:
        print(f"❌ Error sending email: {str(e)}")
        return False


def send_via_resend(to_email, subject, html_body, text_body):
    """Send email via Resend API"""
    import requests
    
    api_key = os.environ.get('RESEND_API_KEY')
    from_email = os.environ.get('RESEND_FROM_EMAIL', 'noreply@zeno.example.com')
    
    url = 'https://api.resend.com/emails'
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    payload = {
        'from': from_email,
        'to': [to_email],
        'subject': subject,
        'html': html_body
    }
    
    if text_body:
        payload['text'] = text_body
    
    response = requests.post(url, json=payload, headers=headers)
    response.raise_for_status()
    
    return True


def send_via_sendgrid(to_email, subject, html_body, text_body):
    """Send email via SendGrid API"""
    from sendgrid import SendGridAPIClient
    from sendgrid.helpers.mail import Mail
    
    api_key = os.environ.get('SENDGRID_API_KEY')
    from_email = os.environ.get('SENDGRID_FROM_EMAIL', 'noreply@zeno.example.com')
    
    message = Mail(
        from_email=from_email,
        to_emails=to_email,
        subject=subject,
        html_content=html_body
    )
    
    if text_body:
        message.plain_text_content = text_body
    
    sg = SendGridAPIClient(api_key)
    response = sg.send(message)
    
    return response.status_code == 202


def send_via_ses(to_email, subject, html_body, text_body):
    """Send email via AWS SES"""
    import boto3
    
    ses_client = boto3.client(
        'ses',
        region_name=os.environ.get('AWS_REGION', 'us-east-1'),
        aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY')
    )
    
    from_email = os.environ.get('SES_FROM_EMAIL', 'noreply@zeno.example.com')
    
    message = {
        'Subject': {'Data': subject},
        'Body': {
            'Html': {'Data': html_body}
        }
    }
    
    if text_body:
        message['Body']['Text'] = {'Data': text_body}
    
    response = ses_client.send_email(
        Source=from_email,
        Destination={'ToAddresses': [to_email]},
        Message=message
    )
    
    return response['ResponseMetadata']['HTTPStatusCode'] == 200


def send_budget_alert(user, budget, percentage_used):
    """
    Send budget alert email to user
    
    Args:
        user: User object
        budget: Budget object
        percentage_used: Percentage of budget used (0-100)
    """
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
    
    # Determine alert level
    if percentage_used >= 100:
        alert_level = 'exceeded'
        alert_message = f"You've exceeded your {budget.category} budget!"
        alert_color = '#ef4444'  # Red
    elif percentage_used >= 90:
        alert_level = 'critical'
        alert_message = f"You're at {percentage_used:.0f}% of your {budget.category} budget"
        alert_color = '#f59e0b'  # Orange
    elif percentage_used >= 80:
        alert_level = 'warning'
        alert_message = f"You're at {percentage_used:.0f}% of your {budget.category} budget"
        alert_color = '#fbbf24'  # Yellow
    else:
        return  # Don't send alerts below 80%
    
    subject = f"Budget Alert: {budget.category} - {alert_message}"
    
    html_body = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: linear-gradient(135deg, #17B5BD 0%, #0d9488 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
            .alert-box {{ background: {alert_color}; color: white; padding: 20px; border-radius: 8px; margin: 20px 0; text-align: center; }}
            .button {{ display: inline-block; background: #17B5BD; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; margin: 20px 0; }}
            .stats {{ background: white; padding: 20px; border-radius: 8px; margin: 20px 0; }}
            .stat-row {{ display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #e5e7eb; }}
            .stat-row:last-child {{ border-bottom: none; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>💰 Budget Alert</h1>
            </div>
            <div class="content">
                <div class="alert-box">
                    <h2 style="margin: 0;">{alert_message}</h2>
                </div>
                
                <div class="stats">
                    <div class="stat-row">
                        <strong>Category:</strong>
                        <span>{budget.category}</span>
                    </div>
                    <div class="stat-row">
                        <strong>Budget:</strong>
                        <span>${float(budget.amount):,.2f}</span>
                    </div>
                    <div class="stat-row">
                        <strong>Spent:</strong>
                        <span>${float(budget.spent):,.2f}</span>
                    </div>
                    <div class="stat-row">
                        <strong>Remaining:</strong>
                        <span>${float(budget.amount) - float(budget.spent):,.2f}</span>
                    </div>
                    <div class="stat-row">
                        <strong>Percentage Used:</strong>
                        <span>{percentage_used:.1f}%</span>
                    </div>
                </div>
                
                <p style="text-align: center;">
                    <a href="{frontend_url}/budget" class="button">View Budget Details</a>
                </p>
                
                <p style="color: #6b7280; font-size: 14px; text-align: center; margin-top: 30px;">
                    You're receiving this because you have budget alerts enabled.<br>
                    <a href="{frontend_url}/settings" style="color: #17B5BD;">Manage notification preferences</a>
                </p>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_body = f"""
Budget Alert: {budget.category}

{alert_message}

Category: {budget.category}
Budget: ${float(budget.amount):,.2f}
Spent: ${float(budget.spent):,.2f}
Remaining: ${float(budget.amount) - float(budget.spent):,.2f}
Percentage Used: {percentage_used:.1f}%

View your budget: {frontend_url}/budget
Manage notifications: {frontend_url}/settings
    """
    
    return send_email(user.email, subject, html_body, text_body)


def send_weekly_summary(user, stats):
    """
    Send weekly spending summary email
    
    Args:
        user: User object
        stats: dict with spending stats
        {
            'total_spent': float,
            'receipt_count': int,
            'top_category': str,
            'top_category_amount': float,
            'budget_status': str,  # 'on_track', 'over_budget', 'under_budget'
        }
    """
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
    
    subject = "Your Weekly Spending Summary"
    
    # Determine status emoji and color
    if stats.get('budget_status') == 'over_budget':
        status_emoji = '⚠️'
        status_color = '#ef4444'
        status_text = 'Over Budget'
    elif stats.get('budget_status') == 'under_budget':
        status_emoji = '✅'
        status_color = '#10b981'
        status_text = 'Under Budget'
    else:
        status_emoji = '📊'
        status_color = '#17B5BD'
        status_text = 'On Track'
    
    html_body = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: linear-gradient(135deg, #17B5BD 0%, #0d9488 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
            .stat-card {{ background: white; padding: 20px; border-radius: 8px; margin: 15px 0; text-align: center; }}
            .stat-value {{ font-size: 32px; font-weight: bold; color: #17B5BD; margin: 10px 0; }}
            .stat-label {{ color: #6b7280; font-size: 14px; }}
            .status-badge {{ display: inline-block; background: {status_color}; color: white; padding: 8px 16px; border-radius: 20px; margin: 10px 0; }}
            .button {{ display: inline-block; background: #17B5BD; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; margin: 20px 0; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>📊 Weekly Summary</h1>
                <p>Here's your spending overview for this week</p>
            </div>
            <div class="content">
                <div class="stat-card">
                    <div class="stat-value">${stats.get('total_spent', 0):,.2f}</div>
                    <div class="stat-label">Total Spent This Week</div>
                </div>
                
                <div class="stat-card">
                    <div class="stat-value">{stats.get('receipt_count', 0)}</div>
                    <div class="stat-label">Receipts Tracked</div>
                </div>
                
                {f'''
                <div class="stat-card">
                    <div class="stat-label">Top Category</div>
                    <div style="font-size: 24px; font-weight: bold; margin: 10px 0;">{stats.get('top_category', 'N/A')}</div>
                    <div class="stat-label">${stats.get('top_category_amount', 0):,.2f}</div>
                </div>
                ''' if stats.get('top_category') else ''}
                
                <div style="text-align: center; margin: 20px 0;">
                    <div class="status-badge">
                        {status_emoji} {status_text}
                    </div>
                </div>
                
                <p style="text-align: center;">
                    <a href="{frontend_url}/dashboard" class="button">View Full Dashboard</a>
                </p>
                
                <p style="color: #6b7280; font-size: 14px; text-align: center; margin-top: 30px;">
                    Keep tracking your expenses to get better insights!<br>
                    <a href="{frontend_url}/settings" style="color: #17B5BD;">Manage email preferences</a>
                </p>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_body = f"""
Weekly Spending Summary

Total Spent: ${stats.get('total_spent', 0):,.2f}
Receipts Tracked: {stats.get('receipt_count', 0)}
Top Category: {stats.get('top_category', 'N/A')} (${stats.get('top_category_amount', 0):,.2f})
Status: {status_text}

View your dashboard: {frontend_url}/dashboard
Manage preferences: {frontend_url}/settings
    """
    
    return send_email(user.email, subject, html_body, text_body)

