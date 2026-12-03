"""Every intermission pattern as its own clip, so the Kulp can shuffle them for real (Anthony
2026-12-02: "the patterns should shuffle all the time ... randomized in the intermissions").

Each clip: data/clips/<name>.bin (PIXX: 901 pixels per frame at 30 fps - arches 0-299, tree 300-799)
and data/clips/<name>.json (TapTap levels per frame, family). data/clips/sets.json lists which clips
belong to each set (christmas-shuffle, christmas-day, new-years). The Kulp (tools/pattern_player.py)
picks them at random, never the same family twice in a row nor a recent one, and blends them.

    python tools/kulp_pattern_clips.py
"""
import json, struct, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kulp_christmas_loop as base
import kulp_christmas_shuffle as sh
import kulp_holidays as hol
from kulp_christmas_loop import FPS, W, H

APP = Path(__file__).resolve().parents[1]
OUT = APP / "data" / "clips"
SKIP = {"lighting_up", "finale"}               # the show's start/end pieces, not intermission patterns


def render(secs, fn):
    st, n = {}, int(secs * FPS)
    f901 = np.zeros((n, 901, 3), np.uint8)
    lv = np.zeros((n, 6), np.uint8)
    for i in range(n):
        tr, ar, l = fn(i / FPS, st)
        f901[i, 300:300 + W * H] = (np.clip(tr, 0, 1) * 255).astype(np.uint8).reshape(W * H, 3)
        f901[i, 0:300] = (np.clip(ar, 0, 1) * 255).astype(np.uint8).reshape(300, 3)
        lv[i] = np.clip(np.round(l), 0, 10).astype(np.uint8)
    return f901, lv


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fam = {fn.__name__: f for _, fn, f in sh.PARTS}
    fam.update({"snowfall": "snow", "candy_cane": "candy", "peppermint": "candy", "little_fireworks": "fireworks",
                "champagne": "sparkle", "glitter": "sparkle"})
    pool = [(s, fn) for s, fn, _ in sh.PARTS] + [(s, fn) for s, fn in base.PARTS if fn.__name__ not in SKIP]
    sets = {"christmas-shuffle": pool}
    for name, parts in hol.holiday_sets().items():
        sets[name] = [(s, fn) for s, fn in parts if fn.__name__ not in SKIP]
    done, lists = set(), {}
    for set_name, parts in sets.items():
        lists[set_name] = []
        for secs, fn in parts:
            key = fn.__name__
            if key not in lists[set_name]:
                lists[set_name].append(key)
            if key in done:
                continue
            done.add(key)
            f901, lv = render(secs, fn)
            (OUT / f"{key}.bin").write_bytes(b"PIXX" + struct.pack("<IHH", len(f901), 1000 // FPS, 901 * 3) + f901.tobytes())
            (OUT / f"{key}.json").write_text(json.dumps({"fps": FPS, "family": fam.get(key, key.split("_")[0]),
                                                         "levels": lv.tolist()}))
            print(f"  {key}: {secs}s")
    (OUT / "sets.json").write_text(json.dumps(lists, indent=1))
    print({k: len(v) for k, v in lists.items()})


if __name__ == "__main__":
    main()
