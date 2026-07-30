"""Loopback port handshake between the GUI window and the background worker.

The worker binds a free port on 127.0.0.1 and writes it here; the GUI reads it to
find the worker (instead of guessing a fixed port that might collide with other
software, e.g. a CCTV VMS on 8080). health_ok() confirms the marker so we never
attach to a foreign server that happens to sit on the same port.
"""

import os
import json
import socket
import urllib.request

import store

PREFERRED = (8787, 8788, 8910, 47600)


def path() -> str:
    return os.path.join(store.config_dir(), 'port.txt')


def write(port: int) -> None:
    tmp = path() + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(str(port))
    os.replace(tmp, path())


def read():
    try:
        with open(path(), 'r', encoding='utf-8') as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _can_bind(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(('127.0.0.1', port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def free_port() -> int:
    """A free loopback port: try a few uncommon ones, else an OS-assigned ephemeral."""
    for p in PREFERRED:
        if _can_bind(p):
            return p
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def health_ok(port, timeout: float = 1.0) -> bool:
    """True only if OUR worker answers on this port (marker check)."""
    if not port:
        return False
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=timeout) as r:
            if r.status != 200:
                return False
            data = json.loads(r.read().decode() or '{}')
            return data.get('app') == 'restreamer'
    except Exception:
        return False
