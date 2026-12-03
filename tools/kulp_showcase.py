"""Christmas showcase - a ~2.5 minute piece for the whole display, made to look Christmassy rather
than Las Vegas (Anthony 2026-12-02): soft warm colours, slow movement, the tree treated as ONE picture
(10 strands x 50), with the arches, the star (TapTap 3) and the house lights (TapTap 1-6) coordinated.

    python tools/kulp_showcase.py      -> uploads showcase-christmas-kulp.fseq + writes the TapTap timeline

Parts:
  1 Lighting up      the house lights come on one by one, warm white twinkles fade into the tree,
                     the star rises last
  2 Candy cane       red and soft-white stripes slowly winding up the tree; arches run candy-cane stripes
  3 Snowfall         gentle flakes drifting down the tree and settling into a snowbank; arches frosty
  4 Decorating       a pine-green tree; red and gold ornaments appear one by one; the star glows gold
  5 Ribbon           a gold ribbon sweeps across tree and arches; the house lights follow it 1 -> 6
  6 Northern lights  slow green and red curtains drifting across the tree
  7 Finale           the tree fills from the bottom to the star in green to gold, the star blazes,
                     everything holds, then a slow goodnight fade
"""
import json, math, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kulp_setup as ks

APP = Path(__file__).resolve().parents[1]
FPS = 30
W, H = 10, 50                       # tree: strands left -> right, pixels bottom -> top
rng = np.random.default_rng(12)

WARM = np.array([1.0, 0.62, 0.28]) * 0.55      # warm white, kept soft
RED = np.array([0.85, 0.05, 0.05])
GREEN = np.array([0.03, 0.55, 0.12])
GOLD = np.array([1.0, 0.55, 0.05])
SNOW = np.array([0.55, 0.62, 0.75]) * 0.6
SKY = np.array([0.0, 0.02, 0.07])

tree_frames, arch_frames, tap = [], [], []    # tap: list of 6 levels (0..10) per frame
yy = np.arange(H) / (H - 1)
xx = np.arange(W) / (W - 1)


def add(tree, arch, levels):
    tree_frames.append(np.clip(np.broadcast_to(tree, (W, H, 3)), 0, 1).astype(np.float32))
    arch_frames.append(np.clip(np.broadcast_to(arch, (3, 100, 3)), 0, 1).astype(np.float32))
    tap.append([int(max(0, min(10, round(v)))) for v in levels])


def ease(p):
    p = min(1, max(0, p))
    return p * p * (3 - 2 * p)


# ---- 1 Lighting up (16 s)
tw = rng.random((W, H)) * 6.28
for i in range(16 * FPS):
    t = i / FPS
    p = t / 16
    glow = ease((t - 4) / 8)
    twk = 0.55 + 0.45 * np.sin(tw + t * (1.2 + (tw % 1)))
    tree = (twk[..., None] * WARM) * glow * (0.4 + 0.6 * (yy[None, :, None] < 0.2 + glow))
    arch = np.tile(WARM * 0.6 * ease((t - 8) / 6), (3, 100, 1))
    lv = [10 * ease((t - k * 1.6) / 1.5) * 0.8 for k in range(6)]          # house lights one by one
    lv[2] = 10 * ease((t - 12) / 3)                                         # the star rises last
    add(tree, arch, lv)

# ---- 2 Candy cane (22 s)
for i in range(22 * FPS):
    t = i / FPS
    ph = yy[None, :] * 3.0 + xx[:, None] * 1.2 - t * 0.35                   # slow true spiral
    red = (np.floor(ph) % 2 == 0)
    edge = np.clip(np.minimum(ph % 1, 1 - ph % 1) * 6, 0, 1)
    tree = np.where(red[..., None], RED, WARM * 0.8) * edge[..., None]
    au = np.arange(100) / 99
    aph = au * 4 - t * 0.5
    ared = (np.floor(aph) % 2 == 0)
    arch = np.tile(np.where(ared[:, None], RED, WARM * 0.8), (3, 1, 1))
    lv = [6, 6, 8 + 2 * math.sin(t * 1.5), 6, 9, 5]
    add(tree, arch, lv)

# ---- 3 Snowfall (24 s)
flakes, pile = [], np.zeros(W)
for i in range(24 * FPS):
    t = i / FPS
    if rng.random() < 0.35:
        flakes.append([rng.integers(0, W), 1.0, 0.18 + rng.random() * 0.15])
    tree = np.tile(SKY, (W, H, 1)).astype(float)
    keep = []
    for f in flakes:
        f[1] -= f[2] / FPS
        x = int(f[0])
        if f[1] <= pile[x] / H:
            pile[x] = min(H * 0.35, pile[x] + 0.6)
            continue
        keep.append(f)
        y = f[1] * (H - 1)
        tree[x] = np.maximum(tree[x], np.clip(1 - np.abs(np.arange(H) - y) / 1.2, 0, 1)[:, None] * SNOW)
    flakes = keep
    for x in range(W):
        tree[x, :int(pile[x])] = np.maximum(tree[x, :int(pile[x])], SNOW * 0.8)
    shimmer = 0.5 + 0.5 * np.sin(np.arange(100) * 0.7 + t * 2)
    arch = np.tile((SNOW * 0.25 + SNOW * 0.5 * shimmer[:, None])[None], (3, 1, 1))
    lv = [3, 3, 5 + 3 * (0.5 + 0.5 * math.sin(t * 0.8)), 3, 3, 2]
    add(tree, arch, lv)

# ---- 4 Decorating (24 s)
orn = []
for i in range(24 * FPS):
    t = i / FPS
    if i % 12 == 0 and len(orn) < 60:
        orn.append((rng.integers(0, W), rng.integers(3, H - 3), GOLD if rng.random() < 0.4 else RED, t))
    tree = np.tile(GREEN * (0.55 + 0.1 * math.sin(t)), (W, H, 1))
    for x, y, c, t0 in orn:
        pop = 1 + 0.6 * max(0, 1 - (t - t0) * 3)                            # pops in, settles
        tree[x, y] = c * min(1, pop * 0.8)
        tree[x, y - 1] = np.maximum(tree[x, y - 1], c * 0.25)
    au = np.arange(100) / 99
    sway = 0.5 + 0.5 * np.sin(au * 6.28 * 2 - t * 0.6)
    arch = np.tile((GREEN * 0.4 + GOLD * 0.35 * sway[:, None])[None], (3, 1, 1))
    lv = [7, 7, 6 + 4 * min(1, len(orn) / 60), 7, 7, 7]                      # star warms as the tree fills
    add(tree, arch, lv)

# ---- 5 Ribbon (18 s)
for i in range(18 * FPS):
    t = i / FPS
    pos = (t / 3) % 1                                                       # a sweep every 3 s
    d = np.abs(xx - pos)
    band = np.clip(1 - d / 0.12, 0, 1) ** 1.5
    tree = np.tile(RED * 0.35, (W, H, 1)) + band[:, None, None] * GOLD * 0.9
    apos = np.arange(300) / 299
    ab = np.clip(1 - np.abs(apos - pos) / 0.06, 0, 1) ** 1.5
    arch = (np.tile(RED * 0.35, (300, 1)) + ab[:, None] * GOLD * 0.9).reshape(3, 100, 3)
    lv = [3 + 7 * max(0, 1 - abs(pos - k / 5) * 4) for k in range(6)]       # house lights follow the ribbon
    lv[2] = max(lv[2], 6)
    add(tree, arch, lv)

# ---- 6 Northern lights (20 s)
ph0 = rng.random(3) * 9
for i in range(20 * FPS):
    t = i / FPS
    n = (np.sin(xx[:, None] * 4 + t * 0.5 + ph0[0]) + np.sin(yy[None, :] * 3 - t * 0.3 + ph0[1])
         + 0.7 * np.sin((xx[:, None] + yy[None, :]) * 5 + t * 0.4 + ph0[2]))
    v = np.clip((n + 1) / 3.2, 0, 1) ** 2
    mix = 0.5 + 0.5 * np.sin(xx[:, None] * 3 - t * 0.25)
    col = GREEN[None, None] * (1 - mix[..., None]) + RED[None, None] * 0.7 * mix[..., None]
    tree = col * v[..., None] + SKY
    au = np.arange(100) / 99
    av = (0.5 + 0.5 * np.sin(au * 5 + t * 0.6)) ** 2
    arch = np.tile((GREEN * 0.6 * av[:, None])[None], (3, 1, 1))
    lv = [2, 2, 4, 2, 2, 2]
    add(tree, arch, lv)

# ---- 7 Finale (14 s)
for i in range(14 * FPS):
    t = i / FPS
    fill = ease(t / 5)
    lit = (yy[None, :] <= fill).astype(float)
    grad = GREEN[None, :] * (1 - yy[:, None]) + GOLD[None, :] * yy[:, None]
    fade = 1 if t < 10 else max(0, 1 - (t - 10) / 4)
    tree = lit[..., None] * grad[None] * 0.85 * fade
    sweep = ease((t - 2) / 3)
    au = np.arange(300) / 299
    arch = ((au <= sweep)[:, None] * RED * 0.8 * fade).reshape(3, 100, 3)
    star = 10 if t >= 5 else 4
    lv = [10 * fade if t > 5 else 4, 10 * fade if t > 5 else 4, star * fade, 10 * fade if t > 5 else 4,
          10 * fade if t > 5 else 4, 10 * fade if t > 5 else 4]
    add(tree, arch, lv)


def build():
    n = len(tree_frames)
    f901 = np.zeros((n, 901, 3), np.uint8)
    T = (np.array(tree_frames) * 255).astype(np.uint8)            # (n, W, H, 3)
    A = (np.array(arch_frames) * 255).astype(np.uint8)            # (n, 3, 100, 3)
    f901[:, 300:300 + W * H] = T.reshape(n, W * H, 3)
    f901[:, 0:300] = A.reshape(n, 300, 3)
    setup = ks.check(ks.load())
    f901 = ks.fit_tree(f901, setup)
    frames = ks.layout(lambda prop: ks.prop_slice(f901, prop), setup)
    ks.upload("showcase-christmas-kulp.fseq", ks.fseq_v1(frames, 1000 // FPS))
    out = APP / "data" / "fseq" / "showcase-christmas.taptap.json"
    out.write_text(json.dumps({"fps": FPS, "levels": tap}))
    print(f"showcase: {n} frames, {n / FPS:.0f} s, uploaded; TapTap timeline -> {out.name}")


if __name__ == "__main__":
    build()
