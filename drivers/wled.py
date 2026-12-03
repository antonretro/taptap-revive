"""RGB strips running WLED (open-source firmware for cheap ESP32/ESP8266
controllers). Uses DDP realtime over UDP port 4048.

Each studio channel = one segment of the strip (opts["leds_per_channel"]),
lit in that channel's colour (opts["colors"], hex list) at the level's
brightness. Simple to start; per-LED effects can come later.
"""
import socket

from .base import Driver

DEFAULT_COLORS = ["#ff2a2a", "#ff9a00", "#ffe600", "#22dd55", "#1aa3ff", "#b44bff"]


def _hex(c):
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


class WledDriver(Driver):
    kind = "wled"

    def __init__(self, dev_id, name, channels=6, opts=None):
        super().__init__(dev_id, name, channels or 6, opts)
        self.ip = self.opts.get("ip", "")
        self.per = int(self.opts.get("leds_per_channel", 10))
        cols = self.opts.get("colors") or DEFAULT_COLORS
        self.colors = [_hex(cols[i % len(cols)]) for i in range(self.channels)]
        self.sock = None
        self.levels = [0] * self.channels
        self.seq = 0

    async def connect(self):
        if not self.ip:
            self.error = "no IP set"
            return
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.connected = True
        self.error = ""

    async def send_changes(self, changes):
        for ch, lv in changes:
            self.levels[ch - 1] = lv
        data = bytearray()
        for i, lv in enumerate(self.levels):
            r, g, b = self.colors[i]
            k = lv / 10
            data += bytes((int(r * k), int(g * k), int(b * k))) * self.per
        self.seq = (self.seq % 15) + 1
        hdr = bytes((0x41, self.seq, 0x01, 0x01)) + (0).to_bytes(4, "big") + len(data).to_bytes(2, "big")
        self.sock.sendto(hdr + data, (self.ip, 4048))

    async def close(self):
        self.connected = False
        if self.sock:
            self.sock.close()
            self.sock = None
