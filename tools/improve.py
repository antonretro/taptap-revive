"""Improve a hand-recorded show while keeping the person's style.

usage: python tools/improve.py "<show name>"      -> saves "<show name> (improved)"
needs data/midi/<song>.notes.json (tools/to_midi.py)

1. every recorded tap is moved onto the real note onset it was aiming for (<=150 ms)
2. flow: each light holds until the next tap in the chase, with a fading tail (comet)
3. fills: inside busy stretches, gaps > 1 beat get extra chase steps on real notes,
   walking to a neighbouring channel like the person does, slightly dimmer
4. accents: strongest beats get a full-brightness pop; last tap = finale flash on all
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compose import ROOT, SR, HOP, load, stft, band, flux  # noqa: E402

STEP = 0.025


def taps_of(show):
    out = []
    for i, l in enumerate(show["lanes"]):
        lv = l["levels"]
        k = 0
        while k < len(lv):
            if not lv[k]:
                k += 1
                continue
            e = k
            while e < len(lv) and lv[e]:
                e += 1
            out.append([k * STEP, i, (e - k) * STEP, max(lv[k:e])])
            k = e
    return sorted(out)


def main():
    name = sys.argv[1]
    show = json.loads((ROOT / "data" / "shows" / f"{name}.json").read_text())
    song = show["song"]
    notes = np.array(json.loads((ROOT / "data" / "midi" / f"{Path(song).stem}.notes.json").read_text()))
    onsets = np.unique(np.round(notes[:, 0], 3))
    period = show["beat"]["period"]
    nch = len(show["lanes"])
    steps = len(show["lanes"][0]["levels"])
    dur = steps * STEP
    rng = np.random.default_rng(7)

    # 1. snap taps to note onsets
    taps = taps_of(show)
    moved = 0
    for tp in taps:
        j = np.searchsorted(onsets, tp[0])
        cand = [onsets[i] for i in (j - 1, j) if 0 <= i < len(onsets)]
        best = min(cand, key=lambda o: abs(o - tp[0])) if cand else None
        if best is not None and abs(best - tp[0]) <= 0.15:
            moved += abs(best - tp[0]) > 0.01
            tp[0] = float(best)
    taps.sort()

    # tap density per 4-beat window -> where the person wanted it busy
    win = period * 4
    dens = np.zeros(int(dur / win) + 1)
    for t, *_ in taps:
        dens[int(t / win)] += 1
    busy = np.convolve(dens, [0.25, 0.5, 0.25], mode="same")
    busy_thr = max(3.0, np.quantile(busy[busy > 0], 0.4)) if (busy > 0).any() else 99

    # 3. fills on real notes in busy stretches
    fills = []
    for a, b in zip(taps, taps[1:]):
        gap = b[0] - a[0]
        if gap <= period * 1.0 or busy[int(a[0] / win)] < busy_thr:
            continue
        inner = onsets[(onsets > a[0] + period * 0.4) & (onsets < b[0] - period * 0.4)]
        if not len(inner):
            continue
        # keep onsets at least half a beat apart, like the person's spacing
        keep, last = [], a[0]
        for o in inner:
            if o - last >= period * 0.5:
                keep.append(o); last = o
        ch = a[1]
        for o in keep:
            step = rng.choice([-1, 1]) if 0 < ch < nch - 1 else (1 if ch == 0 else -1)
            ch = int(ch + step)
            fills.append([float(o), ch, 0.0, 7])
    allt = sorted([t + [True] for t in taps] + [f + [False] for f in fills])

    # 4. accents: loudest beats in the song
    x = load(ROOT / "data" / "songs" / song)
    fps = SR / HOP
    hit = flux(band(stft(x), 30, 8000))
    def strength(t):
        i = int(t * fps)
        return float(hit[max(0, i - 2): i + 3].max(initial=0))
    st = np.array([strength(t[0]) for t in allt])
    accent_thr = np.quantile(st, 0.9) if len(st) else 1

    # 2. render with flow + comet tail
    L = np.zeros((nch, steps))
    s = lambda t: int(round(t / STEP))
    for n, (t, ch, _, lvl, mine) in enumerate(allt):
        nxt = allt[n + 1][0] if n + 1 < len(allt) else t + period
        hold = float(np.clip(nxt - t, 0.12, period * 1.5))
        top = 10 if (mine or st[n] >= accent_thr) else lvl
        a, b = s(t), s(t + hold)
        for k in range(a, min(b, steps)):                 # main light: slight decay
            f = (k - a) / max(1, b - a)
            L[ch, k] = max(L[ch, k], top * (1 - 0.35 * f))
        tail = s(min(0.35, period * 0.8))                  # comet tail after it hands over
        for k in range(b, min(b + tail, steps)):
            f = (k - b) / max(1, tail)
            L[ch, k] = max(L[ch, k], top * 0.35 * (1 - f))
        if st[n] >= accent_thr and mine:                   # accent: neighbours glow too
            for nb in (ch - 1, ch + 1):
                if 0 <= nb < nch:
                    for k in range(a, min(a + s(0.15), steps)):
                        L[nb, k] = max(L[nb, k], 5)

    if taps:                                               # finale
        t_end = taps[-1][0]
        a = s(t_end)
        for ch in range(nch):
            for k in range(a, min(a + s(2.5), steps)):
                L[ch, k] = max(L[ch, k], 10 * (1 - (k - a) / s(2.5)))

    L = np.clip(np.round(L), 0, 10).astype(int)
    out = dict(show)
    out["name"] = f"{name} (improved)"
    out["composer"] = "tools/improve.py (from hand-recorded taps)"
    out["lanes"] = [dict(l, levels=L[i].tolist()) for i, l in enumerate(show["lanes"])]
    (ROOT / "data" / "shows" / f"{out['name']}.json").write_text(json.dumps(out))
    print(f"{len(taps)} taps kept ({moved} nudged onto notes), {len(fills)} fill steps added, "
          f"{int((st >= accent_thr).sum())} accents -> saved '{out['name']}'")


if __name__ == "__main__":
    main()
