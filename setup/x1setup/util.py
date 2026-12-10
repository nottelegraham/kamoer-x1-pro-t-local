# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
import re, socket, subprocess, sys

NO_WINDOW = 0x08000000 if sys.platform == 'win32' else 0


def run(args, timeout=30, input=None, env=None):
    """Run a program (never through a shell). Returns (exit code, output)."""
    try:
        p = subprocess.run(args, capture_output=True, timeout=timeout, input=input, env=env,
                           text=True, errors='replace', creationflags=NO_WINDOW)
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def norm_mac(mac):
    """'A-B-c:...' (any separator, leading zeros optional) -> 'aa:bb:cc:dd:ee:ff'."""
    parts = re.split(r'[:\-]', (mac or '').strip())
    if len(parts) != 6 or not all(re.fullmatch(r'[0-9a-fA-F]{1,2}', p) for p in parts):
        return ''
    return ':'.join(p.lower().zfill(2) for p in parts)


def parse_arp(text):
    """{ip: mac} from `arp -a` (Windows) or `arp -an` (macOS)."""
    found = {}
    for line in text.splitlines():
        ip = re.search(r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])', line)
        mac = re.search(r'(?<![0-9a-fA-F])((?:[0-9a-fA-F]{1,2}[:\-]){5}[0-9a-fA-F]{1,2})(?![0-9a-fA-F])', line)
        if not ip or not mac:
            continue
        m = norm_mac(mac.group(1))
        # skip broadcast and multicast entries
        if m and not int(m[:2], 16) & 1:
            found[ip.group(1)] = m
    return found


def local_ip(target='8.8.8.8'):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((target, 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        return None


def mask(secret):
    if not secret:
        return ''
    return secret[:4] + '…' + secret[-4:] if len(secret) > 10 else '…'
