"""Transcribe a song to MIDI notes with Spotify's Basic Pitch (runs locally).

usage: .venv-midi/Scripts/python.exe tools/to_midi.py <song file in data/songs>
writes data/midi/<song>.mid and data/midi/<song>.notes.json  [[start, end, pitch, velocity], ...]
"""
import json
import logging
import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

from basic_pitch import inference  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main():
    song = sys.argv[1]
    src = ROOT / "data" / "songs" / song
    model = os.path.join(os.path.dirname(inference.__file__), "saved_models", "icassp_2022", "nmp.onnx")
    _, midi, notes = inference.predict(str(src), model,
                                       onset_threshold=0.5, frame_threshold=0.3,
                                       minimum_note_length=80, melodia_trick=True)
    out = ROOT / "data" / "midi"
    out.mkdir(parents=True, exist_ok=True)
    stem = Path(song).stem
    midi.write(str(out / f"{stem}.mid"))
    rows = sorted([[float(s), float(e), int(p), float(v)] for s, e, p, v, *_ in notes])
    (out / f"{stem}.notes.json").write_text(json.dumps(rows))
    ps = [r[2] for r in rows]
    print(f"{len(rows)} notes, pitch {min(ps)}-{max(ps)}, saved {out / (stem + '.mid')}")


if __name__ == "__main__":
    main()
