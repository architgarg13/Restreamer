"""Windows auto-start permission: register/query the boot Scheduled Task, and
elevate to set it when needed. No firewall rule is used — the app's local server is
loopback-only (not filtered by Windows Firewall) and outbound to the cloud is allowed
by default. All no-ops on non-Windows (dev).

The boot task runs the exe with ``--background`` — headless streaming, no window.
"""

import os
import sys
import shutil
import logging
import subprocess

logger = logging.getLogger('restreamer.installer')

INSTALL_DIR = r'C:\restreamer'          # manual (no-installer) copy target
TASK_NAME = 'Restreamer'

CREATE_NO_WINDOW = 0x08000000


def is_frozen() -> bool:
    return getattr(sys, 'frozen', False)


def _exe_path() -> str:
    return os.path.abspath(sys.executable)


def _run(cmd) -> subprocess.CompletedProcess:
    # CREATE_NO_WINDOW on Windows so schtasks doesn't flash a console window.
    flags = CREATE_NO_WINDOW if os.name == 'nt' else 0
    return subprocess.run(cmd, capture_output=True, text=True, creationflags=flags)


# ---- status checks (for /api/permissions) ---------------------------------
def is_admin() -> bool:
    if os.name != 'nt':
        return True
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def task_registered() -> bool:
    if os.name != 'nt':
        return False
    try:
        return _run(['schtasks', '/query', '/tn', TASK_NAME]).returncode == 0
    except Exception:
        return False


def permissions_status() -> dict:
    return {
        'admin': is_admin(),
        'autostart': task_registered(),
        'platform': os.name,
    }


# ---- register auto-start (needs admin) ------------------------------------
def register_autostart(exe_path=None) -> bool:
    """Create/replace the ONSTART task -> `"<exe>" --background` as SYSTEM."""
    if os.name != 'nt':
        logger.info('register_autostart skipped (not Windows)')
        return False
    exe = exe_path or _exe_path()
    cmd = [
        'schtasks', '/create', '/tn', TASK_NAME,
        '/tr', f'"{exe}" --background',
        '/sc', 'onstart', '/ru', 'SYSTEM', '/rl', 'HIGHEST', '/f',
    ]
    r = _run(cmd)
    if r.returncode == 0:
        logger.info('auto-start task "%s" registered', TASK_NAME)
        return True
    logger.warning('schtasks failed: %s', (r.stderr or r.stdout).strip())
    return False


def fix_permissions_inproc() -> dict:
    """Apply the auto-start task in-process (assumes this process is elevated)."""
    register_autostart()
    return permissions_status()


# ---- elevation --------------------------------------------------------------
def _run_elevated(params: str) -> bool:
    """Re-launch this exe elevated (UAC 'runas'), hidden, and wait for it to finish."""
    import ctypes
    from ctypes import wintypes

    class SHELLEXECUTEINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
            ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR),
            ("lpParameters", wintypes.LPCWSTR), ("lpDirectory", wintypes.LPCWSTR),
            ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
            ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR),
            ("hkeyClass", wintypes.HKEY), ("dwHotKey", wintypes.DWORD),
            ("hIcon", wintypes.HANDLE), ("hProcess", wintypes.HANDLE),
        ]

    SEE_MASK_NOCLOSEPROCESS = 0x00000040
    SW_HIDE = 0
    sei = SHELLEXECUTEINFO()
    sei.cbSize = ctypes.sizeof(sei)
    sei.fMask = SEE_MASK_NOCLOSEPROCESS
    sei.lpVerb = 'runas'
    sei.lpFile = _exe_path()
    sei.lpParameters = params
    sei.nShow = SW_HIDE
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei)):
        logger.warning('elevation cancelled or failed (UAC declined?)')
        return False
    if sei.hProcess:
        ctypes.windll.kernel32.WaitForSingleObject(sei.hProcess, 120000)
        code = wintypes.DWORD()
        ctypes.windll.kernel32.GetExitCodeProcess(sei.hProcess, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(sei.hProcess)
        return code.value == 0
    return True


def elevate_and_fix() -> dict:
    """Grant/Fix from the wizard: apply directly if already admin, else UAC-elevate."""
    if os.name != 'nt':
        return permissions_status()
    if is_admin():
        return fix_permissions_inproc()
    ok = _run_elevated('--apply-permissions')
    status = permissions_status()
    status['elevated'] = ok
    return status


# alias kept for callers
def fix_permissions() -> dict:
    return elevate_and_fix()


# ---- manual double-click self-install (no-installer path) ------------------
def self_install(conf_path=None) -> str:
    """Copy exe to INSTALL_DIR and register the auto-start task. Returns exe path."""
    current_exe = _exe_path()
    if os.name != 'nt' or not is_frozen():
        logger.info('self-install skipped (not a Windows exe) — running in place')
        return current_exe
    try:
        os.makedirs(INSTALL_DIR, exist_ok=True)
    except Exception as e:
        logger.warning('could not create %s: %s', INSTALL_DIR, e)
        return current_exe

    target_exe = os.path.join(INSTALL_DIR, 'restreamer.exe')
    if os.path.normcase(current_exe) != os.path.normcase(os.path.abspath(target_exe)):
        try:
            shutil.copy2(current_exe, target_exe)
            logger.info('installed exe -> %s', target_exe)
        except Exception as e:
            logger.warning('exe copy failed (%s); using current path', e)
            target_exe = current_exe

    register_autostart(target_exe)
    return target_exe
