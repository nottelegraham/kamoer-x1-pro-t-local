# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""The local web page: localhost only, behind a random path, for the owner's own browser."""
import json, secrets, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import resource

IDLE_QUIT = 15 * 60         # page closed: stop and put the computer's settings back
FILES = {'': ('index.html', 'text/html; charset=utf-8'), 'logo.svg': ('logo.svg', 'image/svg+xml')}
CSP = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
       "img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'")


def show_in_folder(path):
    if sys.platform == 'win32':
        subprocess.Popen(['explorer.exe', '/select,', path])
    else:
        subprocess.Popen(['open', '-R', path])


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, wizard, port=0):
        super().__init__(('127.0.0.1', port), Handler)
        self.wizard = wizard
        self.token = secrets.token_urlsafe(18)
        self.last_seen = time.monotonic()
        self.host = f'127.0.0.1:{self.server_address[1]}'
        self.url = f'http://{self.host}/{self.token}/'

    def watch_idle(self):
        def loop():
            while True:
                time.sleep(20)
                if time.monotonic() - self.last_seen > IDLE_QUIT:
                    self.shutdown()
                    return
        threading.Thread(target=loop, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body=b'', ctype='application/json'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', CSP)
        self.end_headers()
        self.wfile.write(body)

    def _route(self):
        """The part of the path after the server's random token, or None."""
        prefix = f'/{self.server.token}/'
        if self.headers.get('Host') != self.server.host or not self.path.startswith(prefix):
            return None
        return self.path[len(prefix):]

    def do_GET(self):
        route = self._route()
        if route is None:
            return self._send(404)
        self.server.last_seen = time.monotonic()
        if route == 'api/state':
            return self._send(200, self.server.wizard.state())
        if route == 'api/file':
            text = self.server.wizard.full_text()
            if not text:
                return self._send(404)
            return self._send(200, text.encode(), 'application/x-yaml; charset=utf-8')
        if route in FILES:
            name, ctype = FILES[route]
            with open(resource('ui', name), 'rb') as f:
                return self._send(200, f.read(), ctype)
        self._send(404)

    def do_POST(self):
        route = self._route()
        # A page on another site cannot set a custom header on a request to us.
        if route is None or self.headers.get('X-Sentinel') != '1' or not route.startswith('api/action/'):
            return self._send(404)
        self.server.last_seen = time.monotonic()
        try:
            length = int(self.headers.get('Content-Length') or 0)
            data = json.loads(self.rfile.read(length) or b'{}') if 0 < length <= 4096 else {}
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        self.server.wizard.action(route[len('api/action/'):], data)
        if route == 'api/action/open-folder':
            show_in_folder(self.server.wizard.path or self.server.wizard.folder)
        self._send(200, self.server.wizard.state())
