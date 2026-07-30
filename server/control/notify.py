"""Alert channels for offline/recovery events. Always logs; optionally posts to a
generic webhook and/or Telegram, chosen by environment variables."""

import os
import logging

import httpx

logger = logging.getLogger('control.notify')

ALERT_WEBHOOK = os.environ.get('ALERT_WEBHOOK', '').strip()
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID', '').strip()


def send(event: str, path: str, camera_id: str = '', extra: dict | None = None):
    """event: 'offline' | 'online'. Fan out to all configured channels."""
    who = camera_id or path
    if event == 'offline':
        text = f'⚠ {who} ({path}) went OFFLINE'
    elif event == 'online':
        text = f'✓ {who} ({path}) is ONLINE'
    else:
        text = f'{event}: {who} ({path})'

    logger.warning('ALERT %s', text)

    if ALERT_WEBHOOK:
        try:
            httpx.post(ALERT_WEBHOOK, json={
                'event': event, 'path': path, 'camera_id': camera_id,
                'text': text, **(extra or {}),
            }, timeout=6)
        except Exception as e:
            logger.error('webhook alert failed: %s', e)

    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        try:
            httpx.post(
                f'https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage',
                json={'chat_id': TELEGRAM_CHAT_ID, 'text': text}, timeout=6)
        except Exception as e:
            logger.error('telegram alert failed: %s', e)
