"""restreamer.exe entrypoint.

Modes:
    restreamer.exe                 # default: open the setup GUI (spawns/attaches worker)
    restreamer.exe --background    # headless streaming worker (boot task runs this)
    restreamer.exe --probe [conf]  # test cameras in a file, print table + JSON, exit
    restreamer.exe --serve [conf]  # legacy: stream a specific conf file, no GUI

The GUI window is only a viewer onto the background worker, so closing it never stops
streaming. The worker streams whatever the wizard saved to the shared config.
"""

import os
import sys
import json
import logging
import argparse

DEFAULT_MEDIAMTX = os.environ.get('RESTREAMER_MEDIAMTX', 'rtsp://103.150.187.51:8554')
HOST = '127.0.0.1'


def _setup_logging():
    handlers = []
    # In a --windowed frozen build sys.stdout is None — only add a stream handler if real.
    if sys.stdout is not None:
        handlers.append(logging.StreamHandler(sys.stdout))
    try:
        import store
        logfile = os.path.join(store.config_dir(), 'restreamer.log')
        handlers.append(logging.FileHandler(logfile, encoding='utf-8'))
    except Exception:
        pass
    if not handlers:
        handlers.append(logging.NullHandler())
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s  %(levelname)-7s %(name)s  %(message)s',
        handlers=handlers,
    )


log = logging.getLogger('restreamer')


def cmd_probe(conf_arg):
    from conf_loader import load_cameras, find_conf
    from stream import probe
    conf = find_conf(conf_arg)
    if not conf:
        log.error('cameras.conf not found. Pass a path: --probe PATH')
        return 2
    cams = load_cameras(conf)
    if not cams:
        log.error('no cameras in %s', conf)
        return 2
    results, ok = [], 0
    print(f'\n  {"CAMERA":<12} {"STATUS":<6} DETAIL')
    print('  ' + '-' * 52)
    for c in cams:
        r = probe(c['input'])
        results.append({'name': c['name'], **r})
        if r['ok']:
            ok += 1
            print(f'  {c["name"]:<12} {"OK":<6} {r.get("info","")}')
        else:
            print(f'  {c["name"]:<12} {"FAIL":<6} {r.get("error","")}')
    print(f'\n  {ok}/{len(cams)} cameras reachable\n')
    print('PROBE_JSON=' + json.dumps(results))
    return 0 if ok == len(cams) else 1


def _run_engine(mediamtx, port):
    """Start the streaming engine + FastAPI server (headless) on a loopback port. Blocks."""
    import uvicorn
    from server import Manager, create_app
    manager = Manager(mediamtx)
    manager.start_all()
    log.info('worker streaming %d camera(s) -> %s', len(manager.streams), mediamtx.rstrip('/'))
    log.info('serving on http://%s:%d', HOST, port)
    app = create_app(manager)
    try:
        uvicorn.run(app, host=HOST, port=port, log_level='warning')
    finally:
        manager.stop_all()


def cmd_background():
    import portfile
    # Single-instance: if a healthy worker is already up, don't start a second engine.
    existing = portfile.read()
    if portfile.health_ok(existing):
        log.info('worker already running on port %s — exiting (single instance)', existing)
        return
    # Honor an explicit port (dev/tests); otherwise pick a free loopback port.
    env_port = os.environ.get('RESTREAMER_PORT')
    port = int(env_port) if env_port else portfile.free_port()
    portfile.write(port)
    _run_engine(DEFAULT_MEDIAMTX, port)


def cmd_serve_legacy(conf_arg):
    """Legacy: import a specific conf into the store, then run the engine."""
    from conf_loader import find_conf, load_cameras
    import store
    conf = find_conf(conf_arg)
    if conf:
        store.save(load_cameras(conf))
        log.info('loaded %d camera(s) from %s into the store', len(store.load()), conf)
    import portfile
    env_port = os.environ.get('RESTREAMER_PORT')
    port = int(env_port) if env_port else portfile.free_port()
    portfile.write(port)
    _run_engine(DEFAULT_MEDIAMTX, port)


def cmd_gui():
    import app
    app.run_gui()


def cmd_apply_permissions():
    """Elevated child: register the auto-start task in-process (assumes admin), then exit."""
    import installer
    installer.fix_permissions_inproc()


def main():
    _setup_logging()
    p = argparse.ArgumentParser(prog='restreamer', add_help=True)
    p.add_argument('--background', action='store_true', help='headless streaming worker')
    p.add_argument('--probe', nargs='?', const=True, default=False, help='test cameras in a file, exit')
    p.add_argument('--serve', nargs='?', const=True, default=False, help='legacy: stream a conf file')
    p.add_argument('--gui', action='store_true', help='open the setup GUI (default)')
    p.add_argument('--apply-permissions', action='store_true',
                   help='(elevated child) register auto-start, then exit')
    args = p.parse_args()

    if args.apply_permissions:
        cmd_apply_permissions()
        return
    if args.probe is not False:
        conf = args.probe if isinstance(args.probe, str) else None
        sys.exit(cmd_probe(conf))
    if args.background:
        cmd_background()
        return
    if args.serve is not False:
        cmd_serve_legacy(args.serve if isinstance(args.serve, str) else None)
        return
    cmd_gui()


if __name__ == '__main__':
    main()
