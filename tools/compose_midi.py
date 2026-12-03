"""Compose a 6-channel TapTap show from a MIDI transcription + beat grid.

usage: python tools/compose_midi.py <song file> "<show name>" [--device taptap1]
needs data/midi/<song>.notes.json from tools/to_midi.py

  ch1  kick  - counts 1 and 3 of each bar (only where the song has a beat)
  ch2  snare - counts 2 and 4
  ch3-6 melody - top voice of the transcription; pitch picks the channel
         (low -> ch3, high -> ch6), light lasts as long as the note,
         brightness follows note velocity
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compose import ROOT, SR, HOP, STEP, load, stft, band, flux, smooth  # noqa: E402


def beat_grid(x):
    S = stft(x)
    fps = SR / HOP
    o = flux(S)
    oc = np.maximum(o - smooth(o, 31), 0)
    lags = np.arange(int(fps * 60 / 180), int(fps * 60 / 60))
    ac = np.array([np.dot(oc[l:], oc[:-l]) for l in lags])
    ac *= np.exp(-0.5 * (np.log2(60 * fps / lags / 115) / 0.7) ** 2)
    lag = lags[ac.argmax()]
    phase = max(range(lag), key=lambda p: oc[p::lag].sum())
    period = lag / fps
    beats = np.arange(phase / fps, len(x) / SR, period)
    kick = flux(band(S, 30, 150))
    snare = flux(band(S, 1500, 8000))
    at = lambda a, t: float(a[max(0, int(t * fps) - 2): int(t * fps) + 3].max(initial=0))
    return beats, period, [at(kick, b) for b in beats], [at(snare, b) for b in beats]


def skyline(notes, window=0.06, min_pitch=55):
    """Top voice: for notes starting within `window` of each other keep the highest."""
    mel, i = [], 0
    notes = [n for n in notes if n[2] >= min_pitch]
    while i < len(notes):
        j = i
        while j < len(notes) and notes[j][0] - notes[i][0] < window:
            j += 1
        mel.append(max(notes[i:j], key=lambda n: n[2]))
        i = j
    return mel


def main():
    song, name = sys.argv[1], sys.argv[2]
    device = sys.argv[sys.argv.index("--device") + 1] if "--device" in sys.argv else "taptap1"
    notes = json.loads((ROOT / "data" / "midi" / f"{Path(song).stem}.notes.json").read_text())
    x = load(ROOT / "data" / "songs" / song)
    dur = len(x) / SR
    beats, period, kick, snare = beat_grid(x)

    # bar phase: count where the bass notes land most
    bass_on = np.array([n[0] for n in notes if n[2] < 52])
    def phase_score(p):
        return sum(np.min(np.abs(bass_on - b)) < 0.08 for b in beats[p::4]) if len(bass_on) else 0
    bar = max(range(4), key=phase_score)

    # is there a beat here? percussive strength vs the song's typical level
    kthr = np.quantile(kick, 0.35)
    sthr = np.quantile(snare, 0.35)

    steps = int(np.ceil(dur / STEP))
    L = np.zeros((6, steps))
    st = lambda t: int(round(t / STEP))

    def light(ch, t0, t1, top, decay=0.45):
        a, b = st(t0), max(st(t1), st(t0) + 2)
        for k in range(a, min(b, steps)):
            f = (k - a) / max(1, b - a)
            L[ch, k] = max(L[ch, k], top * (1 - decay * f))

    # drums on/off per stretch of 4 bars (16 beats), not per beat, so the pattern stays steady
    perc = np.array(kick) / (kthr or 1) + np.array(snare) / (sthr or 1)
    groove = smooth(perc, 16)
    thr = np.quantile(groove, 0.25)
    active = np.zeros(len(beats), bool)
    for start in range(bar - 4 if bar else 0, len(beats), 4):      # whole bars only
        a, b2 = max(0, start), min(len(beats), start + 4)
        if a < b2:
            active[a:b2] = groove[a:b2].mean() > thr
    for k, b in enumerate(beats):
        if not active[k]:
            continue
        count = (k - bar) % 4          # 0,1,2,3 -> "1,2,3,4"
        if count in (0, 2):
            light(0, b, b + period * 0.45, 10 if count == 0 else 8, decay=0.9)
        else:
            light(1, b, b + period * 0.35, 9, decay=0.9)

    mel = skyline(notes)
    ps = np.array([n[2] for n in mel])
    edges = np.quantile(ps, [0.25, 0.5, 0.75])
    vmax = max(n[3] for n in mel) or 1
    for s, e, p, v in mel:
        ch = 2 + int(np.searchsorted(edges, p))
        e = min(e, s + 0.9)
        light(ch, s, e, 4 + 6 * (v / vmax) ** 0.7)

    L = np.clip(np.round(L), 0, 10).astype(int)
    colors = ["#ff4d5e", "#ffb300", "#02bac1", "#5ea6ff", "#b77bff", "#ff6fa8"]
    names = ["Kick (1 & 3)", "Snare (2 & 4)", "Melody low", "Melody mid", "Melody high", "Melody top"]
    show = {
        "version": 1, "name": name, "song": song, "stepMs": 25, "durationMs": int(dur * 1000),
        "beat": {"bpm": round(60 / period, 1), "period": period, "offset": float(beats[0])},
        "composer": "tools/compose_midi.py (Basic Pitch MIDI + beat grid)",
        "lanes": [{"name": names[i], "device": device, "channel": i + 1, "color": colors[i],
                   "levels": L[i].tolist()} for i in range(6)],
    }
    (ROOT / "data" / "shows" / f"{name}.json").write_text(json.dumps(show))
    hits = [(L[i, 1:] > L[i, :-1]).sum() for i in range(6)]
    print(f"{name}: {60/period:.1f} BPM, bar starts on beat {bar}, melody notes {len(mel)} "
          f"(pitch {ps.min()}-{ps.max()}), light hits per channel {hits}")


if __name__ == "__main__":
    main()
