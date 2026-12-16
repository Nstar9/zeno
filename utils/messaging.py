"""How Zeno reaches a customer outside the product.

The close agents need to ask people for things, and the channel that gets an
answer differs by market: email works in the US, WhatsApp is how business
actually happens in India. So there is one interface and one message, and each
channel renders it the way that channel requires.

Same shape as utils/storage.py and utils/tasks.py: real backends, plus a
memory backend so tests exercise the whole path without a provider.

    email      Resend / SendGrid / SES, through utils/email_sender.
    whatsapp   Meta's WhatsApp Cloud API.
    memory     Records messages. Tests.

Two rules every channel follows:

**Only reach people who can be reached.** A channel reports whether it can
deliver to *this* customer before anything is recorded as sent. WhatsApp in
particular requires the customer's explicit opt-in, and messaging someone who
has not given it gets the business number blocked -- so no opt-in, no message.

**Fail loudly.** A send that did not happen raises ChannelError. The caller
records it where a reviewer will see it; a chase that silently reached nobody
looks exactly like a customer who is ignoring us.
"""

import os
import re
from dataclasses import dataclass, field

from flask import current_app

#: International format, e.g. +919812345678. WhatsApp addresses people by
#: this and nothing else.
E164 = re.compile(r'^\+[1-9]\d{7,14}$')

GRAPH_API_VERSION = 'v21.0'
SEND_TIMEOUT_SECONDS = 10


class ChannelError(Exception):
    """A message could not be delivered. Message is safe to show a reviewer."""


@dataclass
class Message:
    subject: str
    html: str
    text: str
    #: WhatsApp will only deliver a business-initiated message as a template
    #: approved in advance by Meta, so the words live in the template and we
    #: supply only the values: [first name, count, month].
    template_params: list = field(default_factory=list)
    #: The per-customer end of the template's link button. Meta fixes the
    #: start of the URL when the template is approved.
    link_suffix: str = ''


def normalize_phone(raw):
    """A phone number in E.164, or None if it is not one.

    Spaces, dashes, dots and brackets are dropped because that is how people
    type numbers. A missing country code is refused rather than guessed: a
    guessed country sends someone's financial reminders to a stranger.
    """
    if not raw:
        return None
    cleaned = re.sub(r'[\s\-().]', '', str(raw))
    if cleaned.startswith('00'):
        cleaned = '+' + cleaned[2:]
    return cleaned if E164.match(cleaned) else None


def mask_phone(number):
    """+919812345678 -> +91 ••••• 5678. For logs and reviewer screens."""
    if not number or len(number) < 8:
        return None
    return f'{number[:3]} ••••• {number[-4:]}'


# --------------------------------------------------------------------------
# Channels
# --------------------------------------------------------------------------

class EmailChannel:
    name = 'email'

    def configured(self):
        # Mirrors utils/email_sender.send_email, which tries these in order.
        return any(os.environ.get(key) for key in (
            'RESEND_API_KEY', 'SENDGRID_API_KEY', 'AWS_REGION',
        ))

    def available(self, user):
        return self.configured() and bool(getattr(user, 'email', None))

    def describe(self, user):
        return user.email

    def send(self, user, message):
        # Looked up at call time so tests can replace the sender.
        from utils import email_sender

        delivered = email_sender.send_email(
            to_email=user.email,
            subject=message.subject,
            html_body=message.html,
            text_body=message.text,
        )
        if not delivered:
            raise ChannelError('The email provider did not accept the message.')


class WhatsAppChannel:
    name = 'whatsapp'

    @staticmethod
    def _setting(key, default=None):
        return os.environ.get(key) or default

    def configured(self):
        return all(self._setting(key) for key in (
            'WHATSAPP_ACCESS_TOKEN', 'WHATSAPP_PHONE_NUMBER_ID', 'WHATSAPP_CLOSE_TEMPLATE',
        ))

    def available(self, user):
        return (
            self.configured()
            and normalize_phone(getattr(user, 'whatsapp_number', None)) is not None
            and getattr(user, 'whatsapp_opt_in_at', None) is not None
        )

    def describe(self, user):
        return mask_phone(getattr(user, 'whatsapp_number', None))

    def send(self, user, message):
        import requests

        number = normalize_phone(user.whatsapp_number)
        if number is None or user.whatsapp_opt_in_at is None:
            raise ChannelError('This customer has not opted in to WhatsApp.')

        components = [{
            'type': 'body',
            'parameters': [{'type': 'text', 'text': str(p)} for p in message.template_params],
        }]
        if message.link_suffix:
            components.append({
                'type': 'button', 'sub_type': 'url', 'index': '0',
                'parameters': [{'type': 'text', 'text': message.link_suffix}],
            })

        url = (f'https://graph.facebook.com/{GRAPH_API_VERSION}/'
               f'{self._setting("WHATSAPP_PHONE_NUMBER_ID")}/messages')
        try:
            response = requests.post(
                url,
                json={
                    'messaging_product': 'whatsapp',
                    'to': number.lstrip('+'),
                    'type': 'template',
                    'template': {
                        'name': self._setting('WHATSAPP_CLOSE_TEMPLATE'),
                        'language': {'code': self._setting('WHATSAPP_TEMPLATE_LANGUAGE', 'en')},
                        'components': components,
                    },
                },
                headers={'Authorization': f'Bearer {self._setting("WHATSAPP_ACCESS_TOKEN")}'},
                timeout=SEND_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            raise ChannelError(f'WhatsApp could not be reached: {type(exc).__name__}') from exc

        if response.status_code >= 300:
            # The response body can echo the recipient's number. The status is
            # enough to act on; the body is not worth leaking into a log.
            raise ChannelError(f'WhatsApp refused the message (HTTP {response.status_code}).')


class MemoryChannel:
    """Delivers to a list. Tests."""

    def __init__(self, name='memory', reachable=True, fail=False):
        self.name = name
        self.reachable = reachable
        self.fail = fail
        self.sent = []

    def configured(self):
        return True

    def available(self, user):
        return self.reachable

    def describe(self, user):
        return getattr(user, 'email', None)

    def send(self, user, message):
        if self.fail:
            raise ChannelError('Memory channel set to fail.')
        self.sent.append({'user_id': user.id, 'message': message})


def get_channels():
    """Every channel, in the order they are tried. Tests may override."""
    app = current_app._get_current_object()
    override = getattr(app, '_zeno_channels', None)
    if override is not None:
        return override
    return [EmailChannel(), WhatsAppChannel()]
