"""Poll the MediaMTX HTTP API for live path state, drive the dashboard, and fire
offline/recovery alerts on transitions. Runs as a background asyncio task."""

import os
import time
import asyncio
import logging
from typing import Dict, Any

import httpx

import registry
import notify

logger = logging.getLogger('control.poller')

MEDIAMTX_API = os.environ.get('MEDIAMTX_API', 'http://mediamtx:9997').rstrip('/')
POLL_SECS = float(os.environ.get('POLL_SECS', '4'))
OFFLINE_GRACE = float(os.environ.get('OFFLINE_GRACE', '10'))  # seconds before alerting offline

# In-memory live view keyed by path: {ready, bytes, bytes_prev, ts_prev, bitrate, readers, source}
_live: Dict[str, Dict[str, Any]] = {}
# Alert state per path: last notified status ('online'|'offline')
_alerted: Dict[str, str] = {}


def live_snapshot() -> Dict[str, Dict[str, Any]]:
    return _live


async def _fetch_paths(client: httpx.AsyncClient) -> Dict[str, Any]:
    try:
        r = await client.get(f'{MEDIAMTX_API}/v3/paths/list', timeout=5)
        r.raise_for_status()
        data = r.json()
        return {p['name']: p for p in data.get('items', [])}
    except Exception as e:
        logger.debug('paths/list failed: %s', e)
        return {}


def _bitrate(path: str, total_bytes: int, now: float) -> float:
    prev = _live.get(path, {})
    pb, pt = prev.get('bytes'), prev.get('ts')
    if pb is not None and pt is not None and now > pt and total_bytes >= pb:
        return (total_bytes - pb) * 8 / (now - pt)  # bits/sec
    return prev.get('bitrate', 0.0)


async def poll_loop():
    logger.info('poller started -> %s every %.0fs', MEDIAMTX_API, POLL_SECS)
    async with httpx.AsyncClient() as client:
        while True:
            now = time.time()
            items = await _fetch_paths(client)

            for path in registry.list_all():
                name = path['path']
                item = items.get(name)
                ready = bool(item and item.get('ready'))
                total = 0
                readers = 0
                source = None
                if item:
                    total = int(item.get('bytesReceived') or 0)
                    readers = len(item.get('readers') or [])
                    src = item.get('source') or {}
                    source = src.get('type')

                br = _bitrate(name, total, now) if ready else 0.0
                _live[name] = {
                    'ready': ready, 'bytes': total, 'ts': now,
                    'bitrate': br, 'readers': readers, 'source': source,
                }

                # State + alert transitions (with an offline grace period).
                if ready:
                    registry.mark_active(name)
                    if _alerted.get(name) != 'online':
                        if _alerted.get(name) == 'offline':
                            notify.send('online', name, path.get('camera_id') or '')
                        _alerted[name] = 'online'
                else:
                    was = _alerted.get(name)
                    # Only alert offline for cameras that were seen online before.
                    last_seen = path.get('last_seen')
                    if was == 'online' and last_seen and (now - last_seen) >= OFFLINE_GRACE:
                        registry.mark_state(name, 'offline')
                        notify.send('offline', name, path.get('camera_id') or '')
                        _alerted[name] = 'offline'

            await asyncio.sleep(POLL_SECS)
