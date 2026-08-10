"""Capture a single JPEG frame from an RTSP camera for the wizard preview."""

import os
import time
import tempfile
import subprocess
from typing import Optional

from ffmpeg_path import FFMPEG
from util import hidden_kwargs


def snapshot(rtsp_url: str, timeout: float = 12.0) -> Optional[bytes]:
    """Grab one frame -> JPEG bytes, or None on failure."""
    fd, tmp = tempfile.mkstemp(suffix='.jpg', prefix='rsnap_')
    os.close(fd)
    try:
        cmd = [
            FFMPEG, '-hide_banner', '-nostdin', '-loglevel', 'error',
            '-rtsp_transport', 'tcp',
            '-timeout', str(int(timeout * 1_000_000)),
            '-i', rtsp_url,
            '-frames:v', '1', '-q:v', '3', '-f', 'image2', '-y', tmp,
        ]
        try:
            subprocess.run(cmd, capture_output=True, timeout=timeout + 6, **hidden_kwargs())
        except subprocess.TimeoutExpired:
            return None
        if os.path.isfile(tmp) and os.path.getsize(tmp) > 0:
            with open(tmp, 'rb') as f:
                return f.read()
        return None
    finally:
        for _ in range(3):
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
                break
            except OSError:
                time.sleep(0.1)
