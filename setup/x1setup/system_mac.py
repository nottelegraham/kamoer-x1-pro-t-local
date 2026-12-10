# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""macOS side: Internet Sharing (switched on by the owner), pf, Wi-Fi."""
import re, subprocess, time

from . import hosts
from .util import run, norm_mac, parse_arp

PROXY_PORT = 18883
# macOS's main pf rules already evaluate "com.apple/*", so our own anchor under it
# works without reloading (and risking) the Mac's other firewall rules.
ANCHOR = 'com.apple/sentinel_x1_setup'
BRIDGE = 'bridge100'
LEASES = '/var/db/dhcpd_leases'


def parse_leases(text):
    out = []
    for block in re.findall(r'\{(.*?)\}', text, re.S):
        fields = dict(re.findall(r'^\s*(\w+)=(.*?)\s*$', block, re.M))
        mac = norm_mac(fields.get('hw_address', '').split(',', 1)[-1])
        if mac and fields.get('ip_address'):
            out.append({'ip': fields['ip_address'], 'mac': mac})
    return out


def wifi_device():
    out = run(['networksetup', '-listallhardwareports'])[1]
    m = re.search(r'Hardware Port: (?:Wi-Fi|AirPort)\s+Device: (\w+)', out)
    return m.group(1) if m else 'en0'


def bridge_ip():
    m = re.search(r'\binet (\d+\.\d+\.\d+\.\d+)', run(['ifconfig', BRIDGE])[1])
    return m.group(1) if m else ''


class MacSystem:
    name = 'mac'
    manual_hotspot = True

    def __init__(self, undo):
        self.undo = undo
        self.gateway_ip = '192.168.2.1'
        self._listen = ('127.0.0.1', PROXY_PORT)

    def check(self):
        route = run(['route', '-n', 'get', 'default'])[1]
        m = re.search(r'interface: (\w+)', route)
        if not m:
            return [('fail', 'No internet connection. Plug in a network cable (or an iPhone by USB).')]
        if m.group(1) == wifi_device():
            return [('fail', 'This Mac gets its internet over Wi-Fi. Plug in a network cable, a USB-C '
                             'Ethernet adapter or an iPhone by USB, then check again.')]
        return [('ok', 'Wired internet found')]

    def start_hotspot(self):
        return {}           # the owner does this in System Settings

    def hotspot_status(self):
        ip = bridge_ip()
        if ip:
            self.gateway_ip = ip
        return bool(ip)

    def clients(self):
        arp = parse_arp(run(['arp', '-an', '-i', BRIDGE])[1])
        found = {m: ip for ip, m in arp.items() if ip != self.gateway_ip}
        try:
            with open(LEASES, encoding='utf-8', errors='replace') as f:
                # leases outlive the connection, so only count ones that are also live
                for lease in parse_leases(f.read()):
                    if lease['mac'] in found:
                        found[lease['mac']] = lease['ip']
        except OSError:
            pass
        return [{'mac': m, 'ip': ip} for m, ip in found.items()]

    def mac_for_ip(self, ip):
        for c in self.clients():
            if c['ip'] == ip:
                return c['mac']
        try:
            with open(LEASES, encoding='utf-8', errors='replace') as f:
                for lease in parse_leases(f.read()):
                    if lease['ip'] == ip:
                        return lease['mac']
        except OSError:
            pass
        return ''

    # ---- redirect ----
    def listen_address(self):
        rules = run(['pfctl', '-sn'])[1]
        if 'com.apple/*' in rules:
            self._listen = ('127.0.0.1', PROXY_PORT)
        else:                                   # custom pf setup: use the hosts file instead
            self._listen = (self.gateway_ip, 1883)
        return self._listen

    def redirect_on(self):
        if self._listen[0] != '127.0.0.1':
            self._hosts_on()
            return
        run(['sysctl', '-w', 'net.inet.ip.forwarding=1'])
        rule = (f'rdr pass on {BRIDGE} inet proto tcp from any to any port 1883 '
                f'-> 127.0.0.1 port {PROXY_PORT}\n')
        self.undo.add('pf', token='')
        code, out = run(['pfctl', '-a', ANCHOR, '-f', '-'], input=rule)
        if code:
            raise RuntimeError('Could not set the redirect: ' + out.strip())
        m = re.search(r'Token\s*:\s*(\d+)', run(['pfctl', '-E'])[1])
        self.undo.add('pf', token=m.group(1) if m else '')

    def _hosts_on(self):
        self.undo.add('hosts')
        hosts.add(self.gateway_ip)
        run(['dscacheutil', '-flushcache'])
        run(['killall', '-HUP', 'mDNSResponder'])

    def backup_redirect_on(self):
        """Hosts-file route. Needs the proxy on the gateway's port 1883 as well."""
        self._hosts_on()

    def backup_listen_address(self):
        return (self.gateway_ip, 1883) if self._listen[0] == '127.0.0.1' else None

    def redirect_off(self):
        self.undo.run(('pf', 'hosts'))

    def stop_hotspot(self):
        pass                # the owner switches Internet Sharing off

    # ---- pump hotspot ----
    def home_ssid(self):
        out = run(['networksetup', '-getairportnetwork', wifi_device()])[1]
        m = re.search(r'Network: (.+?)\s*$', out, re.M)
        return m.group(1) if m else ''

    def find_pump_network(self):
        return ''           # recent macOS hides network names; the owner picks it in the Wi-Fi menu

    def join_pump_network(self, ssid, previous):
        run(['networksetup', '-setairportnetwork', wifi_device(), ssid])

    def pump_network_ip(self):
        out = run(['ipconfig', 'getifaddr', wifi_device()])[1].strip()
        return out if re.fullmatch(r'192\.168\.4\.\d+', out) and out != '192.168.4.1' else ''

    def leave_pump_network(self):
        dev = wifi_device()
        # turning Wi-Fi off and on makes macOS rejoin the known home network
        run(['networksetup', '-setairportpower', dev, 'off'])
        time.sleep(2)
        run(['networksetup', '-setairportpower', dev, 'on'])

    def neighbors(self, base_ip):
        net = base_ip.rsplit('.', 1)[0]
        procs = [subprocess.Popen(['ping', '-c', '1', '-t', '1', f'{net}.{i}'],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                 for i in range(1, 255)]
        time.sleep(2.5)
        for p in procs:
            if p.poll() is None:
                p.kill()
        return {ip: m for ip, m in parse_arp(run(['arp', '-an'])[1]).items() if ip.startswith(net + '.')}


def undo_step(kind, data):
    if kind == 'pf':
        run(['pfctl', '-a', ANCHOR, '-F', 'all'])
        token = str(data.get('token', ''))
        if token.isdigit():
            run(['pfctl', '-X', token])       # releases only our own "enable"
    elif kind == 'hosts':
        hosts.remove()
        run(['dscacheutil', '-flushcache'])
        run(['killall', '-HUP', 'mDNSResponder'])
