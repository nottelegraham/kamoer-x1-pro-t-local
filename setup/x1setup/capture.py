# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Runs the repo's own secret-finder (secret-finder/find_secret.py) in-process,
for the owner's own pump, and never prints or stores what it captures except to
the private output file. See secret-finder/README.md for how the method works."""
import datetime, ipaddress, json, os, socket, ssl, threading, urllib.request

import find_secret                      # secret-finder/: hooks the MQTT decoder
import kamoer_capture_proxy as proxy    # secret-finder/: the TLS relay

_current = threading.local()
_found_from = {}
_original_extract = find_secret.extract
_original_resolve = proxy.resolve_honest


def _extract(info):
    already = find_secret.FOUND.is_set()
    _original_extract(info)
    if not already and find_secret.FOUND.is_set():
        if not find_secret.RESULT.get('LAN_PREFIX'):    # the add-on needs both
            find_secret.FOUND.clear()
            return
        _found_from['ip'] = getattr(_current, 'ip', '')


def _resolve(host):
    """Ask over HTTPS first, so our own hosts-file line can't loop the relay back."""
    for url in ('https://1.1.1.1/dns-query', 'https://8.8.8.8/resolve'):
        try:
            req = urllib.request.Request(f'{url}?name={host}&type=A',
                                         headers={'accept': 'application/dns-json'})
            with urllib.request.urlopen(req, timeout=4) as r:
                for a in json.load(r).get('Answer', []):
                    if a.get('type') == 1:
                        return a['data']
        except Exception:
            pass
    ip = _original_resolve(host)
    if not ipaddress.ip_address(ip).is_global:
        raise OSError('could not find the real address of ' + host)
    return ip


find_secret.extract = _extract
proxy.resolve_honest = _resolve


def ensure_cert(certfile, keyfile):
    """Throwaway self-signed certificate (no openssl needed)."""
    if os.path.exists(certfile) and os.path.exists(keyfile):
        return
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, 'KamoerLab'),
                      x509.NameAttribute(NameOID.COMMON_NAME, '*.aliyuncs.com')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=3650))
            .add_extension(x509.SubjectAlternativeName(
                [x509.DNSName(n) for n in ('*.aliyuncs.com', '*.iotgds.aliyuncs.com', '*.aliyun.com')]),
                critical=False)
            .sign(key, hashes.SHA256()))
    fd = os.open(keyfile, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))
    with open(certfile, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


class Capture:
    """One-time capture of the owner's own pump's startup message, per
    secret-finder/README.md Option 1/2. Only ever targets whatever address
    connects to our own listening socket — never scans or contacts other hosts."""

    def __init__(self, workdir, upstream=None):
        self.workdir, self.upstream = workdir, upstream
        self.servers = []
        self.stopping = threading.Event()
        self.seen = ''          # '', 'connected', 'reading', 'rejected', 'no_internet'
        self.error = ''

    def _log(self, *parts):
        # The underlying proxy logs every decoded message; we only keep the milestone.
        line = ' '.join(str(p) for p in parts)
        if line.startswith('[+] TLS up'):
            self.seen = 'reading'
        elif line.startswith('[!] TLS handshake'):
            self.seen = 'rejected'
        elif line.startswith('[!] upstream connect failed'):
            self.seen = 'no_internet'

    def start(self, address):
        find_secret.FOUND.clear()
        find_secret.RESULT.clear()
        _found_from.clear()
        self.stopping.clear()
        self.seen = ''
        cert = os.path.join(self.workdir, 'proxy_cert.pem')
        key = os.path.join(self.workdir, 'proxy_key.pem')
        ensure_cert(cert, key)
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.ctx.load_cert_chain(cert, key)
        try:
            self.ctx.set_ciphers(proxy.RSA_CIPHERS)
        except ssl.SSLError:
            self.ctx.set_ciphers('DEFAULT:@SECLEVEL=0')
        self.ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        self.listen(address)

    def listen(self, address):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if os.name != 'nt':
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(address)
            srv.listen(16)
        except OSError as e:
            srv.close()
            raise RuntimeError(f'Port {address[1]} is busy on this computer ({e}). '
                               'Close any MQTT broker (for example Mosquitto) and try again.')
        srv.settimeout(1)
        self.servers.append(srv)
        threading.Thread(target=self._accept, args=(srv,), daemon=True).start()
        return srv.getsockname()

    def _accept(self, srv):
        while not self.stopping.is_set():
            try:
                cli, addr = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            cli.settimeout(None)
            if not self.seen:
                self.seen = 'connected'
            threading.Thread(target=self._handle, args=(cli, addr), daemon=True).start()

    def _handle(self, cli, addr):
        _current.ip = addr[0]
        try:
            proxy.handle(cli, addr, self.ctx, self._log, addr[0], 1883, self.upstream)
        except Exception as e:
            self.error = type(e).__name__

    def result(self):
        """The captured details, or None."""
        if not find_secret.FOUND.is_set():
            return None
        r = find_secret.RESULT
        return {'product_key': r['PK'], 'device_name': r['DN'], 'device_secret': r['DEVICE_SECRET'],
                'lan_prefix': r['LAN_PREFIX'], 'pump_ip': _found_from.get('ip', '')}

    def stop(self):
        self.stopping.set()
        for s in self.servers:
            try:
                s.close()
            except OSError:
                pass
        self.servers = []
