"""Christmas pixel-art pictures and more patterns for the intermissions (Anthony 2026-12-02: "some
Christmas picture designs and some other pixel designs ... fun pixel art").

Everything here is drawn 12 strands wide (the tree may grow from 10 to 12 strands): the Kulp shows
the middle 10 columns while there are 10 strands, and the whole picture once there are 12
(tools/pattern_player.py crops "wide" clips to the strands in the Setup). Pictures are drawn at
12 x ~22 and doubled in height, because the tree has far more lights up a strand than across.

    python tools/kulp_pictures.py      -> data/clips/pic_*.bin/.json + new patterns, added to sets.json
"""
import json, math, struct, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

APP = Path(__file__).resolve().parents[1]
OUT = APP / "data" / "clips"
FPS = 30
W, H = 12, 50
rng = np.random.default_rng(1212)

C = {"R": (0.85, 0.04, 0.04), "r": (0.45, 0.02, 0.02), "G": (0.03, 0.6, 0.12), "g": (0.01, 0.3, 0.06),
     "W": (0.75, 0.62, 0.45), "w": (0.5, 0.56, 0.66), "Y": (1.0, 0.6, 0.05), "O": (1.0, 0.3, 0.0),
     "B": (0.35, 0.12, 0.02), "b": (0.7, 0.32, 0.08), "P": (0.9, 0.3, 0.4), "U": (0.08, 0.2, 0.9),
     "L": (0.3, 0.55, 0.95), "S": (0.5, 0.55, 0.62), "K": (0.0, 0.0, 0.0)}


def art(rows, yscale=2):
    """rows (top first) of 12 characters -> (12, h) colour indices, bottom row first, doubled up"""
    for r in rows:
        assert len(r) == W, (r, len(r))
    grid = [list(r) for r in reversed(rows)]
    out = []
    for r in grid:
        out += [r] * yscale
    return np.array(out).T                                       # (12, h)


def paint(chars, bottom, tree, k=1.0, skip_black=True):
    w, h = chars.shape
    for x in range(w):
        for y in range(h):
            c = chars[x, y]
            yy = bottom + y
            if c == "." or not (0 <= yy < H) or (skip_black and c == "K"):
                continue
            tree[x, yy] = np.array(C[c]) * k
    return tree


def mask_of(chars):
    return np.isin(chars, list(C.keys()))


# ------------------------------------------------------------------ the pictures
SNOWMAN = art([
    "....RRRR....",
    "...RRRRRR...",
    "..WWWWWWWW..",
    "...wwwwww...",
    "..ww.ww.ww..",
    "..wwwOOwww..",
    "...w.ww.w...",
    "....wwww....",
    "..GGGGGGGG..",
    "..wwwwwGGw..",
    "..wwwwwwww..",
    ".wwwwRwwwww.",
    ".wwwwwwwwww.",
    ".wwwwRwwwww.",
    "..wwwwwwww..",
    "...wwwwww...",
    "..wwwwwwww..",
    ".wwwwwwwwww.",
    "wwwwwRwwwwww",
    "wwwwwwwwwwww",
    ".wwwwwwwwww.",
    "..wwwwwwww.."])
GINGERBREAD = art([
    "....bbbb....",
    "...bbbbbb...",
    "...b.bb.b...",
    "...bbbbbb...",
    "...bWWWWb...",
    "....bbbb....",
    ".bbbbbbbbbb.",
    "bWbbbRbbbbWb",
    "bbbbbbbbbbbb",
    "....bGbb....",
    "...bbbbbb...",
    "...bbRbbb...",
    "...bbbbbb...",
    "..bbb..bbb..",
    "..bb....bb..",
    ".bbb....bbb.",
    ".WWb....bWW."])
SANTA = art([
    ".........WW.",
    "........RWW.",
    "......RRR...",
    "....RRRRR...",
    "...RRRRRRR..",
    "..WWWWWWWW..",
    "..PPPPPPPP..",
    "..P.PPPP.P..",
    "..PPPPPPPP..",
    ".WWWPRRPWWW.",
    ".WWWWWWWWWW.",
    ".WWW.RR.WWW.",
    "..WWWWWWWW..",
    "..WWWWWWWW..",
    "...WWWWWW...",
    "....WWWW...."])
REINDEER = art([
    "B.B......B.B",
    ".B.B....B.B.",
    "..BB....BB..",
    "...BBBBBB...",
    "..bbbbbbbb..",
    ".bb.bbbb.bb.",
    "..bbbbbbbb..",
    "...bbbbbb...",
    "...bbbbbb...",
    "....bbbb....",
    "....bRRb....",
    ".....RR....."])
PENGUIN = art([
    "....UUUU....",
    "...UUUUUU...",
    "...UwUUwU...",
    "...UUOOUU...",
    "..UUwwwwUU..",
    ".UUwwwwwwUU.",
    ".UUwwwwwwUU.",
    "UUUwwwwwwUUU",
    ".UUwwwwwwUU.",
    "..UwwwwwwU..",
    "...wwwwww...",
    "...OO..OO..."])
STOCKING = art([
    "..WWWWWWW...",
    "..WWWWWWW...",
    "..RRRRRRR...",
    "..RRGRRRR...",
    "..RRRRRRR...",
    "..RRRRGRR...",
    "..RRRRRRR...",
    "..RGRRRRR...",
    "..RRRRRRRR..",
    "..RRRRRRRRR.",
    "...RRRRRRRRW",
    "....RRRRRRWW",
    "......RRRWW."])
MUG = art([
    "...w..w..w..",
    "....w..w..w.",
    "...w..w..w..",
    "............",
    ".RRRRRRRR...",
    ".RWRRRRWR...",
    ".RRRRRRRRRR.",
    ".RRRWRRRR.R.",
    ".RRRRRRRR.R.",
    ".RRRRRRRRRR.",
    ".RRRRWRRR...",
    "..RRRRRR....",
    "SSSSSSSSSSS."])
BELL = art([
    ".....YY.....",
    "....YYYY....",
    "...YYYYYY...",
    "...YYYYYY...",
    "..YYYYYYYY..",
    "..YYYYYYYY..",
    ".YYYYYYYYYY.",
    "YYYYYYYYYYYY",
    "....GRRG....",
    ".....YY....."])
PRESENT = art([
    "..RR....RR..",
    "...RR..RR...",
    "....RRRR....",
    "GGGGGRRGGGGG",
    "GGGGGRRGGGGG",
    "RRRRRRRRRRRR",
    "GGGGGRRGGGGG",
    "GGGGGRRGGGGG",
    "GGGGGRRGGGGG",
    "GGGGGRRGGGGG",
    "GGGGGRRGGGGG"])

FONT = {"N": ["X...X", "XX..X", "X.X.X", "X..XX", "X...X", "X...X", "X...X"],
        "O": [".XXX.", "X...X", "X...X", "X...X", "X...X", "X...X", ".XXX."],
        "E": ["XXXXX", "X....", "X....", "XXXX.", "X....", "X....", "XXXXX"],
        "L": ["X....", "X....", "X....", "X....", "X....", "X....", "XXXXX"],
        "J": ["..XXX", "...X.", "...X.", "...X.", "X..X.", "X..X.", ".XX.."],
        "Y": ["X...X", "X...X", ".X.X.", "..X..", "..X..", "..X..", "..X.."]}


def word(text, col_cycle, yscale):
    """letters stacked down the tree, each 10 wide (5 doubled) - top letter first"""
    rows = []
    for i, ch in enumerate(text):
        c = col_cycle[i % len(col_cycle)]
        for r in FONT[ch]:
            line = "." + "".join(c * 2 if p == "X" else ".." for p in r) + "."
            rows += [line] * yscale
        rows += ["." * W] * 2
    return art(rows[:-2], 1)


PICTURES = {"snowman": (SNOWMAN, 3), "gingerbread": (GINGERBREAD, 8), "santa": (SANTA, 10),
            "reindeer": (REINDEER, 18), "penguin": (PENGUIN, 14), "stocking": (STOCKING, 12),
            "cocoa": (MUG, 12), "bell": (BELL, 20), "present": (PRESENT, 14)}


def sky(t, tree, k=1.0):
    """soft snow falling behind a picture"""
    flakes = sky.flakes
    for fx, ph, sp in flakes:
        y = (1 - ((t * (0.05 + sp * 0.05) + ph) % 1)) * (H - 1)
        tree[int(fx * (W - 1)), int(y)] += np.array(C["w"]) * 0.35 * k
    return tree


sky.flakes = rng.random((40, 3))


def picture_clip(name, chars, bottom, secs=15):
    m = mask_of(chars)
    reveal = rng.random(chars.shape)
    cols = [np.array(C[c]) for c in set(chars.flatten()) if c in C and c not in "Kw"] or [np.array(C["W"])]
    main = max(cols, key=lambda c: c.sum())

    def fn(t, st):
        tree = np.zeros((W, H, 3))
        sky(t, tree, 1 - 0.6 * min(1, t / 2))
        k_in = np.clip((t / 1.6) - reveal, 0, 1)               # sparkles in, pixel by pixel
        k_out = np.clip(((secs - t) / 1.4) - reveal, 0, 1)      # and sparkles out
        k = np.minimum(k_in, k_out)
        pic = np.zeros((W, H, 3))
        b = bottom
        if name == "bell":                                     # the bell swings
            b = bottom
            shift = int(round(math.sin(t * 3.2)))
            chars2 = np.roll(chars, shift, axis=0)
            paint(chars2, b, pic)
        elif name == "present" and 4 < t < 7:                  # the lid hops
            hop = int(3 * abs(math.sin((t - 4) * math.pi)))
            body, lid = chars[:, :16], chars[:, 16:]
            paint(body, b, pic)
            paint(lid, b + 16 + hop, pic)
        else:
            paint(chars, b, pic)
        tw = 0.85 + 0.15 * np.sin(st.setdefault("ph", rng.random((W, H)) * 6.28) + t * 2.5)
        if name == "reindeer":                                 # Rudolph's nose
            nose = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(t * 5))
            for x in range(W):
                for y in range(chars.shape[1]):
                    if chars[x, y] == "R":
                        pic[x, b + y] = np.array(C["R"]) * nose
        if name == "cocoa":                                    # the steam rises
            for x in range(W):
                for y in range(chars.shape[1] - 6, chars.shape[1]):
                    pic[x, b + y] *= 0
            for x in (3, 6, 9):
                y = b + chars.shape[1] - 6 + int((t * 4 + x) % 7)
                if y < H:
                    pic[x + int(math.sin(t * 2 + x) > 0.3), y] = np.array(C["w"]) * 0.7
        kk = np.zeros((W, H))
        h = chars.shape[1]
        kk[:, bottom:bottom + h] = k[:, :max(0, min(h, H - bottom))]
        if name in ("cocoa",):
            kk[:, bottom + h - 6:bottom + h] = 1
        tree = np.where(pic.sum(axis=2, keepdims=True) > 0, pic * (tw * kk)[..., None], tree)
        arch = np.tile(main * 0.35 * (0.6 + 0.4 * np.sin(np.arange(100) / 99 * 6.28 - t))[:, None], (3, 1, 1))
        lv = [4, 4, 8, 4, 4, 4]
        if name == "santa":                                    # HO HO HO on the house lights
            p = (t * 1.5) % 1
            lv = [10 * (1 - p) if int(t * 1.5) % 3 == c % 3 else 3 for c in range(6)]
            lv[2] = 9
        if name == "bell":
            lv = [3 + 7 * max(0, math.sin(t * 3.2 + c)) for c in range(6)]
        return tree, arch, lv
    return fn


def word_clip(text, cols, secs=15):
    chars = word(text, cols, 1 if len(text) > 3 else 2)
    h = chars.shape[1]
    bottom = max(0, (H - h) // 2)

    def fn(t, st):
        tree = np.zeros((W, H, 3))
        sky(t, tree, 0.6)
        n = len(text)
        per = h / n
        shown = min(n, int(t / 1.0) + 1)                       # letters light one by one, top first
        k_out = max(0, min(1, (secs - t) / 1.2))
        pic = np.zeros((W, H, 3))
        paint(chars, bottom, pic)
        for y in range(H):
            idx = int((bottom + h - 1 - y) // per) if bottom <= y < bottom + h else -1
            if idx >= shown:
                pic[:, y] = 0
        glow = 0.8 + 0.2 * math.sin(t * 3)
        tree = np.where(pic.sum(axis=2, keepdims=True) > 0, pic * glow * k_out, tree)
        arch = np.zeros((3, 100, 3))
        for a in range(3):
            arch[a] = np.array(C[cols[a % len(cols)]]) * 0.45 * k_out
        lv = [3 + 7 * (shown > c % n) * (1 if t < n + 0.5 else 0.5) for c in range(6)]
        lv[2] = 10 if shown == n else 5
        return tree, arch, lv
    return fn


# ------------------------------------------------------------------ more patterns (12 wide)
yy = np.arange(H)
xx = np.arange(W)


def sweater(t, st):
    """a Christmas jumper knit pattern scrolling up: zig-zags, snowflake dots and hearts"""
    band = (yy[None, :] + int(t * 4)) % 24
    tree = np.tile(np.array(C["R"]) * 0.6, (W, H, 1))
    zig = (np.abs((xx[:, None] % 4) - 2) == (band % 4)) & ((band < 4) | ((band >= 12) & (band < 16)))
    dots = ((xx[:, None] + band // 6) % 4 == 0) & (band % 6 == 2) & (band >= 5) & (band < 11)
    tree[zig] = np.array(C["W"]) * 0.7
    tree[dots] = np.array(C["W"]) * 0.7
    tree[(band >= 18) & (band < 22) & ((xx[:, None] % 3) == 1)] = np.array(C["G"]) * 0.8
    arch = np.where(((np.arange(100) + int(t * 6)) // 4 % 2 == 0)[:, None], np.array(C["R"]) * 0.6, np.array(C["W"]) * 0.5)
    return tree, np.tile(arch, (3, 1, 1)), [5, 4, 7, 4, 5, 4]


def buffalo_plaid(t, st):
    """red and dark-red buffalo check, gliding slowly"""
    a = ((xx[:, None] + int(t * 1.5)) // 2) % 2
    b = ((yy[None, :] + int(t * 3)) // 5) % 2
    lvl = np.where(a & b, 0.85, np.where(a | b, 0.45, 0.08))
    tree = lvl[..., None] * np.array(C["R"])
    arch = np.where(((np.arange(100) + int(t * 4)) // 8 % 2 == 0)[:, None], np.array(C["R"]) * 0.7, np.array(C["r"]) * 0.3)
    return tree, np.tile(arch, (3, 1, 1)), [6, 3, 7, 3, 6, 3]


def wrapping_paper(t, st):
    """gold polka dots on green paper, then red-and-gold stripes, scrolling down"""
    if (t // 7) % 2 == 0:
        dots = ((xx[:, None] + (yy[None, :] + int(t * 3)) // 4) % 3 == 0) & ((yy[None, :] + int(t * 3)) % 4 == 0)
        tree = np.where(dots[..., None], np.array(C["Y"]) * 0.8, np.array(C["G"]) * 0.45)
    else:
        s = ((yy[None, :] + xx[:, None] + int(t * 4)) // 3) % 2
        tree = np.where(s[..., None] == 0, np.array(C["R"]) * 0.7, np.array(C["Y"]) * 0.6) * np.ones((W, H, 1))
    arch = np.array(C["Y"]) * 0.4 * np.ones((3, 100, 3))
    return tree, arch, [5, 5, 8, 5, 5, 5]


def comet(t, st):
    """a golden comet circles round and round the tree as it climbs, leaving sparkles; the arches catch it"""
    sp = st.setdefault("sp", np.zeros((W, H)))
    sp *= 0.9
    ph = t * 2.2
    x = (math.sin(ph) * 0.5 + 0.5) * (W - 1)
    y = (t * 6) % (H + 10) - 5
    for k in range(6):
        xi, yi = int(round((math.sin(ph - k * 0.15) * 0.5 + 0.5) * (W - 1))), int(y - k * 1.2)
        if 0 <= yi < H:
            sp[xi, yi] = max(sp[xi, yi], 1 - k / 6)
    tree = sp[..., None] * np.array(C["Y"]) + np.array([0, 0.005, 0.03])
    top = y > H - 4
    arch = np.array(C["Y"]) * (0.6 if top else 0.15) * np.ones((3, 100, 3))
    return tree, arch, [3, 3, 10 if top else 5, 3, 3, 3]


def gift_rain(t, st):
    """little presents fall and stack up at the bottom; when it's full they sparkle away"""
    pile = st.setdefault("pile", np.zeros(W, int))
    falling = st.setdefault("f", [])
    cols = st.setdefault("c", {})
    cyc = t % 16
    if cyc < 0.05 and t > 1:
        pile[:] = 0
        cols.clear()
    if cyc < 13 and rng.random() < 0.12:
        x = int(rng.integers(0, W // 2)) * 2
        falling.append([x, H - 1.0, ["R", "G", "Y", "U", "P"][int(rng.integers(0, 5))]])
    tree = np.zeros((W, H, 3))
    keep = []
    for f in falling:
        f[1] -= 0.7
        land = max(pile[f[0]], pile[f[0] + 1])
        if f[1] <= land:
            for dx in (0, 1):
                for dy in range(3):
                    cols[(f[0] + dx, land + dy)] = f[2]
                pile[f[0] + dx] = land + 3
            continue
        keep.append(f)
        for dx in (0, 1):
            for dy in range(3):
                yy_ = int(f[1]) + dy
                if 0 <= yy_ < H:
                    tree[f[0] + dx, yy_] = np.array(C[f[2]]) * 0.7
    st["f"] = keep
    fade = 1 if cyc < 13 else max(0, 1 - (cyc - 13) / 3)
    for (x, y), c in cols.items():
        if y < H:
            tree[x, y] = np.array(C[c]) * 0.6 * fade * (1 if fade == 1 or rng.random() > 0.3 else 2)
    arch = np.array(C["G"]) * 0.3 * np.ones((3, 100, 3))
    return tree, arch, [4, 4, 6 + 4 * (cyc > 13), 4, 4, 4]


def fireflies(t, st):
    """warm little lights drifting slowly all over the tree, like fireflies on a summer night in winter"""
    f = st.setdefault("f", rng.random((22, 4)))
    tree = np.zeros((W, H, 3))
    for i, (x0, y0, a, b) in enumerate(f):
        x = (x0 + 0.15 * math.sin(t * (0.3 + a * 0.4) + i)) % 1
        y = (y0 + 0.08 * math.sin(t * (0.2 + b * 0.3) + i * 2)) % 1
        k = 0.5 + 0.5 * math.sin(t * (1 + a) + i)
        tree[int(x * (W - 1)), int(y * (H - 1))] += np.array(C["W"]) * k
    arch = np.array(C["W"]) * 0.2 * np.ones((3, 100, 3))
    return tree, arch, [2, 2, 6, 2, 2, 2]


def ornament_drop(t, st):
    """shiny ornaments drop onto the tree's branches one by one and bounce to a stop"""
    orn = st.setdefault("o", [])
    if len(orn) < 14 and rng.random() < 0.06:
        orn.append({"x": int(rng.integers(0, W - 1)), "y": float(H), "v": 0.0, "rest": int(rng.integers(3, 44)),
                    "c": ["R", "Y", "U", "P", "S"][int(rng.integers(0, 5))], "b": 0})
    tree = np.tile(np.array(C["g"]) * 0.5, (W, H, 1))
    for o in orn:
        if o["b"] < 3:
            o["v"] -= 0.12
            o["y"] += o["v"]
            if o["y"] <= o["rest"]:
                o["y"], o["v"], o["b"] = o["rest"], -o["v"] * 0.4, o["b"] + 1
        y = int(o["y"])
        for dx in (0, 1):
            for dy in (0, 1, 2):
                if 0 <= y + dy < H:
                    tree[o["x"] + dx, y + dy] = np.array(C[o["c"]]) * (0.9 if dy == 2 and dx == 0 else 0.6)
    if t > 14:
        tree *= max(0, 1 - (t - 14) / 2)
    arch = np.array(C["g"]) * 0.4 * np.ones((3, 100, 3))
    return tree, arch, [4, 4, 4 + len(orn) * 0.4, 4, 4, 4]


# ------------------------------------------------------------------ 2026-12-02 (2): candy cane, bubbles, shooting star
def _cane():
    """the candy cane's pixels and how far along the cane each one is (for the stripes)"""
    along, m = np.full((W, H), -1.0), np.zeros((W, H), bool)
    for x in range(W):
        for y in range(H):
            if 7 <= x <= 9 and 3 <= y <= 38:                       # the straight part
                m[x, y], along[x, y] = True, (38 - y) + (x - 7) * 0.7
            dx, dy = (x - 5.5), (y - 38) / 2.0                     # the hook (round, tree pixels are taller than wide)
            d = math.hypot(dx, dy)
            if y >= 38 and 2.4 <= d <= 4.6:
                m[x, y], along[x, y] = True, -math.atan2(dy, dx) * 6 - (d - 2.4) * 0.7
            if 2 <= x <= 4 and 31 <= y < 38:                       # the end of the hook
                m[x, y], along[x, y] = True, -20 - (38 - y) + (x - 2) * 0.7
    return m, along


CANE_M, CANE_S = _cane()


def candy_cane_picture(t, st):
    """a big candy cane: it draws itself in from the bottom, then its red stripes run round and round it"""
    tree = np.zeros((W, H, 3))
    sky(t, tree, 0.5)
    show = CANE_M & ((yy[None, :] <= t * 20) | (t > 2.5))
    stripe = ((CANE_S + t * 6) // 2.5) % 2 == 0
    glint = np.exp(-((CANE_S - (t * 14) % 70 + 10) ** 2) / 4)       # a shine sliding along the cane
    col = np.where(stripe[..., None], np.array(C["R"]), np.array([0.85, 0.8, 0.75]))
    col = col + glint[..., None] * 0.5
    fade = min(1, (16 - t) / 1.2)
    tree = np.where(show[..., None], col * fade, tree)
    a = (np.arange(100) + int(t * 8)) // 5 % 2 == 0
    arch = np.where(a[:, None], np.array(C["R"]) * 0.8, np.array([0.7, 0.65, 0.6]))
    lv = [8 if int(t * 4) % 2 == c % 2 else 3 for c in range(6)]
    lv[2] = 8
    return tree, np.tile(arch, (3, 1, 1)), lv


def bubbles(t, st):
    """soap-bubble rings floating up the tree, wobbling side to side, popping in a sparkle at the top"""
    bs = st.setdefault("b", [])
    pops = st.setdefault("pops", [])
    if t < 15 and (not bs or t - st.get("last", -9) > 1.15):
        st["last"] = t
        hue = [(0.2, 0.6, 1.0), (0.9, 0.3, 0.8), (0.3, 0.95, 0.7), (1.0, 0.75, 0.2), (0.6, 0.4, 1.0)][len(pops) % 5]
        bs.append({"x": rng.uniform(2, 9), "y": -6.0, "r": rng.uniform(1.6, 3.4), "sp": rng.uniform(5, 9),
                   "ph": rng.uniform(0, 6.3), "c": np.array(hue), "top": rng.uniform(H - 12, H - 3)})
        pops.append(None)
    tree = np.zeros((W, H, 3)) + np.array([0.0, 0.01, 0.04])
    X, Y = np.meshgrid(xx, yy, indexing="ij")
    keep = []
    for b in bs:
        b["y"] += b["sp"] / FPS
        cx = b["x"] + math.sin(t * 1.6 + b["ph"]) * 1.2
        if b["y"] > b["top"]:                                      # pop!
            st.setdefault("sparks", []).append([cx, b["y"], 1.0, b["c"]])
            continue
        keep.append(b)
        d = np.hypot(X - cx, (Y - b["y"]) / 2.0)
        ring = np.clip(1 - np.abs(d - b["r"]) * 2.2, 0, 1)
        inside = (d < b["r"]) * 0.08
        shine = np.clip(1 - np.hypot(X - (cx - b["r"] * 0.45), (Y - b["y"] - b["r"]) / 2.0) * 1.5, 0, 1)
        tree += (ring + inside)[..., None] * b["c"] + shine[..., None] * 0.6
    st["b"] = keep
    sp_keep = []
    for s_ in st.get("sparks", []):
        s_[2] -= 1 / (FPS * 0.6)
        if s_[2] > 0:
            sp_keep.append(s_)
            r = (1 - s_[2]) * 4
            d = np.hypot(X - s_[0], (Y - s_[1]) / 2.0)
            tree += (np.clip(1 - np.abs(d - r) * 2, 0, 1) * s_[2] * (rng.random((W, H)) > 0.4))[..., None] * (s_[3] * 0.5 + 0.5)
    st["sparks"] = sp_keep
    if t > 15:
        tree *= max(0, 1 - (t - 15) / 1.5)
    arch = np.zeros((3, 100, 3))
    for k, b in enumerate(keep[-3:]):
        arch[k] = b["c"] * 0.45 * (0.6 + 0.4 * np.sin(np.arange(100) / 8 + t * 2))[:, None]
    lv = [3 + 4 * (0.5 + 0.5 * math.sin(t * 2 + c)) for c in range(6)]
    lv[2] = 4 + 6 * min(1, len(sp_keep))                            # the star twinkles on every pop
    return tree, arch, lv


def shooting_star(t, st):
    """a shooting star flies up the tree from the bottom, faster and faster, with a long sparkling tail -
    and when it reaches the top the real star lights up and showers gold down the tree. Three times."""
    period = 16 / 3
    k = t % period
    sp = st.setdefault("sp", np.zeros((W, H)))
    sp *= 0.88
    tree = np.zeros((W, H, 3)) + np.array([0.0, 0.005, 0.03])
    fly = 2.2                                                       # seconds from the ground to the top
    star_lv, arch_k = 2.0, 0.08
    if k < fly:
        p = (k / fly) ** 1.6                                        # speeds up as it climbs
        y = p * (H + 2) - 2
        x = (W - 1) / 2 + math.sin(p * 9 + int(t / period)) * (W / 2 - 1.5) * (1 - p)   # swirls in to the middle
        for j in range(10):                                         # the tail
            yj = int(y - j * 1.4)
            xj = int(round((W - 1) / 2 + math.sin(max(0, p - j * 0.03) * 9 + int(t / period)) * (W / 2 - 1.5) * (1 - p + j * 0.03)))
            if 0 <= yj < H and 0 <= xj < W:
                sp[xj, yj] = max(sp[xj, yj], 1 - j / 10)
        for _ in range(2):                                          # sparkles shed by the tail
            yj = int(y - rng.uniform(2, 12))
            if 0 <= yj < H:
                sp[rng.integers(0, W), yj] = max(0.5, sp[0, 0])
        star_lv = 2 + 6 * p
        arch_k = 0.1 + 0.3 * p
    else:
        a = k - fly                                                 # it has reached the top: the star blazes
        star_lv = 10 if a < 1.5 else max(4, 10 - (a - 1.5) * 3)
        if a < 0.15:                                                # a flash across the whole tree
            tree += np.array(C["Y"]) * 0.6 * (1 - a / 0.15)
        gold = st.setdefault("gold", [])
        if a < 0.9 and rng.random() < 0.8:
            for _ in range(1):
                gold.append([rng.uniform(0, W - 1), H - 1.0, rng.uniform(14, 26)])
        keep = []
        for g in gold:
            g[1] -= g[2] / FPS
            if g[1] >= 0:
                keep.append(g)
                sp[int(g[0]), int(g[1])] = max(sp[int(g[0]), int(g[1])], 1.0)
        st["gold"] = keep
        arch_k = 0.7 * max(0, 1 - a / 2.5)
    tree += sp[..., None] * np.array([1.0, 0.85, 0.5])
    if k < fly and 0 <= int(y) < H:                                 # the bright white head
        tree[int(round(x)), int(y)] = [1.0, 1.0, 0.9]
    tree[:, H - 2:] += np.array(C["Y"]) * (star_lv / 10) * 0.5      # the top of the tree glows with the star
    arch = np.array(C["Y"]) * arch_k * np.ones((3, 100, 3))
    lv = [2 + 6 * arch_k] * 6
    lv[2] = star_lv
    return tree, arch, lv


# ------------------------------------------------------------------ 2026-12-02 (3): swirl, water blobs
def _hsv(h, sat=1.0, v=1.0):
    h = (h % 1.0) * 6
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, u = v * (1 - sat), v * (1 - sat * f), v * (1 - sat * (1 - f))
    r = np.choose(i, [v + 0 * f, q, p, p, u, v + 0 * f])
    g = np.choose(i, [u, v + 0 * f, v + 0 * f, q, p, p])
    b = np.choose(i, [p, p, u, v + 0 * f, v + 0 * f, q])
    return np.stack([r, g, b], -1)


def swirl(t, st):
    """spiral bands twisting round the tree: Christmas red/green/white first, then a rainbow galaxy,
    the twist winding tighter and looser and spinning one way then the other"""
    twist = 1.5 + 1.2 * math.sin(t * 0.35)
    spin = math.sin(t * 0.25 + 0.6) * 2.4
    u = xx[:, None] / W + yy[None, :] / H * twist - t * spin * 0.25
    band = (u * 3) % 1.0
    if t < 9:                                                      # red, white, green candy swirl
        pal = np.array([C["R"], (0.8, 0.75, 0.7), C["G"]])
        col = pal[(np.floor(u * 3) % 3).astype(int)]
        edge = np.clip(np.minimum(band, 1 - band) * 8, 0, 1)
        tree = col * (0.25 + 0.75 * edge)[..., None]
    else:                                                          # rainbow galaxy, a white core spinning up
        tree = _hsv(u + t * 0.05) * (0.35 + 0.65 * (0.5 + 0.5 * np.cos(band * 6.283)))[..., None]
        core = np.exp(-((yy[None, :] - (t - 9) * 7 % (H + 10) + 5) ** 2) / 6)
        tree = tree + core[..., None] * 0.5
    if t < 1:
        tree *= t
    if t > 16:
        tree *= max(0, (18 - t) / 2)
    au_ = np.arange(100) / 100
    arch = np.stack([_hsv(au_ * 2 - t * spin * 0.25 + k / 3, 0.9 if t >= 9 else 0.0, 0.5) for k in range(3)])
    if t < 9:
        arch = np.stack([np.where(((au_ * 6 + t * spin * 0.3 + k) % 2 < 1)[:, None], np.array(C["R"]) * 0.7, np.array(C["G"]) * 0.7) for k in range(3)])
    lv = [3 + 6 * (0.5 + 0.5 * math.sin(t * spin * 1.5 + c * 1.05)) for c in range(6)]
    lv[2] = 7 + 3 * (0.5 + 0.5 * math.sin(t * 2))
    return tree, arch, lv


def blobs(t, st):
    """wobbly water blobs with real-ish physics: gravity pulls them down, they bounce off the ground
    and the sides, bump into each other and merge like liquid where they touch. Every few seconds
    the ground 'kicks' and throws them all back up the tree."""
    if "b" not in st:
        cols = [(0.1, 0.45, 1.0), (0.0, 0.85, 0.75), (0.55, 0.2, 1.0), (0.1, 0.9, 0.35), (0.95, 0.2, 0.55)]
        st["b"] = [{"x": rng.uniform(2, 9), "y": rng.uniform(20, 45), "vx": rng.uniform(-6, 6), "vy": 0.0,
                    "r": rng.uniform(1.3, 1.8), "c": np.array(c), "sq": 0.0} for c in cols]
        st["kick"] = 3.5
    dt, g = 1 / FPS, -38.0
    B = st["b"]
    kicked = False
    if t >= st["kick"] and t < 15:                                 # the ground throws everything back up
        st["kick"] += rng.uniform(3.0, 4.0)
        kicked = True
        for b in B:
            b["vy"] = rng.uniform(26, 46)
            b["vx"] += rng.uniform(-5, 5)
    for b in B:
        b["vy"] += g * dt
        b["x"] += b["vx"] * dt
        b["y"] += b["vy"] * dt * 2                                 # tree pixels are taller than wide
        b["sq"] *= 0.85
        if b["y"] - b["r"] * 2 < 0:                                # bounce off the ground, squash
            b["y"] = b["r"] * 2
            if b["vy"] < -3:
                b["sq"] = min(0.5, -b["vy"] / 60)
            b["vy"] = -b["vy"] * 0.62
            b["vx"] *= 0.9
        if b["x"] < b["r"] * 0.6 or b["x"] > W - 1 - b["r"] * 0.6:   # bounce off the sides
            b["x"] = min(max(b["x"], b["r"] * 0.6), W - 1 - b["r"] * 0.6)
            b["vx"] = -b["vx"] * 0.8
    for i in range(len(B)):                                        # blobs bump into each other
        for j in range(i + 1, len(B)):
            a, c = B[i], B[j]
            dx, dy = c["x"] - a["x"], (c["y"] - a["y"]) / 2
            d = math.hypot(dx, dy) or 0.01
            m = (a["r"] + c["r"]) * 0.95
            if d < m:
                nx, ny = dx / d, dy / d
                push = (m - d) / 2
                a["x"] -= nx * push; c["x"] += nx * push
                a["y"] -= ny * push * 2; c["y"] += ny * push * 2
                rv = (c["vx"] - a["vx"]) * nx + (c["vy"] - a["vy"]) * ny
                if rv < 0:
                    a["vx"] += rv * nx * 0.9; a["vy"] += rv * ny * 0.9
                    c["vx"] -= rv * nx * 0.9; c["vy"] -= rv * ny * 0.9
    X, Y = np.meshgrid(xx, yy, indexing="ij")
    field = np.zeros((W, H))
    colw = np.zeros((W, H, 3))
    for b in B:                                                    # metaballs: they melt together like liquid
        sx = 1 + b["sq"]
        sy = 1 - b["sq"] * 0.8
        wob = 1 + 0.08 * np.sin(np.arctan2(Y - b["y"], X - b["x"]) * 3 + t * 6)
        d2 = ((X - b["x"]) / sx) ** 2 + ((Y - b["y"]) / (2 * sy)) ** 2 + 0.01
        f = ((b["r"] * wob) ** 2 / d2) ** 1.6
        field += f
        colw += f[..., None] * b["c"]
    colw /= np.maximum(field, 1e-6)[..., None]
    inside = np.clip((field - 1.0) * 3, 0, 1)
    rim = np.clip(1 - np.abs(field - 1.1) * 4, 0, 1)
    tree = colw * (inside * 0.55)[..., None] + (colw * 0.5 + 0.5) * rim[..., None] * 0.9
    tree += np.array([0.0, 0.01, 0.03])
    if t < 0.8:
        tree *= t / 0.8
    if t > 16:
        tree *= max(0, (17.5 - t) / 1.5)
    hit = max(b["sq"] for b in B)
    arch = np.zeros((3, 100, 3))
    for k in range(3):
        arch[k] = B[k]["c"] * (0.25 + 0.6 * hit) * (0.7 + 0.3 * np.sin(np.arange(100) / 6 + t * 3 + k))[:, None]
    lv = [3 + 14 * B[c % len(B)]["sq"] for c in range(6)]           # house lights thump when blobs land
    lv[2] = 10 if kicked else 5 + 8 * hit
    return tree, arch, lv


# ------------------------------------------------------------------ 2026-12-02 (4): smiley emojis
FACES = {   # 6 wide x 9 tall, drawn for the tree's tall pixels; "." = outside, "K" = dark (eyes, mouth)
    "smile":  [".YYYY.", "YYYYYY", "YKYYKY", "YKYYKY", "YYYYYY", "YKYYKY", "YYKKYY", "YYYYYY", ".YYYY."],
    "blink":  [".YYYY.", "YYYYYY", "YYYYYY", "KKYYKK", "YYYYYY", "YKYYKY", "YYKKYY", "YYYYYY", ".YYYY."],
    "wink":   [".YYYY.", "YYYYYY", "YKYYYY", "YKYKKY", "YYYYYY", "YKYYKY", "YYKKYY", "YYYYYY", ".YYYY."],
    "grin":   [".YYYY.", "YYYYYY", "YKYYKY", "YKYYKY", "YYYYYY", "YKKKKY", "YKRRKY", "YYKKYY", ".YYYY."],
    "hearts": [".YYYY.", "YYYYYY", "RRYYRR", "RRYYRR", "YRYYRY", "YKYYKY", "YYKKYY", "YYYYYY", ".YYYY."],
    "laugh":  [".YYYY.", "YYYYYY", "YYYYYY", "KKYYKK", "YYYYYY", "YKKKKY", "YKRRKY", "YYKKYY", ".YYYY."],
    "cool":   [".YYYY.", "YYYYYY", "KKKKKK", "KKYYKK", "YYYYYY", "YKYYKY", "YYKKYY", "YYYYYY", ".YYYY."],
    "tongue": [".YYYY.", "YYYYYY", "YKYYKY", "YKYYKY", "YYYYYY", "YKYYKY", "YYKKYY", "YYRRYY", ".YRRY."],
}
FACE_H = 9


def _face(name):
    g = np.zeros((6, FACE_H, 3))
    for r, row in enumerate(reversed(FACES[name])):
        for x, ch in enumerate(row):
            if ch in "YR":
                g[x, r] = (1.0, 0.72, 0.0) if ch == "Y" else (0.95, 0.05, 0.08)
    return g


FACE_PX = {k: _face(k) for k in FACES}


def smileys(t, st):
    """lots of yellow smiley emojis floating up the tree two by two, bobbing about, blinking and winking;
    every few seconds they all burst out laughing together and bounce, and the house lights go with them"""
    if "f" not in st:
        kinds = ["smile", "grin", "hearts", "wink", "cool", "tongue"]
        st["f"] = [{"col": i % 2, "y": 44 - i * 6.5, "kind": kinds[i % len(kinds)],
                    "ph": rng.uniform(0, 6.3), "blink": rng.uniform(1, 4)} for i in range(14)]
    tree = np.zeros((W, H, 3)) + np.array([0.01, 0.0, 0.03])
    laugh = (t % 6) > 4.6                                          # everyone laughs together
    for f in st["f"]:
        f["y"] += 5.5 / FPS
        if f["y"] > H + 2:                                         # off the top: comes back at the bottom as someone new
            f["y"] -= 14 * 6.5
            f["kind"] = rng.choice(list(FACES))
        kind = f["kind"]
        if laugh:
            kind = "laugh"
        elif (t + f["ph"]) % f["blink"] < 0.15:
            kind = "blink" if kind not in ("cool", "wink") else kind
        hop = abs(math.sin(t * 9 + f["ph"])) * 3 if laugh else math.sin(t * 2 + f["ph"]) * 0.8
        y0 = int(round(f["y"] + hop))
        x0 = f["col"] * 6 + (1 if laugh and int(t * 9 + f["ph"]) % 2 else 0) * (1 - 2 * f["col"])
        px = FACE_PX[kind]
        for dx in range(6):
            X = x0 + dx
            if not 0 <= X < W:
                continue
            for dy in range(FACE_H):
                Y = y0 + dy
                if 0 <= Y < H and px[dx, dy].any():
                    tree[X, Y] = px[dx, dy]
    if t < 1:
        tree *= t
    if t > 16.5:
        tree *= max(0, (18 - t) / 1.5)
    au_ = np.arange(100)
    yel = np.array([1.0, 0.72, 0.0])
    if laugh:
        arch = np.tile((yel * (0.4 + 0.5 * (((au_ + int(t * 20)) // 6) % 2)))[None], (3, 1, 1)) if False else \
            np.stack([np.outer(0.35 + 0.5 * (((au_ + int(t * 20) + k * 7) // 6) % 2), yel) for k in range(3)])
        lv = [10 if int(t * 9) % 2 == c % 2 else 2 for c in range(6)]
        lv[2] = 10
    else:
        arch = np.stack([np.outer(0.25 + 0.2 * np.sin(au_ / 10 - t * 2 + k), yel) for k in range(3)])
        lv = [4 + 2 * math.sin(t * 2 + c) for c in range(6)]
        lv[2] = 7
    return tree, arch, lv


# ------------------------------------------------------------------ big emojis (one face filling the tree's width)
BIG_BASE = ["...YYYY...", ".YYYYYYYY.", "YYYYYYYYYY", "@1", "@2", "@3", "@4", "@5", "@6", ".YYYYYYYY.", "...YYYY..."]
BIG_PARTS = {   # rows 3-8 of each face (10 wide; it sits in the middle 10 strands, so it is whole on 10 or 12)
    "smile":  ["YYKKYYKKYY", "YYKKYYKKYY", "YYYYYYYYYY", "YKYYYYYYKY", "YYKYYYYKYY", "YYYKKKKYYY"],
    "blink":  ["YYYYYYYYYY", "YKKKYYKKKY", "YYYYYYYYYY", "YKYYYYYYKY", "YYKYYYYKYY", "YYYKKKKYYY"],
    "wink":   ["YYKKYYYYYY", "YYKKYKKKYY", "YYYYYYYYYY", "YKYYYYYYKY", "YYKYYYYKYY", "YYYKKKKYYY"],
    "hearts": ["YRYRYYRYRY", "YRRRYYRRRY", "YYRYYYYRYY", "YKYYYYYYKY", "YYKYYYYKYY", "YYYKKKKYYY"],
    "cool":   ["KKKKKKKKKK", "YKKKYYKKKY", "YYYYYYYYYY", "YYYYYYYYKY", "YYYYYYYKYY", "YYYKKKKYYY"],
    "tongue": ["YYKKYYKKYY", "YYKKYYKKYY", "YYYYYYYYYY", "YKKKKKKKKY", "YYYKRRKYYY", "YYYYRRYYYY"],
    "laugh":  ["YKYYYYYYKY", "YYKYYYYKYY", "YKYYYYYYKY", "YKKKKKKKKY", "YYKRRRRKYY", "YYYKKKKYYY"],
    "wow":    ["YYKKYYKKYY", "YYKKYYKKYY", "YYYYYYYYYY", "YYYYKKYYYY", "YYYKYYKYYY", "YYYYKKYYYY"],
}


def _big(kind):
    rows = []
    for r in BIG_BASE:
        rows.append("." + (BIG_PARTS[kind][int(r[1]) - 1] if r.startswith("@") else r) + ".")
    g = np.zeros((W, len(rows) * 2, 3))
    for r, row in enumerate(reversed(rows)):
        for x, ch in enumerate(row):
            if ch in "YR":
                g[x, 2 * r] = g[x, 2 * r + 1] = (1.0, 0.72, 0.0) if ch == "Y" else (0.95, 0.05, 0.08)
    return g


BIG_PX = {k: _big(k) for k in BIG_PARTS}


def big_smileys(t, st):
    """one BIG smiley at a time: it bounces up into the middle of the tree, pulls faces (wink, heart eyes,
    sunglasses, tongue out, wow, laughing), then floats up and away and the next one bounces in"""
    order = ["smile", "wink", "hearts", "cool", "tongue", "wow", "laugh"]
    per = 6.0
    k = int(t // per)
    a = t % per
    face = order[(k * 2) % len(order)] if a < 3 else order[(k * 2 + 1) % len(order)]
    if a < 3 and (a % 1.6) > 1.45:
        face = "blink"
    if 4.6 < a < 5.4:
        face = "laugh"
    h = BIG_PX["smile"].shape[1]
    mid = (H - h) // 2
    if a < 1.0:                                                    # bounces in from below
        y = -h + (mid + h) * (1 - (1 - a) ** 2) + abs(math.sin(a * 9)) * 3 * (1 - a)
    elif a > per - 1.0:                                            # floats away out of the top
        y = mid + (H - mid) * ((a - (per - 1.0)) / 1.0) ** 1.5
    else:
        y = mid + (abs(math.sin(a * 9)) * 2.5 if 4.6 < a < 5.4 else math.sin(a * 2.2) * 1.2)
    tree = np.zeros((W, H, 3)) + np.array([0.01, 0.0, 0.03])
    tw = st.setdefault("tw", rng.random((W, H)))                   # little twinkles behind it
    tree += ((np.sin(tw * 40 + t * 3) > 0.96)[..., None] * np.array([1.0, 0.72, 0.0]) * 0.3)
    px = BIG_PX[face]
    if face == "hearts":
        beat = 0.6 + 0.4 * abs(math.sin(a * 6))
        px = px.copy()
        red = px[..., 1] < 0.2
        px[red] *= beat
    y0 = int(round(y))
    shake = (1 if int(t * 12) % 2 else -1) if 4.6 < a < 5.4 else 0
    for x in range(W):
        X = x + shake
        if not 0 <= X < W:
            continue
        for dy in range(h):
            Y = y0 + dy
            if 0 <= Y < H and px[x, dy].any():
                tree[X, Y] = px[x, dy]
    if t < 0.5:
        tree *= t / 0.5
    au_ = np.arange(100)
    yel = np.array([1.0, 0.72, 0.0])
    if 4.6 < a < 5.4:
        arch = np.stack([np.outer(0.35 + 0.5 * (((au_ + int(t * 20) + i * 7) // 6) % 2), yel) for i in range(3)])
        lv = [10 if int(t * 9) % 2 == c % 2 else 2 for c in range(6)]
    else:
        arch = np.stack([np.outer(0.3 + 0.2 * np.sin(au_ / 10 - t * 2 + i), yel if face != "hearts" else np.array(C["R"])) for i in range(3)])
        lv = [4 + 2 * math.sin(t * 2 + c) for c in range(6)]
    lv[2] = 10 if a < 1.0 else 7
    return tree, arch, lv


# ------------------------------------------------------------------ 2026-12-02 (5): wreath, cross + angels, manger, reindeer, cats, houses
C.update({"H": (0.9, 0.9, 0.95), "E": (0.35, 1.0, 0.1), "V": (0.3, 0.05, 0.5), "M": (1.0, 0.85, 0.5)})


def spr(rows, yscale=2):
    """a sprite of any width: rows (top first) -> (w, h) characters, bottom row first, rows repeated yscale times"""
    out = []
    for r in reversed(rows):
        out += [list(r)] * yscale
    return np.array(out).T


def blit(tree, sp, x0, y0, k=1.0, cmap=None):
    w, h = sp.shape
    for x in range(w):
        X = x0 + x
        if not 0 <= X < W:
            continue
        for y in range(h):
            c = sp[x, y]
            Y = y0 + y
            if c in ".K" or not 0 <= Y < H:
                continue
            tree[X, Y] = np.array(cmap[c] if cmap and c in cmap else C[c]) * k
    return tree


def stars_bg(st, t, n=26, k=0.5):
    """a dark night sky full of twinkling stars"""
    s_ = st.setdefault("stars", [(rng.integers(0, W), rng.integers(0, H), rng.uniform(0, 6.3)) for _ in range(n)])
    tree = np.zeros((W, H, 3)) + np.array([0.0, 0.004, 0.035]) * (0.6 + 0.4 * yy[None, :, None] / H)
    for x, y, ph in s_:
        tree[x, y] += np.array([0.8, 0.8, 1.0]) * k * max(0, math.sin(t * 1.7 + ph)) ** 3
    return tree


def wreath(t, st):
    """a big green wreath with a red bow, its lights chasing round it and twinkling"""
    tree = np.zeros((W, H, 3)) + np.array([0.0, 0.004, 0.02])
    cx, cy = 5.5, 28
    X, Y = np.meshgrid(xx, yy, indexing="ij")
    ang = np.arctan2((Y - cy) / 2.0, X - cx)
    d = np.hypot(X - cx, (Y - cy) / 2.0)
    ring = (d > 3.0) & (d < 6.2)
    tex = 0.55 + 0.45 * np.sin(ang * 9 + d * 3)
    grow = min(1, t / 1.5)
    ring &= ((ang + math.pi) / (2 * math.pi)) <= grow                 # it draws itself round in a circle
    tree[ring] = (np.array(C["G"]) * tex[..., None])[ring]
    bulbs = st.setdefault("bulbs", [(a, rng.uniform(3.6, 5.6)) for a in np.linspace(0, 6.283, 14, endpoint=False)])
    pal = [C["R"], C["Y"], C["U"], C["H"], C["P"]]
    for i, (a, r) in enumerate(bulbs):
        bx, by = int(round(cx + math.cos(a) * r)), int(round(cy + math.sin(a) * r * 2))
        if ring[min(max(bx, 0), W - 1), min(max(by, 0), H - 1)]:
            col = np.array(pal[(i + int(t * 3)) % len(pal)])
            tree[bx, by] = col * (0.6 + 0.4 * math.sin(t * 5 + i))
    bow = spr(["RR..RR", "RRRRRR", ".RRRR.", "R.RR.R", "R....R"], 1)
    if t > 1.5:
        blit(tree, bow, 3, 15)
    fade = max(0, min(1, (18 - t) / 1.2))
    arch = np.stack([np.where((((np.arange(100) + int(t * 10) + i * 5) // 5) % 3 == 0)[:, None], np.array(C["R"]) * 0.7,
                              np.array(C["G"]) * 0.5) for i in range(3)])
    lv = [5 + 3 * math.sin(t * 3 + c) for c in range(6)]
    lv[2] = 8
    return tree * fade, arch * fade, lv


ANGEL = [[".Y.", ".H.", "HHH", ".H.", "HHH"], [".Y.", ".H.", "H.H", "HHH", "HHH"]]


def cross_angels(t, st):
    """a glowing golden cross in the middle of the tree with rays of light turning slowly behind it,
    and little angels with gold haloes flying up past it on both sides, flapping their wings"""
    tree = stars_bg(st, t, 18, 0.35)
    X, Y = np.meshgrid(xx, yy, indexing="ij")
    cx, cy = 5.5, 33
    ang = np.arctan2((Y - cy) / 2.0, X - cx)
    rays = np.clip(np.sin(ang * 8 + t * 0.4), 0, 1) ** 2 * np.exp(-np.hypot(X - cx, (Y - cy) / 2) / 7)
    glow = min(1, t / 3)
    tree += rays[..., None] * np.array([1.0, 0.75, 0.3]) * 0.5 * glow
    cross = ((np.abs(X - cx) < 1.0) & (Y >= 10) & (Y <= 44)) | ((np.abs(Y - cy) < 2.0) & (X >= 2) & (X <= 9))
    pulse = 0.75 + 0.25 * math.sin(t * 1.5)
    up = Y <= 10 + glow * 40                                          # it lights from the bottom up
    tree[cross & up] = np.array([1.0, 0.85, 0.55]) * pulse
    for k, side in enumerate([0, 9]):                                 # two angels on each side, taking turns
        for j in range(2):
            ph = (t * 4.0 + j * 27 + k * 13) % 60 - 8
            fr = ANGEL[int(t * 6 + k) % 2]
            blit(tree, spr(fr, 1), side + (1 if (int(t * 2 + j) % 2 and side == 0) else 0), int(ph), 0.9)
    fade = max(0, min(1, (18 - t) / 1.5))
    arch = np.array([1.0, 0.8, 0.45]) * 0.45 * glow * (0.7 + 0.3 * np.sin(np.arange(100) / 8 + t))[None, :, None] * np.ones((3, 1, 3))
    lv = [3 + 4 * glow] * 6
    lv[2] = 10 * glow
    return tree * fade, arch * fade, lv


STABLE = spr([".....BB.....", "....BBBB....", "...BB..BB...", "..BB....BB..", ".BBBBBBBBBB.", ".B........B.",
              ".B.W....W.B.", ".B.U....b.B.", ".B.U.HH.b.B.", ".B.UYYYYb.B.", ".B..bbbb..B.", ".B..b..b..B."])


def manger(t, st):
    """a quiet night: stars twinkling, a stable with Mary, Joseph and the baby in the manger glowing warm,
    and one big bright star high above shining a soft beam of light down on them"""
    tree = stars_bg(st, t, 30, 0.55)
    sx, sy = 5.5, 44
    show = min(1, t / 2.5)
    X, Y = np.meshgrid(xx, yy, indexing="ij")
    beam = np.exp(-((X - sx) / (0.8 + (sy - Y) * 0.06)) ** 2) * (Y < sy) * (Y > 10) * 0.18 * show
    tree += beam[..., None] * np.array([1.0, 0.85, 0.5]) * (0.8 + 0.2 * math.sin(t * 2))
    tw = 0.8 + 0.2 * math.sin(t * 3)                                  # the star
    for dx, dy, k in [(0, 0, 1), (0, 0, 1), (-1, 0, .6), (1, 0, .6), (0, 2, .6), (0, -2, .6), (0, 1, .9), (0, -1, .9),
                      (-2, 0, .25 * tw), (2, 0, .25 * tw), (0, 4, .3 * tw), (0, -4, .3 * tw)]:
        for xx_ in (5, 6):
            X_ = xx_ + dx
            if 0 <= X_ < W and 0 <= sy + dy < H:
                tree[X_, sy + dy] = np.maximum(tree[X_, sy + dy], np.array([1.0, 0.92, 0.7]) * k * tw * show)
    blit(tree, STABLE, 0, 1, 0.85 * min(1, t / 1.5))
    for x in range(4, 8):                                             # the warm glow round the manger
        for y in range(5, 9):
            tree[x, y] += np.array([1.0, 0.6, 0.15]) * 0.25 * (0.7 + 0.3 * math.sin(t * 2.5 + x))
    fade = max(0, min(1, (18 - t) / 1.5))
    arch = np.array([0.02, 0.05, 0.3]) * np.ones((3, 100, 3)) + (rng.random((3, 100, 1)) > 0.97) * 0.6
    lv = [3, 3, 10 * show * tw, 3, 3, 3]
    return tree * fade, arch * fade, lv


REINDEER_RUN = [spr(["W.W.........", ".WW.W.......", "..WWW.......", "..bb........", ".bbbb.......", "Rbbb........",
                     "..bbbbbbbbb.", "...bbbbbbbbb", "...bbbbbbbb.", "...b.b..b.b.", "..b...b.b..b"], 2),
                spr(["W.W.........", ".WW.W.......", "..WWW.......", "..bb........", ".bbbb.......", "Rbbb........",
                     "..bbbbbbbbb.", "...bbbbbbbbb", "...bbbbbbbb.", "....bb..bb..", "....bb..bb.."], 2)]


def reindeer_fly(t, st):
    """reindeer gallop up into the sky one after another, legs going, Rudolph's nose blinking,
    leaving a trail of magic sparkles behind them"""
    tree = stars_bg(st, t, 16, 0.35)
    sp = st.setdefault("sp", np.zeros((W, H)))
    sp *= 0.9
    deer = []
    for j in range(3):
        y = (t - j * 5.8) * 9.0 - 22
        if -22 < y < H:
            deer.append((j, y))
            for _ in range(2):                                         # magic dust trailing below
                yy_ = int(y) - rng.integers(1, 6)
                if 0 <= yy_ < H:
                    sp[rng.integers(3, 12), yy_] = 1
    tree += sp[..., None] * np.array([1.0, 0.85, 0.4]) * 0.7
    for j, y in deer:
        fr = REINDEER_RUN[int(t * 8) % 2]
        nose = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(t * 6))
        blit(tree, fr, 0, int(y), 1.0, {"R": np.array(C["R"]) * (nose if j == 0 else 0.25)})
    fade = max(0, min(1, (18 - t) / 1.2))
    arch = np.array(C["b"]) * 0.4 * np.ones((3, 100, 3))
    lv = [6 if int(t * 8) % 2 == c % 2 else 3 for c in range(6)]
    lv[2] = 8
    return tree * fade, arch * fade, lv


CAT = [".O........O.", ".OO......OO.", ".OOOOOOOOOO.", "OOEEOOOOEEOO", "OOOOOPPOOOOO", "SOOOOOOOOOOS",
       ".OOOKOOKOOO.", "..OOOKKOOO..", "...OOOOOO...", "..OOOOOOOO..", ".OOOOHHOOOO.", ".OOOOHHOOOO.",
       ".OOOOHHOOOO.", ".OHH.OO.HHO."]


def cat(t, st):
    """a fluffy ginger cat sitting on the tree: it blinks, twitches its ears, swishes its tail,
    and little hearts float up when it purrs"""
    tree = np.zeros((W, H, 3)) + np.array([0.02, 0.0, 0.03])
    rows = list(CAT)
    if (t % 3.3) < 0.18:                                              # blink
        rows[3] = "OOKKOOOOKKOO"
    if (t % 5.1) < 0.25:                                              # ear twitch
        rows[0] = "..O.......O."
    body = spr(rows, 2)
    y0 = 6
    blit(tree, body, 0, y0, 1.0, {"O": (1.0, 0.42, 0.05), "S": (0.6, 0.6, 0.65)})
    sw = math.sin(t * 2.2)                                            # the tail swishes beside it
    for k in range(7):
        x = int(round(11 + sw * (k / 6) * 2 - (1 if k > 3 else 0)))
        y = y0 + 2 + k
        if 0 <= x < W:
            tree[min(max(x, 0), W - 1), y] = (1.0, 0.42, 0.05)
    hearts = st.setdefault("h", [])
    if int(t * 10) % 25 == 0 and (not hearts or hearts[-1][2] < t - 1):
        hearts.append([rng.integers(1, 10), y0 + 29.0, t])
    for h_ in hearts:
        h_[1] += 6 / FPS
        hx, hy = int(h_[0]), int(h_[1])
        for dx, dy in [(0, 0), (1, 0), (-1, 1), (0, 1), (1, 1), (2, 1)]:   # a little heart
            if 0 <= hx + dx < W and 0 <= hy + dy < H:
                tree[hx + dx, hy + dy] = np.array(C["P"]) * 0.9
    fade = max(0, min(1, (18 - t) / 1.2)) * min(1, t / 0.8)
    arch = np.array([1.0, 0.42, 0.05]) * 0.35 * np.ones((3, 100, 3))
    lv = [4 + 2 * math.sin(t * 4)] * 6                                # purring
    lv[2] = 7
    return tree * fade, arch * fade, lv


BLACK_CAT = ["..K......K..", "..KK....KK..", "..KKKKKKKK..", "..KEKKKKEK..", "..KKKKKKKK..", "...KKKKKK...",
             "....KKKK....", "...KKKKKK...", "..KKKKKKKK..", "..KKKKKKKK..", "..KKKKKKKK..", "..KKKKKKKK..",
             "..KK.KK.KK.."]


def black_cat(t, st):
    """a black cat sitting on a fence in front of a huge full moon, on a purple night: only its glowing
    green eyes show (blinking), its tail curls, and its shape stands out black against the moon"""
    tree = np.zeros((W, H, 3))
    tree += np.array([0.15, 0.02, 0.3]) * (0.25 + 0.75 * (yy[None, :, None] / H))
    tree += stars_bg(st, t, 14, 0.4) * 0.6
    X, Y = np.meshgrid(xx, yy, indexing="ij")
    rise = min(1, t / 3)
    mcy = 18 + 14 * rise
    moon = np.hypot(X - 5.5, (Y - mcy) / 2.0)
    tree[moon < 5.3] = np.array(C["M"]) * 0.95
    tree += (np.clip(1 - (moon - 5.3) / 2, 0, 1) * (moon >= 5.3))[..., None] * np.array(C["M"]) * 0.25
    for x in range(W):                                                # the fence
        for y in range(0, 7):
            if x % 3 == 1 or y in (2, 5):
                tree[x, y] = np.array([0.25, 0.1, 0.03])
    rows = list(BLACK_CAT)
    eyes = (t % 4) > 0.2
    if not eyes:
        rows[3] = "..KKKKKKKK.."
    cat_ = spr(rows, 2)
    y0 = 7
    w_, h_ = cat_.shape
    for x in range(w_):
        for y in range(h_):
            c = cat_[x, y]
            if c == "K":
                tree[x, y0 + y] = (0, 0, 0)
            elif c == "E":
                tree[x, y0 + y] = np.array(C["E"]) * (0.7 + 0.3 * math.sin(t * 3))
    for k in range(9):                                                # the tail, curling
        a = k / 8
        x = int(round(10 + a * 1.5 + math.sin(t * 1.5 + a * 3) * a * 1.2))
        y = int(y0 + 1 + a * 12)
        if 0 <= x < W and 0 <= y < H:
            tree[x, y] = 0
    fade = max(0, min(1, (18 - t) / 1.2))
    arch = np.array([0.2, 0.03, 0.4]) * np.ones((3, 100, 3))
    lv = [2, 2, 6, 2, 2, 2]
    return tree * fade, arch * fade, lv


HOUSE_A = spr(["..RR..", ".RRRR.", "RRRRRR", "bYbbYb", "bYbbYb", "bbbbbb", "bbOObb", "bbOObb"], 2)
HOUSE_B = spr(["......", "..GG..", ".GGGG.", "GGGGGG", "SYSSYS", "SYSSYS", "SSOOSS", "SSOOSS"], 2)


def snowy_houses(t, st):
    """two little houses with their windows lit, on a snowy night: the snow keeps falling, piles up on
    the roofs and the ground, and slowly buries them - until only a warm glow shows through the snow"""
    tree = stars_bg(st, t, 10, 0.3)
    blit(tree, HOUSE_A, 0, 0)
    blit(tree, HOUSE_B, 6, 0)
    win = (rng.random() > 0.02)
    snow = np.array([0.75, 0.8, 0.9])
    level = 22 * min(1, (t / 17) ** 1.3)                               # how deep the snow is
    bump = st.setdefault("bump", rng.random(W) * 2)
    roof = [12, 14, 16, 16, 14, 12, 0, 12, 14, 16, 14, 12]
    for x in range(W):
        lv_ = level + bump[x] * min(1, t / 4)
        cap = roof[x] + min(3, t / 4)                                 # snow on the roof
        for y in range(H):
            if y < lv_:
                glow = tree[x, y] * 0.25 if tree[x, y][0] > 0.6 and tree[x, y][2] < 0.2 else 0
                tree[x, y] = snow * (0.8 + 0.2 * math.sin(x * 3 + y)) + glow
            elif roof[x] and roof[x] <= y < cap:
                tree[x, y] = snow
    fl = st.setdefault("fl", [[rng.uniform(0, W), rng.uniform(0, H), rng.uniform(4, 9)] for _ in range(26)])
    for f in fl:
        f[1] -= f[2] / FPS
        f[0] += math.sin(t + f[2]) * 0.02
        if f[1] < level:
            f[1], f[0] = H - 1.0, rng.uniform(0, W)
        tree[int(f[0]) % W, int(f[1])] = snow
    fade = max(0, min(1, (19 - t) / 1.5))
    arch = snow * 0.35 * np.ones((3, 100, 3))
    lv = [4] * 6
    lv[2] = 6
    return tree * fade, arch * fade, lv


FISH = spr(["T..AA.", "TTAHKA", "T..AA."], 2)                   # facing right; K = the eye (shows the water)
FISH_KINDS = [{"A": (1.0, 0.35, 0.0), "H": (0.9, 0.9, 0.9), "T": (1.0, 0.35, 0.0)},     # clownfish
              {"A": (0.05, 0.2, 1.0), "H": (0.0, 0.05, 0.4), "T": (1.0, 0.75, 0.0)},    # blue tang
              {"A": (1.0, 0.8, 0.0), "H": (1.0, 0.8, 0.0), "T": (1.0, 0.55, 0.0)},      # yellow tang
              {"A": (0.6, 0.1, 1.0), "H": (1.0, 0.35, 0.7), "T": (0.6, 0.1, 1.0)}]      # angelfish


def fish_tank(t, st):
    """the tree becomes a fish tank (Anthony 2026-12-02): blue water with light rippling at the top,
    sand and swaying seaweed at the bottom, bubbles, and tropical fish swimming both ways"""
    if "fish" not in st:
        st["fish"] = [[rng.uniform(-6, 12), y, rng.choice([-1, 1]) * rng.uniform(1.6, 3.2), k % 4, rng.uniform(0, 6.3)]
                      for k, y in enumerate([8, 15, 22, 29, 36, 43])]
        st["weed"] = [(1, 11, 0.0), (5, 8, 1.7), (9, 13, 3.1), (11, 7, 4.4)]
        st["bub"] = []
    h = yy[None, :, None] / H
    tree = np.zeros((W, H, 3)) + np.array([0.0, 0.05, 0.25]) * (0.35 + 0.65 * h)       # deeper = darker
    for x in range(W):                                                              # light rippling near the top
        for y in range(H - 10, H):
            tree[x, y] += np.array([0.1, 0.3, 0.45]) * ((y - (H - 10)) / 10) * max(0, math.sin(x * 1.3 + t * 2.1 + y * 0.5)) ** 4
    tree[:, 0:2] = (0.35, 0.22, 0.06)                                               # sand
    for x0, hh, ph in st["weed"]:                                                   # seaweed sways
        for y in range(hh):
            x = int(round(x0 + math.sin(t * 1.3 + ph + y * 0.35) * 0.8 * (y / hh)))
            if 0 <= x < W:
                tree[x, 2 + y] = np.array([0.02, 0.55, 0.1]) * (0.6 + 0.4 * (y % 2))
    if rng.random() < 0.06:                                                         # bubbles from the bottom
        st["bub"].append([float(rng.choice([1, 5, 9, 11])), 3.0])
    for b in st["bub"]:
        b[1] += 9 / FPS
        b[0] += math.sin(b[1] * 0.8) * 0.04
        bx, by = int(round(b[0])), int(b[1])
        if 0 <= bx < W and by < H:
            tree[bx, by] = (0.55, 0.75, 0.95)
    st["bub"] = [b for b in st["bub"] if b[1] < H]
    for f in st["fish"]:                                                            # the fish
        f[0] += f[2] / FPS
        if f[0] > W + 1 and f[2] > 0 or f[0] < -7 and f[2] < 0:                      # swam out: come back the other way
            f[2] = -f[2]
            f[3] = int(rng.integers(0, 4))
        sp = FISH if f[2] > 0 else FISH[::-1]
        blit(tree, sp, int(round(f[0])), int(round(f[1] + math.sin(t * 1.5 + f[4]) * 1.2)), 1.0, FISH_KINDS[f[3]])
    fade = max(0, min(1, (20 - t) / 1.2)) * min(1, t / 0.8)
    arch = np.zeros((3, 100, 3))
    for a in range(3):
        for i in range(100):
            arch[a, i] = np.array([0.0, 0.25, 0.8]) * (0.35 + 0.35 * math.sin(i * 0.25 - t * 2 + a))
    lv = [3 + 2 * math.sin(t * 0.9 + c) for c in range(6)]                          # house lights drift like water
    lv[2] = 7
    return tree * fade, arch * fade, lv


PATTERNS = [(18, sweater, "knit"), (16, buffalo_plaid, "plaid"), (14, wrapping_paper, "paper"), (16, comet, "comet"),
            (16, gift_rain, "gifts"), (18, fireflies, "fireflies"), (16, ornament_drop, "ornaments"),
            (16, candy_cane_picture, "candy"), (16, bubbles, "bubbles"), (16, shooting_star, "shootingstar"),
            (18, swirl, "swirl"), (17.5, blobs, "blobs"),
            (18, smileys, "smileys"), (18, big_smileys, "bigsmiley"),
            (18, wreath, "wreath"), (18, cross_angels, "holy"), (18, manger, "nativity"), (18, reindeer_fly, "reindeer"),
            (18, cat, "cat"), (18, black_cat, "blackcat"), (19, snowy_houses, "houses"), (20, fish_tank, "fishtank")]


# ------------------------------------------------------------------ write the clips
def save(name, secs, fn, family):
    st, n = {}, int(secs * FPS)
    f901 = np.zeros((n, 901, 3), np.uint8)
    lv = np.zeros((n, 6), np.uint8)
    for i in range(n):
        tr, ar, l = fn(i / FPS, st)
        f901[i, 300:300 + W * H] = (np.clip(tr, 0, 1) * 255).astype(np.uint8).reshape(W * H, 3)
        f901[i, 0:300] = (np.clip(ar, 0, 1) * 255).astype(np.uint8).reshape(300, 3)
        lv[i] = np.clip(np.round(l), 0, 10).astype(np.uint8)
    (OUT / f"{name}.bin").write_bytes(b"PIXX" + struct.pack("<IHH", n, 1000 // FPS, 901 * 3) + f901.tobytes())
    (OUT / f"{name}.json").write_text(json.dumps({"fps": FPS, "family": family, "wide": True, "levels": lv.tolist()}))
    print(f"  {name}: {secs}s ({family})")
    return name


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    new = []
    for name, (chars, bottom) in PICTURES.items():
        new.append(save(f"pic_{name}", 15, picture_clip(name, chars, bottom), "picture"))
    new.append(save("pic_noel", 15, word_clip("NOEL", ["R", "G", "Y", "R"]), "picture"))
    new.append(save("pic_joy", 15, word_clip("JOY", ["Y", "R", "G"]), "picture"))
    for secs, fn, fam in PATTERNS:
        new.append(save(f"px_{fn.__name__}", secs, fn, fam))
    sets = json.loads((OUT / "sets.json").read_text())
    sparkly = ["px_comet", "px_fireflies", "pic_bell", "px_bubbles", "px_shooting_star", "px_swirl", "px_blobs", "px_smileys", "px_big_smileys"]
    for k in sets:
        add = new if k != "new-years" else sparkly
        sets[k] = sets[k] + [n for n in add if n not in sets[k]]
    (OUT / "sets.json").write_text(json.dumps(sets, indent=1))
    print({k: len(v) for k, v in sets.items()})


if __name__ == "__main__":
    main()
