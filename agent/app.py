"""GUI shell: a thin pywebview window onto a detached headless streaming worker.

The window never hosts the engine itself. On launch it ensures a background worker
(``restreamer.exe --background``) is serving on a free loopback port, discovers that
port from the shared portfile, and opens a native window pointing at it. Because the
worker is a separate detached process (and is also what the boot Scheduled Task runs),
closing the window never stops streaming.
"""

import os
import sys
import time
import logging
import subprocess

import portfile

logger = logging.getLogger('restreamer.app')

HOST = '127.0.0.1'


def _worker_cmd():
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--background']
    return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'main.py'), '--background']


def _spawn_worker():
    kwargs = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    if os.name == 'nt':
        # DETACHED_PROCESS | CREATE_NO_WINDOW — survives the GUI, no console window.
        kwargs['creationflags'] = 0x00000008 | 0x08000000
    else:
        kwargs['start_new_session'] = True
    logger.info('starting background worker: %s', _worker_cmd())
    subprocess.Popen(_worker_cmd(), **kwargs)


def resolve_port():
    """Return the port of a healthy worker, spawning one if needed. None on failure."""
    port = portfile.read()
    if portfile.health_ok(port):
        logger.info('attaching to existing worker on port %s', port)
        return port

    _spawn_worker()
    for _ in range(80):  # ~20s for a cold start
        port = portfile.read()
        if portfile.health_ok(port):
            logger.info('worker came up on port %s', port)
            return port
        time.sleep(0.25)
    logger.error('background worker did not come up')
    return None


_ERROR_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<style>body{font-family:system-ui;background:#0b0f17;color:#e6edf6;padding:40px;line-height:1.5}
h2{color:#ef4444}code{background:#131a26;padding:2px 6px;border-radius:5px}</style></head>
<body><h2>Couldn't start the background service</h2>
<p>The Restreamer background service did not start. Please try reopening the app.</p>
<p>If it keeps happening, check the log at:<br>
<code>%PROGRAMDATA%\\Restreamer\\restreamer.log</code></p></body></html>"""


def run_gui():
    port = resolve_port()
    try:
        import webview
    except ImportError:
        # Dev fallback if pywebview isn't installed: use the default browser.
        logger.warning('pywebview not available — opening in browser')
        if port:
            import webbrowser
            webbrowser.open(f'http://{HOST}:{port}/')
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return
        return

    if port:
        # Open maximized so the camera grid gets the whole screen; width/height are the
        # size the window restores to. `maximized` is unknown to older pywebview builds.
        opts = dict(width=1280, height=820, min_size=(900, 620))
        try:
            webview.create_window('Restreamer', f'http://{HOST}:{port}/',
                                  maximized=True, **opts)
        except TypeError:
            logger.warning('pywebview does not support maximized= — opening windowed')
            webview.create_window('Restreamer', f'http://{HOST}:{port}/', **opts)
    else:
        webview.create_window('Restreamer', html=_ERROR_PAGE, width=640, height=360)
    webview.start()   # blocks until window closed; the worker keeps running
