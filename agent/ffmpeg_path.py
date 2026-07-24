"""Resolve the ffmpeg/ffprobe binaries.

When frozen by PyInstaller the binaries are bundled next to the extracted app
(``sys._MEIPASS``) or beside the .exe, so nothing needs to be installed on the
client machine. During local dev on Linux they are taken from PATH.
"""

import os
import sys
import shutil


def _resolve(name: str) -> str:
    exe = name + ('.exe' if os.name == 'nt' else '')

    candidates = []
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        candidates.append(os.path.join(meipass, exe))
    # Beside the running executable (onedir builds / manual placement)
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), exe))
    # Beside this source file (dev)
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), exe))

    for c in candidates:
        if os.path.isfile(c):
            return c

    # Fall back to PATH (dev on Linux, or ffmpeg already installed)
    found = shutil.which(name)
    return found or name


FFMPEG = _resolve('ffmpeg')
FFPROBE = _resolve('ffprobe')
