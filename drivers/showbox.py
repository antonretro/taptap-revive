"""ShowBox (WiiMu/LinkPlay based) - 6 on/off outlets over TCP.

See docs/PROTOCOL.md. getStatus tells us firmware + uart_pass_port.
New firmware (> 3.0): 20-byte LE header 0x20189618, len, zeros + ASCII cmd.
Old firmware (<= 3.0): bare text to port 959.
"""
import asyncio
import json
import re
import struct
import time
from contextlib import suppress

import aiohttp

from .base import Driver, log


class ShowBoxDriver(Driver):
    kind = "showbox"
    dimmable = False

    def __init__(self, dev_id, name, channels=6, opts=None):
        super().__init__(dev_id, name, channels or 6, opts)
        self.ip = self.opts.get("ip", "")
        self.writer = None
        self.reader = None
        self.old = False
        self._receiver = None
        self._switched = [float('-inf')] * self.channels

    async def _receive(self):
        # Consume unsolicited MCU status so the socket cannot back up.
        try:
            while await self.reader.read(4096):
                pass
            self.error = 'ShowBox closed the connection'
        except Exception as e:
            self.error = str(e)
        finally:
            self.connected = False

    async def set_levels(self, levels):
        async with self._lock:
            if not self.connected:
                return
            now = time.monotonic()
            dwell = max(0, float(self.opts.get('min_switch_ms', 250))) / 1000
            threshold = int(self.opts.get('on_threshold', 1))
            changes = []
            for i, value in enumerate(levels[:self.channels]):
                value = 10 if int(value) > 0 and int(value) >= threshold else 0
                if self.last[i] != value and now-self._switched[i] >= dwell:
                    changes.append((i+1, value))
            if not changes:
                return
            try:
                await self.send_changes(changes)
                for ch, value in changes:
                    self.last[ch-1] = value
                    self._switched[ch-1] = now
            except Exception as e:
                self.error = str(e)
                await self.close()

    async def blackout(self):
        # Explicit stop bypasses cue filtering.
        async with self._lock:
            if self.connected:
                await self.send_changes([(ch, 0) for ch in range(1, self.channels+1)])
                self.last = [0] * self.channels
                self._switched = [time.monotonic()] * self.channels

    async def connect(self):
        await self.close()
        if not self.ip:
            self.error = "no IP set"
            return
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(f"http://{self.ip}/httpapi.asp?command=getStatus",
                                 timeout=aiohttp.ClientTimeout(total=5)) as r:
                    st = json.loads(await r.text())
            m = re.search(r"\d+(\.\d+)?", str(st.get("firmware", "0")))
            self.old = (float(m.group(0)) if m else 0.0) <= 3.0
            self.channels = min(self.channels, 6 if self.old else 3)
            port = 959 if self.old else int(st.get("uart_pass_port") or 8899)
            self.reader, self.writer = await asyncio.wait_for(
                asyncio.open_connection(self.ip, port), 5)
            self.opts["port"] = port
            self.opts["firmware"] = st.get("firmware")
            self.connected = True
            self.error = ""
            self.last = [None] * self.channels
            self._switched = [float('-inf')] * self.channels
            if self.opts.get("start_mode", True):
                self._send("MCU+PAS+SET+MODE+START&", "FFAA MODE START BB")
                await self.writer.drain()
            self._receiver = asyncio.create_task(self._receive())
        except Exception as e:
            await self.close()
            self.connected = False
            self.error = f"connect failed: {e}"
            log.warning("ShowBox %s: %s", self.ip, e)

    def _send(self, new_cmd, old_cmd):
        if self.old:
            self.writer.write(old_cmd.encode())
        else:
            p = new_cmd.encode()
            self.writer.write(struct.pack("<III", 0x20189618, len(p), 0) + b"\0" * 8 + p)

    async def send_changes(self, changes):
        for ch, lv in changes:
            w = "ON" if lv > 0 else "OFF"
            self._send(f"MCU+PAS+SET+RELAY+{ch:02d}+{w}&", f"FFAA RELAY {ch:02d} {w} BB")
        await self.writer.drain()

    async def close(self):
        self.connected = False
        if self._receiver is not None:
            self._receiver.cancel()
            with suppress(asyncio.CancelledError):
                await self._receiver
            self._receiver = None
        if self.writer is not None:
            self.writer.close()
            with suppress(Exception):
                await self.writer.wait_closed()
            self.writer = None
