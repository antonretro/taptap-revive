"""Light Show Tester server: serves the 3D show preview (pixel_preview/) and the Lights page
(pixel_preview/lights.html) on the home Wi-Fi, and runs the lights on the Kulp plus the tree's star on
TapTap channel 3 (Anthony 2026-12-02; the other TapTap channels stay off; the ShowBox speaker is never used).

    python tools/kulp_preview_server.py          -> http://<this PC>:8790

    GET  /kulp/start?song=cdrom     play a song's lights (<song>-kulp.fseq, built for the current setup)
    GET  /kulp/fx?name=fireworks    loop one effect (fx-<name>-kulp.fseq)
    GET  /kulp/stop                 lights off
    GET  /kulp/status               what the Kulp is doing
    GET  /kulp/setup                the current setup + choices + whether an apply is running
    POST /kulp/setup                {"ports":[{"port":4,"prop":"arch2","pixels":100}, ...]} -> applies it
                                    (Kulp ports + rebuilds every song and effect), runs in the background
"""
import http.server, json, os, re, socket, sys, threading, time, urllib.request
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kulp_setup
import star as starmod

_STAR = []
import show_player
_PLAYER = []


def my_ip():
    """this machine's address on the home network (the ShowBox fetches the music from here)"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((show_player.showbox_ip(), 80))
        return s.getsockname()[0]
    finally:
        s.close()


def PLAYER():
    if not _PLAYER:
        _PLAYER.append(show_player.SongPlayer(STAR, my_ip))
    return _PLAYER[0]


def STAR():
    """the star on TapTap channel 3 - connects the first time it's needed"""
    if not _STAR:
        _STAR.append(starmod.Star())
    return _STAR[0]

ROOT = Path(__file__).resolve().parents[1]
KULP = kulp_setup.KULP
PORT = 8790
APPLY = {"busy": False, "log": [], "error": None}
GAME = {"sock": socket.socket(socket.AF_INET, socket.SOCK_DGRAM), "seq": 0, "frames": 0, "last": 0.0,
        "setup": None, "setup_t": 0.0}


def game_frame(data):
    """Tree Arcade frame -> the Kulp, live (DDP). The arcade sends its own layout: tree 10 strands x 50
    (bottom to top), star 6 channels, arches 3 x 16 pixels. It is turned into the show layout and then
    into whatever the Setup page says is plugged into each port - same as songs and effects."""
    import numpy as np
    now = time.time()
    if song_busy():                               # a song (or its 3-2-1) has the lights: the game waits
        return False
    if now - GAME["last"] > 2:                    # a game just started: stop any song/effect playing
        stop_patterns()
        try:
            kulp_command("Stop Now", [])
        except Exception:
            pass
    GAME["last"] = now
    if GAME["setup"] is None or now - GAME["setup_t"] > 5:
        GAME["setup"], GAME["setup_t"] = kulp_setup.check(kulp_setup.load()), now
    b = np.frombuffer(data, np.uint8)
    f = np.zeros((1, 901, 3), np.uint8)
    tree = b[:1500]
    if len(tree) == 1500:
        f[0, 300:800] = tree.reshape(500, 3)
    star = b[1500:1506]
    if len(star) >= 3:
        f[0, 900] = star[:3]
        STAR().set(int(star[:3].max()) / 255 * 10)   # the game's star -> the real star (TapTap ch 3)
    arch = b[1506:1506 + 144]
    if len(arch) == 144:
        a = arch.reshape(1, 48, 3)
        for k in range(3):
            f[0, k * 100:(k + 1) * 100] = kulp_setup.resample(a[:, k * 16:(k + 1) * 16], 100)[0]
    f = kulp_setup.fit_tree(f, GAME["setup"])          # the 10-wide games fill however many strands there are
    out = kulp_setup.layout(lambda prop: kulp_setup.prop_slice(f, prop), GAME["setup"])[0].tobytes()
    host = kulp_setup.kulp().split("//")[1]
    for off in range(0, len(out), 1440):
        GAME["seq"] = GAME["seq"] % 15 + 1
        chunk = out[off:off + 1440]
        flags = 0x40 | (0x01 if off + 1440 >= len(out) else 0)
        GAME["sock"].sendto(bytes([flags, GAME["seq"], 0x01, 0x01]) + off.to_bytes(4, "big")
                            + len(chunk).to_bytes(2, "big") + chunk, (host, 4048))
    GAME["frames"] += 1


def start_patterns(name="christmas-shuffle"):
    """a looping showcase (Kulp patterns + every TapTap channel telling the story): the Christmas
    shuffle, or a holiday one (christmas-day, new-years)"""
    if _PLAYER and _PLAYER[0].state.get("song"):
        _PLAYER[0].stop()
    try:                                       # no music without its lights (e.g. left over from a restart)
        show_player.soap("Stop", timeout=2)
    except Exception:
        pass
    kulp_command("Stop Now", [])
    if (kulp_setup.ROOT / "data" / "clips" / "sets.json").exists():
        PATTERNS().play(name)                  # shuffled clip by clip, blended
        return
    tl = json.loads((kulp_setup.ROOT / "data" / "fseq" / f"showcase-{name}.taptap.json").read_text())
    kulp_command("Start Playlist", [f"showcase-{name}-kulp.fseq", "true", "false"])
    STAR().play_all(tl["levels"], tl["fps"], loop=True)


def play_once(name):
    """a showcase played once (the good night sequence)"""
    stop_patterns()
    if _PLAYER and _PLAYER[0].state.get("song"):
        _PLAYER[0].stop()
    kulp_command("Stop Now", [])
    tl = json.loads((kulp_setup.ROOT / "data" / "fseq" / f"showcase-{name}.taptap.json").read_text())
    kulp_command("Start Playlist", [f"showcase-{name}-kulp.fseq", "false", "false"])
    STAR().play_all(tl["levels"], tl["fps"], loop=False)


def stop_all(keep_auto=False):
    stop_patterns()
    if _PLAYER and _PLAYER[0].state.get("song"):
        _PLAYER[0].stop()
    if _STAR:
        _STAR[0].off()
    kulp_command("Stop Now", [])


_DIRECTOR = []
_PATTERNS = []


def PATTERNS():
    """the intermission patterns, shuffled clip by clip (tools/pattern_player.py)"""
    if not _PATTERNS:
        import pattern_player
        _PATTERNS.append(pattern_player.PatternPlayer(STAR))
    return _PATTERNS[0]


def stop_patterns():
    if _PATTERNS:
        _PATTERNS[0].stop()
_RELAY = []


def DIRECTOR():
    return _DIRECTOR[0] if _DIRECTOR else None


def hand_pick():
    """a button on the phone was pressed: the auto show steps aside for 10 minutes"""
    if _DIRECTOR:
        _DIRECTOR[0].manual(10)


def song_busy():
    """True while a song, its countdown or a midnight show is on the lights"""
    if _PLAYER and _PLAYER[0].state.get("song"):
        return True
    return bool(_DIRECTOR and _DIRECTOR[0].state.get("phase") in ("countdown", "midnight", "goodnight"))


def kulp_command(cmd, args):
    req = urllib.request.Request(f"{kulp_setup.kulp()}/api/command", data=json.dumps({"command": cmd, "args": args}).encode(),
                                 method="POST", headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=8).read().decode()[:200]


def run_apply(setup):
    APPLY.update(busy=True, log=[], error=None)
    try:
        kulp_command("Stop Now", [])
        kulp_setup.apply(setup, log=lambda m: APPLY["log"].append(m))
        APPLY["log"].append("done")
    except Exception as e:
        APPLY["error"] = str(e)
    finally:
        APPLY["busy"] = False


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path == "/frame":                     # Tree Arcade sends its lights here
            n = int(self.headers.get("Content-Length") or 0)
            data = self.rfile.read(n)
            ok = True
            try:
                if not APPLY["busy"]:
                    ok = game_frame(data) is not False
            except Exception:
                pass
            self.send_response(204 if ok else 409)     # 409: a song is on - the arcade says "after the song"
            self.end_headers()
            return
        if self.path != "/kulp/setup":
            return self.reply(404, {"ok": False})
        if APPLY["busy"]:
            return self.reply(409, {"ok": False, "error": "already applying"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            setup = kulp_setup.check(json.loads(self.rfile.read(n)))
        except Exception as e:
            return self.reply(400, {"ok": False, "error": str(e)})
        threading.Thread(target=run_apply, args=(setup,), daemon=True).start()
        return self.reply(200, {"ok": True})

    def do_GET(self):
        if self.path == "/bridge":                    # Tree Arcade checks it can send to the tree
            msg = f"ok {kulp_setup.kulp().split('//')[1]} frames={GAME['frames']}".encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
            return
        if not self.path.startswith("/kulp/"):
            return super().do_GET()
        try:
            if self.path == "/kulp/setup":
                return self.reply(200, {"ok": True, "setup": kulp_setup.load(), "props": kulp_setup.PROPS,
                                        "effects": kulp_setup.effects(), "songs": list(kulp_setup.SONGS),
                                        "busy": APPLY["busy"], "log": APPLY["log"], "error": APPLY["error"]})
            if APPLY["busy"] and not self.path.startswith("/kulp/status"):
                return self.reply(409, {"ok": False, "error": "still applying the setup - wait a moment"})
            m = re.match(r"^/kulp/(start|fx)\?(?:song|name)=([a-z0-9-]+)", self.path)
            if m:
                what, key = m.groups()
                hand_pick()
                stop_patterns()
                if _PLAYER and _PLAYER[0].state.get("song"):
                    _PLAYER[0].stop()                 # a ShowBox song was playing: stop it first
                name = f"{key}-kulp.fseq" if what == "start" else f"fx-{key}-kulp.fseq"
                kulp_command("Stop Now", [])
                r = kulp_command("Start Playlist", [name, "true" if what == "fx" else "false", "false"])
                try:                                  # the star (TapTap ch 3) joins in, in step
                    if what == "fx":
                        STAR().play(*starmod.curve_for_effect(key))
                    else:                             # songs: the whole TapTap part, ch 3 = the star
                        lv, fps = starmod.song_taptap(kulp_setup.SONGS[key], key)
                        STAR().play_all(lv, fps, loop=False)
                except Exception:
                    pass
                return self.reply(200, {"ok": True, "kulp": r, "playing": name})
            m2 = re.match(r"^/kulp/show\?name=([a-z0-9-]+)$", self.path)
            if m2:                                    # showcase: Kulp + every TapTap channel, together
                key = m2.group(1)
                hand_pick()
                stop_patterns()
                if _PLAYER and _PLAYER[0].state.get("song"):
                    _PLAYER[0].stop()
                tl = json.loads((kulp_setup.ROOT / "data" / "fseq" / f"showcase-{key}.taptap.json").read_text())
                kulp_command("Stop Now", [])
                loop = bool(tl.get("loop"))
                r = kulp_command("Start Playlist", [f"showcase-{key}-kulp.fseq", "true" if loop else "false", "false"])
                STAR().play_all(tl["levels"], tl["fps"], loop=loop)
                return self.reply(200, {"ok": True, "kulp": r, "playing": f"showcase-{key}"})
            if self.path == "/kulp/star":             # is the star (TapTap ch 3) connected?
                if not _STAR:
                    return self.reply(200, {"ok": True, "star": "not started yet"})
                d = _STAR[0].drv
                return self.reply(200, {"ok": True, "connected": bool(d and d.connected),
                                        "error": getattr(d, "error", "") if d else "starting",
                                        "level_now": (d.last[2] if d and d.last else None)})
            m3 = re.match(r"^/kulp/play\?song=([a-z0-9]+)(&resume=(\w+))?$", self.path)
            if m3:                                    # a song for real: ShowBox music + everything in sync
                key, resume = m3.group(1), m3.group(3) != "0"
                if _DIRECTOR and resume:               # auto show on: countdown + song, then patterns
                    if _PLAYER and _PLAYER[0].state.get("song"):
                        _PLAYER[0].stop()              # a song was playing: the one picked replaces it
                    _DIRECTOR[0].idx_song(key)
                    return self.reply(200, {"ok": True, "playing": key, "music": "ShowBox", "countdown": True})
                hand_pick()
                stop_patterns()
                PLAYER().play(key, then=start_patterns if resume else None)
                return self.reply(200, {"ok": True, "playing": key, "music": "ShowBox"})
            if self.path == "/kulp/song":
                return self.reply(200, {"ok": True, **(PLAYER().state if _PLAYER else {"status": "idle"})})
            mv = re.match(r"^/kulp/volume(?:\?v=(\d+))?$", self.path)
            if mv:
                if mv.group(1):
                    v = min(100, int(mv.group(1)))
                    show_player.set_volume(v)
                    try:
                        import auto_show
                        auto_show.save(volume=v)       # the auto show uses this (quieter late at night)
                    except Exception:
                        pass
                return self.reply(200, {"ok": True, "volume": show_player.get_volume()})
            ma = re.match(r"^/kulp/auto(?:\?(on|song|every|hours|holiday|goodnight)=([0-9:,-]+|now|newyear|xmasmid))?$", self.path)
            if ma:                                    # the show running by itself
                import auto_show
                k, v = ma.groups()
                if k == "on":
                    auto_show.save(on=v == "1")
                    if v == "1" and _DIRECTOR:
                        _DIRECTOR[0].manual_until = 0
                elif k == "goodnight":                 # preview the good night now (then the show carries on)
                    hand_pick()
                    if _DIRECTOR:
                        _DIRECTOR[0].manual(3)
                    play_once("goodnight")
                elif k == "holiday" and _DIRECTOR:
                    _DIRECTOR[0].special_now(v)
                elif k == "song" and _DIRECTOR:
                    _DIRECTOR[0].song_now()
                elif k == "every":
                    auto_show.save(every_min=max(1, int(v)))
                elif k == "hours":
                    on, off = v.split("-")
                    auto_show.save(show_on=on, show_off=off)
                return self.reply(200, {"ok": True, **(_DIRECTOR[0].status() if _DIRECTOR else {"on": False, "phase": "only on the Kulp"})})
            mo = re.match(r"^/kulp/offset(?:\?music=(-?\d+)&tap=(-?\d+))?$", self.path)
            if mo:                                    # lights' head start over the music (ms)
                d = json.loads(kulp_setup.SETUP_FILE.read_text())
                if mo.group(1) is not None:
                    d["music_offset_ms"], d["tap_offset_ms"] = int(mo.group(1)), int(mo.group(2))
                    kulp_setup.SETUP_FILE.write_text(json.dumps(d, indent=1))
                return self.reply(200, {"ok": True, "music": d.get("music_offset_ms", 250), "tap": d.get("tap_offset_ms", 200)})
            mq = re.match(r"^/kulp/quiet\?from=(\d\d:\d\d)&until=(\d\d:\d\d)$", self.path)
            if mq:
                import auto_show
                auto_show.save(quiet_from=mq.group(1), music_until=mq.group(2))
                return self.reply(200, {"ok": True})
            if self.path == "/kulp/relay":            # is the line to your-website/lights up?
                r = _RELAY[0] if _RELAY else None
                return self.reply(200, {"ok": True, "connected": bool(r and r.connected), "error": r.error if r else "not started"})
            if self.path == "/kulp/stop":
                hand_pick()
                stop_patterns()
                if _PLAYER:
                    _PLAYER[0].stop()
                if _STAR:
                    _STAR[0].off()
                return self.reply(200, {"ok": True, "kulp": kulp_command("Stop Now", [])})
            if self.path == "/kulp/status":
                if _PATTERNS and _PATTERNS[0].running():
                    c = _PATTERNS[0].state.get("clip") or ""
                    return self.reply(200, {"ok": True, "status": "playing", "sequence": "patterns: " + c.replace("_", " ")})
                if _PLAYER and _PLAYER[0].state.get("song"):
                    return self.reply(200, {"ok": True, "status": "playing", "sequence": "song: " + _PLAYER[0].state["song"]})
                st = json.loads(urllib.request.urlopen(f"{kulp_setup.kulp()}/api/fppd/status", timeout=4).read())
                return self.reply(200, {"ok": True, "status": st.get("status_name"), "sequence": st.get("current_sequence"),
                                        "played": st.get("seconds_played"), "ms": int(st.get("milliseconds_elapsed") or 0)})
            return self.reply(404, {"ok": False})
        except Exception as e:
            return self.reply(502, {"ok": False, "error": str(e)})


def serve(root=ROOT):
    handler = partial(Handler, directory=str(root / "pixel_preview"))
    # on Windows "reuse address" lets a second copy share the port and answer instead - refuse that,
    # so a second start fails clearly while the first keeps running
    http.server.ThreadingHTTPServer.allow_reuse_address = (os.name != "nt")   # Linux (Kulp): quick restarts
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), handler)
    return srv


if __name__ == "__main__":
    srv = serve()
    if os.environ.get("ANTON_ON_KULP"):          # on the Kulp: the show runs by itself
        import auto_show
        _DIRECTOR.append(auto_show.Director(PLAYER, STAR, start_patterns, lambda: GAME["last"], stop_all, play_once))
        import relay_client                       # visitors on your-website/lights (no home Wi-Fi needed)

        def relay_frame(data):
            if not APPLY["busy"]:
                game_frame(data)

        def relay_votes(v):
            _DIRECTOR[0].votes = dict(v)
        _RELAY.append(relay_client.RelayClient(_DIRECTOR[0].public, relay_frame, relay_votes))
    print(f"Light Show Tester on http://0.0.0.0:{PORT}  (Kulp {kulp_setup.kulp()}; TapTap/ShowBox are never used)")
    sys.stdout.flush()
    srv.serve_forever()
