# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""The files the tool writes. All hold the pump's secret, so only the owner can read them."""
import json, os, sys

from .util import run, mask

YAML_FILE = 'sentinel_x1_pump.yaml'
JSON_FILE = 'sentinel_x1_pump.json'
CREDS_FILE = 'kamoer_creds.json'
PUMP_KEYS = ('product_key', 'device_name', 'device_secret', 'lan_prefix', 'pump_host', 'pump_mac')

# The add-on's other options at their defaults: Home Assistant's YAML editor
# replaces the whole configuration, so the pasted block has to be complete.
OTHER_OPTIONS = {'mqtt_host': 'core-mosquitto', 'mqtt_port': 1883, 'mqtt_username': '',
                 'mqtt_password': '', 'default_speed_rpm': 200, 'safety_max_run_seconds': 1800,
                 'restart_if_pump_unreachable_minutes': 15}


def data_dir(demo=False):
    if demo:
        import tempfile
        d = os.path.join(tempfile.gettempdir(), 'sentinel-x1-demo')
    else:
        home = os.path.expanduser('~')
        user = os.environ.get('SUDO_USER')
        if sys.platform != 'win32' and user:
            home = os.path.expanduser('~' + user)
        d = os.path.join(home, 'Sentinel X1 Setup')
    os.makedirs(d, mode=0o700, exist_ok=True)
    give_to_owner(d)
    return d


def give_to_owner(path):
    """Under sudo, hand the file back to the person who started the tool."""
    uid, gid = os.environ.get('SUDO_UID'), os.environ.get('SUDO_GID')
    if sys.platform != 'win32' and uid and gid:
        os.chown(path, int(uid), int(gid))


def write_private(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    if sys.platform == 'win32':
        user = os.environ.get('USERNAME', '')
        domain = os.environ.get('USERDOMAIN', '')
        if user:
            who = f'{domain}\\{user}' if domain else user
            run(['icacls', path, '/inheritance:r', '/grant:r', f'{who}:F'])
    else:
        os.chmod(path, 0o600)
        give_to_owner(path)


def yaml_text(pump, masked=False):
    values = {k: pump.get(k, '') for k in PUMP_KEYS}
    if masked:
        values['device_secret'] = mask(values['device_secret'])
        values['lan_prefix'] = '••••'
    values.update(OTHER_OPTIONS)
    # a JSON string or number is also valid YAML
    return ''.join(f'{k}: {json.dumps(v, ensure_ascii=False)}\n' for k, v in values.items())


def save(folder, pump):
    """Write all three files; returns the path of the one to paste into the add-on."""
    write_private(os.path.join(folder, JSON_FILE),
                  json.dumps({k: pump.get(k, '') for k in PUMP_KEYS}, indent=2) + '\n')
    write_private(os.path.join(folder, CREDS_FILE),
                  json.dumps({'PK': pump['product_key'], 'DN': pump['device_name'],
                              'DEVICE_SECRET': pump['device_secret'],
                              'LAN_PREFIX': pump['lan_prefix']}, indent=2) + '\n')
    path = os.path.join(folder, YAML_FILE)
    write_private(path, yaml_text(pump))
    return path


def load(folder):
    """A previously saved capture, or None."""
    try:
        with open(os.path.join(folder, JSON_FILE), encoding='utf-8') as f:
            d = json.load(f)
        if all(d.get(k) for k in ('product_key', 'device_name', 'device_secret', 'lan_prefix')):
            return d
    except (OSError, ValueError, AttributeError):
        pass
    return None
