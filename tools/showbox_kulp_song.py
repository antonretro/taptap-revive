"""Play one song for real: Light Studio plays it on the ShowBox (music + TapTap house lights, as it
always has), and the Kulp's tree + arch pixels are streamed live, following the ShowBox's own clock
(Light Studio's /api/status pos_ms), so the pixels stay locked to the music. (Anthony 2026-12-02)

    python tools/showbox_kulp_song.py skating
Needs Light Studio running (python server.py, port 8765) and the Light Show Tester closed (it would
fight Light Studio for the TapTap).
"""
import json, socket, struct, sys, time, urllib.request
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kulp_setup as ks

LS = "http://127.0.0.1:8765"
SHOW_FOR = {"skating": "Vince Guaraldi Trio - Skating (patterns)",
            "cdrom": "Spinstone - CD-ROM Lounge (patterns)",
            "wizards": "Wizards in Winter (patterns)",
            "merry": "Mr. Christmas - Have Yourself a Very Merry Christmas",
            "carol": "Carol of the Bells - David Foster (2026 show)"}


def get(path):
    return json.loads(urllib.request.urlopen(LS + path, timeout=5).read())


def post(path, body):
    req = urllib.request.Request(LS + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def main(key):
    pix_show = ks.SONGS[key]
    raw = (ks.ROOT / "data" / "shows" / f"{pix_show}_pixels.bin").read_bytes()
    steps, ms, bps = struct.unpack("<IHH", raw[4:12])
    f901 = np.frombuffer(raw[12:], np.uint8).reshape(steps, bps // 3, 3)
    setup = ks.check(ks.load())
    f901 = ks.fit_tree(f901, setup)
    frames = ks.layout(lambda prop: ks.prop_slice(f901, prop), setup)   # (steps, channels)
    host = ks.kulp().split("//")[1]
    # the Kulp plays nothing itself now: it shows what we stream
    urllib.request.urlopen(urllib.request.Request(f"http://{host}/api/command",
                           data=b'{"command":"Stop Now","args":[]}', method="POST",
                           headers={"Content-Type": "application/json"}), timeout=8).read()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    seq = [0]

    def send(buf):
        seq[0] = seq[0] % 15 + 1
        for off in range(0, len(buf), 1440):
            chunk = buf[off:off + 1440]
            flags = 0x40 | (0x01 if off + 1440 >= len(buf) else 0)
            sock.sendto(bytes([flags, seq[0], 1, 1]) + off.to_bytes(4, "big") + len(chunk).to_bytes(2, "big") + chunk,
                        (host, 4048))

    print("ShowBox play:", post("/api/showbox/play", {"name": SHOW_FOR[key]}))
    pos, at, started, last_pos = 0.0, time.time(), False, -1
    end_ms = steps * ms
    t_poll = 0
    while True:
        now = time.time()
        if now - t_poll > 0.25:                       # follow the ShowBox clock
            t_poll = now
            try:
                s = get("/api/status")
                p = float(s.get("pos_ms") or 0)
                playing = bool(s.get("showbox_playing") or s.get("playing"))
                if playing and p > 0:
                    started = True
                    if abs(p - (pos + (now - at) * 1000)) > 60 or p != last_pos:
                        pos, at, last_pos = p, now, p
                elif started and not playing:
                    break
            except Exception:
                pass
        cur = pos + (time.time() - at) * 1000 if started else 0
        if started and cur > end_ms + 500:
            break
        i = min(steps - 1, max(0, int(cur / ms)))
        send(frames[i].tobytes() if started else bytes(frames.shape[1]))
        time.sleep(1 / 30)
    send(bytes(frames.shape[1]))
    print("song finished")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "skating")
