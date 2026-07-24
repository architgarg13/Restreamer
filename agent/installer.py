"""Windows permissions: auto-start on power-on + firewall, and status checks.

Used by (a) the Inno Setup installer at install time, (b) the app's
``/api/permissions`` endpoints so the wizard can show/fix what's missing, and
(c) the manual double-click self-install path. All no-ops on non-Windows (dev).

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
FW_RULE_NAME = 'Restreamer'


def is_frozen() -> bool:
    return getattr(sys, 'frozen', False)


def _exe_path() -> str:
    return os.path.abspath(sys.executable)


# ---- status checks (for /api/permissions) ---------------------------------
def is_admin() -> bool:
    if os.name != 'nt':
        return True
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _run(cmd) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def task_registered() -> bool:
    if os.name != 'nt':
        return False
    try:
        return _run(['schtasks', '/query', '/tn', TASK_NAME]).returncode == 0
    except Exception:
        return False


def firewall_rule_exists() -> bool:
    if os.name != 'nt':
        return False
    try:
        r = _run(['netsh', 'advfirewall', 'firewall', 'show', 'rule', f'name={FW_RULE_NAME}'])
        return r.returncode == 0 and 'No rules match' not in (r.stdout or '')
    except Exception:
        return False


def permissions_status() -> dict:
    return {
        'admin': is_admin(),
        'autostart': task_registered(),
        'firewall': firewall_rule_exists(),
        'platform': os.name,
    }


# ---- fixers (for /api/permissions/fix) ------------------------------------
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


def add_firewall_rule(exe_path=None) -> bool:
    if os.name != 'nt':
        return False
    exe = exe_path or _exe_path()
    # Remove any stale rule first (idempotent), then add allow for the program.
    _run(['netsh', 'advfirewall', 'firewall', 'delete', 'rule', f'name={FW_RULE_NAME}'])
    r = _run(['netsh', 'advfirewall', 'firewall', 'add', 'rule',
              f'name={FW_RULE_NAME}', 'dir=out', 'action=allow', f'program={exe}',
              'enable=yes', 'profile=any'])
    ok = r.returncode == 0
    if ok:
        logger.info('firewall allow-rule added for %s', exe)
    else:
        logger.warning('firewall rule failed: %s', (r.stderr or r.stdout).strip())
    return ok


def fix_permissions(exe_path=None) -> dict:
    """Register auto-start + firewall (needs admin). Returns updated status."""
    register_autostart(exe_path)
    add_firewall_rule(exe_path)
    return permissions_status()


# ---- manual double-click self-install (no-installer path) ------------------
def self_install(conf_path=None) -> str:
    """Copy exe to INSTALL_DIR, register task + firewall. Returns installed exe path."""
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
    add_firewall_rule(target_exe)
    return target_exe
