"""Kulp lights setup - which prop each Kulp port plays and how many pixels it has, all changeable
from the phone page (Anthony 2026-11-26: "all this stuff should be customizable").

data/kulp_setup.json:
    {"ports": [{"port": 4, "prop": "arch2", "pixels": 100}, ...]}
props:  arch1 arch2 arch3 (show data: 100 px each, foot to foot)
        tree1 .. tree12   (50 px each, bottom to top)
        star              (one colour, copied to every pixel)
Any pixel count works: the show data is stretched or squeezed to fit.

apply(setup) does everything:
  1. sets the Kulp's pixel ports: each used port gets its pixel count and its own channels,
     unused ports get 0 pixels; then restarts the Kulp's player so it takes effect
  2. rebuilds every song (<song>-kulp.fseq) and every effect (fx-<name>-kulp.fseq) for that layout
     and uploads them to the Kulp
"""
import json, socket, struct, time, urllib.request
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
KULP = "http://fpp.local"           # last known address (data/kulp_ip.txt); kulp() finds it again if it moved
_IP_FILE = ROOT / "data" / "kulp_ip.txt"


def _alive(base):
    """True only if a Kulp/FPP answers there (not some other device that took the old address)"""
    try:
        d = json.loads(urllib.request.urlopen(f"{base}/api/system/info", timeout=2).read())
        return "Platform" in d and "Version" in d
    except Exception:
        return False


def kulp():
    """the Kulp's address. The router can hand it a new one after a restart, so if the last
    known address stops answering, look for it on the home network (this computer's own x.x.x.*)."""
    global KULP
    import os
    if os.environ.get("ANTON_ON_KULP"):                  # running ON the Kulp: talk to itself
        KULP = "http://127.0.0.1"
        return KULP
    try:
        saved = _IP_FILE.read_text().strip()
        if saved:
            KULP = saved
    except Exception:
        pass
    if _alive(KULP):
        return KULP
    import concurrent.futures
    try:                                                 # this computer's own home network, e.g. 192.168.1.*
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        net = s.getsockname()[0].rsplit(".", 1)[0]
        s.close()
    except Exception:
        net = "10.0.0"

    def probe(i):
        base = f"http://{net}.{i}"
        try:
            d = json.loads(urllib.request.urlopen(f"{base}/api/system/info", timeout=1.0).read())
            return base if "Platform" in d and "Version" in d else None
        except Exception:
            return None
    with concurrent.futures.ThreadPoolExecutor(64) as ex:
        for base in ex.map(probe, range(1, 255)):
            if base:
                KULP = base
                try:
                    _IP_FILE.write_text(base)
                except Exception:
                    pass
                return KULP
    return KULP
SETUP_FILE = ROOT / "data" / "kulp_setup.json"
FSEQ_DIR = ROOT / "data" / "fseq"
SPECIALS = {
    "newyear": "New Year Countdown (2026 show)",          # midnight specials (tools/kulp_holidays.py)
    "xmasmid": "Christmas Midnight (2026 show)",
}
# your own songs: data/kulp_songs.json  {"songs": {"key": "<show name in data/shows>", ...}, "rotation": [...]}
# (each needs data/shows/<show name>.json + _pixels.bin, and the song's audio on the ShowBox/speaker)
# optional "rotation": which of them the auto show plays, in order (default: all of them)
try:
    _mine = json.loads((ROOT / "data" / "kulp_songs.json").read_text(encoding="utf-8"))
except Exception:
    _mine = {}
SONGS = {**_mine.get("songs", {}), **SPECIALS}
ROTATION = [k for k in _mine.get("rotation", _mine.get("songs", {})) if k in SONGS and k not in SPECIALS]
PROPS = (["arch1", "arch2", "arch3"] + [f"tree{i}" for i in range(1, 13)]
         + [f"tree{i}+{i + 1}" for i in range(1, 12, 2)] + ["arches", "star"])
# "arches" = all three arches chained on one port: arch 1, then 2, then 3 (100 each, foot to foot)
# "tree1+2" = one string that runs UP strand 1 (from the bottom) and back DOWN strand 2 (zig-zag)
DEFAULT = {"ports": [{"port": 4, "prop": "arch2", "pixels": 100}]}


def load():
    try:
        return json.loads(SETUP_FILE.read_text())
    except Exception:
        return json.loads(json.dumps(DEFAULT))


def check(setup):
    ports = setup.get("ports", [])
    seen = set()
    for p in ports:
        p["port"], p["pixels"] = int(p["port"]), int(p["pixels"])
        p.pop("reverse", None)
        if not 1 <= p["port"] <= 16:
            raise ValueError(f"port {p['port']} - the Kulp has ports 1 to 16")
        if p["port"] in seen:
            raise ValueError(f"port {p['port']} is listed twice")
        if p["prop"] not in PROPS:
            raise ValueError(f"unknown prop {p['prop']}")
        if not 1 <= p["pixels"] <= 1000:
            raise ValueError(f"port {p['port']}: pixels must be 1 to 1000")
        seen.add(p["port"])
    if not ports:
        raise ValueError("add at least one port")
    return {"ports": sorted(ports, key=lambda p: p["port"]), "brightness": int(setup.get("brightness", 50))}


def resample(src, n):
    """src (frames, k, 3) -> (frames, n, 3), stretched or squeezed along the string"""
    k = src.shape[1]
    if k == n:
        return src
    if k == 1:
        return np.repeat(src, n, axis=1)
    pos = np.linspace(0, k - 1, n)
    lo = np.floor(pos).astype(int)
    hi = np.minimum(lo + 1, k - 1)
    w = (pos - lo)[None, :, None]
    return (src[:, lo].astype(np.float32) * (1 - w) + src[:, hi].astype(np.float32) * w).astype(np.uint8)


def prop_slice(frames901, prop):
    """frames (steps, 901, 3) of a song -> the prop's own pixels"""
    if prop == "arches":
        return frames901[:, 0:300]
    if prop.startswith("arch"):
        a = int(prop[4:]) - 1
        return frames901[:, a * 100:(a + 1) * 100]
    if prop.startswith("tree") and "+" in prop:
        a, b = (int(x) - 1 for x in prop[4:].split("+"))
        up = frames901[:, 300 + a * 50:300 + (a + 1) * 50]
        down = frames901[:, 300 + b * 50:300 + (b + 1) * 50][:, ::-1]
        return np.concatenate([up, down], axis=1)
    if prop.startswith("tree"):
        s = int(prop[4:]) - 1
        return frames901[:, 300 + s * 50:300 + (s + 1) * 50]
    return frames901[:, 900:901]


def tree_strands(setup):
    """how many tree strands the Setup uses (10 today, 12 once the extra strings go up)"""
    used = [int(t) for p in setup["ports"] if p["prop"].startswith("tree")
            for t in p["prop"][4:].split("+") if t.isdigit()]
    return max(used) if used else 10


def fit_tree(f901, setup, wide=False):
    """make any effect fill exactly the tree strands that are really there.
    Most songs/patterns/games are drawn 10 strands wide; the newer pictures 12 wide ("wide").
    Fewer strands than drawn: show the middle ones. More: stretch the picture smoothly across them,
    so adding strands 11 + 12 needs no redrawing of anything."""
    if not wide and f901.shape[1] >= 900:
        wide = bool(f901[:, 800:900].any())          # it has light on strands 11-12: it was drawn 12 wide
    src = 12 if wide else 10
    n = tree_strands(setup)
    if n == src:
        return f901
    tree = f901[:, 300:300 + src * 50].reshape(f901.shape[0], src, 50, 3)
    if n < src:
        off = (src - n) // 2
        new = tree[:, off:off + n]
    else:
        pos = np.linspace(0, src - 1, n)
        lo = np.floor(pos).astype(int)
        hi = np.minimum(lo + 1, src - 1)
        w = (pos - lo)[None, :, None, None]
        new = (tree[:, lo].astype(np.float32) * (1 - w) + tree[:, hi].astype(np.float32) * w).astype(np.uint8)
    out = f901.copy()
    out[:, 300:900] = 0
    out[:, 300:300 + n * 50] = new.reshape(f901.shape[0], n * 50, 3)
    return out


def fseq_v1(frames2d, step_ms):
    ch = frames2d.shape[1] + (-frames2d.shape[1]) % 4
    data = np.zeros((frames2d.shape[0], ch), np.uint8)
    data[:, :frames2d.shape[1]] = frames2d
    hdr = b"PSEQ" + struct.pack("<HBBHIIHHHBBH", 28, 0, 1, 28, ch, frames2d.shape[0], step_ms, 0, 0, 1, 2, 0)
    return hdr + data.tobytes()


def read_fseq_v1(path):
    raw = Path(path).read_bytes()
    off, = struct.unpack("<H", raw[4:6])
    ch, steps, ms = struct.unpack("<IIH", raw[10:20])
    return np.frombuffer(raw[off:off + ch * steps], np.uint8).reshape(steps, ch), ms


def layout(frames_for_prop, setup):
    """concatenate every port's pixels, in port order -> (steps, channels)"""
    parts = [resample(frames_for_prop(p["prop"]), p["pixels"]) for p in setup["ports"]]
    steps = min(x.shape[0] for x in parts)
    return np.concatenate([x[:steps].reshape(steps, -1) for x in parts], axis=1)


def upload(name, blob):
    req = urllib.request.Request(f"{kulp()}/api/file/sequences/{name}", data=blob, method="POST",
                                 headers={"Content-Type": "application/octet-stream"})
    urllib.request.urlopen(req, timeout=120).read()


def kulp_ports(setup):
    """set the Kulp's pixel ports for this setup (backup of the old settings kept in data/)"""
    url = f"{kulp()}/api/channel/output/co-bbbStrings"
    cur = json.loads(urllib.request.urlopen(url, timeout=10).read())
    bk = ROOT / "data" / "kulp_ports_backup.json"
    if not bk.exists():
        bk.write_text(json.dumps(cur, indent=1))
    want = {p["port"] - 1: p for p in setup["ports"]}
    start = 0
    starts = {}
    for p in setup["ports"]:
        starts[p["port"] - 1] = start
        start += p["pixels"] * 3
    for o in cur["channelOutputs"][0]["outputs"]:
        vs = o["virtualStrings"][0]
        vs["brightness"] = int(setup.get("brightness", 50))   # 50% keeps the 12 V supply comfortable
        if o["portNumber"] in want:
            vs["pixelCount"] = want[o["portNumber"]]["pixels"]
            vs["startChannel"] = starts[o["portNumber"]]
        else:
            vs["pixelCount"] = 0
            vs["startChannel"] = 0
        o["virtualStrings"] = [vs]
    req = urllib.request.Request(url, data=json.dumps(cur).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=15).read()
    urllib.request.urlopen(f"{kulp()}/api/system/fppd/restart", timeout=30).read()
    for _ in range(30):                                   # wait for the player to come back
        time.sleep(1)
        try:
            urllib.request.urlopen(f"{kulp()}/api/fppd/status", timeout=3).read()
            return start
        except Exception:
            pass
    return start


def apply(setup, log=print):
    setup = check(setup)
    SETUP_FILE.write_text(json.dumps(setup, indent=1))
    log("setting up the Kulp's ports")
    channels = kulp_ports(setup)
    log(f"Kulp ports set: {channels} channels")
    for key, show in SONGS.items():
        raw = (ROOT / "data" / "shows" / f"{show}_pixels.bin").read_bytes()
        steps, ms, bps = struct.unpack("<IHH", raw[4:12])
        f901 = fit_tree(np.frombuffer(raw[12:], np.uint8).reshape(steps, bps // 3, 3), setup)
        frames = layout(lambda prop: prop_slice(f901, prop), setup)
        upload(f"{key}-kulp.fseq", fseq_v1(frames, ms))
        log(f"song {key} ready")
    for fx in sorted(FSEQ_DIR.glob("fx-*.fseq")):
        if fx.stem.endswith("-kulp"):
            continue
        src, ms = read_fseq_v1(fx)
        src = src[:, :150].reshape(src.shape[0], 50, 3)       # every effect is drawn on 50 pixels
        frames = layout(lambda prop: src, setup)             # ...and stretched to each port
        upload(f"{fx.stem}-kulp.fseq", fseq_v1(frames, ms))
    # wiring test, made for each port's exact pixels: first half red, second half green, a white
    # first pixel, blue last pixel, and a white dot running from pixel 1 to the end, over and over
    fps, secs = 40, 12
    parts = []
    for p in setup["ports"]:
        n = p["pixels"]
        fr = np.zeros((fps * secs, n, 3), np.uint8)
        fr[:, : n // 2] = (120, 0, 0)
        fr[:, n // 2:] = (0, 110, 0)
        fr[:, 0] = (150, 150, 150)
        fr[:, -1] = (0, 0, 200)
        for i in range(fps * secs):
            dot = int((i / fps) / 4 * n) % n
            fr[i, dot] = (180, 180, 180)
        parts.append(fr.reshape(fps * secs, -1))
    upload("fx-wiring-test-kulp.fseq", fseq_v1(np.concatenate(parts, axis=1), 1000 // fps))
    log("effects ready")
    return setup


def effects():
    return ["wiring-test"] + sorted(f.stem[3:] for f in FSEQ_DIR.glob("fx-*.fseq") if not f.stem.endswith("-kulp"))


if __name__ == "__main__":
    apply(load())
