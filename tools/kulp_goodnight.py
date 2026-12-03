"""Good night (Anthony 2026-12-02): played once just before the lights go off for the night.
About 2.5 minutes, lights only (the music has stopped for the neighbours by then): soft twinkles,
a dark blue blanket pulled up over the tree, the arches and house lights going to sleep one by one,
and the star last of all, breathing slowly, then out.

    python tools/kulp_goodnight.py   -> uploads showcase-goodnight-kulp.fseq + its TapTap timeline
"""
import json, math, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kulp_christmas_loop as base
from kulp_christmas_loop import W, H, yy, au, WARM, GOLD, ease, T, A

APP = Path(__file__).resolve().parents[1]
rng = np.random.default_rng(2300)
NIGHT = np.array([0.0, 0.02, 0.12])
LENGTH = 150


def twinkle(st, t, speed=1.0):
    tw = st.setdefault("tw", rng.random((W, H)) * 6.28)
    return 0.45 + 0.55 * (0.5 + 0.5 * np.sin(tw + t * speed * (0.6 + (tw % 1))))


def lullaby(t, st):
    """warm, slow twinkles all over; the whole display slowly settles down"""
    dim = 1 - 0.35 * ease(t / 40)
    tree = twinkle(st, t, 0.8)[..., None] * WARM * dim
    arch = WARM * dim * (0.55 + 0.25 * np.sin(au * 6.28 - t * 0.5))[:, None]
    return T(tree), A(arch[None]), [5 * dim] * 2 + [8] + [5 * dim] * 3


def blanket(t, st):
    """a dark blue blanket pulls up over the tree from the ground; warm twinkles stay above it"""
    top = ease(t / 38) * 0.82
    under = (yy[None, :] < top)
    edge = np.clip(1 - np.abs(yy[None, :] - top) * 25, 0, 1)
    tree = np.where(under[..., None], NIGHT * (0.6 + 0.4 * twinkle(st, t, 0.4)[..., None]),
                    twinkle(st, t, 0.7)[..., None] * WARM * 0.65)
    tree = tree + edge[..., None] * GOLD * 0.25
    arch = WARM * 0.5 * (1 - 0.3 * ease(t / 38)) * np.ones((100, 1))
    return T(tree), A(arch[None]), [4] * 2 + [8] + [4] * 3


def sleep_one_by_one(t, st):
    """the arches go to sleep one at a time (3, 2, 1), then the house lights, one by one"""
    tree = NIGHT * 0.7 * np.ones((W, H, 3))
    tree[:, int(H * 0.82):] = twinkle(st, t, 0.5)[:, int(H * 0.82):, None] * WARM * 0.55 * (1 - ease((t - 30) / 10))
    arch = np.zeros((3, 100, 3))
    for k in range(3):
        off = 4 + (2 - k) * 7                         # arch 3 first, then 2, then 1
        arch[k] = WARM * 0.45 * (1 - ease((t - off) / 4))
    lv = [0.0] * 6
    for c in range(6):
        off = 22 + c * 3
        lv[c] = 4 * (1 - ease((t - off) / 2.5))
    lv[2] = 8                                          # the star stays awake
    return T(tree), A(arch), lv


def star_last(t, st):
    """only the star is left, breathing slowly, then it fades out: good night"""
    tree = NIGHT * 0.5 * (1 - ease(t / 12)) * np.ones((W, H, 3))
    tree[:, H - 3:] += GOLD * 0.25 * (0.5 + 0.5 * math.sin(t * 1.2)) * (1 - ease((t - 14) / 10))
    fade = 1 - ease((t - 16) / 12)
    star = (5 + 4 * (0.5 + 0.5 * math.sin(t * 1.2))) * fade
    return T(tree), A(np.zeros((3, 100, 3))), [0, 0, star, 0, 0, 0]


PARTS = [(40, lullaby), (40, blanket), (42, sleep_one_by_one), (31, star_last)]


def build():
    base.build("goodnight", PARTS)
    f = APP / "data" / "fseq" / "showcase-goodnight.taptap.json"
    tl = json.loads(f.read_text())
    tl["loop"] = False                                 # once, then the lights are off for the night
    f.write_text(json.dumps(tl))


if __name__ == "__main__":
    build()
