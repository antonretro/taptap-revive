"""Lights-only FPP sequences for the Kulp test strip: tree strand 1 (50 pixels, pixel 1 = bottom) and
the center arch (100 pixels squeezed onto 50),
from each song's <show>_pixels.bin. All Kulp ports currently mirror channels 1-150, so the strip on
port 4 shows it. Writes data/fseq/<key>-tree-strand1.fseq and uploads them to the Kulp.

    python tools/kulp_fseq.py [--upload]
"""
import struct, sys, urllib.request
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
KULP = "http://10.0.0.124"
SONGS = {
    "cdrom": "Spinstone - CD-ROM Lounge (patterns)",
    "skating": "Vince Guaraldi Trio - Skating (patterns)",
    "wizards": "Wizards in Winter (patterns)",
    "merry": "Mr. Christmas - Have Yourself a Very Merry Christmas",
    "carol": "Carol of the Bells - David Foster (Light-O-Rama)",
    "snow": "Michael Buble - Let It Snow (Song Galaxy preview)",
}


def fseq_v1(frames, step_ms):
    ch = frames.shape[1] + (-frames.shape[1]) % 4
    data = np.zeros((frames.shape[0], ch), np.uint8)
    data[:, :frames.shape[1]] = frames
    hdr = b"PSEQ" + struct.pack("<HBBHIIHHHBBH", 28, 0, 1, 28, ch, frames.shape[0], step_ms, 0, 0, 1, 2, 0)
    return hdr + data.tobytes()


def main(argv):
    out = ROOT / "data" / "fseq"
    out.mkdir(exist_ok=True)
    for key, show in SONGS.items():
        raw = (ROOT / "data" / "shows" / f"{show}_pixels.bin").read_bytes()
        steps, ms, bps = struct.unpack("<IHH", raw[4:12])
        a = np.frombuffer(raw[12:], np.uint8).reshape(steps, bps)
        strand1 = a[:, 300 * 3:350 * 3]
        # center arch = arch 2 (pixels 100-199, foot to foot), squeezed onto the 50-pixel test strip:
        # each strip pixel = the average of 2 arch pixels, so the whole arch's motion runs along it
        arch = a[:, 100 * 3:200 * 3].reshape(steps, 50, 2, 3).astype(np.uint16).mean(axis=2).astype(np.uint8)
        for name, frames in ((f"{key}-tree-strand1.fseq", strand1),
                             (f"{key}-center-arch.fseq", arch.reshape(steps, 150))):
            (out / name).write_bytes(fseq_v1(frames, ms))
            msg = ""
            if "--upload" in argv:
                req = urllib.request.Request(f"{KULP}/api/file/sequences/{name}", data=(out / name).read_bytes(),
                                             method="POST", headers={"Content-Type": "application/octet-stream"})
                msg = urllib.request.urlopen(req, timeout=60).read().decode()[:30]
            print(f"{name}: {steps} frames @ {ms} ms  {msg}")


if __name__ == "__main__":
    main(sys.argv[1:])
