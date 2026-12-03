"""Asante TapTap (gen 1, TapTap II and TapTap 3) over the home network. No Asante cloud needed.

TapTap 3 differences: /app/hello2 instead of /app/hello, plus /app/setSpeakerMute.

Protocol (from the decompiled app, see notes/taptap_protocol.md):
  * HTTP/JSON on port 80:  http://<ip>/app/...   success = {"code": 1}
  * Live mode: POST /app/liveShowEnable {"enable":1} -> masterCode,
    then WebSocket ws://<ip>/wsLiveShow, first text frame = masterCode,
    then frames "<channel 1-6><2-digit level>", e.g. "680" / "600".
    The upgrade must send Origin: http://<ip> and no permessage-deflate,
    otherwise the box refuses it with 400.
  * Party mode fallback: POST /app/setChannel?<ch><digit 0-9>
  * Discovery: UDP broadcast "APP"+our IPv4 to 255.255.255.255:8985,
    box replies starting with b"TT".

The exact meaning of the 2-digit live level is not confirmed yet, so the
mapping is selectable with opts["level_mode"]:
  "tens"    -> level 0..10 becomes "00".."90" (default; matches "80"/"00" seen in app)
  "percent" -> level 0..10 becomes "00".."99"
"""
import asyncio
import json
import socket

import aiohttp

from .base import Driver, log


def _live_code(level, mode):
    if mode == "percent":
        return f"{min(99, round(level * 9.9)):02d}"
    # Proven on the real box (2026-11-04): "680" lights channel 6, "690" does nothing.
    # So full brightness is "80"; the box's own Jamboree page also sends n+"80".
    return f"{min(8, round(level * 0.8))}0"


class TapTapDriver(Driver):
    kind = "taptap"

    def __init__(self, dev_id, name, channels=6, opts=None):
        super().__init__(dev_id, name, 6, opts)
        self.ip = self.opts.get("ip", "")
        self.transport = self.opts.get("transport", "live")   # live | party
        self.level_mode = self.opts.get("level_mode", "tens")
        self.session = None
        self.ws = None
        self._transport_lock = asyncio.Lock()
        self._reader_task = None
        self._keepalive_task = None
        self._live_levels = [0]*6

    async def _http(self, method, path, body=None, timeout=5):
        url = f"http://{self.ip}/app/{path}"
        async with self.session.request(
            method, url, data=json.dumps(body) if body is not None else None,
            headers={"Content-Type": "application/json"},
            timeout=aiohttp.ClientTimeout(total=timeout),
        ) as r:
            txt = await r.text()
            try:
                return json.loads(txt)
            except ValueError:
                return {"raw": txt, "status": r.status}

    async def connect(self):
        if not self.ip:
            self.error = "no IP set"
            return
        if self.session is None:
            self.session = aiohttp.ClientSession()
        try:
            await self.detect_model()
            if self.transport == "live":
                async with self._transport_lock:
                    await self._open_live()
                if not self._keepalive_task or self._keepalive_task.done():
                    self._keepalive_task = asyncio.create_task(self._keepalive())
            self.connected = True
            self.error = ""
            self.last = [None] * self.channels
            log.info("TapTap %s connected (%s)", self.ip, self.transport)
        except Exception as e:
            self.connected = False
            self.error = f"connect failed: {e}"
            log.warning("TapTap %s: %s", self.ip, e)

    async def close(self):
        self.connected = False
        for task in (self._keepalive_task, self._reader_task):
            if task and task is not asyncio.current_task():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._keepalive_task = self._reader_task = None
        try:
            if self.ws is not None:
                await self.ws.close()
        finally:
            self.ws = None
            if self.session is not None:
                await self.session.close()
                self.session = None

    async def _open_live(self):
        """(Re)open live mode. The box drops an idle live socket after ~10 s,
        and any new liveShowEnable call (another app, a test) kicks us off too."""
        if self._reader_task and self._reader_task is not asyncio.current_task():
            self._reader_task.cancel()
            try:
                await self._reader_task
            except asyncio.CancelledError:
                pass
        if self.ws is not None and not self.ws.closed:
            try:
                await self.ws.close()
            except Exception:
                pass
        en = await self._http("POST", "liveShowEnable", {"enable": 1})
        code = str(en.get("masterCode", ""))
        self.ws = await self.session.ws_connect(
            f"ws://{self.ip}/wsLiveShow", timeout=5, heartbeat=None,
            compress=False, headers={"Origin": f"http://{self.ip}"})
        await self.ws.send_str(code)
        self._reader_task = asyncio.create_task(self._read_live(self.ws))
        log.info("TapTap %s live mode (re)opened", self.ip)

    async def _read_live(self, ws):
        try:
            async for _ in ws:
                pass
        finally:
            if ws is self.ws:
                self.last = [None]*6

    async def prepare_for_play(self):
        """Refresh a potentially idle live session before audio is started."""
        if self.transport == "live":
            async with self._transport_lock:
                await self._open_live()
                await asyncio.sleep(.05)
                for channel in range(1,7):
                    await self.ws.send_str(f"{channel}00")
                self._live_levels = [0]*6
                self.last = [0]*6
                self.connected = True
                self.error = ""

    async def _keepalive(self):
        while True:
            await asyncio.sleep(1.5)
            try:
                # Repeat the current state, never queue obsolete frames.
                async with self._lock:
                    await self.send_changes(list(enumerate(self._live_levels,1)))
                    self.connected = True
                    self.error = ""
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.error = f"Reconnecting: {exc}"
                self.connected = False
                self.last = [None]*6

    async def set_levels(self, levels):
        # Keep the desired state current even while disconnected. Recovery must
        # not replay the last frame from before the connection was lost.
        self._live_levels = [max(0,min(10,int(v))) for v in levels[:6]]
        await super().set_levels(levels)

    async def send_changes(self, changes):
        if self.transport == "live":
            async with self._transport_lock:
                await self._send_live(changes)
        else:
            q = "".join(f"{ch}{min(9, round(lv * 0.9))}" for ch, lv in changes)
            result = await self._http("POST", f"setChannel?{q}", {}, timeout=2)
            if result.get("code") != 1:
                raise RuntimeError(f"TapTap rejected channel command: {result}")

    async def _send_live(self, changes):
        msgs = [f"{ch}{_live_code(lv, self.level_mode)}" for ch, lv in changes]
        for attempt in (1, 2):
            try:
                if self.ws is None or self.ws.closed:
                    await self._open_live()
                    msgs = [f"{ch}{_live_code(lv,self.level_mode)}" for ch,lv in enumerate(self._live_levels,1)]
                for m in msgs:
                    await self.ws.send_str(m)
                return
            except Exception:
                if attempt == 2:
                    raise
                self.ws = None   # reconnect once, then retry


    # ---- model: TapTap 3 answers /app/hello2, gen1/II answer /app/hello ----
    async def detect_model(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
        for path, model in (("hello2", "TapTap 3"), ("hello", "TapTap / TapTap II")):
            try:
                r = await self._http("GET", path, timeout=3)
                if isinstance(r, dict) and "raw" not in r:
                    self.opts["model"] = model
                    return model
            except Exception:
                pass
        return None

    async def set_mute(self, mute):
        """TapTap 3 only: speaker mute (action 1 = mute, 0 = unmute, 9 = read)."""
        return await self._http("GET", f"setSpeakerMute?action={1 if mute else 0}", timeout=3)

    # ---- read-only helpers used by the Devices page ----
    async def box_info(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
        out = {"model": await self.detect_model()}
        for p in ("getBoxInfo", "getPlayerInfo", "liveShowInfo", "getBoxFwVer", "setSpeakerMute?action=9"):
            try:
                out[p] = await self._http("GET", p)
            except Exception as e:
                out[p] = {"error": str(e)}
        return out

    async def probe_files(self, folder, info):
        """Read-only: try a few likely web paths for stored show/song files and
        save whatever the box hands out. Nothing is changed on the box."""
        projs = (info.get("getBoxInfo") or {}).get("ProjList") or (info.get("getPlayerInfo") or {}).get("ProjList") or []
        songs = (info.get("liveShowInfo") or {}).get("liveShowList") or []
        paths = ["/", "/index.html", "/app/liveShowURL"]
        for p in projs:
            pid = p.get("ProjId")
            if pid:
                paths += [f"/{pid}", f"/{pid}.json", f"/proj/{pid}", f"/project/{pid}",
                          f"/projects/{pid}", f"/{pid}/{pid}.json", f"/app/getProj?ProjId={pid}"]
        for s in songs:
            sid = s.get("songId")
            if sid:
                paths += [f"/{sid}.mp3", f"/music/{sid}.mp3", f"/song/{sid}"]
        got = []
        async with aiohttp.ClientSession() as sess:
            for path in paths:
                try:
                    async with sess.get(f"http://{self.ip}{path}", timeout=aiohttp.ClientTimeout(total=5)) as r:
                        body = await r.read()
                        if r.status == 200 and len(body) > 16:
                            name = path.strip("/").replace("/", "_").replace("?", "_").replace("=", "_") or "root"
                            (folder / f"{name}.bin").write_bytes(body)
                            got.append({"path": path, "bytes": len(body), "type": r.headers.get("Content-Type", "")})
                except Exception:
                    pass
        return got


def _my_ip_towards(ip="255.255.255.255"):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255" if ip.startswith("255") else ip, 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


async def discover(timeout=3.0):
    """Broadcast like the app does; return [{ip, mac, type, has_owner}]."""
    loop = asyncio.get_running_loop()
    my_ip = _my_ip_towards()
    found = {}

    def run():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            s.bind(("", 8985))
        except OSError:
            s.bind(("", 0))
        s.settimeout(0.5)
        pkt = b"APP" + socket.inet_aton(my_ip)
        import time
        end = time.time() + timeout
        nxt = 0
        while time.time() < end:
            if time.time() >= nxt:
                for dst in ("255.255.255.255", my_ip.rsplit(".", 1)[0] + ".255"):
                    try:
                        s.sendto(pkt, (dst, 8985))
                    except OSError:
                        pass
                nxt = time.time() + 1.0
            try:
                d, addr = s.recvfrom(256)
            except socket.timeout:
                continue
            if d[:2] == b"TT" and addr[0] != my_ip:
                found[addr[0]] = {
                    "ip": addr[0],
                    "mac": d[6:12].hex(":") if len(d) >= 12 else "",
                    "type": int.from_bytes(d[46:50], "little") if len(d) >= 50 else None,
                    "has_owner": (d[50] & 0x0F) if len(d) > 50 else None,
                    "kind": "taptap",
                }
        s.close()

    await loop.run_in_executor(None, run)
    return list(found.values())
