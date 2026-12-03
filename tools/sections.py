"""Find song sections (intro / verse / chorus ...) and label repeats with the same letter.

usage: python tools/sections.py <song file>   -> prints JSON, caches data/midi/<stem>.sections.json
Method: beat grid -> per-bar features (12-note chroma + loudness) -> self-similarity
-> novelty peaks = boundaries (min 4 bars apart) -> segments grouped by similarity (A, B, C...).
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compose import ROOT, SR, HOP, WIN, load, stft  # noqa: E402
from compose_midi import beat_grid  # noqa: E402


def chroma(S):
    f = np.fft.rfftfreq(WIN, 1 / SR)
    ok = (f > 55) & (f < 4000)
    pc = (np.round(12 * np.log2(f[ok] / 440)) % 12).astype(int)
    C = np.zeros((S.shape[0], 12))
    for k in range(12):
        C[:, k] = S[:, ok][:, pc == k].sum(1)
    return C


def main():
    song = sys.argv[1]
    cache = ROOT / "data" / "midi" / f"{Path(song).stem}.sections.json"
    if cache.exists() and "--force" not in sys.argv:
        print(cache.read_text()); return
    x = load(ROOT / "data" / "songs" / song)
    dur = len(x) / SR
    S = stft(x)
    fps = SR / HOP
    beats, period, _, _ = beat_grid(x)
    C = chroma(S)
    rms = np.sqrt((S ** 2).mean(1))
    bars = beats[::4]
    if len(bars) < 6:
        out = [{"start": 0.0, "end": dur, "label": "A"}]
    else:
        feats = []
        edges = list(bars) + [dur]
        for a, b in zip(edges, edges[1:]):
            i, j = int(a * fps), max(int(a * fps) + 1, int(b * fps))
            c = C[i:j].mean(0)
            c = c / (np.linalg.norm(c) or 1)
            feats.append(np.concatenate([c, [rms[i:j].mean()]]))
        F = np.array(feats)
        F[:, 12] /= F[:, 12].max() or 1
        Fn = F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)
        SSM = Fn @ Fn.T
        n, w = len(F), 4
        kern = np.kron(np.array([[1, -1], [-1, 1]]), np.ones((w, w)))
        nov = np.zeros(n)
        for i in range(w, n - w):
            nov[i] = (SSM[i - w:i + w, i - w:i + w] * kern).sum()
        bounds = [0]
        for i in np.argsort(-nov):
            if nov[i] <= 0:
                break
            if all(abs(i - b) >= 4 for b in bounds) and n - i >= 4:
                bounds.append(int(i))
            if len(bounds) > max(3, n // 6):
                break
        bounds = sorted(bounds) + [n]
        segs = [(bounds[k], bounds[k + 1]) for k in range(len(bounds) - 1)]
        means = [Fn[a:b].mean(0) for a, b in segs]
        M = np.array([m / (np.linalg.norm(m) or 1) for m in means])
        P = M @ M.T
        off = P[~np.eye(len(M), dtype=bool)]
        thr = max(0.97, float(np.quantile(off, 0.6))) if len(off) else 1.0   # relative to this song
        labels, protos = [], []
        for m in M:
            sims = [float(m @ p) for p in protos]
            if sims and max(sims) > thr:
                labels.append(chr(65 + int(np.argmax(sims))))
            else:
                protos.append(m); labels.append(chr(65 + len(protos) - 1))
        out = [{"start": float(edges[a]), "end": float(edges[b]), "label": lab, "bars": b - a}
               for (a, b), lab in zip(segs, labels)]
    cache.write_text(json.dumps(out))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
