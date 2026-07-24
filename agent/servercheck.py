"""Check reachability of the cloud MediaMTX and produce human 'possible issues'.

'Connected' for now == the MediaMTX host:port accepts a TCP connection. A real control
API can slot in later behind the same endpoint shape.
"""

import socket
from urllib.parse import urlparse
from typing import Dict, List


def _tcp_ok(host: str, port: int, timeout: float = 4.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def check(mediamtx_url: str) -> Dict[str, object]:
    u = urlparse(mediamtx_url)
    host = u.hostname or ''
    port = u.port or 8554

    issues: List[str] = []

    # 1) Is there any internet at all?
    internet = _tcp_ok('8.8.8.8', 53, 3.0)

    # 2) Does the MediaMTX hostname resolve?
    resolved = None
    try:
        resolved = socket.gethostbyname(host) if host else None
        dns_ok = resolved is not None
    except OSError:
        dns_ok = False

    # 3) Is the MediaMTX RTSP port reachable?
    server_ok = _tcp_ok(host, port, 4.0) if host else False

    if not internet:
        issues.append('No internet connection on this machine (check the network cable / Wi-Fi).')
    if host and not dns_ok:
        issues.append(f'Cannot resolve the server address "{host}" (DNS problem).')
    if not server_ok:
        if internet:
            issues.append(
                f'The cloud server {host}:{port} is not reachable — it may be down, or a '
                f'firewall/router is blocking outbound port {port}.')
        else:
            issues.append(f'Server {host}:{port} unreachable (no internet).')

    return {
        'ok': server_ok,
        'host': host,
        'port': port,
        'internet': internet,
        'dns_ok': dns_ok,
        'resolved': resolved,
        'server_reachable': server_ok,
        'possible_issues': issues,
    }
