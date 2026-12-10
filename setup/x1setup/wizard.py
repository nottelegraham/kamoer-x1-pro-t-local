# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""The five screens, as a small state machine the web page polls."""
import ipaddress, os, threading, time

from . import output
from .util import local_ip, mask, norm_mac

STEPS = ('check', 'hotspot', 'pump', 'capture', 'wifi', 'done')
BACKUP_AFTER = 90       # seconds with no pump connection before the second method
GIVE_UP_AFTER = 300


class Pumps:
    """Talks to the owner's own pump, through the repo's own provisioner and controller."""

    def detect(self, bind_ip):
        import provision
        provision.BIND_IP = bind_ip
        try:
            return isinstance(provision.detect(), dict)
        except OSError:
            return False

    def send_wifi(self, bind_ip, secret, ssid, password):
        import provision
        provision.BIND_IP = bind_ip
        provision.CREDS = {'DEVICE_SECRET': secret}
        r = provision.provision(ssid, password, secure=bool(password))
        return r.get('code') if isinstance(r, dict) else None

    def answers(self, host, pump):
        """True if the pump at this address accepts the captured secret."""
        import kamoerx1
        creds = {'PK': pump['product_key'], 'DN': pump['device_name'],
                 'DEVICE_SECRET': pump['device_secret'], 'LAN_PREFIX': pump['lan_prefix']}
        try:
            return kamoerx1.Pump(host, creds).auth_test()
        except (OSError, ValueError, TimeoutError):
            return False


class Wizard:
    def __init__(self, system, capture, folder, pumps=None):
        self.system, self.capture, self.folder = system, capture, folder
        self.pumps = pumps or Pumps()
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.step = 'check'
        self.busy = ''
        self.error = ''
        self.info = {}
        self.pump = {}
        self.path = ''
        self.saved = output.load(folder)

    # ---------- what the page sees (never the secret) ----------
    def state(self):
        pump = dict(self.pump)
        if pump.get('device_secret'):
            pump['device_secret'] = mask(pump['device_secret'])
        pump.pop('lan_prefix', None)
        return {'os': self.system.name, 'step': self.step, 'busy': self.busy, 'error': self.error,
                'info': self.info, 'pump': pump, 'file': self.path,
                'can_resume': bool(self.saved) and self.step == 'check'}

    def _go(self, step, **info):
        self.step, self.info, self.error, self.busy = step, info, '', ''

    def _background(self, busy, fn, *args):
        """Run one slow job at a time."""
        with self.lock:
            if self.busy:
                return False
            self.busy, self.error = busy, ''
            self.cancel.clear()

        def job():
            try:
                fn(*args)
            except Exception as e:
                self.error = str(e) or type(e).__name__
            finally:
                self.busy = ''
        threading.Thread(target=job, daemon=True).start()
        return True

    # ---------- actions the page can ask for ----------
    def action(self, name, data):
        allowed = {'check': 'check', 'start': 'check', 'resume': 'check', 'capture': 'capture',
                   'wifi': 'wifi', 'find': 'wifi'}
        if name == 'restart':
            self.cancel.set()
            self.capture.stop()
            self.system.redirect_off()
            self.system.leave_pump_network()
            self.system.stop_hotspot()
            self.pump, self.path, self.saved = {}, '', output.load(self.folder)
            self._go('check')
        elif name not in allowed or self.step != allowed[name]:
            return
        elif name == 'check':
            self._background('Checking this computer…', self._check)
        elif name == 'start':
            if self.info.get('ready'):
                self._background('Starting the hotspot…', self._hotspot)
        elif name == 'resume' and self.saved:
            self.pump = dict(self.saved)
            self._go('wifi', home_ssid=self.system.home_ssid())
        elif name == 'capture':
            self._background('', self._capture)
        elif name == 'wifi':
            ssid = str(data.get('ssid', '')).strip()
            password = str(data.get('password', ''))
            if not 1 <= len(ssid.encode()) <= 32:
                self.error = 'Type your home Wi-Fi name.'
            elif password and not 8 <= len(password) <= 63:
                self.error = 'A Wi-Fi password is 8 to 63 characters.'
            else:
                self._background('Looking for the pump’s hotspot…', self._provision, ssid, password)
        elif name == 'find':
            ip = str(data.get('ip', '')).strip()
            if ip:
                try:
                    if not ipaddress.ip_address(ip).is_private:
                        raise ValueError
                except ValueError:
                    self.error = 'That is not a home network address (like 192.168.1.40).'
                    return
            self._background('Looking for the pump on your network…', self._find, ip)

    # ---------- step 1 and 2 ----------
    def _check(self):
        items = self.system.check()
        self.info = {'items': items, 'ready': not any(level == 'fail' for level, _ in items)}

    def _hotspot(self):
        details = self.system.start_hotspot()
        self._go('hotspot', **details)
        self.busy = 'Waiting for the hotspot…'
        while not self.cancel.is_set():
            if self.system.hotspot_status():
                break
            time.sleep(2)
        else:
            return
        self._go('pump', **details)
        self.busy = 'Waiting for the pump to join…'
        while not self.cancel.is_set():
            if self.system.clients():
                break
            time.sleep(3)
        else:
            return
        self._go('capture', **details)
        self.busy = ''
        self._capture()

    # ---------- step 4 ----------
    def _capture(self):
        details = {k: v for k, v in self.info.items() if k in ('ssid', 'password')}
        self.info = dict(details, status='')
        self.busy = 'Turning on the redirect…'
        self.error = ''
        try:
            self.capture.start(self.system.listen_address())
            self.system.redirect_on()
            self.busy = 'Listening for the pump…'
            started = time.monotonic()
            backup = False
            result = None
            while not self.cancel.is_set():
                result = self.capture.result()
                if result:
                    break
                waited = time.monotonic() - started
                self.info = dict(details, status=self.capture.seen, backup=backup)
                if waited > BACKUP_AFTER and not backup and not self.capture.seen:
                    backup = True
                    self._backup()
                    started = time.monotonic()
                elif waited > GIVE_UP_AFTER:
                    raise RuntimeError(self._why_nothing(self.capture.seen))
                time.sleep(1)
            if not result:
                return
            time.sleep(2)           # let the pump finish starting up
        finally:
            self.capture.stop()
            self.system.redirect_off()
        ip = result.pop('pump_ip')
        result['pump_mac'] = norm_mac(self.system.mac_for_ip(ip))
        result['pump_host'] = ''
        self.pump = result
        self.path = output.save(self.folder, self.pump)     # saved at once, in case of a crash
        self.saved = dict(self.pump)
        self.system.stop_hotspot()
        self._go('wifi', home_ssid=self.system.home_ssid(), captured=True)

    def _backup(self):
        try:
            extra = getattr(self.system, 'backup_listen_address', lambda: None)()
            if extra:
                self.capture.listen(extra)
            self.system.backup_redirect_on()
        except Exception as e:
            self.error = 'The backup method could not start: ' + str(e)

    @staticmethod
    def _why_nothing(seen):
        if seen == 'rejected':
            return ('The pump refused the connection. Its firmware may now check certificates, '
                    'which this tool cannot get around.')
        if seen == 'no_internet':
            return 'This computer could not reach Kamoer’s server. Check its internet connection.'
        if seen:
            return 'The pump connected, but Kamoer’s server did not send the secret. Try again.'
        return ('The pump never connected. Check it is still on the hotspot, then try again and '
                'unplug it for a full 10 seconds. Antivirus software can also block this.')

    # ---------- step 5 ----------
    def _provision(self, ssid, password):
        previous = self.system.home_ssid()
        bind = ''
        try:
            deadline = time.monotonic() + 240
            joined = False
            while not self.cancel.is_set():
                bind = self.system.pump_network_ip()
                if bind and self.pumps.detect(bind):
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError('Could not reach the pump’s hotspot. Put the pump in setup '
                                       'mode, pick the KAMOER_ network in your Wi-Fi menu, then try again.')
                name = self.system.find_pump_network()
                if name and not joined:
                    self.system.join_pump_network(name, previous)
                    joined = True
                time.sleep(3)
            if self.cancel.is_set():
                return
            self.busy = 'Sending your Wi-Fi to the pump…'
            code = self.pumps.send_wifi(bind, self.pump['device_secret'], ssid, password)
            if code != 200:
                raise RuntimeError('The pump did not accept the Wi-Fi details'
                                   + (f' (code {code}).' if code is not None else '.')
                                   + ' Check the password and try again.')
        finally:
            self.system.leave_pump_network()
        self.busy = 'Looking for the pump on your network…'
        time.sleep(10)
        self._find('')

    def _find(self, typed_ip):
        deadline = time.monotonic() + (20 if typed_ip else 120)
        mac = self.pump.get('pump_mac', '')
        while not self.cancel.is_set():
            if typed_ip:
                candidates = [typed_ip]
            else:
                base = local_ip()
                near = self.system.neighbors(base) if base else {}
                candidates = [ip for ip, m in near.items() if m == mac]
                if not candidates and not mac:
                    candidates = list(near)
            for ip in candidates:
                if self.pumps.answers(ip, self.pump):
                    self._finish(ip)
                    return
            if time.monotonic() > deadline:
                break
            time.sleep(4)
        if not self.cancel.is_set():
            self.info['not_found'] = True
            raise RuntimeError('The pump was not found. Check it joined your 2.4 GHz Wi-Fi, '
                               'or type its address from your router.')

    def _finish(self, ip):
        self.pump['pump_host'] = ip
        if not self.pump.get('pump_mac'):
            self.pump['pump_mac'] = norm_mac(self.system.mac_for_ip(ip))
        self.path = output.save(self.folder, self.pump)
        self._go('done', preview=output.yaml_text(self.pump, masked=True))

    # ---------- the finished file ----------
    def full_text(self):
        return output.yaml_text(self.pump) if self.step == 'done' else ''

    def close(self):
        self.cancel.set()
        self.capture.stop()
        try:
            self.system.redirect_off()
            self.system.leave_pump_network()
            self.system.stop_hotspot()
        except Exception as e:
            print('Cleanup problem:', e)
