"""Play a song for real, from the Kulp (or the PC): the ShowBox plays the music, and the pixels, the
star and the house lights (TapTap) all follow the ShowBox's own clock. (Anthony 2026-12-02: "the Kulp
is the brain ... if my PC turns off I still want this to work")

The ShowBox only reports its position in whole seconds, so the clock is rebuilt from the moment each
second ticks over (accurate to about 0.1 s), and runs on between ticks.
"""
import json, re, socket, struct, threading, time, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

import kulp_setup as ks

AVT = "urn:schemas-upnp-org:service:AVTransport:1"
RC = "urn:schemas-upnp-org:service:RenderingControl:1"


def showbox_ip():
    try:
        for d in json.loads((ks.ROOT / "data" / "devices.json").read_text()):
            if d.get("kind") == "showbox":
                return d.get("opts", {}).get("ip") or "10.0.0.74"
    except Exception:
        pass
    return "10.0.0.74"


def soap(action, svc=AVT, ctl="rendertransport1", timeout=4, **vals):
    body = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in {"InstanceID": 0, **vals}.items())
    xml = (f'<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
           f's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{action} xmlns:u="{svc}">'
           f"{body}</u:{action}></s:Body></s:Envelope>")
    url = f"http://{showbox_ip()}:49152/upnp/control/{ctl}"
    req = urllib.request.Request(url, data=xml.encode(), headers={"Content-Type": 'text/xml; charset="utf-8"',
                                                                 "SOAPAction": f'"{svc}#{action}"'})
    txt = urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")
    return dict(re.findall(r"<(\w+)>([^<]*)</\1>", txt))


def set_volume(v):
    soap("SetVolume", RC, "rendercontrol1", Channel="Master", DesiredVolume=int(v))


def get_volume():
    return int(soap("GetVolume", RC, "rendercontrol1", Channel="Master").get("CurrentVolume", 0))


def _secs(t):
    h, m, s = (int(x) for x in (t or "0:0:0").split(":"))
    return h * 3600 + m * 60 + s


class SongPlayer:
    def __init__(self, star_getter, my_ip_getter):
        self.star, self.my_ip = star_getter, my_ip_getter
        self.thread, self.stop_flag = None, threading.Event()
        self.state = {"song": None, "pos": 0.0, "status": "idle", "error": ""}

    def stop(self):
        self.stop_flag.set()
        if self.thread:
            self.thread.join(timeout=3)
        try:
            soap("Stop")
        except Exception:
            pass
        self.state.update(song=None, status="idle")

    def play(self, key, then=None):
        self.stop()
        self.stop_flag = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(key, self.stop_flag, then), daemon=True)
        self.thread.start()

    def _run(self, key, stop, then):
        st = self.state
        st.update(song=key, status="starting", error="", pos=0.0)
        try:
            import star as starmod
            show = ks.SONGS[key]
            raw = (ks.ROOT / "data" / "shows" / f"{show}_pixels.bin").read_bytes()
            steps, ms, bps = struct.unpack("<IHH", raw[4:12])
            f901 = np.frombuffer(raw[12:], np.uint8).reshape(steps, bps // 3, 3)
            setup = ks.check(ks.load())
            f901 = ks.fit_tree(f901, setup)                  # 10-strand songs fill 12 strands too
            frames = ks.layout(lambda p: ks.prop_slice(f901, p), setup)
            taplv, tapfps = starmod.song_taptap(show, key)
            host = ks.kulp().split("//")[1]
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            ks_cmd("Stop Now", [])
            url = f"http://{self.my_ip()}:8790/{key}.mp3"
            try:
                soap("Stop")
                time.sleep(0.25)
            except Exception:
                pass
            soap("SetAVTransportURI", CurrentURI=url, CurrentURIMetaData="")
            time.sleep(0.15)
            soap("Play", Speed=1)
            t_play = time.time()
            st["status"] = "buffering"
            # clock from the ShowBox. It reports whole seconds and its ticks are jittery (0.7-1.1 s apart),
            # so keep one steady clock: song start time = the earliest "now - reported second" seen
            # lately (a late report can only make the song look later than it is), eased in gently.
            def offsets():
                """head start for the lights (s): the ShowBox speaker plays a little ahead of the time it
                reports, and the TapTap (Wi-Fi + its switches) reacts later than the pixels"""
                try:
                    d = json.loads(ks.SETUP_FILE.read_text())
                except Exception:
                    d = {}
                return float(d.get("music_offset_ms", 250)) / 1000, float(d.get("tap_offset_ms", 200)) / 1000
            lead, tap_lead = offsets()
            t_off = time.time()
            # The lights run on their own steady clock (30 frames a second, never waiting). A separate
            # thread asks the ShowBox where it is; its answers are whole seconds and jittery, so they
            # only nudge the clock gently, and never make the lights wait or jump (unless off by 2 s+).
            clk = {"t_start": None, "end": False}
            seq, end_s = 0, steps * ms / 1000

            def poll():
                obs, last_rel, t_state, ticks = [], -1, 0.0, 0
                # lights start the moment the ShowBox says PLAYING (position 0 then), so nothing plays
                # without its lights; the first whole-second ticks then correct it freely
                # (the ShowBox can be slow to answer: if it won't say, its clock moving counts as started,
                # and after 5 s the lights start anyway - never music with dark lights)
                ask_pos = False
                while not stop.is_set() and clk["t_start"] is None and not clk["end"]:
                    a = time.time()
                    try:                               # one light question at a time: the ShowBox is slow
                        if ask_pos:
                            rel = _secs(soap("GetPositionInfo", timeout=1.5).get("RelTime"))
                            if rel > 0:
                                clk["t_start"], last_rel = a - rel - 0.5, rel
                        elif soap("GetTransportInfo", timeout=1.5).get("CurrentTransportState") == "PLAYING":
                            clk["t_start"], last_rel = a, 0
                    except Exception:
                        pass
                    ask_pos = not ask_pos
                    if clk["t_start"] is None and time.time() - t_play > 5:
                        clk["t_start"] = t_play + 1.5      # it is playing by now; the ticks will correct it
                    time.sleep(0.15)
                while not stop.is_set() and not clk["end"]:
                    try:
                        a = time.time()
                        rel = _secs(soap("GetPositionInfo", timeout=1.5).get("RelTime"))
                        b = time.time()
                        slow = b - a > 0.6                 # a slow answer says little about the time
                        if rel != last_rel and not slow and (last_rel >= 0 or rel > 0):
                            ticks += 1
                            obs = (obs + [(a + b) / 2 - rel])[-12:]
                            best = sorted(obs)[min(1, len(obs) - 1)]
                            ts = clk["t_start"]
                            if ticks <= 2:                       # the first real ticks set it exactly
                                clk["t_start"] = min(obs) if ticks == 2 else best
                            elif abs(best - ts) > 2:
                                clk["t_start"] = best
                            elif abs(best - ts) > 0.08:
                                clk["t_start"] = ts + (best - ts) * 0.15
                        last_rel = rel
                        if clk["t_start"] is not None and b - t_state > 3:
                            t_state = b
                            if soap("GetTransportInfo", timeout=1.5).get("CurrentTransportState") in ("STOPPED", "NO_MEDIA_PRESENT"):
                                clk["end"] = True
                    except Exception:
                        pass
                    time.sleep(0.2)

            threading.Thread(target=poll, daemon=True).start()
            star = self.star()
            nxt = time.time()
            while not stop.is_set() and not clk["end"]:
                t_start = clk["t_start"]
                started = t_start is not None
                if time.time() - t_off > 1:            # changes from the phone apply within a second
                    lead, tap_lead, t_off = *offsets(), time.time()
                pos = time.time() - t_start + lead if started else 0.0
                if started and pos > end_s + 1:
                    break
                st.update(pos=round(pos, 2), status="playing" if started else "buffering")
                i = min(steps - 1, int(pos * 1000 / ms)) if started else 0
                buf = frames[i].tobytes() if started else bytes(frames.shape[1])
                for off in range(0, len(buf), 1440):
                    seq = seq % 15 + 1
                    ch = buf[off:off + 1440]
                    fl = 0x40 | (0x01 if off + 1440 >= len(buf) else 0)
                    sock.sendto(bytes([fl, seq, 1, 1]) + off.to_bytes(4, "big") + len(ch).to_bytes(2, "big") + ch, (host, 4048))
                j = min(len(taplv) - 1, int((pos + tap_lead) * tapfps)) if started else 0
                star.set_all([int(v) for v in taplv[j]] if started else [0] * 6)
                nxt += 1 / 30
                time.sleep(max(0.0, nxt - time.time()))
                if time.time() - nxt > 0.2:
                    nxt = time.time()
            clk["end"] = True
            sock.sendto(bytes([0x41, 1, 1, 1]) + (0).to_bytes(4, "big") + (len(frames[0])).to_bytes(2, "big")
                        + bytes(len(frames[0])), (host, 4048))
            star.set_all([0] * 6)
        except Exception as e:
            st["error"] = str(e)
        st.update(status="idle", song=None)
        if then and not stop.is_set():
            try:
                then()
            except Exception:
                pass


def ks_cmd(c, a):
    req = urllib.request.Request(f"{ks.kulp()}/api/command", data=json.dumps({"command": c, "args": a}).encode(),
                                 method="POST", headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=8).read().decode()
