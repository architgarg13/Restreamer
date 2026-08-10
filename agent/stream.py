"""Per-camera ffmpeg supervision with auto-reconnect + real liveness tracking.

Design follows the proven StreamProcess from the existing utility: one ffmpeg per
camera, ``-c copy`` (no transcode), pushed to MediaMTX over RTSP/TCP, restarted on
drop. ffmpeg is run with ``-progress pipe:1``; the RTSP muxer does not report
``total_size``/``bitrate`` (always N/A), but ``out_time_us`` advances every ~0.5s
while media is actually being forwarded. That advancing timestamp — together with
``speed`` (realtime keep-up factor) — is the real signal the dashboard animates:
media genuinely leaving the box toward the cloud, not merely "process alive". If a
future output format does report bytes, ``bytes_per_sec`` is populated too.
"""

import os
import subprocess
import threading
import time
from collections import deque
from typing import Optional, Dict, Any

from ffmpeg_path import FFMPEG, FFPROBE
from util import redact, hidden_kwargs


# State machine (also the pill text in the UI)
CONNECTING = 'connecting'
LIVE = 'live'            # bytes flowing to cloud
STALLED = 'stalled'      # process up but no bytes moving
RECONNECTING = 'reconnecting'
ERROR = 'error'
STOPPED = 'stopped'


class Stream:
    def __init__(self, name: str, input_url: str, output_url: str,
                 retry_secs: float = 5.0, stall_secs: float = 8.0, dead_secs: float = 20.0):
        self.name = name
        self.input_url = input_url
        self.output_url = output_url
        self.retry_secs = retry_secs
        # stall_secs = when to LABEL the feed stalled; dead_secs = when to force a reconnect.
        self.stall_secs = float(os.environ.get('RESTREAMER_STALL_SECS', stall_secs))
        self.dead_secs = float(os.environ.get('RESTREAMER_DEAD_SECS', dead_secs))

        self._lock = threading.Lock()
        self.proc: Optional[subprocess.Popen] = None
        self.thread: Optional[threading.Thread] = None
        self.running = False

        # Observable state
        self.state = STOPPED
        self.detail = ''
        self.media_seconds = 0.0        # out_time forwarded to the cloud
        self.speed_x: Optional[float] = None   # realtime keep-up (1.0x = healthy)
        self.dropped = 0
        self.bytes_per_sec: Optional[float] = None  # only if the muxer reports bytes
        self.total_bytes = 0
        self.started_at: Optional[float] = None
        self.last_progress_ts = 0.0
        self.retry_count = 0
        self.last_error = ''
        self._stderr_tail = deque(maxlen=25)
        self._prev_ot: Optional[int] = None
        self._prev_tb: Optional[int] = None
        self._prev_tb_ts = 0.0

    # ---- lifecycle ---------------------------------------------------------
    def start(self):
        with self._lock:
            if self.running:
                return
            self.running = True
        self.retry_count = 0
        self.last_error = ''
        self.thread = threading.Thread(target=self._run, daemon=True, name=f'stream-{self.name}')
        self.thread.start()

    def stop(self):
        self.running = False
        p = self.proc
        if p and p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        t = self.thread
        if t and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=8)
        self._set(STOPPED, '')

    def restart(self):
        self.stop()
        time.sleep(0.4)
        self.start()

    # ---- command -----------------------------------------------------------
    def _cmd(self):
        return [
            FFMPEG, '-hide_banner', '-nostdin', '-loglevel', 'error',
            '-rtsp_transport', 'tcp',
            '-use_wallclock_as_timestamps', '1', '-fflags', '+genpts',
            '-i', self.input_url,
            '-c', 'copy', '-an',
            '-f', 'rtsp', '-rtsp_transport', 'tcp', self.output_url,
            '-progress', 'pipe:1', '-nostats',
        ]

    # ---- supervisor loop ---------------------------------------------------
    def _run(self):
        delay = self.retry_secs
        while self.running:
            self._set(CONNECTING, redact(self.input_url))
            self.media_seconds = 0.0
            self.speed_x = None
            self.dropped = 0
            self.bytes_per_sec = None
            self.total_bytes = 0
            self.started_at = time.time()
            self.last_progress_ts = 0.0
            self._prev_ot = None
            self._prev_tb = None
            self._stderr_tail.clear()

            try:
                self.proc = subprocess.Popen(
                    self._cmd(),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    universal_newlines=True,
                    bufsize=1,
                    **hidden_kwargs(),
                )
            except Exception as e:
                self.last_error = str(e)
                self._set(ERROR, str(e))
                if not self._sleep(delay):
                    break
                continue

            threading.Thread(target=self._drain_stderr, args=(self.proc,), daemon=True).start()
            threading.Thread(target=self._watchdog, args=(self.proc,), daemon=True).start()

            self._read_progress(self.proc)   # blocks until stdout closes (ffmpeg exiting)
            ret = self.proc.wait()
            dur = time.time() - (self.started_at or time.time())

            if not self.running:
                break

            self._classify(ret, dur)
            self.retry_count += 1
            self._set(RECONNECTING, f'{self.last_error} — retry in {delay:.0f}s')

            # Reset backoff after a real session so a stable camera reconnects fast.
            if dur >= max(self.stall_secs, 10):
                delay = self.retry_secs
            if not self._sleep(delay):
                break
            delay = min(delay * 1.5, 60)

        self._set(STOPPED, '')

    def _read_progress(self, proc):
        block: Dict[str, str] = {}
        for line in iter(proc.stdout.readline, ''):
            if not self.running:
                break
            line = line.strip()
            if not line:
                continue
            if '=' in line:
                k, v = line.split('=', 1)
                block[k] = v
            if line.startswith('progress='):
                now = time.time()

                ot = _int_or_none(block.get('out_time_us'))
                tb = _int_or_none(block.get('total_size'))
                self.speed_x = _speed_or_none(block.get('speed'))
                self.dropped = _int_or_none(block.get('drop_frames')) or self.dropped

                advanced = False
                if ot is not None:
                    self.media_seconds = ot / 1_000_000.0
                    if self._prev_ot is not None and ot > self._prev_ot:
                        advanced = True
                    self._prev_ot = ot

                # Optional real byte rate (works if a future output reports total_size).
                if tb is not None:
                    self.total_bytes = tb
                    if self._prev_tb is not None and now > self._prev_tb_ts and tb >= self._prev_tb:
                        self.bytes_per_sec = (tb - self._prev_tb) / (now - self._prev_tb_ts)
                    self._prev_tb, self._prev_tb_ts = tb, now

                if advanced or (self.bytes_per_sec or 0) > 0:
                    self.last_progress_ts = now
                    self._set(LIVE, 'streaming to cloud')
                block = {}

    def _watchdog(self, proc):
        """Detect a frozen feed and KILL ffmpeg so the supervisor loop reconnects.

        ffmpeg on a silently-stalled RTSP input can hang without exiting; without this
        the stream would sit STALLED until a manual Restart. Killing it makes
        _read_progress return -> the loop reconnects automatically (headless, no user).
        """
        while self.running and proc.poll() is None:
            ref = self.last_progress_ts or self.started_at or time.time()
            gap = time.time() - ref
            if gap > self.dead_secs:
                self.bytes_per_sec = 0.0
                self._set(RECONNECTING, 'stalled — auto-restarting')
                try:
                    proc.kill()
                except Exception:
                    pass
                return
            if self.last_progress_ts and gap > self.stall_secs:
                self.bytes_per_sec = 0.0
                self._set(STALLED, 'no data flowing to cloud')
            time.sleep(1)

    def _drain_stderr(self, proc):
        try:
            for line in iter(proc.stderr.readline, ''):
                if not line:
                    break
                self._stderr_tail.append(line.rstrip('\r\n'))
        except Exception:
            pass

    def _classify(self, ret, dur):
        tail = '\n'.join(self._stderr_tail)
        low = tail.lower()
        if 'broken pipe' in low or 'error muxing' in low:
            self.last_error = 'output rejected (another publisher owns this path?)'
        elif '453' in tail:
            self.last_error = 'camera refused extra session (453 not enough bandwidth)'
        elif 'connection refused' in low or 'unauthorized' in low or '401' in tail:
            self.last_error = self._stderr_tail[-1] if self._stderr_tail else 'auth/connection failed'
        elif self._stderr_tail:
            self.last_error = self._stderr_tail[-1]
        else:
            self.last_error = f'exited ({ret}) after {dur:.0f}s'

    # ---- helpers -----------------------------------------------------------
    def _sleep(self, secs) -> bool:
        end = time.time() + secs
        while time.time() < end:
            if not self.running:
                return False
            time.sleep(0.25)
        return self.running

    def _set(self, state, detail):
        self.state = state
        self.detail = detail

    def status(self) -> Dict[str, Any]:
        uptime = None
        if self.state in (LIVE, STALLED) and self.started_at:
            uptime = time.time() - self.started_at
        return {
            'name': self.name,
            'state': self.state,
            'detail': self.detail,
            'live': self.state == LIVE,
            'speed_x': round(self.speed_x, 2) if self.speed_x is not None else None,
            'media_seconds': round(self.media_seconds, 1),
            'dropped': self.dropped,
            'bytes_per_sec': round(self.bytes_per_sec, 1) if self.bytes_per_sec else None,
            'uptime_seconds': uptime,
            'retry_count': self.retry_count,
            'last_error': self.last_error,
            'input': redact(self.input_url),
            'output': self.output_url,
        }


def _int_or_none(v):
    try:
        return int(v)
    except (ValueError, TypeError):
        return None


def _speed_or_none(v):
    if not v or v == 'N/A':
        return None
    try:
        return float(str(v).rstrip('x'))
    except ValueError:
        return None


def probe(input_url: str, timeout: float = 6.0) -> Dict[str, Any]:
    """Test one RTSP input with ffprobe. Replaces the manual VLC check."""
    cmd = [
        FFPROBE, '-v', 'error',
        '-rtsp_transport', 'tcp',
        '-timeout', str(int(timeout * 1_000_000)),
        '-select_streams', 'v:0',
        '-show_entries', 'stream=codec_name,width,height',
        '-of', 'default=noprint_wrappers=1:nokey=1',
        input_url,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 5,
                           **hidden_kwargs())
    except subprocess.TimeoutExpired:
        return {'ok': False, 'error': 'timeout (no response)'}
    except FileNotFoundError:
        return {'ok': False, 'error': 'ffprobe not found'}

    if r.returncode == 0 and r.stdout.strip():
        vals = r.stdout.split()
        info = ''
        if len(vals) >= 3:
            info = f'{vals[0]} {vals[1]}x{vals[2]}'
        elif vals:
            info = ' '.join(vals)
        return {'ok': True, 'info': info}

    err = (r.stderr or '').strip().splitlines()
    return {'ok': False, 'error': err[-1] if err else f'ffprobe exit {r.returncode}'}
