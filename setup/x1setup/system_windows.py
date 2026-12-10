# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Windows side: Mobile Hotspot, hosts file, firewall, Wi-Fi."""
import json, os, re, secrets, subprocess, tempfile, time
from xml.sax.saxutils import escape

from . import hosts, resource
from .util import run, norm_mac, parse_arp

HOTSPOT_IP = '192.168.137.1'
RULE = 'Sentinel X1 Setup'
SSID = 'SentinelSetup'


def new_password():
    alphabet = 'abcdefghjkmnpqrstuvwxyz23456789'   # no 0/o/1/l/i
    return ''.join(secrets.choice(alphabet) for _ in range(10))


def hotspot(action, ssid='', key='', band='', was_on=False, need_key=False):
    env = dict(os.environ, X1_SSID=ssid, X1_KEY=key, X1_BAND=band,
               X1_WAS_ON='1' if was_on else '0', X1_NEED_KEY='1' if need_key else '0')
    code, out = run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                     '-File', resource('hotspot.ps1'), '-Action', action], timeout=90, env=env)
    for line in reversed(out.strip().splitlines()):
        if line.startswith('{'):
            try:
                return json.loads(line)
            except ValueError:
                break
    return {'ok': False, 'error': 'exception', 'detail': 'Windows hotspot control did not answer'}


def wifi_interface():
    """(connected SSID, channel) of the PC's Wi-Fi, or ('', 0)."""
    code, out = run(['netsh', 'wlan', 'show', 'interfaces'])
    ssid = re.search(r'^\s*SSID\s*:\s*(.+?)\s*$', out, re.M)
    channel = re.search(r'^\s*(?:Channel|Kanal|Canal)\s*:\s*(\d+)', out, re.M)
    return (ssid.group(1) if ssid else ''), (int(channel.group(1)) if channel else 0)


class WindowsSystem:
    name = 'windows'
    gateway_ip = HOTSPOT_IP
    manual_hotspot = False

    def __init__(self, undo):
        self.undo = undo
        self.password = new_password()
        self._divert = None

    # ---- step 1 ----
    def check(self):
        items = []
        st = hotspot('status')
        if st.get('ok'):
            items.append(('ok', 'This PC can make a hotspot'))
            items.append(('ok', 'Internet connection found'))
        elif st.get('error') == 'no_internet':
            items.append(('fail', 'No internet connection. Connect this PC to the internet.'))
        elif st.get('error') == 'not_capable':
            items.append(('fail', f"Windows says this PC cannot make a hotspot ({st.get('detail')}). "
                                  'Check that Wi-Fi is switched on.'))
        else:
            items.append(('fail', 'Could not check the hotspot: ' + str(st.get('detail', ''))))
        ssid, channel = wifi_interface()
        if channel > 14:
            items.append(('warn', 'This PC is on 5 GHz Wi-Fi. If the pump cannot see the hotspot, '
                                  'plug in a network cable or switch the PC to 2.4 GHz Wi-Fi.'))
        return items

    # ---- step 2 ----
    def start_hotspot(self):
        before = hotspot('status', need_key=True)
        if before.get('ok'):
            self.undo.add('hotspot', ssid=before.get('ssid', ''), key=before.get('key', ''),
                          band=before.get('band', ''), was_on=bool(before.get('on')))
        r = hotspot('start', ssid=SSID, key=self.password)
        if not r.get('ok'):
            raise RuntimeError('Windows could not start the hotspot: ' + str(r.get('detail') or r.get('error')))
        return {'ssid': SSID, 'password': self.password}

    def hotspot_status(self):
        r = hotspot('status')
        if r.get('ok') and not r.get('on'):          # Windows power saving switched it off
            r = hotspot('start', ssid=SSID, key=self.password)
        return bool(r.get('ok') and r.get('on'))

    def clients(self):
        """Devices on the hotspot: [{'ip', 'mac'}]."""
        r = hotspot('status')
        arp = parse_arp(run(['arp', '-a'])[1])
        by_mac = {m: ip for ip, m in arp.items() if ip.startswith('192.168.137.')}
        found = {}
        for c in r.get('clients') or []:
            mac = norm_mac(c.get('mac'))
            if mac:
                found[mac] = c.get('ip') or by_mac.get(mac, '')
        return [{'mac': m, 'ip': ip} for m, ip in found.items()]

    def mac_for_ip(self, ip):
        for c in self.clients():
            if c['ip'] == ip:
                return c['mac']
        return parse_arp(run(['arp', '-a'])[1]).get(ip, '')

    # ---- step 4: send the pump's MQTT to this PC ----
    def listen_address(self):
        return (HOTSPOT_IP, 1883)

    def redirect_on(self):
        self.undo.add('firewall')
        run(['netsh', 'advfirewall', 'firewall', 'delete', 'rule', f'name={RULE}'])
        code, out = run(['netsh', 'advfirewall', 'firewall', 'add', 'rule', f'name={RULE}', 'dir=in',
                         'action=allow', 'protocol=TCP', 'localport=1883', f'localip={HOTSPOT_IP}'])
        if code:
            raise RuntimeError('Could not open the firewall: ' + out.strip())
        self.undo.add('hosts')
        hosts.add(HOTSPOT_IP)
        run(['ipconfig', '/flushdns'])

    def backup_redirect_on(self):
        """If the pump ignored the hosts-file name, rewrite its packets (WinDivert)."""
        from .divert import Redirect
        if self._divert is None:
            self._divert = Redirect(HOTSPOT_IP)
            self._divert.start()

    def redirect_off(self):
        if self._divert:
            self._divert.stop()
            self._divert = None
        self.undo.run(('hosts', 'firewall'))

    def stop_hotspot(self):
        self.undo.run(('hotspot',))

    # ---- step 5: join the pump's own hotspot, then go home ----
    def home_ssid(self):
        return wifi_interface()[0]

    def find_pump_network(self):
        code, out = run(['netsh', 'wlan', 'show', 'networks'])
        m = re.search(r'^\s*SSID\s+\d+\s*:\s*(KAMOER[^\r\n]*?)\s*$', out, re.M | re.I)
        return m.group(1) if m else ''

    def join_pump_network(self, ssid, previous):
        x = escape(ssid)
        profile = ('<?xml version="1.0"?><WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1">'
                   f'<name>{x}</name><SSIDConfig><SSID><name>{x}</name></SSID></SSIDConfig>'
                   '<connectionType>ESS</connectionType><connectionMode>manual</connectionMode>'
                   '<MSM><security><authEncryption><authentication>open</authentication>'
                   '<encryption>none</encryption><useOneX>false</useOneX></authEncryption></security></MSM>'
                   '</WLANProfile>')
        self.undo.add('wifi', previous=previous, pump=ssid)
        with tempfile.TemporaryDirectory() as d:
            file = os.path.join(d, 'pump.xml')
            with open(file, 'w', encoding='utf-8') as f:
                f.write(profile)
            run(['netsh', 'wlan', 'add', 'profile', f'filename={file}', 'user=current'])
        run(['netsh', 'wlan', 'connect', f'name={ssid}', f'ssid={ssid}'])

    def pump_network_ip(self):
        """This PC's address on the pump's hotspot (192.168.4.x), if joined."""
        code, out = run(['netsh', 'interface', 'ipv4', 'show', 'addresses', 'name=Wi-Fi'])
        m = re.search(r'(192\.168\.4\.\d+)(?!/)', out)
        return m.group(1) if m and m.group(1) != '192.168.4.1' else ''

    def leave_pump_network(self):
        self.undo.run(('wifi',))

    # ---- step 6: find the pump at home ----
    def neighbors(self, base_ip):
        net = base_ip.rsplit('.', 1)[0]
        procs = []
        for i in range(1, 255):
            procs.append(subprocess.Popen(['ping', '-n', '1', '-w', '700', f'{net}.{i}'],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          creationflags=0x08000000))
        time.sleep(2.5)
        for p in procs:
            if p.poll() is None:
                p.kill()
        return {ip: m for ip, m in parse_arp(run(['arp', '-a'])[1]).items() if ip.startswith(net + '.')}


def undo_step(kind, data):
    if kind == 'hosts':
        hosts.remove()
        run(['ipconfig', '/flushdns'])
    elif kind == 'firewall':
        run(['netsh', 'advfirewall', 'firewall', 'delete', 'rule', f'name={RULE}'])
    elif kind == 'hotspot':
        r = hotspot('restore', ssid=str(data.get('ssid', '')), key=str(data.get('key', '')),
                    band=str(data.get('band', '')), was_on=bool(data.get('was_on')))
        if not r.get('ok'):
            hotspot('stop')
    elif kind == 'wifi':
        pump, previous = str(data.get('pump', '')), str(data.get('previous', ''))
        if pump.upper().startswith('KAMOER'):
            run(['netsh', 'wlan', 'delete', 'profile', f'name={pump}'])
        if previous:
            run(['netsh', 'wlan', 'connect', f'name={previous}'])
