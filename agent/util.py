"""Small shared helpers."""

import os
import re
import subprocess


def hidden_kwargs() -> dict:
    """subprocess kwargs that suppress the child's console window on Windows.

    ffmpeg/ffprobe are console apps; without this each spawn pops up a terminal.
    Returns {} on non-Windows so behaviour there is unchanged.
    """
    if os.name != 'nt':
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return {'creationflags': 0x08000000, 'startupinfo': si}  # CREATE_NO_WINDOW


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
