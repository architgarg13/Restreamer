"""Check reachability of the cloud MediaMTX and produce human 'possible issues'.

'Connected' means the server actually speaks **RTSP** — not just that the TCP port
accepts a connection. This distinguishes the common failure where a firewall/DPI lets
the TCP handshake through but blocks RTSP, or a proxy accepts TCP but doesn't serve RTSP.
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


def _rtsp_probe(host: str, port: int, timeout: float = 5.0) -> Dict[str, object]:
    """Open TCP, send an RTSP OPTIONS request, and see if the server answers in RTSP.

    Returns {tcp_ok, rtsp_ok, status_line, error}. rtsp_ok is True for any RTSP reply
    (200/401/404 all prove the server is speaking RTSP).
    """
    try:
        s = socket.create_connection((host, port), timeout=timeout)
    except OSError as e:
        return {'tcp_ok': False, 'rtsp_ok': False, 'status_line': '', 'error': str(e)}

    try:
        s.settimeout(timeout)
        req = (
            f'OPTIONS rtsp://{host}:{port}/ RTSP/1.0\r\n'
            f'CSeq: 1\r\n'
            f'User-Agent: Restreamer\r\n\r\n'
        )
        s.sendall(req.encode('ascii'))
        try:
            data = s.recv(1024)
        except socket.timeout:
            return {'tcp_ok': True, 'rtsp_ok': False, 'status_line': '',
                    'error': 'no RTSP reply (connection accepted but silent)'}
        if not data:
            return {'tcp_ok': True, 'rtsp_ok': False, 'status_line': '',
                    'error': 'connection closed with no RTSP reply'}
        text = data.decode('latin1', 'ignore')
        first = text.split('\r\n', 1)[0].strip()
        rtsp_ok = 'RTSP/1' in text
        return {
            'tcp_ok': True,
            'rtsp_ok': rtsp_ok,
            'status_line': first,
            'error': '' if rtsp_ok else 'port answered but not with RTSP',
        }
    finally:
        try:
            s.close()
        except OSError:
            pass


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

    # 3) Does the server actually speak RTSP on that port?
    probe = _rtsp_probe(host, port) if host else {'tcp_ok': False, 'rtsp_ok': False,
                                                  'status_line': '', 'error': 'no host'}
    tcp_ok = bool(probe['tcp_ok'])
    rtsp_ok = bool(probe['rtsp_ok'])

    if not internet:
        issues.append('No internet connection on this machine (check the network cable / Wi-Fi).')
    if host and not dns_ok:
        issues.append(f'Cannot resolve the server address "{host}" (DNS problem).')
    if not tcp_ok:
        if internet:
            issues.append(
                f'The cloud server {host}:{port} is not reachable — it may be down, or a '
                f'firewall/router is blocking port {port}.')
        else:
            issues.append(f'Server {host}:{port} unreachable (no internet).')
    elif not rtsp_ok:
        # The reported case: TCP handshake works but RTSP does not.
        got = probe.get('status_line') or '(no reply)'
        issues.append(
            f'Port {port} accepts a TCP connection but the RTSP service did not respond — '
            f'the firewall may be allowing only TCP (not RTSP), or RTSP is being blocked. '
            f'Server reply: {got}')

    return {
        'ok': rtsp_ok,
        'host': host,
        'port': port,
        'internet': internet,
        'dns_ok': dns_ok,
        'resolved': resolved,
        'tcp_ok': tcp_ok,
        'rtsp_ok': rtsp_ok,
        'status_line': probe.get('status_line', ''),
        'possible_issues': issues,
    }
