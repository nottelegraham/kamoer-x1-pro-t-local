# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Windows backup for the pump's own MQTT redirect, the same job pf does on a
Mac (see secret-finder/redirect.sh): used only if the hosts-file route didn't
reach the pump. Re-addresses the owner's own pump's packets on port 1883 so
they arrive at this tool's capture listener instead, and addresses the replies
back so the pump sees the server name it asked for."""
import threading

from .util import run


class Redirect:
    def __init__(self, gateway):
        self.gateway = gateway
        self.original = {}              # (pump ip, pump port) -> server the pump wanted
        self.handles = []

    def start(self):
        import pydivert
        net = self.gateway.rsplit('.', 1)[0]
        code, out = run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
                         f'(Get-NetIPAddress -IPAddress {self.gateway}).InterfaceIndex'])
        index = int(out.strip())
        incoming = pydivert.WinDivert(
            f'ip and tcp.DstPort == 1883 and ip.SrcAddr >= {net}.2 and ip.SrcAddr <= {net}.254 '
            f'and ip.DstAddr != {self.gateway}', layer=pydivert.Layer.NETWORK_FORWARD)
        replies = pydivert.WinDivert(
            f'outbound and ip and tcp.SrcPort == 1883 and ip.SrcAddr == {self.gateway} '
            f'and ip.DstAddr >= {net}.2 and ip.DstAddr <= {net}.254')
        for handle in (incoming, replies):
            handle.open()
            self.handles.append(handle)
        threading.Thread(target=self._incoming, args=(incoming, replies, index, pydivert),
                         daemon=True).start()
        threading.Thread(target=self._replies, args=(replies,), daemon=True).start()

    def _incoming(self, handle, sender, index, pydivert):
        while True:
            try:
                p = handle.recv()
            except Exception:
                if not handle.is_open:
                    return
                continue
            self.original[(p.src_addr, p.src_port)] = p.dst_addr
            p.dst_addr = self.gateway
            try:
                sender.send(pydivert.Packet(bytearray(p.raw), interface=index,
                                            direction=pydivert.Direction.INBOUND))
            except Exception:
                pass

    def _replies(self, handle):
        while True:
            try:
                p = handle.recv()
            except Exception:
                if not handle.is_open:
                    return
                continue
            wanted = self.original.get((p.dst_addr, p.dst_port))
            if wanted:
                p.src_addr = wanted
            try:
                handle.send(p)
            except Exception:
                pass

    def stop(self):
        for handle in self.handles:
            try:
                handle.close()
            except Exception:
                pass
        self.handles = []
