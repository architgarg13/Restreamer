"""Find cameras on the local network + guess a working RTSP URL.

Two parts:
  * scan_subnet()   — detect the box's own /24 and TCP-probe port 554 (threaded).
  * resolve_rtsp()  — given ip+user+pass, try common vendor RTSP paths until one plays
                      (reuses stream.probe). Falls back to a raw RTSP URL the user pastes.
Always cheap and cancellable; the wizard also offers pure manual entry.
"""

import socket
import ipaddress
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Optional
from urllib.parse import quote

from stream import probe

RTSP_PORT = 554

# Common RTSP paths across the usual CCTV vendors, tried in order.
COMMON_PATHS = [
    'profile1',                       # many ONVIF/Chinese cams (your current fleet)
    'Streaming/Channels/101',         # Hikvision
    'cam/realmonitor?channel=1&subtype=0',  # Dahua
    'live',
    'h264',
    'live/ch0',
    'stream1',
    '11',
    'video1',
    '',                               # some cameras stream at the root
]


def _local_ipv4() -> Optional[str]:
    """Best-effort local IPv4 (the address used to reach the internet)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def _port_open(ip: str, port: int, timeout: float = 0.6) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((ip, port)) == 0


def scan_subnet(cidr: Optional[str] = None, timeout: float = 0.6) -> Dict[str, object]:
    """Scan the local /24 (or a given CIDR) for hosts with RTSP port 554 open."""
    if not cidr:
        ip = _local_ipv4()
        if not ip:
            return {'subnet': None, 'found': [], 'error': 'could not determine local IP'}
        cidr = f'{ip}/24'

    net = ipaddress.ip_network(cidr, strict=False)
    hosts = [str(h) for h in net.hosts()]
    found: List[str] = []
    lock = threading.Lock()

    def check(host):
        if _port_open(host, RTSP_PORT, timeout):
            with lock:
                found.append(host)

    with ThreadPoolExecutor(max_workers=64) as ex:
        list(ex.map(check, hosts))

    found.sort(key=lambda a: tuple(int(x) for x in a.split('.')))
    return {'subnet': str(net), 'found': found}


def build_rtsp(ip: str, user: str, password: str, path: str, port: int = RTSP_PORT) -> str:
    cred = ''
    if user:
        cred = f'{quote(user, safe="")}:{quote(password, safe="")}@'
    p = path.lstrip('/')
    return f'rtsp://{cred}{ip}:{port}/{p}'


def resolve_rtsp(ip: str, user: str = 'admin', password: str = '',
                 port: int = RTSP_PORT, timeout: float = 5.0) -> Dict[str, object]:
    """Try common paths until one plays. Returns {ok, rtsp, info} or {ok:False, tried}."""
    tried = []
    for path in COMMON_PATHS:
        url = build_rtsp(ip, user, password, path, port)
        r = probe(url, timeout=timeout)
        tried.append({'path': path or '/', 'ok': r['ok']})
        if r['ok']:
            return {'ok': True, 'rtsp': url, 'info': r.get('info', '')}
    return {'ok': False, 'tried': tried,
            'error': 'no common RTSP path worked — paste the camera RTSP URL manually'}


def test_url(rtsp_url: str, timeout: float = 6.0) -> Dict[str, object]:
    """Test a raw RTSP URL the user pasted (manual fallback)."""
    r = probe(rtsp_url, timeout=timeout)
    if r['ok']:
        return {'ok': True, 'rtsp': rtsp_url, 'info': r.get('info', '')}
    return {'ok': False, 'error': r.get('error', 'could not open stream')}
