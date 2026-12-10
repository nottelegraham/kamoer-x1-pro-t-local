# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Add and remove the tool's own lines in the hosts file. Nothing else is touched."""
import os, sys

MARK = '# sentinel-x1-setup'
# The pump's cloud MQTT names. productKey is the same for every X1 Pro-T.
NAMES = ('public.iot-as-mqtt.ap-southeast-1.aliyuncs.com',
         'a1ArHZrSOGC.iot-as-mqtt.ap-southeast-1.aliyuncs.com')


def path():
    if sys.platform == 'win32':
        return os.path.join(os.environ.get('SystemRoot', r'C:\Windows'),
                            'System32', 'drivers', 'etc', 'hosts')
    return '/etc/hosts'


def strip(text):
    return ''.join(l for l in text.splitlines(True) if MARK not in l)


def add_lines(text, ip, newline='\n'):
    text = strip(text)
    if text and not text.endswith('\n'):
        text += newline
    return text + ''.join(f'{ip} {name} {MARK}{newline}' for name in NAMES)


def _rewrite(change, file=None):
    file = file or path()
    # latin-1 round-trips every byte, so other people's lines come back unchanged.
    with open(file, 'r', encoding='latin-1', newline='') as f:
        old = f.read()
    new = change(old)
    if new != old:
        with open(file, 'w', encoding='latin-1', newline='') as f:
            f.write(new)


def add(ip, file=None):
    _rewrite(lambda t: add_lines(t, ip, '\r\n' if '\r\n' in t else '\n'), file)


def remove(file=None):
    _rewrite(strip, file)
