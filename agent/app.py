"""GUI shell: a thin pywebview window onto a detached headless streaming worker.

The window never hosts the engine itself. On launch it ensures a background worker
(``restreamer.exe --background``) is serving on 127.0.0.1:PORT — spawning a detached
one if none is running — then opens a native window pointing at it. Because the worker
is a separate detached process (and is also what the boot Scheduled Task runs), closing
the window never stops streaming: the data keeps flowing in the background.
"""

import os
import sys
import time
import logging
import subprocess
import urllib.request

logger = logging.getLogger('restreamer.app')

HOST = '127.0.0.1'
PORT = int(os.environ.get('RESTREAMER_PORT', '8080'))
URL = f'http://{HOST}:{PORT}/'


def _health(timeout=1.0) -> bool:
    try:
        with urllib.request.urlopen(f'http://{HOST}:{PORT}/api/health', timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def _worker_cmd():
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--background']
    return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'main.py'), '--background']


def ensure_worker() -> bool:
    """Return True once a background worker is serving; spawn a detached one if needed."""
    if _health():
        logger.info('background worker already running on %s', URL)
        return True

    kwargs = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    if os.name == 'nt':
        # DETACHED_PROCESS | CREATE_NO_WINDOW — survives the GUI, no console window.
        kwargs['creationflags'] = 0x00000008 | 0x08000000
    else:
        kwargs['start_new_session'] = True

    logger.info('starting background worker: %s', _worker_cmd())
    subprocess.Popen(_worker_cmd(), **kwargs)

    for _ in range(60):  # up to ~15s for cold start
        if _health():
            return True
        time.sleep(0.25)
    logger.error('background worker did not come up on %s', URL)
    return False


def run_gui():
    ensure_worker()
    try:
        import webview
    except ImportError:
        # Dev fallback if pywebview isn't installed: use the default browser.
        logger.warning('pywebview not available — opening in browser')
        import webbrowser
        webbrowser.open(URL)
        # Keep the process alive so a dev run stays open.
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return
        return

    webview.create_window('Restreamer', URL, width=940, height=700, min_size=(720, 560))
    webview.start()   # blocks until window closed; the worker keeps running
