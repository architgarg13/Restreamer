"""Control service: allocates stream paths (/get_url), authorizes publishes (/auth,
MediaMTX hook), and serves a live health dashboard. Binding = per-path token."""

import os
import time
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

import registry
import mtx_client
from dashboard import DASHBOARD_HTML

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s  %(levelname)-7s %(name)s  %(message)s',
)
logger = logging.getLogger('control')

PUBLIC_HOST = os.environ.get('PUBLIC_HOST', '103.150.187.51')
PUBLIC_PORT = int(os.environ.get('PUBLIC_PORT', '8554'))


@asynccontextmanager
async def lifespan(app: FastAPI):
    registry.init()
    logger.info('control service up — public %s:%d', PUBLIC_HOST, PUBLIC_PORT)
    task = asyncio.create_task(mtx_client.poll_loop())
    yield
    task.cancel()


app = FastAPI(title='Restreamer Control', docs_url=None, redoc_url=None, lifespan=lifespan)


class AllocReq(BaseModel):
    camera_id: Optional[str] = None


@app.post('/get_url')
def get_url(req: AllocReq | None = None):
    camera_id = req.camera_id if req else None
    rec = registry.allocate(camera_id)
    path, token = rec['path'], rec['token']
    logger.info('ALLOCATED %s for camera_id=%s', path, camera_id or '-')
    return {
        'path': path,
        'token': token,
        'rtsp_publish_url': f'rtsp://publish:{token}@{PUBLIC_HOST}:{PUBLIC_PORT}/{path}',
        'rtsp_view_url': f'rtsp://{PUBLIC_HOST}:{PUBLIC_PORT}/{path}',
    }


@app.post('/auth')
async def auth(request: Request):
    """MediaMTX HTTP auth hook. 2xx = allow, 401 = deny."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    action = body.get('action', '')
    path = body.get('path', '')
    password = body.get('password', '') or body.get('token', '')
    ip = body.get('ip', '')

    # Open reads for now; internal actions are excluded in mediamtx.yml but allow anyway.
    if action in ('read', 'playback', 'api', 'metrics', 'pprof'):
        return Response(status_code=200)

    if action == 'publish':
        rec = registry.get(path)
        if not rec:
            logger.warning('DENY publish %s ip=%s reason=unknown-path', path, ip)
            return Response(status_code=401)
        if password != rec['token']:
            logger.warning('DENY publish %s ip=%s reason=token-mismatch', path, ip)
            return Response(status_code=401)
        registry.mark_active(path, ip)
        logger.info('ALLOW publish %s ip=%s camera_id=%s', path, ip, rec.get('camera_id') or '-')
        return Response(status_code=200)

    logger.warning('DENY action=%s path=%s ip=%s', action, path, ip)
    return Response(status_code=401)


@app.get('/', response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(DASHBOARD_HTML)


@app.get('/api/streams')
def api_streams():
    live = mtx_client.live_snapshot()
    now = time.time()
    rows = []
    for rec in registry.list_all():
        p = rec['path']
        lv = live.get(p, {})
        ready = lv.get('ready', False)
        if ready:
            state = 'live'
        elif rec['state'] == 'reserved' and not rec.get('last_seen'):
            state = 'reserved'
        else:
            state = 'offline'
        last_seen = rec.get('last_seen')
        rows.append({
            'path': p,
            'camera_id': rec.get('camera_id') or '',
            'state': state,
            'bitrate_bps': round(lv.get('bitrate', 0.0), 0),
            'readers': lv.get('readers', 0),
            'source': lv.get('source'),
            'last_seen_ago': round(now - last_seen, 0) if last_seen else None,
            'created_ago': round(now - rec['created_at'], 0),
        })
    live_n = sum(1 for r in rows if r['state'] == 'live')
    return JSONResponse({
        'total': len(rows), 'live': live_n,
        'offline': sum(1 for r in rows if r['state'] == 'offline'),
        'reserved': sum(1 for r in rows if r['state'] == 'reserved'),
        'streams': rows, 'timestamp': now,
    })


@app.delete('/api/streams/{path}')
def api_delete(path: str):
    ok = registry.remove(path)
    logger.info('RELEASED %s (%s)', path, 'ok' if ok else 'not-found')
    return {'ok': ok, 'path': path}


@app.get('/health')
def health():
    return {'ok': True}
