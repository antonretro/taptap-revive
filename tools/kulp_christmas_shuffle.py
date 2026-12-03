"""Christmas shuffle (Anthony 2026-12-02): many variations - candy cane styles, snow styles and story
pieces - in a random order, the arches and the TapTap house lights telling the story with the tree.
Loops forever (a new random order every time it's rebuilt).

    python tools/kulp_christmas_shuffle.py [seed]   -> uploads showcase-christmas-shuffle-kulp.fseq
"""
import json, math, random, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kulp_setup as ks
import kulp_christmas_loop as base                 # the 14 loop parts, reused
from kulp_christmas_loop import (FPS, W, H, yy, xx, au, a3, WARM, RED, GREEN, GOLD, SNOW, SKY, BULBS,
                                 ease, T, A)

APP = Path(__file__).resolve().parents[1]
rng = np.random.default_rng(7)
ICE = np.array([0.35, 0.6, 0.9]) * 0.6
PARTS = []


def part(secs, family):
    def deco(fn):
        PARTS.append((secs, fn, family))
        return fn
    return deco


# ===================== candy cane styles =====================
@part(18, "candy")
def cc_row_of_canes(t, st):
    """every strand is its own candy cane: stripes climbing, the arches are the hooks"""
    ph = yy[None, :] * 6 + (np.arange(W)[:, None] % 2) * 0.5 - t * 0.6
    tree = np.where((np.floor(ph) % 2 == 0)[..., None], RED, WARM * 0.75)
    aph = au * 10 - t * 1.2
    arch = np.where((np.floor(aph) % 2 == 0)[:, None], RED, WARM * 0.75)
    lv = [9 if (int(t * 1.5) + k) % 2 == 0 else 4 for k in range(6)]
    lv[2] = 8
    return T(tree), A(arch[None]), lv


@part(16, "candy")
def cc_stripe_wipe(t, st):
    """thick red and white bands rising up the tree, then falling back"""
    p = abs(((t / 4) % 2) - 1)
    bands = np.floor(yy * 6 + (1 - p) * 3) % 2 == 0
    tree = np.where(bands[None, :, None], RED, WARM * 0.75) * np.ones((W, 1, 1))
    fill = (au <= p)[:, None]
    arch = np.where(fill, RED, WARM * 0.35)
    lv = [3 + 7 * p] * 6
    lv[2] = 10 if p > 0.95 else 5
    return T(tree), A(arch[None]), lv


@part(18, "candy")
def cc_holiday_twist(t, st):
    """red, white and green twisted together like Christmas ribbon candy"""
    ph = yy[None, :] * 4 + xx[:, None] * 2.0 - t * 0.5
    k = np.floor(ph).astype(int) % 3
    cols = np.stack([RED, WARM * 0.75, GREEN])
    edge = np.clip(np.minimum(ph % 1, 1 - ph % 1) * 6, 0, 1)
    tree = cols[k] * edge[..., None]
    ak = np.floor(au * 9 - t * 0.8).astype(int) % 3
    return T(tree), A(cols[ak][None]), [7, 5, 8, 5, 7, 6]


@part(16, "candy")
def cc_peppermint_rain(t, st):
    """little red and white peppermints falling down the tree; the arches catch the colours"""
    drops = st.setdefault("d", [])
    if rng.random() < 0.4:
        drops.append([rng.integers(0, W), 1.0, 0.3 + rng.random() * 0.3, RED if rng.random() < 0.5 else WARM * 0.8])
    tree = np.tile(np.array([0.05, 0.0, 0.0]), (W, H, 1)).astype(float)
    keep, last = [], st.get("last", WARM * 0.3)
    for d in drops:
        d[1] -= d[2] / FPS
        if d[1] < 0:
            last = d[3]
            continue
        keep.append(d)
        tree[int(d[0])] = np.maximum(tree[int(d[0])], np.clip(1 - np.abs(np.arange(H) - d[1] * (H - 1)) / 1.3, 0, 1)[:, None] * d[3])
    st["d"], st["last"] = keep, last
    return T(tree), A(np.tile(last * 0.6, (100, 1))[None]), [5, 5, 7, 5, 5, 5]


# ===================== snow styles =====================
@part(18, "snow")
def snow_blizzard(t, st):
    """thick snow blown sideways by gusts of wind; the house lights flicker with the gusts"""
    fl = st.setdefault("f", [])
    gust = 0.6 * math.sin(t * 0.7) + 0.4 * math.sin(t * 1.9)
    for _ in range(3):
        fl.append([rng.random() * W, 1.0, 0.25 + rng.random() * 0.25])
    tree = np.tile(SKY, (W, H, 1)).astype(float)
    keep = []
    for f in fl:
        f[1] -= f[2] / FPS
        f[0] += gust * 3 / FPS
        if f[1] < 0 or not 0 <= f[0] < W:
            continue
        keep.append(f)
        tree[int(f[0]), int(f[1] * (H - 1))] = SNOW * 1.2
    st["f"] = keep[-160:]
    shimmer = (0.3 + 0.7 * rng.random(100))[:, None]
    lv = [max(2, 6 - 4 * abs(gust))] * 6
    lv[2] = 4
    return T(tree), A((ICE * shimmer)[None]), lv


@part(16, "snow")
def snow_sparkle(t, st):
    """frost sparkles appearing and vanishing all over a deep blue tree"""
    sp = st.setdefault("s", np.zeros((W, H)))
    sp *= 0.9
    for _ in range(4):
        sp[rng.integers(0, W), rng.integers(0, H)] = 1.0
    tree = np.tile(np.array([0.0, 0.03, 0.12]), (W, H, 1)) + sp[..., None] * SNOW
    asp = st.setdefault("a", np.zeros(100))
    asp *= 0.88
    asp[rng.integers(0, 100)] = 1.0
    return T(tree), A((np.array([0, 0.03, 0.12]) + asp[:, None] * SNOW)[None]), [2, 2, 6, 2, 2, 2]


@part(18, "snow")
def snow_icicles(t, st):
    """icicles grow down from the top of the tree and drip; the arches frost over"""
    ln = st.setdefault("len", np.zeros(W))
    rate = st.setdefault("rate", 0.5 + rng.random(W))
    ln += rate / FPS * 3
    ln = np.minimum(ln, 18 + 6 * np.sin(np.arange(W)))
    st["len"] = ln
    tree = np.tile(np.array([0.0, 0.01, 0.05]), (W, H, 1)).astype(float)
    for x in range(W):
        L = int(ln[x])
        if L:
            g = np.linspace(1, 0.35, L)[:, None]
            tree[x, H - L:] = (ICE * g)[::-1]
        drip = (t * rate[x] * 0.7) % 1
        y = int((H - 1 - L) * (1 - drip))
        if 0 <= y < H:
            tree[x, y] = np.maximum(tree[x, y], ICE * 1.4)
    frost = ease(t / 10)
    arch = ICE * (0.2 + 0.5 * frost) * np.ones((100, 1))
    return T(tree), A(arch[None]), [3, 3, 5, 3, 3, 3]


@part(16, "snow")
def snow_globe(t, st):
    """a snow globe gets shaken: the snow swirls up, then slowly settles back down"""
    n = 70
    p = st.setdefault("p", rng.random((n, 2)) * [W, 0.25])
    v = st.setdefault("v", np.zeros((n, 2)))
    if int(t * FPS) == 1 or int(t * FPS) == 8 * FPS:     # shake!
        v[:, 0] = (rng.random(n) - 0.5) * 6
        v[:, 1] = 0.6 + rng.random(n) * 1.6                 # every flake tossed differently
    v[:, 1] -= 0.6 / FPS
    v *= 0.985
    p += v / FPS
    p[:, 0] %= W
    p[:, 1] = np.clip(p[:, 1], 0, 1)
    tree = np.tile(np.array([0.02, 0.02, 0.08]), (W, H, 1)).astype(float)
    for x, y in p:
        tree[int(x), int(y * (H - 1))] = SNOW * 1.1
    shake = max(0, 1 - (t % 8) / 1.5)
    arch = (WARM * 0.3 + GOLD * 0.5 * shake) * np.ones((100, 1))
    lv = [4 + 6 * shake] * 6
    return T(tree), A(arch[None]), lv


# ===================== story pieces =====================
@part(18, "story")
def santas_sleigh(t, st):
    """Santa's sleigh flies across the three arches; each house light flicks on as it passes,
    reindeer bells sparkle on the tree, and the star flashes when he's overhead"""
    pos = (t / 6) % 1
    head = pos * 299
    d = head - np.arange(300)
    trail = np.where(d >= 0, np.clip(1 - d / 40, 0, 1) ** 2, 0)
    arch = (np.tile(np.array([0.0, 0.01, 0.05]), (300, 1)) + trail[:, None] * GOLD).reshape(3, 100, 3)
    arch.reshape(300, 3)[int(head)] = RED                     # Rudolph's nose at the front
    tree = np.tile(np.array([0.0, 0.01, 0.06]), (W, H, 1)).astype(float)
    sp = st.setdefault("s", np.zeros((W, H)))
    sp *= 0.85
    if rng.random() < 0.5:
        sp[min(W - 1, int(pos * W)), rng.integers(H // 2, H)] = 1
    tree += sp[..., None] * GOLD
    lv = [9 if pos * 6 >= k else 2 for k in range(6)]
    lv[2] = 10 if 0.45 < pos < 0.55 else 4
    return T(tree), A(arch), lv


@part(18, "story")
def fireplace(t, st):
    """a cosy fire burns at the bottom of the tree; the house lights glow and flicker with it"""
    heat = st.setdefault("h", np.zeros((W, H)))
    heat[:, :6] = np.clip(heat[:, :6] + rng.random((W, 6)) * 0.5, 0, 1)
    up = np.roll(heat, 1, axis=1)
    up[:, 0] = 0
    heat = np.clip(up * 0.86 + heat * 0.06, 0, 1)
    st["h"] = heat
    tree = np.stack([heat, heat ** 2 * 0.5, heat ** 5 * 0.08], axis=2) * 0.9
    fl = 0.6 + 0.4 * rng.random()
    arch = np.array([0.8, 0.3, 0.02]) * fl * 0.5 * np.ones((100, 1))
    lv = [5 + 3 * rng.random() for _ in range(6)]
    lv[2] = 6
    return T(tree), A(arch[None]), lv


@part(18, "story")
def tree_grows(t, st):
    """the tree grows up from the ground, branch by branch, then the star lights on top"""
    grow = ease(t / 10)
    lit = yy[None, :] <= grow
    shade = 0.45 + 0.2 * np.sin(np.arange(H)[None, :] * 0.6 + np.arange(W)[:, None])
    tree = lit[..., None] * GREEN * shade[..., None]
    arch = GREEN * 0.5 * (a3 <= grow)[:, None]
    star = 10 if t > 10.5 else 0
    lv = [3 + 5 * grow] * 6
    lv[2] = star
    return T(tree), A(arch.reshape(3, 100, 3)), lv


@part(18, "story")
def classic_chase(t, st):
    """classic marching Christmas lights: groups of red, green, blue and gold chasing round"""
    k = (np.arange(H)[None, :] + np.arange(W)[:, None] * 2 + int(t * 6)) // 3 % 4
    cols = np.stack([RED, GREEN, BULBS[2], GOLD])
    tree = cols[k] * 0.8
    ak = (np.arange(100) + int(t * 6)) // 3 % 4
    lv = [10 if (int(t * 6) // 3 + i) % 4 == 0 else 3 for i in range(6)]
    return T(tree), A((cols[ak] * 0.8)[None]), lv


def build(seed=None):
    rnd = random.Random(seed)
    pool = PARTS + [(s, fn, "loop") for s, fn in base.PARTS if fn.__name__ not in ("lighting_up", "finale")]
    order = pool[:]
    rnd.shuffle(order)
    for i in range(1, len(order)):                       # no two of the same family back to back
        if order[i][2] == order[i - 1][2] and order[i][2] != "loop":
            for j in range(i + 1, len(order)):
                if order[j][2] != order[i - 1][2]:
                    order[i], order[j] = order[j], order[i]
                    break
    first = [p for p in base.PARTS if p[1].__name__ == "lighting_up"][0]
    last = [p for p in base.PARTS if p[1].__name__ == "finale"][0]
    seq = [(first[0], first[1])] + [(s, fn) for s, fn, _ in order] + [(last[0], last[1])]
    base.build("christmas-shuffle", seq)
    print("shuffle order:", " > ".join(fn.__name__ for _, fn in seq))


if __name__ == "__main__":
    build(int(sys.argv[1]) if len(sys.argv) > 1 else None)
