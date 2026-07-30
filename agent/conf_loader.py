"""Load the camera list from ``cameras.conf``.

Accepts either the pipe format you already maintain::

    # NAME | INPUT_RTSP | OUTPUT_PATH
    cam150|rtsp://admin:YourPass%40123@11.11.76.150:554/profile1|pushedstream_150

or a comma/CSV variant (``name, rtsp, pushed_stream``) used by the bulk-import in the
wizard. ``#`` disables a line. Whitespace/CRLF (Windows-edited files) is stripped.
"""

import os
import sys
from typing import List, Dict, Optional


def _clean(s: str) -> str:
    return s.replace('\r', '').replace('\n', '').strip()


def parse_line(line: str) -> Optional[Dict[str, str]]:
    """Parse one config/CSV row -> {name, input, output}, or None if blank/comment/invalid.

    Splits on ``|`` when present (RTSP URLs never contain ``|``), otherwise on ``,``.
    RTSP query strings use ``&`` not ``,``, so comma-splitting is safe for our inputs.
    """
    line = _clean(line)
    if not line or line.startswith('#'):
        return None
    delim = '|' if '|' in line else ','
    parts = [p.strip() for p in line.split(delim)]
    if len(parts) < 3:
        return None
    name, inp, out = parts[0], parts[1], parts[2]
    if not name or not inp or not out:
        return None
    # Optional 4th field = per-path publish token (issued by the server /get_url).
    token = parts[3] if len(parts) >= 4 else ''
    return {'name': name, 'input': inp, 'output': out, 'token': token}


def parse_text(text: str) -> List[Dict[str, str]]:
    """Parse many rows (used by bulk import). Skips a header row like ``name,rtsp,...``."""
    cams: List[Dict[str, str]] = []
    for raw in text.splitlines():
        cam = parse_line(raw)
        if not cam:
            continue
        # Drop an obvious header row.
        if cam['input'].lower() in ('rtsp', 'rtsp_url', 'url') and '://' not in cam['input']:
            continue
        cams.append(cam)
    return cams


def load_cameras(path: str) -> List[Dict[str, str]]:
    # utf-8-sig transparently drops a BOM if a Windows editor added one.
    with open(path, 'r', encoding='utf-8-sig') as f:
        return parse_text(f.read())


def find_conf(explicit: Optional[str] = None) -> Optional[str]:
    """Locate cameras.conf: explicit path, then beside the exe, then C:\\restreamer."""
    if explicit:
        return explicit if os.path.isfile(explicit) else None

    search = [
        os.path.join(os.path.dirname(os.path.abspath(sys.executable)), 'cameras.conf'),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cameras.conf'),
        os.path.join(os.getcwd(), 'cameras.conf'),
    ]
    if os.name == 'nt':
        search.append(r'C:\restreamer\cameras.conf')

    for p in search:
        if os.path.isfile(p):
            return p
    return None
