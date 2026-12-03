"""The tree's star, which is plugged into TapTap channel 3 (Anthony 2026-12-02), joining in with
the Kulp effects, songs and games. Only channel 3 is used; the other TapTap channels stay off.

    star = Star()            # connects in the background
    star.play(curve, fps)    # loop a 0..10 level curve in step with a Kulp effect / song
    star.set(level)          # one level now (games)
    star.off()
"""
import asyncio, json, struct, sys, threading, time
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
STAR_CH = 3


def _taptap_opts():
    try:
        for d in json.loads((APP / "data" / "devices.json").read_text()):
            if d.get("kind") == "taptap":
                return dict(d.get("opts", {}))
    except Exception:
        pass
    return {"ip": "10.0.0.7", "transport": "live"}


class Star:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.drv = None
        self.curve, self.fps, self.t0, self.loop_it = None, 10, 0.0, True
        self.all6 = None                     # (frames, 6) levels: a showcase drives every TapTap channel
        self.direct = None                   # 6 levels set from outside (a song following the ShowBox)
        self.level = 0
        self.ok = False
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._main())

    async def _main(self):
        from drivers.taptap import TapTapDriver
        self.drv = TapTapDriver("taptap1", "TapTap", 6, _taptap_opts())
        while True:
            try:
                if not self.drv.connected:
                    await self.drv.connect()
                    self.ok = self.drv.connected
                lvl = self.level
                if self.curve is not None:
                    i = int((time.time() - self.t0) * self.fps)
                    if self.loop_it:
                        i %= len(self.curve)
                    lvl = int(self.curve[i]) if i < len(self.curve) else 0
                levels = [0] * 6
                levels[STAR_CH - 1] = lvl
                if self.direct is not None:
                    levels = list(self.direct)
                elif self.all6 is not None:
                    i = int((time.time() - self.t0) * self.fps)
                    if self.loop_it:
                        i %= len(self.all6)
                    levels = [int(v) for v in self.all6[i]] if i < len(self.all6) else [0] * 6
                await self.drv.set_levels(levels)
            except Exception:
                self.ok = False
            await asyncio.sleep(0.05)

    def play(self, curve, fps, loop=True):
        self.all6 = None
        self.direct = None
        self.curve, self.fps, self.t0, self.loop_it = np.asarray(curve, int), fps, time.time(), loop

    def play_all(self, levels6, fps, loop=False):
        """showcases: every TapTap channel follows a timeline (frames x 6, levels 0..10)"""
        self.curve = None
        self.direct = None
        self.all6, self.fps, self.t0, self.loop_it = np.asarray(levels6, int), fps, time.time(), loop

    def set_all(self, levels6):
        """all 6 TapTap channels, now (a song player following the ShowBox clock calls this ~30x/s)"""
        self.curve = None
        self.all6 = None
        self.direct = [max(0, min(10, int(v))) for v in levels6]

    def set(self, level):
        self.curve = None
        self.all6 = None
        self.direct = None
        self.level = max(0, min(10, int(level)))

    def off(self):
        self.set(0)


def _read_fseq(path):
    raw = Path(path).read_bytes()
    off, = struct.unpack("<H", raw[4:6])
    ch, steps, ms = struct.unpack("<IIH", raw[10:20])
    return np.frombuffer(raw[off:off + ch * steps], np.uint8).reshape(steps, ch), ms


def curve_for_effect(name):
    """star level 0..10 over an effect: bright when the effect reaches the top of the tree
    (top 8 lights of the 50-light design), with a soft glow (2) the rest of the time"""
    if name == "wiring-test":                      # blink once a second
        return np.array(([10] * 20 + [0] * 20) * 12), 40
    data, ms = _read_fseq(APP / "data" / "fseq" / f"fx-{name}.fseq")
    px = data[:, :150].reshape(len(data), 50, 3).astype(float)
    top = px[:, 42:].max(axis=2).mean(axis=1) / 255
    lvl = np.clip(2 + top * 14, 0, 10).round()
    return lvl, round(1000 / ms)


def song_taptap(show_name, key=None):
    """the song's own TapTap part (its 6 lanes) for every house channel, with channel 3 swapped for
    the star (pixel 900 of the song's design), as (frames x 6, fps). Shows are 25 ms steps."""
    shows = APP / "data" / "shows"
    lanes_show = {"carol": "Carol of the Bells - David Foster (2026 show)"}.get(key, show_name)
    sj = json.loads((shows / f"{lanes_show}.json").read_text(encoding="utf-8"))
    L = np.array([l["levels"] for l in sj["lanes"][:6]], float).T            # (steps, 6) at stepMs
    fps = round(1000 / sj["stepMs"])
    star, sfps = curve_for_song(show_name)
    idx = (np.arange(len(L)) / fps * sfps).astype(int).clip(0, len(star) - 1)
    L[:, STAR_CH - 1] = star[idx]
    return L.round().astype(int), fps


def curve_for_song(show_name):
    """the star in each song's own design (pixel 900 of the show), as 0..10"""
    raw = (APP / "data" / "shows" / f"{show_name}_pixels.bin").read_bytes()
    steps, ms, bps = struct.unpack("<IHH", raw[4:12])
    star = np.frombuffer(raw[12:], np.uint8).reshape(steps, bps // 3, 3)[:, 900].astype(float)
    return np.clip(star.max(axis=1) / 204 * 10, 0, 10).round(), round(1000 / ms)
