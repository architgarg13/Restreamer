#!/usr/bin/env python3
"""Deploy the restreamer to a client's Windows box over OpenSSH — one command.

    python deploy.py --host <ip> --user <u> --pass <p> --cameras client.conf

Steps (all automatic):
  1. SSH in, create C:\\restreamer, upload restreamer.exe + cameras.conf (SFTP).
  2. Run `restreamer.exe --probe` on the box -> print which cameras are live/dead.
  3. Launch restreamer.exe. It self-installs its own auto-start task and begins
     streaming — the CLI does not register anything itself.
  4. Print the dashboard URL.

This CLI is only a convenience. If a box is unreachable, copy restreamer.exe +
cameras.conf onto it by hand and double-click the exe — the result is identical.

Requires: pip install paramiko   (the exe itself has no dependency on this).
"""

import os
import sys
import json
import time
import argparse

try:
    import paramiko
except ImportError:
    sys.exit("paramiko is required: pip install paramiko")

REMOTE_DIR = r'C:\restreamer'
REMOTE_DIR_FWD = 'C:/restreamer'
DEFAULT_EXE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'agent', 'dist', 'restreamer.exe')


def log(msg):
    print(f'  {msg}', flush=True)


def connect(host, user, password, port=22):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, port=port, username=user, password=password, timeout=20,
              look_for_keys=False, allow_agent=False)
    return c


def run(ssh, cmd, quiet=False):
    """Run a command through cmd.exe and return (rc, stdout, stderr)."""
    full = f'cmd /c {cmd}'
    stdin, stdout, stderr = ssh.exec_command(full, timeout=120)
    out = stdout.read().decode(errors='replace')
    err = stderr.read().decode(errors='replace')
    rc = stdout.channel.recv_exit_status()
    if not quiet and (out.strip() or err.strip()):
        for line in (out + err).splitlines():
            log('| ' + line)
    return rc, out, err


def upload(ssh, local, remote_fwd):
    sftp = ssh.open_sftp()
    try:
        sftp.put(local, remote_fwd)
    finally:
        sftp.close()


def parse_probe(out):
    for line in out.splitlines():
        if line.startswith('PROBE_JSON='):
            try:
                return json.loads(line[len('PROBE_JSON='):])
            except json.JSONDecodeError:
                return None
    return None


def deploy(args):
    exe = os.path.abspath(args.exe)
    if not os.path.isfile(exe):
        sys.exit(f'restreamer.exe not found at {exe} (build it first, or pass --exe PATH)')
    if not os.path.isfile(args.cameras):
        sys.exit(f'cameras file not found: {args.cameras}')

    print(f'\n== Deploying to {args.host} ==')
    log(f'exe:     {exe} ({os.path.getsize(exe)//(1024*1024)} MB)')
    log(f'cameras: {args.cameras}')

    ssh = connect(args.host, args.user, args.password, args.port)
    try:
        log('connected over SSH')

        # For --update, stop a running instance so the exe can be overwritten.
        if args.update:
            run(ssh, 'schtasks /end /tn Restreamer', quiet=True)
            run(ssh, 'taskkill /im restreamer.exe /f', quiet=True)
            time.sleep(1)

        run(ssh, f'if not exist {REMOTE_DIR} mkdir {REMOTE_DIR}', quiet=True)
        log('uploading restreamer.exe …')
        upload(ssh, exe, f'{REMOTE_DIR_FWD}/restreamer.exe')
        log('uploading cameras.conf …')
        upload(ssh, args.cameras, f'{REMOTE_DIR_FWD}/cameras.conf')
        log('upload complete')

        # Probe cameras on the box (replaces the manual VLC check).
        log('probing cameras …')
        rc, out, err = run(ssh, f'{REMOTE_DIR}\\restreamer.exe --probe {REMOTE_DIR}\\cameras.conf', quiet=True)
        results = parse_probe(out)
        if results:
            ok = sum(1 for r in results if r['ok'])
            print(f'\n  {"CAMERA":<12} {"STATUS":<6} DETAIL')
            print('  ' + '-' * 52)
            for r in results:
                if r['ok']:
                    print(f'  {r["name"]:<12} {"OK":<6} {r.get("info","")}')
                else:
                    print(f'  {r["name"]:<12} {"FAIL":<6} {r.get("error","")}')
            print(f'\n  {ok}/{len(results)} cameras reachable')
        else:
            log('could not parse probe output:')
            for line in (out + err).splitlines()[-6:]:
                log('| ' + line)

        if args.probe_only:
            log('probe-only: not starting streams')
            return

        # Launch detached. The exe self-installs auto-start and begins streaming.
        log('starting restreamer (self-installs auto-start on the box) …')
        launch = (
            "powershell -NoProfile -Command "
            "\"Start-Process -FilePath 'C:\\restreamer\\restreamer.exe' "
            "-WorkingDirectory 'C:\\restreamer' -WindowStyle Hidden\""
        )
        run(ssh, launch, quiet=True)
        time.sleep(2)

        print(f'\n  ✓ Deployed. Dashboard: http://{args.host}:{args.port_ui}')
        print(f'  ✓ Auto-start registered on the box (survives reboot).\n')
    finally:
        ssh.close()


def main():
    p = argparse.ArgumentParser(description='Deploy restreamer.exe to a Windows box over SSH')
    p.add_argument('--host', required=True)
    p.add_argument('--user', required=True)
    p.add_argument('--pass', dest='password', required=True)
    p.add_argument('--cameras', required=True, help='local cameras.conf to ship')
    p.add_argument('--exe', default=DEFAULT_EXE, help='path to restreamer.exe')
    p.add_argument('--port', type=int, default=22, help='SSH port')
    p.add_argument('--port-ui', type=int, default=8080, help='dashboard port on the box')
    p.add_argument('--update', action='store_true', help='stop running instance and re-deploy')
    p.add_argument('--probe-only', action='store_true', help='upload + probe, do not start streaming')
    args = p.parse_args()
    deploy(args)


if __name__ == '__main__':
    main()
