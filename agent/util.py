"""Small shared helpers."""

import re


def redact(url: str) -> str:
    """Hide the password in an rtsp URL for display: user:pass@host -> user:***@host."""
    return re.sub(r'(rtsp://[^:/@]+:)[^@/]+(@)', r'\1***\2', url or '')


def human_rate(bytes_per_sec: float) -> str:
    """Format a byte/sec rate for the UI."""
    bits = (bytes_per_sec or 0) * 8
    for unit in ('bps', 'Kbps', 'Mbps', 'Gbps'):
        if bits < 1000:
            return f'{bits:.0f} {unit}' if unit == 'bps' else f'{bits:.1f} {unit}'
        bits /= 1000
    return f'{bits:.1f} Tbps'
