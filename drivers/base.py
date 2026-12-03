"""Base class for every light controller Anton Light Studio can drive.

A driver owns N channels. The engine calls set_levels() up to 40 times a
second with a full list of levels (0-10). Drivers send only what changed.
"""
import asyncio
import logging
import time

log = logging.getLogger("als")


class Driver:
    kind = "base"
    max_level = 10          # 0..max_level brightness steps
    dimmable = True

    def __init__(self, dev_id, name, channels, opts=None):
        self.id = dev_id
        self.name = name
        self.channels = channels
        self.opts = opts or {}
        self.connected = False
        self.error = ""
        self.last = [None] * channels      # last level actually sent
        self.latency_ms = float(self.opts.get("latency_ms", 0))
        self._lock = asyncio.Lock()
        self.last_send_ms = None

    def info(self):
        return {
            "id": self.id, "name": self.name, "kind": self.kind,
            "channels": self.channels, "dimmable": self.dimmable,
            "connected": self.connected, "error": self.error,
            "latency_ms": self.latency_ms, "opts": self.opts,
            "last_send_ms": self.last_send_ms,
        }

    async def connect(self):
        self.connected = True

    async def close(self):
        self.connected = False

    async def set_levels(self, levels):
        async with self._lock:
            await self._set_levels(levels)

    async def _set_levels(self, levels):
        """levels: list of ints 0..10, one per channel."""
        changes = []
        for i, lv in enumerate(levels[: self.channels]):
            lv = max(0, min(10, int(lv)))
            if not self.dimmable:
                lv = 10 if lv >= int(self.opts.get("on_threshold", 1)) else 0
            if self.last[i] != lv:
                changes.append((i + 1, lv))
        if changes and self.connected:
            try:
                began = time.monotonic()
                await self.send_changes(changes)
                self.last_send_ms = round((time.monotonic()-began)*1000,2)
                for ch, lv in changes:
                    self.last[ch-1] = lv
            except Exception as e:  # keep the show running if one box drops
                self.error = str(e)
                self.connected = False
                log.warning("%s send failed: %s", self.name, e)
                self.last = [None] * self.channels

    async def send_changes(self, changes):
        """changes: list of (channel 1-based, level 0..10)."""
        raise NotImplementedError

    async def blackout(self):
        await self.set_levels([0] * self.channels)
