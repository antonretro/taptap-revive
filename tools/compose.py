"""Compose a TapTap light show from a song: the lights "play the melody".

usage: python tools/compose.py <song file in data/songs> "<show name>" [--device taptap1]

Analysis (numpy + ffmpeg only):
  * beats / tempo  - spectral-flux onset curve + autocorrelation
  * bars           - which beat phase carries the most low-end energy
  * melody notes   - onsets in the 200-2500 Hz band, pitch = strongest harmonic peak
  * sections       - loudness envelope, smoothed (quiet / medium / loud)
Lights (6 channels, 25 ms steps, level 0-10):
  ch1-5  melody: note pitch picks the channel (low->ch1, high->ch5), flash + decay
  ch6    bass/downbeats: bar pulse; on loud parts also every beat
  loud sections: echo of each melody hit on a neighbour channel (shimmer)
  ending: last note = all channels flash, then a slow fade
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SR, HOP, WIN, STEP = 22050, 256, 2048, 0.025


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def stft(x):
    n = 1 + (len(x) - WIN) // HOP
    idx = np.arange(WIN)[None, :] + HOP * np.arange(n)[:, None]
    return np.abs(np.fft.rfft(x[idx] * np.hanning(WIN), axis=1))


def band(S, lo, hi):
    f = np.fft.rfftfreq(WIN, 1 / SR)
    return S[:, (f >= lo) & (f < hi)]


def flux(B):
    L = np.log1p(10 * B)
    d = np.diff(L, axis=0, prepend=L[:1])
    o = np.maximum(d, 0).sum(1)
    return o / (o.max() or 1)


def smooth(a, n):
    k = np.ones(n) / n
    return np.convolve(a, k, mode="same")


def peaks(o, thr=0.08, wait=4, win=10):
    out, last = [], -99
    m = smooth(o, 2 * win + 1)
    for i in range(1, len(o) - 1):
        if o[i] > m[i] + thr and o[i] >= o[i - 1] and o[i] > o[i + 1] and i - last >= wait:
            out.append(i); last = i
    return np.array(out)


def main():
    song, name = sys.argv[1], sys.argv[2]
    device = sys.argv[sys.argv.index("--device") + 1] if "--device" in sys.argv else "taptap1"
    x = load(ROOT / "data" / "songs" / song)
    dur = len(x) / SR
    S = stft(x)
    fps = SR / HOP
    freqs = np.fft.rfftfreq(WIN, 1 / SR)

    # ---- tempo + beats
    o_all = flux(S)
    oc = o_all - smooth(o_all, 31)
    oc[oc < 0] = 0
    lags = np.arange(int(fps * 60 / 180), int(fps * 60 / 60))
    ac = np.array([np.dot(oc[l:], oc[:-l]) for l in lags])
    bpms = 60 * fps / lags
    ac *= np.exp(-0.5 * (np.log2(bpms / 115) / 0.7) ** 2)
    lag = lags[ac.argmax()]
    period = lag / fps
    phase = max(range(lag), key=lambda p: oc[p::lag].sum())
    beats = np.arange(phase / fps, dur, period)

    # ---- bars: which of 3 or 4 phases has most low energy (music box dancer is in 4)
    low = band(S, 30, 200).sum(1)
    low /= low.max() or 1
    beat_low = np.array([low[min(len(low) - 1, int(b * fps))] for b in beats])
    meter = 4
    bar_phase = max(range(meter), key=lambda p: beat_low[p::meter].mean())

    # ---- loudness / sections
    rms = np.sqrt(smooth((x[: len(x) // HOP * HOP].reshape(-1, HOP) ** 2).mean(1), int(fps * 2)))
    rms /= rms.max() or 1
    loud_at = lambda t: float(rms[min(len(rms) - 1, int(t * fps))])
    q33, q66 = np.quantile(rms[rms > 0.05], [0.33, 0.66])

    # ---- melody notes with pitch
    mel = band(S, 200, 2500)
    on = peaks(flux(mel), thr=0.06, wait=int(0.07 * fps))
    notes = []
    for i in on:
        seg = S[i:i + 4].mean(0)
        m = (freqs >= 200) & (freqs < 2500)
        k = np.argmax(np.where(m, seg, 0))
        if seg[k] < 1e-3:
            continue
        f0 = freqs[k]
        midi = 69 + 12 * np.log2(f0 / 440)
        notes.append((i / fps, midi, float(flux(mel)[i])))
    notes = np.array(notes) if notes else np.zeros((0, 3))
    # map pitch -> channel 1..5 by quantiles of the melody's own range
    if len(notes):
        qs = np.quantile(notes[:, 1], [0.2, 0.4, 0.6, 0.8])
        ch_of = lambda p: int(np.searchsorted(qs, p))  # 0..4

    steps = int(np.ceil(dur / STEP))
    L = np.zeros((6, steps))
    st = lambda t: int(round(t / STEP))

    def flash(ch, t, length, top, tail=0):
        a = st(t); n = max(1, st(length))
        for k in range(n):
            if a + k >= steps:
                break
            v = top * (1 - k / n) + tail * (k / n)
            L[ch, a + k] = max(L[ch, a + k], v)

    # melody
    for j, (t, p, s) in enumerate(notes):
        nxt = notes[j + 1][0] if j + 1 < len(notes) else t + 0.5
        length = float(np.clip(nxt - t, 0.12, 0.6))
        ld = loud_at(t)
        top = 6 + 4 * min(1, ld / q66)
        c = ch_of(p)
        flash(c, t, length, top, tail=1.5 if ld > q33 else 0)
        if ld > q66:                       # loud: shimmer on the neighbour channel
            flash(min(4, c + 1) if c < 4 else c - 1, t + 0.05, length * 0.6, top * 0.5)

    # ch6: bars and beats
    for k, b in enumerate(beats):
        ld = loud_at(b)
        if (k - bar_phase) % meter == 0:
            flash(5, b, period * 2.5, 6 + 4 * min(1, ld / q66), tail=2)
        elif ld > q66:
            flash(5, b, period * 0.5, 7)

    # quiet sections: gentle breathing glow on ch6 if nothing else is lit there
    for k, b in enumerate(beats):
        if loud_at(b) < q33 and (k - bar_phase) % (meter * 2) == 0:
            flash(5, b, period * meter * 2, 4)

    # ending: all flash on the last note, then fade
    if len(notes):
        t_end = notes[-1][0]
        for c in range(6):
            flash(c, t_end, min(3.0, dur - t_end), 10)

    L = np.clip(np.round(L), 0, 10).astype(int)
    colors = ["#02bac1", "#5ea6ff", "#b77bff", "#ff6fa8", "#ffb300", "#6be38a"]
    names = ["Low notes", "Low-mid notes", "Mid notes", "High-mid notes", "High notes", "Bass & bars"]
    show = {
        "version": 1, "name": name, "song": song, "stepMs": 25, "durationMs": int(dur * 1000),
        "beat": {"bpm": round(60 / period, 1), "period": period, "offset": float(beats[0])},
        "composer": "tools/compose.py (melody-to-channel)",
        "lanes": [{"name": names[i], "device": device, "channel": i + 1, "color": colors[i],
                   "levels": L[i].tolist()} for i in range(6)],
    }
    out = ROOT / "data" / "shows" / f"{name}.json"
    out.write_text(json.dumps(show))
    busy = (L > 0).mean(1)
    print(f"{name}: {dur:.1f}s, {60/period:.1f} BPM, {len(beats)} beats, {len(notes)} melody notes, "
          f"bar phase {bar_phase}; channel busy %: {np.round(busy*100).astype(int).tolist()}")
    print("pitch range (MIDI):", (round(notes[:, 1].min()), round(notes[:, 1].max())) if len(notes) else None)
    print("saved", out)


if __name__ == "__main__":
    main()
