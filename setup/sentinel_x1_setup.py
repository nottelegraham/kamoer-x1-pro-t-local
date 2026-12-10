#!/usr/bin/env python3
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Sentinel X1 Setup — one-time wizard for the Kamoer X1 Pro-T.

Captures the pump's productKey, deviceName, deviceSecret, LAN prefix, MAC and
home-network IP, using this computer's own hotspot, and writes a file to paste
into the Sentinel Kamoer X1 Bridge Home Assistant add-on.

Run it by double-clicking the packaged app. From source: needs administrator
(Windows) or sudo (Mac), because it has to turn on networking features.
"""
import argparse, atexit, ctypes, os, sys, threading, time, webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x1setup
from x1setup import output, server, undo, wizard


def is_admin():
    if sys.platform == 'win32':
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except OSError:
            return False
    return os.geteuid() == 0


def relaunch_as_admin():
    """Windows: ask for elevation once, then run this same script again."""
    params = ' '.join(f'"{a}"' for a in sys.argv[1:])
    exe = sys.executable
    args = f'"{__file__}" {params}' if not x1setup.FROZEN else params
    rc = ctypes.windll.shell32.ShellExecuteW(None, 'runas', exe, args, None, 1)
    if rc <= 32:
        sys.exit('Administrator approval is needed to run Sentinel X1 Setup.')
    sys.exit(0)


def build_system(undo_mgr, demo):
    if demo:
        from x1setup.system_demo import DemoSystem
        return DemoSystem('windows' if sys.platform == 'win32' else 'mac')
    if sys.platform == 'win32':
        from x1setup.system_windows import WindowsSystem
        return WindowsSystem(undo_mgr)
    from x1setup.system_mac import MacSystem
    return MacSystem(undo_mgr)


def build_capture(demo, workdir):
    if demo:
        from x1setup.system_demo import DemoCapture
        return DemoCapture()
    from x1setup.capture import Capture
    return Capture(workdir)


def build_pumps(demo):
    if demo:
        from x1setup.system_demo import DemoPumps
        return DemoPumps()
    return None   # wizard.Wizard defaults to the real Pumps()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--demo', action='store_true', help='click through every screen, change nothing')
    ap.add_argument('--no-browser', action='store_true')
    ap.add_argument('--watchdog', nargs=2, metavar=('PID', 'FILE'))
    a = ap.parse_args()

    if a.watchdog:
        undo.watchdog(int(a.watchdog[0]), a.watchdog[1])
        return

    if not a.demo and not is_admin():
        if sys.platform == 'win32':
            relaunch_as_admin()
        sys.exit('Run this with sudo: sudo python3 sentinel_x1_setup.py')

    folder = output.data_dir(demo=a.demo)
    undo_file = os.path.join(folder, '.undo.json')
    undo_mgr = undo.Undo(undo_file)
    watchdog_proc = None
    if not a.demo:
        watchdog_proc = undo.start_watchdog(undo_file, os.path.abspath(__file__))

    system = build_system(undo_mgr, a.demo)
    capture = build_capture(a.demo, folder)
    pumps = build_pumps(a.demo)
    wiz = wizard.Wizard(system, capture, folder, pumps=pumps)

    closed = threading.Event()

    def cleanup():
        if closed.is_set():
            return
        closed.set()
        print('Closing — putting this computer’s settings back…')
        wiz.close()
        if watchdog_proc:
            try:
                watchdog_proc.terminate()
            except OSError:
                pass
            undo_mgr.run()           # belt and suspenders: also undo from here

    atexit.register(cleanup)

    srv = server.Server(wiz)
    srv.watch_idle()
    print(f'Sentinel X1 Setup is running: {srv.url}')
    if not a.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(srv.url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        cleanup()


if __name__ == '__main__':
    main()
