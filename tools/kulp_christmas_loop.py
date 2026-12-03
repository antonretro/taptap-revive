"""Non-stop Christmas loop (Anthony 2026-12-02: "keep them going, more variations, more kinds").
~6 minutes, 14 soft Christmassy parts that blend into each other, then it starts again - forever,
until Lights off. Tree (10 x 50 as one picture) + 3 arches + the star and house lights on the TapTap.

    python tools/kulp_christmas_loop.py   -> uploads showcase-christmas-loop-kulp.fseq + TapTap timeline
"""
import json, math, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kulp_setup as ks

APP = Path(__file__).resolve().parents[1]
FPS = 30
W, H = 10, 50
rng = np.random.default_rng(25)
yy = np.arange(H) / (H - 1)
xx = np.arange(W) / (W - 1)
au = np.arange(100) / 99
a3 = np.arange(300) / 299

WARM = np.array([1.0, 0.62, 0.28]) * 0.55
RED = np.array([0.85, 0.05, 0.05])
GREEN = np.array([0.03, 0.55, 0.12])
GOLD = np.array([1.0, 0.55, 0.05])
SNOW = np.array([0.55, 0.62, 0.75]) * 0.6
SKY = np.array([0.0, 0.02, 0.07])
BULBS = [RED, GREEN, np.array([0.1, 0.25, 0.9]), np.array([1.0, 0.35, 0.0]), GOLD]   # vintage C9 colours


def ease(p):
    p = min(1, max(0, p))
    return p * p * (3 - 2 * p)


def T(v):   # tree helper: broadcast to (W, H, 3)
    return np.broadcast_to(v, (W, H, 3)).astype(np.float32)


def A(v):   # arches helper: (3, 100, 3)
    return np.broadcast_to(v, (3, 100, 3)).astype(np.float32)


PARTS = []


def part(secs):
    def deco(fn):
        PARTS.append((secs, fn))
        return fn
    return deco


@part(16)
def lighting_up(t, st):
    tw = st.setdefault("tw", rng.random((W, H)) * 6.28)
    glow = ease(t / 6)
    twk = 0.55 + 0.45 * np.sin(tw + t * (1.2 + (tw % 1)))
    tree = twk[..., None] * WARM * glow
    lv = [8 * ease((t - k * 1.2) / 1.5) for k in range(6)]
    lv[2] = 10 * ease((t - 7) / 3)
    return T(tree), A(WARM * 0.6 * ease((t - 4) / 5)), lv


@part(22)
def candy_cane(t, st):
    ph = yy[None, :] * 3.0 + xx[:, None] * 1.2 - t * 0.35
    edge = np.clip(np.minimum(ph % 1, 1 - ph % 1) * 6, 0, 1)
    tree = np.where((np.floor(ph) % 2 == 0)[..., None], RED, WARM * 0.8) * edge[..., None]
    aph = au * 4 - t * 0.5
    arch = np.where((np.floor(aph) % 2 == 0)[:, None], RED, WARM * 0.8)
    return T(tree), A(arch[None]), [6, 6, 8 + 2 * math.sin(t * 1.5), 6, 9, 5]


@part(22)
def snowfall(t, st):
    fl, pile = st.setdefault("fl", []), st.setdefault("pile", np.zeros(W))
    if rng.random() < 0.35:
        fl.append([rng.integers(0, W), 1.0, 0.18 + rng.random() * 0.15])
    tree = np.tile(SKY, (W, H, 1)).astype(float)
    keep = []
    for f in fl:
        f[1] -= f[2] / FPS
        x = int(f[0])
        if f[1] <= pile[x] / H:
            pile[x] = min(H * 0.35, pile[x] + 0.6)
            continue
        keep.append(f)
        tree[x] = np.maximum(tree[x], np.clip(1 - np.abs(np.arange(H) - f[1] * (H - 1)) / 1.2, 0, 1)[:, None] * SNOW)
    st["fl"] = keep
    for x in range(W):
        tree[x, :int(pile[x])] = np.maximum(tree[x, :int(pile[x])], SNOW * 0.8)
    sh = 0.5 + 0.5 * np.sin(np.arange(100) * 0.7 + t * 2)
    return T(tree), A((SNOW * 0.25 + SNOW * 0.5 * sh[:, None])[None]), [3, 3, 5 + 3 * (0.5 + 0.5 * math.sin(t * 0.8)), 3, 3, 2]


@part(22)
def vintage_bulbs(t, st):
    """old-fashioned big coloured bulbs, every other light, each glowing softly on its own"""
    col = st.setdefault("col", rng.integers(0, 5, (W, H)))
    ph = st.setdefault("ph", rng.random((W, H)) * 6.28)
    on = ((np.arange(H)[None, :] + np.arange(W)[:, None]) % 3 == 0)
    lvl = 0.65 + 0.35 * np.sin(ph + t * 0.9)
    tree = np.stack([BULBS[c] for c in col.ravel()]).reshape(W, H, 3) * (on * lvl)[..., None]
    acol = np.stack([BULBS[(k // 4) % 5] for k in range(100)])
    arch = acol * ((np.arange(100) % 4 == 0) * (0.7 + 0.3 * np.sin(np.arange(100) + t)))[:, None]
    lv = [7 + 3 * math.sin(t * 0.7 + k) for k in range(6)]
    return T(tree), A(arch[None]), lv


@part(22)
def decorating(t, st):
    orn = st.setdefault("orn", [])
    if int(t * FPS) % 12 == 0 and len(orn) < 60:
        orn.append((rng.integers(0, W), rng.integers(3, H - 3), GOLD if rng.random() < 0.4 else RED, t))
    tree = np.tile(GREEN * (0.55 + 0.1 * math.sin(t)), (W, H, 1))
    for x, y, c, t0 in orn:
        tree[x, y] = c * min(1, (1 + 0.6 * max(0, 1 - (t - t0) * 3)) * 0.8)
        tree[x, y - 1] = np.maximum(tree[x, y - 1], c * 0.25)
    sway = 0.5 + 0.5 * np.sin(au * 6.28 * 2 - t * 0.6)
    return T(tree), A((GREEN * 0.4 + GOLD * 0.35 * sway[:, None])[None]), [7, 7, 6 + 4 * min(1, len(orn) / 60), 7, 7, 7]


@part(20)
def shooting_stars(t, st):
    """golden stars fall from the top of the tree; the arches catch them and glow"""
    sts = st.setdefault("s", [])
    if rng.random() < 0.06:
        sts.append([rng.integers(0, W), 1.0, 0.5 + rng.random() * 0.4])
    tree = np.tile(SKY * 1.5, (W, H, 1)).astype(float)
    keep, catch = [], st.get("catch", 0.0) * 0.96
    for s in sts:
        s[1] -= s[2] / FPS
        if s[1] < 0:
            catch = 1.0
            continue
        keep.append(s)
        d = (np.arange(H) - s[1] * (H - 1))
        trail = np.where(d >= 0, np.clip(1 - d / 8, 0, 1), np.clip(1 + d, 0, 1))
        tree[int(s[0])] = np.maximum(tree[int(s[0])], trail[:, None] * GOLD)
    st["s"], st["catch"] = keep, catch
    arch = GOLD * (0.15 + 0.6 * catch) * np.ones((100, 1))
    return T(tree), A(arch[None]), [2, 2, 10 if catch > 0.8 else 5, 2, 2, 2]


@part(18)
def ribbon(t, st):
    pos = (t / 3) % 1
    band = np.clip(1 - np.abs(xx - pos) / 0.12, 0, 1) ** 1.5
    tree = np.tile(RED * 0.35, (W, H, 1)) + band[:, None, None] * GOLD * 0.9
    ab = np.clip(1 - np.abs(a3 - pos) / 0.06, 0, 1) ** 1.5
    arch = (np.tile(RED * 0.35, (300, 1)) + ab[:, None] * GOLD * 0.9).reshape(3, 100, 3)
    lv = [3 + 7 * max(0, 1 - abs(pos - k / 5) * 4) for k in range(6)]
    lv[2] = max(lv[2], 6)
    return T(tree), A(arch), lv


@part(20)
def stacking_presents(t, st):
    """gift boxes stack up the tree layer by layer, each a present colour with a gold ribbon line"""
    layers = 8
    k = min(layers, int(t / 2.2) + 1)
    tree = np.zeros((W, H, 3))
    cols = [RED, GREEN, np.array([0.1, 0.25, 0.9]), GOLD * 0.8, np.array([0.6, 0.05, 0.4])]
    for L in range(k):
        y0, y1 = int(L * H / layers), int((L + 1) * H / layers)
        drop = max(0, 1 - (t - L * 2.2) * 2) if L == k - 1 else 0     # the newest box drops in
        sh = int(drop * 6)
        a, b = min(H, y0 + sh), min(H, y1 + sh)
        tree[:, a:b] = cols[L % 5] * 0.7
        tree[:, a] = GOLD * 0.8
        tree[W // 2, a:b] = GOLD * 0.8
    lvls = [(k % 6 == i) * 4 + 5 for i in range(6)]
    lvls[2] = 10 if k >= layers else 4
    arch = np.tile(np.where((np.arange(100) // 10) % 2 == 0, 1, 0)[:, None] * RED * 0.6, (1, 1))
    return T(tree), A(arch[None]), lvls


@part(20)
def jingle_bells(t, st):
    """bells ring down the tree in layers on a steady 120 bpm swing; the house lights answer"""
    beat = t * 2
    b, p = int(beat), beat % 1
    tree = np.tile(GREEN * 0.15, (W, H, 1)).astype(float)
    tier = 3 - (b % 4)
    lo, hi = tier / 4, (tier + 1) / 4
    band = ((yy >= lo) & (yy < hi)).astype(float) * (1 - p) ** 1.5
    tree += band[None, :, None] * GOLD
    arch = np.zeros((3, 100, 3))
    arch[b % 3] = GOLD * (1 - p) ** 1.5
    lv = [10 * (b % 6 == i) * (1 - p) + 2 for i in range(6)]
    lv[2] = 10 if b % 4 == 0 and p < 0.4 else 5
    return T(tree), A(arch), lv


@part(20)
def northern_lights(t, st):
    ph0 = st.setdefault("ph", rng.random(3) * 9)
    n = (np.sin(xx[:, None] * 4 + t * 0.5 + ph0[0]) + np.sin(yy[None, :] * 3 - t * 0.3 + ph0[1])
         + 0.7 * np.sin((xx[:, None] + yy[None, :]) * 5 + t * 0.4 + ph0[2]))
    v = np.clip((n + 1) / 3.2, 0, 1) ** 2
    mix = 0.5 + 0.5 * np.sin(xx[:, None] * 3 - t * 0.25)
    col = GREEN[None, None] * (1 - mix[..., None]) + RED[None, None] * 0.7 * mix[..., None]
    av = (0.5 + 0.5 * np.sin(au * 5 + t * 0.6)) ** 2
    return T(col * v[..., None] + SKY), A((GREEN * 0.6 * av[:, None])[None]), [2, 2, 4, 2, 2, 2]


@part(20)
def peppermint(t, st):
    """a peppermint swirl turning around the middle of the tree"""
    cx, cy = (W - 1) / 2, H * 0.45
    X, Y = np.meshgrid(np.arange(W) * 5.0, np.arange(H), indexing="ij")
    ang = np.arctan2(Y - cy, X - cx * 5)
    r = np.hypot(Y - cy, X - cx * 5)
    stripe = (np.floor((ang * 4 / math.pi) + r * 0.04 - t * 0.8) % 2 == 0)
    tree = np.where(stripe[..., None], RED, WARM * 0.7)
    aph = np.floor(au * 8 + t * 1.5) % 2 == 0
    arch = np.where(aph[:, None], RED, WARM * 0.7)
    return T(tree), A(arch[None]), [5 + 5 * (int(t * 2) % 2), 5 + 5 * (int(t * 2 + 1) % 2), 8,
                                    5 + 5 * (int(t * 2) % 2), 5 + 5 * (int(t * 2 + 1) % 2), 6]


@part(18)
def cocoa_glow(t, st):
    """warm amber waves rising slowly like the heat over a mug of cocoa"""
    w = 0.5 + 0.5 * np.sin(yy[None, :] * 8 - t * 1.2 + np.sin(xx[:, None] * 6 + t * 0.4) * 1.5)
    tree = (np.array([0.9, 0.35, 0.05]) * 0.25 + np.array([1.0, 0.55, 0.15]) * 0.55 * w[..., None] ** 2)
    arch = np.array([0.9, 0.4, 0.1]) * (0.3 + 0.3 * np.sin(au * 4 - t))[:, None]
    return T(tree), A(arch[None]), [4, 4, 6, 4, 4, 4]


@part(20)
def wreath_ripples(t, st):
    """rings of green and red spreading down the tree from the star, like ripples"""
    r = (1 - yy)[None, :] * 1.0 + np.abs(xx[:, None] - 0.5) * 0.4
    ph = r * 5 - t * 0.9
    ring = np.clip(1 - np.abs((ph % 1) - 0.5) * 4, 0, 1)
    col = np.where((np.floor(ph) % 2 == 0)[..., None], GREEN, RED)
    tree = col * ring[..., None] * 0.9
    star_pulse = 6 + 4 * (0.5 + 0.5 * math.cos(t * 0.9 * 2 * math.pi / 1.0)) if False else 7 + 3 * math.sin(t * 5.65)
    arch = np.where((np.floor(au * 3 - t * 0.9) % 2 == 0)[:, None], GREEN, RED) * 0.6
    return T(tree), A(arch[None]), [4, 4, star_pulse, 4, 4, 4]


@part(16)
def finale(t, st):
    fill = ease(t / 5)
    lit = (yy[None, :] <= fill).astype(float)
    grad = GREEN[None, :] * (1 - yy[:, None]) + GOLD[None, :] * yy[:, None]
    fade = 1 if t < 11 else max(0, 1 - (t - 11) / 5)
    tree = lit[..., None] * grad[None] * 0.85 * fade
    arch = ((a3 <= ease((t - 2) / 3))[:, None] * RED * 0.8 * fade).reshape(3, 100, 3)
    on = 10 * fade if t > 5 else 4
    return T(tree), A(arch), [on, on, (10 if t >= 5 else 4) * fade, on, on, on]


def build(name="christmas-loop", parts=None):
    parts = PARTS if parts is None else parts
    tree_f, arch_f, tap = [], [], []
    XF = int(1.5 * FPS)                                  # blend 1.5 s between parts
    prev = None
    for secs, fn in parts:
        st = {}
        frames = []
        for i in range(int(secs * FPS)):
            frames.append(fn(i / FPS, st))
        if prev is not None:                             # crossfade the start of this part over the end of the last
            for j in range(XF):
                a = (j + 1) / (XF + 1)
                pt, pa, pl = prev[-XF + j]
                nt, na, nl = frames[j]
                frames[j] = (pt * (1 - a) + nt * a, pa * (1 - a) + na * a,
                             [p * (1 - a) + n * a for p, n in zip(pl, nl)])
            del tree_f[-XF:], arch_f[-XF:], tap[-XF:]
        for tr, ar, lv in frames:
            tree_f.append(np.clip(tr, 0, 1))
            arch_f.append(np.clip(ar, 0, 1))
            tap.append([int(max(0, min(10, round(v)))) for v in lv])
        prev = frames
    n = len(tree_f)
    f901 = np.zeros((n, 901, 3), np.uint8)
    f901[:, 300:300 + W * H] = (np.array(tree_f) * 255).astype(np.uint8).reshape(n, W * H, 3)
    f901[:, 0:300] = (np.array(arch_f) * 255).astype(np.uint8).reshape(n, 300, 3)
    setup = ks.check(ks.load())
    f901 = ks.fit_tree(f901, setup)
    frames = ks.layout(lambda prop: ks.prop_slice(f901, prop), setup)
    ks.upload(f"showcase-{name}-kulp.fseq", ks.fseq_v1(frames, 1000 // FPS))
    (APP / "data" / "fseq" / f"showcase-{name}.taptap.json").write_text(json.dumps({"fps": FPS, "levels": tap, "loop": True}))
    print(f"{name}: {len(parts)} parts, {n / FPS / 60:.1f} min, uploaded")
    return tree_f, arch_f


if __name__ == "__main__":
    build()
