"""
AI-generated analyst summaries for risk cases, using the same Claude
integration pattern as utils/ai_extractor.py.
"""
import anthropic
from flask import current_app

SUMMARY_MODEL = 'claude-sonnet-4-6'
SUMMARY_MAX_TOKENS = 400


def generate_case_summary(event, score):
    """
    Generate a concise analyst-facing summary of a risk case.

    Args:
        event: a RiskEvent instance
        score: the RiskScore instance for that event

    Returns:
        str: a short natural-language summary an analyst can read at a glance.

    Raises:
        Exception: if CLAUDE_API_KEY is not configured or the API call fails.
        Callers (routes/risk.py) are expected to catch and return a proper
        error response rather than silently swallowing failures here.
    """
    api_key = current_app.config.get('CLAUDE_API_KEY')
    if not api_key:
        raise Exception('CLAUDE_API_KEY not configured')

    client = anthropic.Anthropic(api_key=api_key)

    signal_lines = '\n'.join(
        f"- {s['code']} (weight {s['weight']}): {s['description']}"
        for s in (score.signals or [])
    ) or '- none'

    prompt = f"""You are assisting a fraud/AML analyst. Summarize this flagged transaction \
in 2-4 plain sentences: what it is, why it was flagged, and what the analyst should check first. \
Do not restate every number, focus on what matters for a fast investigation decision.

Transaction:
- Amount: {event.amount} {event.currency}
- Country: {event.country or 'unknown'}
- Merchant category: {event.merchant_category or 'unknown'}
- Channel: {event.channel or 'unknown'}
- Customer ID: {event.customer_id or 'unknown'}
- Originator: {event.originator_name or 'unknown'}
- Beneficiary: {event.beneficiary_name or 'unknown'}
- Narrative: {event.narrative or '(none provided)'}

Risk assessment:
- Fraud score: {score.fraud_score}
- AML score: {score.aml_score}
- Unified score: {score.unified_score}
- Decision: {score.decision}
- Signals triggered:
{signal_lines}

Write the summary as plain text, no markdown, no headers."""

    message = client.messages.create(
        model=SUMMARY_MODEL,
        max_tokens=SUMMARY_MAX_TOKENS,
        messages=[{'role': 'user', 'content': prompt}],
    )

    return message.content[0].text.strip()
