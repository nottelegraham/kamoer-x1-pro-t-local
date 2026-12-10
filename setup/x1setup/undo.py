# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Everything the tool changes on the computer is written down first, then undone.

The list lives in a small file, so it is still undone after a crash or a closed
window: a watchdog process does it, and so does the next launch.
"""
import json, os, subprocess, sys, threading, time

from . import FROZEN

ORDER = ('pf', 'hosts', 'firewall', 'hotspot', 'wifi')


def _step(kind, data):
    if sys.platform == 'win32':
        from .system_windows import undo_step
    else:
        from .system_mac import undo_step
    undo_step(kind, data)


class Undo:
    def __init__(self, file, step=_step):
        self.file, self.step = file, step
        self.lock = threading.RLock()

    def load(self):
        try:
            with open(self.file, encoding='utf-8') as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, d):
        if not d:
            try:
                os.remove(self.file)
            except OSError:
                pass
            return
        tmp = self.file + '.tmp'
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(d, f)
        os.replace(tmp, self.file)

    def add(self, kind, **data):
        with self.lock:
            d = self.load()
            # keep the oldest "how it was before"; only the pf token is filled in later
            if kind not in d or (kind == 'pf' and data.get('token')):
                d[kind] = data
                self._save(d)

    def run(self, kinds=ORDER):
        """Undo the listed changes. Safe to call twice."""
        with self.lock:
            for kind in [k for k in ORDER if k in kinds]:
                d = self.load()
                if kind not in d:
                    continue
                try:
                    self.step(kind, d[kind])
                except Exception as e:
                    print(f'Could not undo "{kind}": {e}')
                    continue                    # stays listed, retried next time
                d = self.load()
                d.pop(kind, None)
                self._save(d)


# ---------- watchdog ----------
def _wait_for_exit(pid):
    if sys.platform == 'win32':
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        handle = k.OpenProcess(0x00100000, False, pid)          # SYNCHRONIZE
        if handle:
            k.WaitForSingleObject(ctypes.c_void_p(handle), 0xFFFFFFFF)
            k.CloseHandle(ctypes.c_void_p(handle))
        return
    while True:
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(1)


def watchdog(pid, file):
    _wait_for_exit(pid)
    Undo(file).run()


def start_watchdog(file, script):
    args = [sys.executable] if FROZEN else [sys.executable, script]
    args += ['--watchdog', str(os.getpid()), file]
    kw = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL,
          'env': dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1')}
    if sys.platform == 'win32':
        # its own hidden console, so closing our window does not take it down too
        kw['creationflags'] = 0x08000000 | 0x00000200      # no window, new process group
    else:
        kw['start_new_session'] = True
    return subprocess.Popen(args, **kw)
