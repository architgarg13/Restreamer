"""FastAPI app: manages camera streams, serves the wizard + dashboard, and exposes
the wizard's back-end endpoints (permissions, server check, discovery, preview, add)."""

import re
import time
import logging
import threading
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

import store
import installer
import servercheck
import discovery
import preview
from stream import Stream, LIVE, STALLED
from dashboard import DASHBOARD_HTML
from wizard import WIZARD_HTML

logger = logging.getLogger('restreamer.server')


def _out_path(pushed_stream: str) -> str:
    """Turn a pushed_stream value into a MediaMTX path segment.

    A bare number -> ``pushedstream_<n>``; anything else is sanitized and used as-is.
    """
    s = str(pushed_stream).strip()
    if re.fullmatch(r'\d+', s):
        return f'pushedstream_{s}'
    s = re.sub(r'[^A-Za-z0-9_./-]', '', s)
    return s or 'pushedstream'


class Manager:
    """Runtime-mutable set of camera streams, persisted via the store."""

    def __init__(self, mediamtx: str):
        self.mediamtx = mediamtx.rstrip('/')
        self.streams: Dict[str, Stream] = {}
        self._lock = threading.RLock()
        for c in store.load():
            self.streams[c['name']] = Stream(
                c['name'], c['input'], self._publish_url(c['output'], c.get('token', '')))

    def _publish_url(self, output_path: str, token: str = '') -> str:
        """Build the RTSP publish URL, injecting the per-path token as credentials
        (rtsp://publish:<token>@host:port/path) when a token is present."""
        base = self.mediamtx
        if token:
            base = base.replace('rtsp://', f'rtsp://publish:{token}@', 1)
        return f"{base}/{output_path}"

    def start_all(self):
        with self._lock:
            for s in self.streams.values():
                s.start()

    def stop_all(self):
        with self._lock:
            for s in self.streams.values():
                s.stop()

    def add(self, name: str, input_url: str, output_path: str, token: str = '') -> Dict[str, Any]:
        with self._lock:
            old = self.streams.pop(name, None)
            if old:
                old.stop()
            s = Stream(name, input_url, self._publish_url(output_path, token))
            self.streams[name] = s
            store.add({'name': name, 'input': input_url, 'output': output_path, 'token': token})
            s.start()
            return s.status()

    def remove(self, name: str) -> bool:
        with self._lock:
            s = self.streams.pop(name, None)
            if not s:
                return False
            s.stop()
            store.remove(name)
            return True

    def import_cameras(self, text: str) -> Dict[str, Any]:
        import conf_loader
        incoming = conf_loader.parse_text(text)
        with self._lock:
            existing = {c['name']: c for c in store.load()}
            added = 0
            for c in incoming:
                norm = {'name': c['name'], 'input': c['input'],
                        'output': _out_path(c['output']), 'token': c.get('token', '')}
                existing[norm['name']] = norm
                added += 1
            cams = list(existing.values())
            store.save(cams)
            for c in cams:
                if c['name'] in self.streams:
                    continue
                s = Stream(c['name'], c['input'], self._publish_url(c['output'], c.get('token', '')))
                self.streams[c['name']] = s
                s.start()
        return {'added': added, 'total': len(cams)}

    def status(self) -> Dict[str, Any]:
        with self._lock:
            streams = [s.status() for s in self.streams.values()]
        live = sum(1 for s in streams if s['state'] == LIVE)
        stalled = sum(1 for s in streams if s['state'] == STALLED)
        return {
            'mediamtx': self.mediamtx,
            'total': len(streams),
            'live': live,
            'stalled': stalled,
            'down': len(streams) - live - stalled,
            'streams': streams,
            'timestamp': time.time(),
        }


# ---- request models --------------------------------------------------------
class ScanReq(BaseModel):
    cidr: Optional[str] = None


class TestReq(BaseModel):
    ip: Optional[str] = None
    user: str = 'admin'
    password: str = ''
    rtsp: Optional[str] = None


class AddReq(BaseModel):
    name: str
    rtsp: str
    pushed_stream: str
    token: str = ''


class AllocReq(BaseModel):
    name: Optional[str] = None


class ImportReq(BaseModel):
    text: str


def _control_api(manager: 'Manager') -> str:
    """Base URL of the server control API. Defaults to the MediaMTX host over HTTP
    (same open port, demuxed by HAProxy)."""
    import os
    return (os.environ.get('RESTREAMER_CONTROL_API')
            or manager.mediamtx.replace('rtsp://', 'http://', 1))


def create_app(manager: Manager) -> FastAPI:
    app = FastAPI(title='RTSP Restreamer', docs_url=None, redoc_url=None)
    app.state.manager = manager

    # ---- pages ----
    @app.get('/', response_class=HTMLResponse)
    def index():
        return HTMLResponse(WIZARD_HTML)

    @app.get('/dashboard', response_class=HTMLResponse)
    def dashboard():
        return HTMLResponse(DASHBOARD_HTML)

    # ---- status / control (existing) ----
    @app.get('/api/health')
    def health():
        return {'ok': True, 'app': 'restreamer'}

    @app.get('/api/status')
    def status():
        return JSONResponse(manager.status())

    @app.get('/api/config')
    def config():
        return {'mediamtx': manager.mediamtx, 'count': len(manager.streams)}

    @app.post('/api/streams/{name}/{action}')
    def control(name: str, action: str):
        s = manager.streams.get(name)
        if not s:
            raise HTTPException(404, 'unknown camera')
        if action == 'start':
            s.start()
        elif action == 'stop':
            s.stop()
        elif action == 'restart':
            s.restart()
        elif action == 'remove':
            manager.remove(name)
        else:
            raise HTTPException(400, 'action must be start|stop|restart|remove')
        return {'ok': True, 'name': name, 'action': action}

    # ---- wizard: permissions ----
    @app.get('/api/permissions')
    def permissions():
        return installer.permissions_status()

    @app.post('/api/permissions/fix')
    def permissions_fix():
        return installer.fix_permissions()

    # ---- wizard: server reachability ----
    @app.get('/api/server/check')
    def server_check():
        return servercheck.check(manager.mediamtx)

    # ---- wizard: discovery + camera test/preview/add ----
    @app.post('/api/discovery/scan')
    def scan(req: ScanReq):
        return discovery.scan_subnet(req.cidr)

    @app.post('/api/camera/test')
    def camera_test(req: TestReq):
        if req.rtsp:
            return discovery.test_url(req.rtsp)
        if req.ip:
            return discovery.resolve_rtsp(req.ip, req.user, req.password)
        raise HTTPException(400, 'provide either rtsp or ip')

    @app.get('/api/camera/preview')
    def camera_preview(rtsp: str):
        img = preview.snapshot(rtsp)
        if not img:
            raise HTTPException(504, 'could not capture a frame')
        return Response(content=img, media_type='image/jpeg')

    @app.post('/api/camera/allocate')
    def camera_allocate(req: AllocReq):
        """Ask the server control API for a fresh, never-used path + publish token."""
        import json as _json
        import urllib.request as _u
        base = _control_api(manager).rstrip('/')
        body = _json.dumps({'camera_id': req.name or None}).encode()
        try:
            r = _u.Request(f'{base}/get_url', data=body,
                           headers={'Content-Type': 'application/json'}, method='POST')
            with _u.urlopen(r, timeout=10) as resp:
                data = _json.loads(resp.read().decode())
            return {'ok': True, 'path': data['path'], 'token': data['token'],
                    'control_api': base}
        except Exception as e:
            raise HTTPException(502, f'could not reach control API at {base}: {e}')

    @app.post('/api/camera/add')
    def camera_add(req: AddReq):
        name = re.sub(r'[^A-Za-z0-9_-]', '', req.name.strip()) or 'cam'
        return manager.add(name, req.rtsp.strip(), _out_path(req.pushed_stream), req.token)

    @app.post('/api/cameras/import')
    def cameras_import(req: ImportReq):
        return manager.import_cameras(req.text)

    return app
