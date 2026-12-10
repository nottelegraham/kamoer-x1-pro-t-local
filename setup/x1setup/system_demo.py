# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Pretend computer and pump for --demo: click through every screen, change nothing."""
import time


class DemoSystem:
    def __init__(self, name='windows'):
        self.name = name
        self.manual_hotspot = name == 'mac'
        self.joined = 0

    def check(self):
        time.sleep(1)
        return [('ok', 'This computer can make a hotspot'), ('ok', 'Internet connection found')]

    def start_hotspot(self):
        time.sleep(1)
        return {} if self.manual_hotspot else {'ssid': 'SentinelSetup', 'password': 'demo-pass-42'}

    def hotspot_status(self):
        time.sleep(3)
        return True

    def clients(self):
        self.joined += 1
        return [{'ip': '192.168.137.23', 'mac': 'a0:b1:c2:00:00:01'}] if self.joined % 3 == 0 else []

    def mac_for_ip(self, ip):
        return 'a0:b1:c2:00:00:01'

    def listen_address(self):
        return ('127.0.0.1', 0)

    def redirect_on(self):
        pass

    def backup_redirect_on(self):
        pass

    def redirect_off(self):
        pass

    def stop_hotspot(self):
        pass

    def join_pump_network(self, ssid, previous):
        pass

    def leave_pump_network(self):
        pass

    def home_ssid(self):
        return 'MyHomeWiFi'

    def find_pump_network(self):
        return 'KAMOER_DEMO'

    def pump_network_ip(self):
        time.sleep(2)
        return '192.168.4.2'

    def neighbors(self, base_ip):
        return {'192.168.1.40': 'a0:b1:c2:00:00:01'}


class DemoCapture:
    seen = ''

    def start(self, address):
        self.at = time.monotonic()
        self.seen = ''

    def listen(self, address):
        pass

    def stop(self):
        pass

    def result(self):
        waited = time.monotonic() - self.at
        self.seen = 'reading' if waited > 6 else ''
        if waited < 9:
            return None
        return {'product_key': 'a1ArHZrSOGC', 'device_name': 'DEMOPUMP0001',
                'device_secret': '0123456789abcdef0123456789abcdef',
                'lan_prefix': 'demoprefix', 'pump_ip': '192.168.137.23'}


class DemoPumps:
    def detect(self, bind_ip):
        return True

    def send_wifi(self, bind_ip, secret, ssid, password):
        time.sleep(2)
        return 200

    def answers(self, host, pump):
        return True
