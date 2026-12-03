"""Holiday specials (Anthony 2026-12-02): an epic New Year's countdown at midnight on New Year's Eve, a
Christmas countdown at midnight on Christmas Eve, and special intermission patterns on Christmas and
New Year's. The music is made here from scratch (Auld Lang Syne and Jingle Bells are public domain
tunes; every sound is synthesised), and the lights are made from the same timeline, so every boom,
beep and bell has its light exactly with it.

Each midnight show is a "song" the ShowBox plays (pixel_preview/<key>.mp3 + data/shows/<name>...),
with midnight (the big moment) exactly MIDNIGHT_AT seconds into the music.

    python tools/kulp_holidays.py          -> builds both midnight shows + both holiday showcases
"""
import json, math, struct, subprocess, sys, wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kulp_setup as ks
import kulp_christmas_loop as base
from kulp_christmas_loop import W, H, yy, xx, au, a3, WARM, RED, GREEN, GOLD, SNOW, ease, T, A

APP = Path(__file__).resolve().parents[1]
SR = 44100
STEP = 0.05                              # light frames: 50 ms (20 per second), like the other songs
MIDNIGHT_AT = 60.0                       # seconds into the music when the clock strikes twelve
BLUE = np.array([0.1, 0.25, 0.95])
PURPLE = np.array([0.55, 0.08, 0.75])
SILVER = np.array([0.55, 0.6, 0.7])
FW_COLS = [RED, GREEN, GOLD, BLUE, PURPLE, SILVER, np.array([1.0, 0.3, 0.0])]

SPECIALS = {"newyear": "New Year Countdown (2026 show)", "xmasmid": "Christmas Midnight (2026 show)"}


# ============================================================ sound ============================================================
def tone_bell(f, dur, amp=1.0):
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for k, a, d in ((1, 1, 1.6), (2.0, 0.5, 2.2), (2.76, 0.35, 3.0), (5.4, 0.15, 5.0), (8.9, 0.06, 7.0)):
        out += a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * d / max(0.4, dur * 0.5))
    att = np.clip(t / 0.004, 0, 1)
    return out * att * amp * 0.5


def tone_pad(f, dur, amp=1.0):
    t = np.arange(int(dur * SR)) / SR
    env = np.clip(t / 0.25, 0, 1) * np.clip((dur - t) / 0.35, 0, 1)
    out = sum(a * np.sin(2 * np.pi * f * k * t + k) for k, a in ((1, 1), (2, 0.35), (3, 0.12), (1.003, 0.6)))
    return out * env * amp * 0.18


def tone_beep(f, dur=0.18, amp=1.0):
    t = np.arange(int(dur * SR)) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 9) * np.clip(t / 0.003, 0, 1) * amp * 0.6


def tick(amp=0.25):
    rng = np.random.default_rng(1)
    t = np.arange(int(0.03 * SR)) / SR
    return (rng.standard_normal(len(t)) * np.exp(-t * 250) + np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 180)) * amp


def lowpass(x, a):
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):                      # simple one-pole filter (short sounds only)
        acc += a * (x[i] - acc)
        y[i] = acc
    return y


def firework_sound(rng, big=1.0):
    """whistle up (0.8 s), then a boom and crackle; the boom is at 0.8 s"""
    up = 0.8
    t = np.arange(int(up * SR)) / SR
    f = 700 + 1300 * (t / up) ** 1.5
    whistle = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.07 * np.clip(t / 0.1, 0, 1) * (1 - t / up * 0.4)
    nb = int(1.8 * SR)
    tb = np.arange(nb) / SR
    noise = rng.standard_normal(nb)
    boom = lowpass(noise, 0.035) * np.exp(-tb * 3.2) * 3.0 * big
    thump = np.sin(2 * np.pi * (55 + 30 * np.exp(-tb * 8)) * tb) * np.exp(-tb * 5) * 0.6 * big
    crackle = np.zeros(nb)
    for _ in range(int(60 * big)):
        p = int(rng.uniform(0.15, 1.6) * SR)
        if p < nb - 200:
            crackle[p:p + 200] += rng.standard_normal(200) * np.exp(-np.arange(200) / 25) * rng.uniform(0.05, 0.18)
    out = np.zeros(int((up + 1.8) * SR))
    out[:len(whistle)] += whistle
    out[int(up * SR):int(up * SR) + nb] += boom + thump + crackle
    return out


def sleigh_shake(rng, dur=0.35, amp=0.25):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for _ in range(14):
        f = rng.uniform(2600, 7800)
        st = int(rng.uniform(0, dur * 0.6) * SR)
        tt = t[: n - st]
        out[st:] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 28) * rng.uniform(0.3, 1)
    return out * amp / 4


def mix(buf, snd, at):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(snd))
    buf[i:j] += snd[: j - i]


def midi_f(n):
    return 440.0 * 2 ** ((n - 69) / 12)


NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def nn(s):                                   # "C5" -> MIDI number
    return 12 * (int(s[-1]) + 1) + NOTE[s[0]] + (1 if "#" in s else 0)


# Auld Lang Syne (traditional, public domain), in C, quarter-note beats; pickup first
AULD = [("G4", 1),
        ("C5", 1.5), ("C5", .5), ("C5", 1), ("E5", 1), ("D5", 1.5), ("C5", .5), ("D5", 1), ("E5", .5), ("D5", .5),
        ("C5", 1.5), ("C5", .5), ("E5", 1), ("G5", 1), ("A5", 3), ("A5", 1),
        ("G5", 1.5), ("E5", .5), ("E5", 1), ("C5", 1), ("D5", 1.5), ("C5", .5), ("D5", 1), ("E5", .5), ("D5", .5),
        ("C5", 1.5), ("A4", .5), ("A4", 1), ("G4", 1), ("C5", 3), ("A5", 1),
        ("G5", 1.5), ("E5", .5), ("E5", 1), ("C5", 1), ("D5", 1.5), ("C5", .5), ("D5", 1), ("A5", 1),
        ("G5", 1.5), ("E5", .5), ("E5", 1), ("G5", 1), ("A5", 3), ("C6", 1),
        ("G5", 1.5), ("E5", .5), ("E5", 1), ("C5", 1), ("D5", 1.5), ("C5", .5), ("D5", 1), ("E5", .5), ("D5", .5),
        ("C5", 1.5), ("A4", .5), ("A4", 1), ("G4", 1), ("C5", 4)]
AULD_CHORDS = ["C", "G", "C", "F", "C", "G", "F", "C"] * 2           # one per bar
# Jingle Bells chorus (James Lord Pierpont, 1857, public domain), in C
JINGLE = [("E5", 1), ("E5", 1), ("E5", 2), ("E5", 1), ("E5", 1), ("E5", 2), ("E5", 1), ("G5", 1), ("C5", 1.5), ("D5", .5),
          ("E5", 4), ("F5", 1), ("F5", 1), ("F5", 1.5), ("F5", .5), ("F5", 1), ("E5", 1), ("E5", 1), ("E5", .5), ("E5", .5),
          ("E5", 1), ("D5", 1), ("D5", 1), ("E5", 1), ("D5", 2), ("G5", 2),
          ("E5", 1), ("E5", 1), ("E5", 2), ("E5", 1), ("E5", 1), ("E5", 2), ("E5", 1), ("G5", 1), ("C5", 1.5), ("D5", .5),
          ("E5", 4), ("F5", 1), ("F5", 1), ("F5", 1.5), ("F5", .5), ("F5", 1), ("E5", 1), ("E5", 1), ("E5", .5), ("E5", .5),
          ("G5", 1), ("G5", 1), ("F5", 1), ("D5", 1), ("C5", 4)]
JINGLE_CHORDS = ["C", "C", "C", "C", "F", "C", "D", "G", "C", "C", "C", "C", "F", "C", "G", "C"]
CHORD = {"C": [48, 52, 55], "G": [43, 47, 50], "F": [41, 45, 48], "D": [50, 54, 57], "Am": [45, 48, 52]}


def play_tune(buf, tune, chords, start, bpm, events, amp=1.0, bell_amp=1.0, pickup=1.0):
    """melody on bells + chords on a soft organ; returns the end time. Each melody note is added to
    events as ("note", time, pitch 0..1) so the lights can follow it."""
    beat = 60 / bpm
    t = start
    for n, d in tune:
        mix(buf, tone_bell(midi_f(nn(n)), max(0.6, d * beat * 1.6), 0.55 * bell_amp * amp), t)
        events.append(("note", t, (nn(n) - 55) / 30, d * beat))
        t += d * beat
    bar0 = start + pickup * beat
    for k, c in enumerate(chords):
        for m in CHORD[c]:
            mix(buf, tone_pad(midi_f(m), 4 * beat, 0.9 * amp), bar0 + k * 4 * beat)
            mix(buf, tone_pad(midi_f(m + 12), 4 * beat, 0.35 * amp), bar0 + k * 4 * beat)
        events.append(("bar", bar0 + k * 4 * beat, k, 4 * beat))
    return t


def write_mp3(buf, key):
    buf = buf / max(1e-6, np.abs(buf).max()) * 0.89
    wav = APP / "data" / "shows" / f"{key}.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype("<i2").tobytes())
    mp3 = APP / "pixel_preview" / f"{key}.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "2", "-b:a", "160k", str(mp3)], check=True)
    wav.unlink()
    return mp3


# ============================================================ lights ============================================================
class Fireworks:
    """rockets rise up a tree strand and burst into falling sparks; each burst also flashes an arch
    and a house light. Times come from the same event list as the sound."""

    def __init__(self, rng):
        self.rng, self.list = rng, []

    def add(self, t_launch, col, big=1.0):
        r = self.rng
        x = r.uniform(1, W - 2)
        y = r.uniform(0.55, 0.92) * (H - 1)
        n = int(45 * big)
        ang = r.uniform(0, 2 * np.pi, n)
        sp = r.uniform(0.4, 1.0, n) * 22 * (0.8 + 0.4 * big)
        self.list.append({"t0": t_launch, "x": x, "y": y, "col": col, "ang": ang, "sp": sp,
                          "arch": int(r.integers(0, 3)), "tap": int(r.integers(0, 6)), "big": big})

    def draw(self, t, tree, arch, lv):
        for f in self.list:
            dt = t - f["t0"]
            if dt < 0 or dt > 3.2:
                continue
            if dt < 0.8:                                      # the rocket climbing
                y = f["y"] * (dt / 0.8) ** 0.8
                xi = int(round(f["x"]))
                ys = np.arange(H)
                trail = np.clip(1 - (y - ys) / 6, 0, 1) * (ys <= y)
                tree[xi] += trail[:, None] * GOLD * 0.6
                continue
            b = dt - 0.8                                       # the burst
            fade = max(0, 1 - b / 2.2) ** 1.6
            px = f["x"] + np.cos(f["ang"]) * f["sp"] * b * 0.22    # strands are further apart than pixels
            py = f["y"] + np.sin(f["ang"]) * f["sp"] * b - 9 * b * b
            ok = (px >= 0) & (px <= W - 1) & (py >= 0) & (py <= H - 1)
            for xi, yi in zip(np.round(px[ok]).astype(int), np.round(py[ok]).astype(int)):
                tree[xi, yi] += f["col"] * fade * 1.1
            if b < 0.25:                                       # the flash at the centre
                tree[int(round(f["x"])), max(0, int(f["y"]) - 2):int(f["y"]) + 3] += 1.0
            arch[f["arch"]] += f["col"] * max(0, 1 - b / 1.2) * 0.9
            lv[f["tap"]] = max(lv[f["tap"]], 10 * max(0, 1 - b / 1.0))
            if f["big"] > 1.2:
                lv[2] = max(lv[2], 10 * max(0, 1 - b / 1.5))


def render(dur, fn):
    n = int(dur / STEP)
    f901 = np.zeros((n, 901, 3), np.uint8)
    lanes = np.zeros((6, int(dur / 0.025)), np.uint8)
    for i in range(n):
        t = i * STEP
        tree = np.zeros((W, H, 3))
        arch = np.zeros((3, 100, 3))
        lv = [0.0] * 6
        fn(t, tree, arch, lv)
        f901[i, 300:300 + W * H] = (np.clip(tree, 0, 1) * 255).astype(np.uint8).reshape(W * H, 3)
        f901[i, 0:300] = (np.clip(arch, 0, 1) * 255).astype(np.uint8).reshape(300, 3)
        star = min(10, max(0, lv[2]))
        f901[i, 900] = int(star / 10 * 204)
        lanes[:, i * 2:i * 2 + 2] = np.clip(np.round(lv), 0, 10).astype(np.uint8)[:, None]
    return f901, lanes


def save_show(key, f901, lanes, mp3, dur):
    name = SPECIALS[key]
    steps = len(f901)
    raw = b"PIXX" + struct.pack("<IHH", steps, int(STEP * 1000), 901 * 3) + f901.tobytes()
    (APP / "data" / "shows" / f"{name}_pixels.bin").write_bytes(raw)
    show = {"version": 1, "name": name, "song": mp3.name, "stepMs": 25, "durationMs": int(dur * 1000),
            "composer": "tools/kulp_holidays.py", "midnight_s": MIDNIGHT_AT,
            "lanes": [{"name": f"TapTap {c + 1}", "device": "taptap1", "channel": c + 1, "color": "#ffcc66",
                       "levels": lanes[c].tolist()} for c in range(6)]}
    (APP / "data" / "shows" / f"{name}.json").write_text(json.dumps(show), encoding="utf-8")
    print(f"{key}: {dur:.0f} s, midnight at {MIDNIGHT_AT:.0f} s -> {mp3.name}")


# ============================================================ New Year ============================================================
def build_newyear():
    rng = np.random.default_rng(2027)
    ev = []
    fw_times = []                                         # (launch time, colour, size)
    # the music
    bpm = 96
    beat = 60 / bpm
    auld1 = MIDNIGHT_AT + 3.0
    auld_len = sum(d for _, d in AULD) * beat
    auld2 = auld1 + auld_len + beat
    finale = auld2 + auld_len + 0.5
    dur = finale + 16
    buf = np.zeros(int(dur * SR))
    for s in range(int(MIDNIGHT_AT) - 10):                 # the last minute: a soft clock ticking ...
        mix(buf, tick(0.12 + 0.18 * s / 50), s)
    for m, a in ((48, .5), (55, .4), (60, .35), (62, .25), (64, .3)):          # ... and a rising glow
        t = np.arange(int(50 * SR)) / SR
        mix(buf, np.sin(2 * np.pi * midi_f(m) * t) * (t / 50) ** 2 * a * 0.25, 0)
    for k in range(10):                                    # 10, 9, 8 ... 1 - each beep higher
        mix(buf, tone_beep(midi_f(64 + k), 0.4, 0.9), MIDNIGHT_AT - 10 + k)
        mix(buf, tone_beep(midi_f(76 + k), 0.4, 0.4), MIDNIGHT_AT - 10 + k)
    for m in (36, 48, 55, 60, 64, 67, 72):                 # MIDNIGHT: a huge chord
        mix(buf, tone_bell(midi_f(m), 5, 0.6), MIDNIGHT_AT)
        mix(buf, tone_pad(midi_f(m), 3.5, 1.4), MIDNIGHT_AT)
    for k in range(9):                                     # and a sky full of fireworks
        fw_times.append((MIDNIGHT_AT - 0.8 + k * 0.33, FW_COLS[k % len(FW_COLS)], 1.6 if k < 3 else 1.1))
    play_tune(buf, AULD, AULD_CHORDS, auld1, bpm, ev, amp=0.8)
    play_tune(buf, AULD, AULD_CHORDS, auld2, bpm, ev, amp=1.0, bell_amp=1.2)
    for e in ev:                                           # a firework every two bars of the song
        if e[0] == "bar" and e[2] % 2 == 1:
            fw_times.append((e[1] - 0.8, FW_COLS[int(rng.integers(0, len(FW_COLS)))], 1.0))
    for k in range(26):                                    # the grand finale
        tt = finale + k * 0.45 + rng.uniform(0, 0.2)
        fw_times.append((tt, FW_COLS[k % len(FW_COLS)], 1.7 if k in (8, 17, 25) else 1.1))
    for t0, col, big in fw_times:
        mix(buf, firework_sound(rng, big) * (0.9 if t0 > MIDNIGHT_AT else 1.0), t0)
    mp3 = write_mp3(buf, "newyear")

    fw = Fireworks(rng)
    for t0, col, big in fw_times:
        fw.add(t0, col, big)
    notes = [e for e in ev if e[0] == "note"]

    def frame(t, tree, arch, lv):
        if t < MIDNIGHT_AT - 10:                          # the last minute: the tree is a clock, the gold
            left = 1 - t / (MIDNIGHT_AT - 10)             # drains from the top as the seconds go
            top = int(left * H)
            p = 1 - (t % 1)
            tree[:, :top] = GOLD * (0.35 + 0.15 * p ** 3)
            tree[:, max(0, top - 1):top] += GOLD * 0.4 * p
            arch[:] = SILVER * (0.08 + 0.3 * p ** 4)      # the arches tick with the clock
            lv[:] = [1 + 3 * p ** 4] * 6
            lv[2] = 3 + 4 * p ** 4
        elif t < MIDNIGHT_AT:                             # 10 ... 1: one band of the tree goes out each second
            k = int(t - (MIDNIGHT_AT - 10))
            p = 1 - ((t - (MIDNIGHT_AT - 10)) % 1)
            bands = 10 - k
            tree[:, :bands * 5] = GOLD * (0.35 + 0.6 * p ** 2)
            arch[k % 3] = np.array([1.0, 0.85, 0.6]) * p ** 2
            for c in range(6):
                lv[c] = 10 * p if c < (10 - k) * 6 // 10 + 1 else 0
            lv[2] = 10 * p
        else:                                             # HAPPY NEW YEAR
            m = t - MIDNIGHT_AT
            if m < 1.2:                                   # the whole display flashes white-gold
                tree[:] = np.array([1.0, 0.85, 0.55]) * (1 - m / 1.2)
                arch[:] = np.array([1.0, 0.85, 0.55]) * (1 - m / 1.2)
                lv[:] = [10] * 6
            # glitter under everything
            g = rng.random((W, H)) < 0.05
            tree[g] += GOLD * 0.35
            for e in notes:                              # the song's melody lights the tree, low notes low
                if e[1] <= t < e[1] + e[3]:
                    y = int(np.clip(e[2], 0, 1) * (H - 8))
                    tree[:, y:y + 8] += GOLD * 0.35 * (1 - (t - e[1]) / e[3])
            hue = (au * 3 + t * 0.25) % 1                 # the arches: a slow rainbow of party colours
            cols = np.stack([FW_COLS[int(h * 6) % 6] for h in hue]) * 0.25
            arch += cols[None]
            lv[2] = max(lv[2], 6 + 2 * math.sin(t * 3))   # the star twinkles all through the celebration
            if t > finale - 2:
                lv[:] = [max(v, 4) for v in lv]
        fw.draw(t, tree, arch, lv)

    f901, lanes = render(dur, frame)
    save_show("newyear", f901, lanes, mp3, dur)


# ============================================================ Christmas midnight ============================================================
def build_xmasmid():
    rng = np.random.default_rng(1225)
    ev = []
    bpm = 120
    beat = 60 / bpm
    j1 = MIDNIGHT_AT + 2.5
    jl = sum(d for _, d in JINGLE) * beat
    j2 = j1 + jl + beat
    end = j2 + jl
    dur = end + 9
    buf = np.zeros(int(dur * SR))
    shakes = []
    for k in range(int((MIDNIGHT_AT - 10) / 1.5)):         # the last minute: sleigh bells coming closer
        t = k * 1.5 + rng.uniform(0, 0.4)
        shakes.append(t)
        mix(buf, sleigh_shake(rng, 0.4, 0.05 + 0.35 * (t / 50) ** 2), t)
    t = np.arange(int(50 * SR)) / SR
    for m, a in ((52, .3), (59, .25), (64, .25)):           # a soft starry pad
        mix(buf, np.sin(2 * np.pi * midi_f(m) * t) * (0.3 + 0.7 * t / 50) * a * 0.2, 0)
    for k in range(10):                                     # 10 ... 1 on church-bell dings
        mix(buf, tone_bell(midi_f(67 + [0, 2, 4, 5, 7, 9, 11, 12, 14, 16][k]), 1.2, 0.7), MIDNIGHT_AT - 10 + k)
    for m in (36, 48, 55, 60, 64, 67, 72, 76):               # MIDNIGHT: it's Christmas!
        mix(buf, tone_bell(midi_f(m), 6, 0.55), MIDNIGHT_AT)
        mix(buf, tone_pad(midi_f(m), 3, 1.2), MIDNIGHT_AT)
    for k in range(10):
        mix(buf, sleigh_shake(rng, 0.4, 0.5), MIDNIGHT_AT + k * 0.25)
    play_tune(buf, JINGLE, JINGLE_CHORDS, j1, bpm, ev, amp=0.85, pickup=0)
    play_tune(buf, JINGLE, JINGLE_CHORDS, j2, bpm, ev, amp=1.0, bell_amp=1.2, pickup=0)
    for k in range(int((end - j1) / beat)):                 # sleigh bells on every beat of Jingle Bells
        mix(buf, sleigh_shake(rng, 0.3, 0.22), j1 + k * beat)
    for m in (48, 55, 60, 64, 67, 72):                       # big ending
        mix(buf, tone_bell(midi_f(m), 6, 0.5), end)
    mp3 = write_mp3(buf, "xmasmid")
    notes = [e for e in ev if e[0] == "note"]
    bars = [e for e in ev if e[0] == "bar"]
    flakes = rng.random((140, 3))                           # x, phase, speed

    def frame(t, tree, arch, lv):
        if t < MIDNIGHT_AT - 10:                            # snow falling, the sleigh crosses the arches
            sky = np.array([0.0, 0.01, 0.06])
            tree[:] = sky
            for fx, ph, spd in flakes:
                y = (1 - ((t * (0.04 + spd * 0.05) + ph) % 1)) * (H - 1)
                tree[int(fx * (W - 1)), int(y)] += SNOW * 0.9
            pos = t / (MIDNIGHT_AT - 10)
            head = pos * 299
            d = head - np.arange(300)
            trail = np.where(d >= 0, np.clip(1 - d / 30, 0, 1) ** 2, 0)
            arch.reshape(300, 3)[:] = trail[:, None] * GOLD * 0.7
            arch.reshape(300, 3)[int(head)] = RED
            near = [s for s in shakes if 0 <= t - s < 0.4]
            lv[:] = [1 + (4 if near else 0) * pos] * 6
            lv[2] = 2 + 3 * pos
        elif t < MIDNIGHT_AT:                               # 10 ... 1: the tree fills from the bottom
            k = int(t - (MIDNIGHT_AT - 10))
            p = 1 - ((t - (MIDNIGHT_AT - 10)) % 1)
            for b in range(k + 1):
                tree[:, b * 5:(b + 1) * 5] = (RED if b % 2 == 0 else GREEN) * (0.5 + 0.4 * (b == k) * p)
            arch[k % 3] = GOLD * p ** 2
            for c in range(min(6, k // 2 + 1)):
                lv[c] = 6 + 4 * p
            lv[2] = 10 * p if k < 9 else 10
        else:                                               # MERRY CHRISTMAS
            m = t - MIDNIGHT_AT
            if m < 2.5:                                     # a golden starburst pours down from the star
                fill = 1 - ease(m / 2.5)
                lit = yy[None, :] >= fill
                tree[:] = lit[..., None] * GOLD * (0.9 - 0.3 * m / 2.5)
                arch[:] = GOLD * (1 - m / 2.5) * 0.9
                lv[:] = [10] * 6
            else:
                bar = max([b for b in bars if b[1] <= t], key=lambda b: b[1], default=None)
                k = bar[2] if bar else 0
                c1, c2 = (RED, GREEN) if k % 2 == 0 else (GREEN, RED)
                tree[:] = np.where((np.arange(W)[:, None] % 2 == 0)[..., None], c1, c2) * 0.3
                for e in notes:                             # each bell note rings a tier of the tree
                    if e[1] <= t < e[1] + max(0.25, e[3]):
                        y = int(np.clip(e[2], 0, 1) * (H - 10))
                        tree[:, y:y + 10] += GOLD * 0.8 * (1 - (t - e[1]) / max(0.25, e[3]))
                bpos = ((t - j1) / beat) if t >= j1 else 0
                head = (bpos / 16 % 1) * 299                # the sleigh crosses the arches every 4 bars
                d = head - np.arange(300)
                trail = np.where(d >= 0, np.clip(1 - d / 40, 0, 1) ** 2, 0)
                arch.reshape(300, 3)[:] = np.tile(c2 * 0.15, (300, 1)) + trail[:, None] * GOLD * 0.8
                p = 1 - (bpos % 1)
                for c in range(6):
                    lv[c] = 4 + 6 * p if int(bpos) % 6 == c else 4
                lv[2] = 8 + 2 * p
                if t > end:                                 # the ending: everything glows, then fades
                    f = max(0, 1 - (t - end) / 8)
                    tree[:] = (GOLD * 0.6 + RED * 0.2) * f
                    arch[:] = RED * 0.6 * f
                    lv[:] = [10 * f] * 6

    f901, lanes = render(dur, frame)
    save_show("xmasmid", f901, lanes, mp3, dur)


# ============================================================ intermission showcases ============================================================
def holiday_sets():
    """the holiday intermission parts, as {set name: [(seconds, part function), ...]}"""
    import kulp_christmas_shuffle as sh
    rng = np.random.default_rng(31)

    def champagne(t, st):
        """golden champagne bubbles rise up the tree and pop at the top; the star sparkles"""
        b = st.setdefault("b", [])
        if rng.random() < 0.5:
            b.append([rng.integers(0, W), 0.0, 0.4 + rng.random() * 0.5])
        tree = np.tile(GOLD * 0.08, (W, H, 1))
        keep = []
        for q in b:
            q[1] += q[2] / 20
            if q[1] < 1:
                keep.append(q)
                tree[int(q[0]), int(q[1] * (H - 1))] += np.array([1.0, 0.85, 0.5]) * 0.8
        st["b"] = keep
        arch = GOLD * (0.25 + 0.15 * np.sin(au * 12 - t * 2))[:, None]
        return T(tree), A(arch[None]), [3, 3, 7 + 3 * (rng.random() < 0.2), 3, 3, 3]

    def glitter(t, st):
        """gold and silver glitter all over, the arches shimmering in turn"""
        tree = np.where((rng.random((W, H)) < 0.5)[..., None], GOLD, SILVER) * (rng.random((W, H, 1)) ** 4)
        arch = np.zeros((3, 100, 3))
        k = int(t / 1.5) % 3
        arch[k] = SILVER * (rng.random((100, 1)) ** 3)
        lv = [2] * 6
        lv[int(t * 2) % 6] = 8
        return T(tree), A(arch), lv

    fwst = {}

    def little_fireworks(t, st):
        fwk = st.setdefault("fw", Fireworks(rng))
        if not fwk.list or t - fwk.list[-1]["t0"] > 1.6:
            fwk.add(t, FW_COLS[int(rng.integers(0, len(FW_COLS)))], 0.8)
        tree = np.tile(np.array([0.0, 0.0, 0.03]), (W, H, 1))
        arch = np.zeros((3, 100, 3))
        lv = [1.0] * 6
        fwk.draw(t, tree, arch, lv)
        return T(np.clip(tree, 0, 1)), A(np.clip(arch, 0, 1)), lv

    def christmas_morning(t, st):
        """sunrise on Christmas morning: warm light rises up the tree, twinkles wake up, the star last"""
        tw = st.setdefault("tw", rng.random((W, H)) * 6.28)
        rise = ease(t / 9)
        lit = np.clip((rise * 1.2 - yy[None, :]) * 4, 0, 1)
        twk = 0.6 + 0.4 * np.sin(tw + t * 2)
        tree = (lit * twk)[..., None] * (WARM * 1.2 + GOLD * 0.2)
        arch = (WARM * 1.1 * rise)[None, None] * np.ones((3, 100, 1))
        return T(tree), A(arch), [2 + 6 * rise] * 2 + [10 if t > 9 else 2] + [2 + 6 * rise] * 3

    def unwrap_presents(t, st):
        """a giant present: the tree wrapped red with a gold ribbon, the ribbon pulls, it bursts open"""
        tree = np.tile(RED * 0.55, (W, H, 1))
        tree[W // 2] = GOLD * 0.8
        tree[:, H // 2 - 1:H // 2 + 1] = GOLD * 0.8
        lv = [5] * 6
        if t > 6:
            p = ease((t - 6) / 3)
            sp = st.setdefault("s", rng.random((W, H)))
            tree = np.where((sp < p)[..., None], np.where((sp < p * 0.6)[..., None], GOLD, GREEN) * 0.7, tree)
            lv = [5 + 5 * p] * 6
        arch = np.where(((np.arange(100) // 8) % 2 == 0)[:, None], RED, GOLD) * 0.5
        return T(tree), A(arch[None]), lv

    for fn, sec in ((champagne, 18), (glitter, 16), (little_fireworks, 20), (christmas_morning, 14), (unwrap_presents, 14)):
        fn.__doc__ = fn.__doc__ or ""
    pick = lambda names, src: [(s, fn) for s, fn, *_ in src if fn.__name__ in names]
    loopp = base.PARTS
    shp = sh.PARTS
    first = pick(["lighting_up"], loopp)
    last = pick(["finale"], loopp)
    xmas = (first + [(14, christmas_morning)] + pick(["santas_sleigh"], shp) + [(14, unwrap_presents)]
            + pick(["stacking_presents"], loopp) + pick(["cc_holiday_twist"], shp) + pick(["jingle_bells"], loopp)
            + pick(["snow_globe"], shp) + pick(["tree_grows"], shp) + pick(["shooting_stars"], loopp)
            + pick(["fireplace"], shp) + pick(["wreath_ripples"], loopp) + last)
    ny = (first + [(18, champagne), (20, little_fireworks), (16, glitter)] + pick(["shooting_stars"], loopp)
          + [(18, champagne)] + pick(["northern_lights"], loopp) + [(20, little_fireworks)]
          + pick(["classic_chase"], shp) + [(16, glitter), (20, little_fireworks)] + last)
    return {"christmas-day": xmas, "new-years": ny}


def build_showcases():
    for name, parts in holiday_sets().items():
        base.build(name, parts)


if __name__ == "__main__":
    what = sys.argv[1:] or ["newyear", "xmasmid", "showcases"]
    if "newyear" in what:
        build_newyear()
    if "xmasmid" in what:
        build_xmasmid()
    if "showcases" in what:
        build_showcases()
