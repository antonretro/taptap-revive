"""Intermission patterns on the Kulp, shuffled for real (Anthony 2026-12-02): one random clip after
another from the night's set (tools/kulp_pattern_clips.py), never the same family twice in a row,
none of the last few again, each blended into the next over 1.5 s. Pixels go out live (DDP) and the
TapTap house lights + star follow the clip.
"""
import json, random, socket, struct, threading, time

import numpy as np

import kulp_setup as ks

CLIPS = ks.ROOT / "data" / "clips"
# colour versions (Anthony 2026-12-02): patterns that aren't pictures sometimes come out in other colours
_L = np.array([0.3, 0.5, 0.2])
VARIANTS = {
    "swap":   np.array([[0, 1, 0], [1, 0, 0], [0, 0, 1]], float),        # red <-> green
    "cool":   np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float),        # red->green->blue->red
    "warm":   np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float),
    "icy":    np.outer([0.55, 0.8, 1.0], _L) * 1.6,
    "gold":   np.outer([1.0, 0.65, 0.15], _L) * 1.6,
    "pink":   np.outer([1.0, 0.25, 0.55], _L) * 1.6,
    "purple": np.outer([0.6, 0.15, 1.0], _L) * 1.6,
}
KEEP_COLOURS = {"picture", "smileys", "bigsmiley", "cat", "blackcat", "holy", "nativity", "reindeer", "houses",
                "story", "christmas", "cocoa", "decorating", "stacking", "unwrap", "wreath", "fishtank"}
ORIGINAL_CHANCE = 0.45
FPS = 30
XF = int(1.5 * FPS)


class PatternPlayer:
    def __init__(self, star_getter):
        self.star = star_getter
        self.thread, self.stop_flag = None, threading.Event()
        self.state = {"set": None, "clip": None}
        self.cache = {}                                  # clip -> (frames laid out for the ports, levels, family)
        self.setup_key = None
        self.recent = []

    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def stop(self):
        self.stop_flag.set()
        if self.thread:
            self.thread.join(timeout=3)
        self.state.update(set=None, clip=None)

    def play(self, set_name):
        self.stop()
        self.stop_flag = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(set_name, self.stop_flag), daemon=True)
        self.thread.start()

    def _load(self, name, setup, variant=None):
        key = json.dumps(setup, sort_keys=True)
        if key != self.setup_key:                        # the ports changed: lay every clip out again
            self.cache, self.setup_key = {}, key
        ck = (name, variant)
        if ck not in self.cache:
            raw = (CLIPS / f"{name}.bin").read_bytes()
            n, ms, bps = struct.unpack("<IHH", raw[4:12])
            f901 = np.frombuffer(raw[12:], np.uint8).reshape(n, bps // 3, 3)
            meta = json.loads((CLIPS / f"{name}.json").read_text())
            f901 = ks.fit_tree(f901, setup, wide=meta.get("wide", False))   # fit 10 or 12 strands
            if variant in VARIANTS:                      # a colour version
                f901 = np.clip(f901.astype(np.float32) @ VARIANTS[variant].T.astype(np.float32), 0, 255).astype(np.uint8)
            frames = ks.layout(lambda p: ks.prop_slice(f901, p), setup)
            if len(self.cache) > 8:                      # keep memory small on the Kulp
                self.cache.pop(next(iter(self.cache)))
            self.cache[ck] = (frames, np.array(meta["levels"], float), meta.get("family", name))
        return self.cache[ck]

    def _variant(self, name):
        try:
            fam = json.loads((CLIPS / f"{name}.json").read_text()).get("family", name)
        except Exception:
            return None
        if fam in KEEP_COLOURS or random.random() < ORIGINAL_CHANCE:
            return None
        return random.choice(list(VARIANTS))

    def _pick(self, names, last_family):
        fams = {}
        for n in names:
            try:
                fams[n] = json.loads((CLIPS / f"{n}.json").read_text()).get("family", n)
            except Exception:
                fams[n] = n
        keep = max(0, min(6, len(names) - 2))
        ok = [n for n in names if n not in self.recent[-keep:] and fams[n] != last_family] if keep else names
        choice = random.choice(ok or names)
        self.recent = (self.recent + [choice])[-12:]
        return choice

    def _run(self, set_name, stop):
        try:
            names = json.loads((CLIPS / "sets.json").read_text())[set_name]
        except Exception:
            names = json.loads((CLIPS / "sets.json").read_text())["christmas-shuffle"]
        setup = ks.check(ks.load())
        host = ks.kulp().split("//")[1]
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        star = self.star()
        self.state["set"] = set_name
        seq, fam = 0, None
        cur = self._pick(names, None)
        fr, lv, fam = self._load(cur, setup, self._variant(cur))
        i, nxt_t = 0, time.time()
        nxt = None
        while not stop.is_set():
            self.state["clip"] = cur
            n = len(fr)
            if i >= n - XF - 2 * FPS and nxt is None:    # choose + load the next clip 2 s before the blend
                nn = self._pick(names, fam)
                var = self._variant(nn)
                nxt = (nn + (f" ({var})" if var else ""),) + self._load(nn, setup, var)
            if nxt is not None and i >= n - XF:
                k = i - (n - XF)
                a = (k + 1) / (XF + 1)
                _, fr2, lv2, _ = nxt
                buf = (fr[min(i, n - 1)] * (1 - a) + fr2[k] * a).astype(np.uint8).tobytes()
                levels = lv[min(i, n - 1)] * (1 - a) + lv2[k] * a
            else:
                buf = fr[i].tobytes()
                levels = lv[i]
            for off in range(0, len(buf), 1440):
                seq = seq % 15 + 1
                ch = buf[off:off + 1440]
                fl = 0x40 | (0x01 if off + 1440 >= len(buf) else 0)
                sock.sendto(bytes([fl, seq, 1, 1]) + off.to_bytes(4, "big") + len(ch).to_bytes(2, "big") + ch, (host, 4048))
            star.set_all([int(round(v)) for v in levels])
            i += 1
            if i >= n:                                   # the blend has carried us into the next clip
                cur, fr, lv, fam = nxt
                i, nxt = XF, None
            nxt_t += 1 / FPS
            time.sleep(max(0.0, nxt_t - time.time()))
            if time.time() - nxt_t > 0.3:
                nxt_t = time.time()
        self.state.update(set=None, clip=None)
