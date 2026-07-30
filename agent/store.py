"""Persistent camera store shared by the GUI and the background boot task.

The config lives in a stable per-machine location (``%ProgramData%\\Restreamer`` on
Windows) so that whatever the client sets up in the wizard is exactly what streams
after a reboot. Written in the pipe format the engine already reads.
"""

import os
import sys
import threading
from typing import List, Dict

import conf_loader

_lock = threading.RLock()


def config_dir() -> str:
    if os.name == 'nt':
        base = os.environ.get('PROGRAMDATA', r'C:\ProgramData')
        d = os.path.join(base, 'Restreamer')
    else:
        # Dev on Linux: keep it next to the source unless overridden.
        d = os.environ.get('RESTREAMER_CONFIG_DIR',
                            os.path.join(os.path.dirname(os.path.abspath(__file__)), '.data'))
    os.makedirs(d, exist_ok=True)
    return d


def conf_path() -> str:
    # Honour an explicit --conf via env if the app set one; else the stable location.
    return os.environ.get('RESTREAMER_CONF') or os.path.join(config_dir(), 'cameras.conf')


def load() -> List[Dict[str, str]]:
    with _lock:
        p = conf_path()
        if not os.path.isfile(p):
            return []
        return conf_loader.load_cameras(p)


def save(cams: List[Dict[str, str]]) -> None:
    with _lock:
        p = conf_path()
        tmp = p + '.tmp'
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            f.write('# NAME | INPUT_RTSP | OUTPUT_PATH | TOKEN\n')
            for c in cams:
                token = c.get('token', '') or ''
                f.write(f"{c['name']}|{c['input']}|{c['output']}|{token}\n")
        os.replace(tmp, p)


def add(cam: Dict[str, str]) -> List[Dict[str, str]]:
    """Add or replace a camera by name; returns the full list."""
    with _lock:
        cams = load()
        cams = [c for c in cams if c['name'] != cam['name']]
        cams.append(cam)
        save(cams)
        return cams


def import_text(text: str) -> Dict[str, object]:
    """Merge many rows from an uploaded CSV/conf; returns {added, skipped, cameras}."""
    with _lock:
        existing = {c['name']: c for c in load()}
        incoming = conf_loader.parse_text(text)
        added = 0
        for c in incoming:
            existing[c['name']] = c
            added += 1
        cams = list(existing.values())
        save(cams)
        return {'added': added, 'total': len(cams), 'cameras': cams}


def remove(name: str) -> List[Dict[str, str]]:
    with _lock:
        cams = [c for c in load() if c['name'] != name]
        save(cams)
        return cams
