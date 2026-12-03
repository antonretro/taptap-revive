"""Anton Light Studio - home helper + editor server.

Run:  python server.py        then open http://localhost:8765
On iPhone (same Wi-Fi): http://<this PC's IP>:8765  -> Share -> Add to Home Screen.

The browser plays the song and reports its position here; this server keeps
the clock and sends light levels to every box at 40 steps per second.
"""
import asyncio
import json
import logging
import os
import re
import socket
import sys
import time
import uuid
from collections import deque
from studio_support import inspect_show, write_show, versions, content_key
from pathlib import Path

from aiohttp import web

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drivers  # noqa: E402
from drivers.taptap import discover as taptap_discover

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('ALS_DATA_DIR') or ROOT / "data")
DATA.mkdir(parents=True, exist_ok=True)
SHOWS = DATA / "shows"
SONGS = DATA / "songs"
CFG = DATA / "devices.json"
STEP_MS = 25
PORT = int(os.environ.get("ALS_PORT") or "8765")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("als")

SAFE = re.compile(r"^[\w\- .()'&,!]+$")


def safe_name(n):
    n = n.strip()
    if not n or not SAFE.match(n) or ".." in n:
        raise web.HTTPBadRequest(text="bad name")
    return n


# ---------------------------------------------------------------- devices
class Rig:
    def __init__(self):
        self.devs = {}
        self.load()

    def load(self):
        cfg = json.loads(CFG.read_text()) if CFG.exists() else [
            {"id": "taptap1", "kind": "taptap", "name": "TapTap",
             "opts": {"ip": "", "transport": "live", "level_mode": "tens"}},
            {"id": "sim1", "kind": "sim", "name": "Virtual box", "channels": 6},
        ]
        for c in cfg:
            self.devs[c["id"]] = drivers.make(c)
        self.save()

    def save(self):
        CFG.write_text(json.dumps([
            {"id": d.id, "kind": d.kind, "name": d.name, "channels": d.channels, "opts": d.opts}
            for d in self.devs.values()], indent=2))

    def info(self):
        return [d.info() for d in self.devs.values()]


rig = Rig()


# ---------------------------------------------------------------- playback engine
class Engine:
    def __init__(self):
        self.show = None          # dict
        self.playing = False
        self.pos_ms = 0.0         # song position at self.stamp
        self.stamp = time.perf_counter()
        self.live = {}            # (dev, ch) -> level, manual overrides (live pads)
        self.task = None
        self.preview = True
        self.local_audio = False  # "computer" mode: real lights, music from this computer's browser
        self.preview_token = uuid.uuid4().hex

    def mode(self):
        return "preview" if self.preview else ("computer" if self.local_audio else "live")

    def now_ms(self):
        if not self.playing:
            return self.pos_ms
        return self.pos_ms + (time.perf_counter() - self.stamp) * 1000

    def sync(self, pos_ms, playing):
        self.pos_ms = float(pos_ms)
        self.stamp = time.perf_counter()
        self.playing = bool(playing)

    def frame(self):
        """Return {dev_id: [levels]} for the current moment."""
        out = {d.id: [0] * d.channels for d in rig.devs.values()}
        if self.show and self.playing:
            for lane in self.show.get("lanes", []):
                dev = out.get(lane.get("device"))
                if dev is None or lane.get("mute"):
                    continue
                d = rig.devs[lane["device"]]
                if d.kind == "showbox" and not d.opts.get("sequence_enabled", False):
                    continue
                step = int((self.now_ms() + d.latency_ms) // STEP_MS)
                lv = lane["levels"]
                v = lv[step] if 0 <= step < len(lv) else 0
                ch = int(lane.get("channel", 1)) - 1
                if 0 <= ch < len(dev):
                    dev[ch] = max(dev[ch], v)
        for (dv, ch), v in self.live.items():
            if dv in out and 0 <= ch - 1 < len(out[dv]):
                out[dv][ch - 1] = v
        return out

    def model_frame(self):
        """Return {model_name: level} for custom/pixel model lanes."""
        models = {}
        if self.show and self.playing:
            now = self.now_ms()
            for lane in self.show.get("lanes", []):
                if lane.get("device") == "pixel_visualizer" or lane.get("device") not in rig.devs:
                    lv = lane.get("levels", [])
                    step = int(now // STEP_MS)
                    v = lv[step] if 0 <= step < len(lv) else 0
                    models[lane.get("name", "")] = v
        return models

    async def run(self):
        pending = {}
        nxt = time.perf_counter()
        try:
            while True:
                fr = self.frame()
                if not self.preview:
                    for key, values in fr.items():
                        task = pending.get(key)
                        if task is None or task.done():
                            if task and not task.cancelled():
                                task.exception()
                            pending[key] = asyncio.create_task(rig.devs[key].set_levels(values))
                nxt += STEP_MS / 1000
                await asyncio.sleep(max(0, nxt - time.perf_counter()))
                if time.perf_counter() - nxt > 0.5:
                    nxt = time.perf_counter()
        finally:
            for task in pending.values(): task.cancel()
            await asyncio.gather(*pending.values(), return_exceptions=True)


engine = Engine()
from showbox_player import ShowBoxPlayer
showbox_player = ShowBoxPlayer(rig, engine, SHOWS, PORT)
playlist_task = None
playlist_state = {'index': None, 'next': None}
playback_lock = asyncio.Lock()


async def cancel_playlist():
    global playlist_task
    task, playlist_task = playlist_task, None
    if task and not task.done() and task is not asyncio.current_task():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


async def start_show(name, mode, not_before=None):
    if mode not in ("live", "preview", "computer"):
        raise web.HTTPBadRequest(text="Choose computer preview or live playback")
    name = safe_name(name)
    p = SHOWS / (name + ".json")
    if not p.is_file():
        raise web.HTTPNotFound(text="Show not found")
    body = json.loads(p.read_text(encoding="utf-8"))
    issues = inspect_show(body, rig.devs, SONGS)
    blockers = [c['message'] for c in issues if c['level']=='error']
    if blockers and mode == 'live':
        raise web.HTTPBadRequest(text='; '.join(blockers))
    if mode == "computer":               # only a missing song stops it: the music plays in the browser
        missing = [m for m in blockers if m.startswith('Music file is missing')]
        if missing:
            raise web.HTTPBadRequest(text='; '.join(missing))
    if mode in ("preview", "computer"):
        await showbox_player.stop()
        engine.preview = mode == "preview"
        engine.local_audio = mode == "computer"
        engine.show = json.loads(p.read_text(encoding="utf-8"))
        engine.sync(0, False)
        engine.preview_token = uuid.uuid4().hex
        return {"ok": True, "show": engine.show, "mode": mode, "token": engine.preview_token}
    engine.local_audio = False
    try:
        return await showbox_player.play(name, not_before=not_before)
    except Exception as exc:
        showbox_player.state, showbox_player.error = "error", str(exc)
        engine.sync(0, False)
        raise web.HTTPBadGateway(text=str(exc))


async def run_playlist(config):
    not_before = None
    playlist_state['items'] = list(config.get('items',[]))
    try:
        while True:
            for item_index, name in enumerate(config.get("items", [])):
                items = config["items"]
                playlist_state.update(index=item_index, next=items[item_index+1] if item_index+1<len(items) else items[0] if config.get("loop") else None)
                await start_show(name, "live", not_before=not_before)
                if showbox_player.task:
                    await asyncio.shield(showbox_player.task)
                if showbox_player.error:
                    return
                not_before = time.monotonic() + max(0, min(60, float(config.get("gap", 3))))
            if not config.get("loop"):
                return
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        showbox_player.state, showbox_player.error = "error", str(exc)


# ---------------------------------------------------------------- song helpers
def id3_title(p):
    try:
        d = p.read_bytes()[:8192]
        i = d.find(b"TIT2")
        if i < 0:
            return None
        n = int.from_bytes(d[i + 4:i + 8], "big")
        raw = d[i + 10:i + 10 + n]
        enc, body = raw[0], raw[1:]
        t = body.decode("utf-16" if enc in (1, 2) else "latin1", "replace").strip("\x00 ")
        return t or None
    except Exception:
        return None


def song_list():
    meta_p = SONGS / "titles.json"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    out = []
    for p in sorted(SONGS.iterdir()):
        if p.suffix.lower() not in (".mp3", ".m4a", ".wav", ".ogg", ".aac"):
            continue
        out.append({"file": p.name, "title": meta.get(p.name) or id3_title(p) or p.stem,
                    "size": p.stat().st_size})
    return out


# ---------------------------------------------------------------- HTTP API
routes = web.RouteTableDef()


@routes.get("/")
async def index(_):
    return web.FileResponse(ROOT / "web" / "studio.html")


@routes.get("/remote")
async def remote(_):
    """Simple phone remote: big buttons, the good shows, music always on the ShowBox (2026-11-21)."""
    return web.FileResponse(ROOT / "web" / "remote.html")


@routes.get("/api/speaker/volume")
async def speaker_volume_get(_):
    sb = rig.devs.get("showbox1")
    return web.json_response({"volume": sb.opts.get("volume") if sb else None})


@routes.post("/api/speaker/volume")
async def speaker_volume_set(req):
    """ShowBox speaker volume 0-100 via its httpapi (setPlayerCmd:vol:N). Body {"volume": N} or {"change": +-N}."""
    sb = rig.devs.get("showbox1")
    if sb is None or not sb.opts.get("ip"):
        raise web.HTTPNotFound(text="No ShowBox set up")
    b = await req.json()
    cur = int(sb.opts.get("volume", 40))
    vol = int(b["volume"]) if "volume" in b else cur + int(b.get("change", 0))
    vol = max(0, min(100, vol))
    import aiohttp as _aiohttp
    async with _aiohttp.ClientSession(timeout=_aiohttp.ClientTimeout(total=4)) as s:
        async with s.get(f"http://{sb.opts['ip']}/httpapi.asp?command=setPlayerCmd:vol:{vol}") as r:
            await r.text()
    sb.opts["volume"] = vol
    rig.save()
    return web.json_response({"volume": vol})


@routes.get("/api/access")
async def phone_access(_):
    try:
        ip = showbox_player.get_local_lan_ip()
    except Exception:
        ip = next((ip for ip in lan_ips() if ip.startswith("10.0.0.")), "127.0.0.1")
    return web.json_response({"url": f"http://{ip}:{PORT}", "requires_pc": True})


@routes.post("/api/systems/connect")
async def systems_connect(_):
    result = {}
    tap = rig.devs.get("taptap1")
    if tap:
        try:
            if not tap.connected:
                await tap.connect()
            result["taptap"] = {"connected": tap.connected, "error": tap.error}
        except Exception as exc:
            result["taptap"] = {"connected": False, "error": str(exc)}
    try:
        await showbox_player.soap("GetTransportInfo")
        result["showbox"] = {"connected": True, "error": ""}
    except Exception as exc:
        result["showbox"] = {"connected": False, "error": str(exc)}
    return web.json_response(result)


@routes.get("/api/stream")
async def status_stream(req):
    stream = web.StreamResponse(headers={"Content-Type":"text/event-stream", "Cache-Control":"no-cache"})
    await stream.prepare(req)
    try:
        while True:
            response = await status(None)
            await stream.write(b"data: "+response.body+b"\n\n")
            await asyncio.sleep(.05)
    except (ConnectionError, asyncio.CancelledError):
        pass
    return stream


@routes.get("/editor")
async def editor(_):
    return web.FileResponse(ROOT / "web" / "index.html")


@routes.get("/api/devices")
async def devices(_):
    return web.json_response(rig.info())


@routes.post("/api/devices")
async def device_save(req):
    c = await req.json()
    c.setdefault("id", c["kind"] + uuid.uuid4().hex[:4])
    old = rig.devs.get(c["id"])
    if old:
        await old.close()
    rig.devs[c["id"]] = drivers.make(c)
    rig.save()
    return web.json_response(rig.devs[c["id"]].info())


@routes.delete("/api/devices/{id}")
async def device_del(req):
    d = rig.devs.pop(req.match_info["id"], None)
    if d:
        await d.close()
    rig.save()
    return web.json_response({"ok": True})


@routes.post("/api/devices/{id}/connect")
async def device_connect(req):
    d = rig.devs[req.match_info["id"]]
    d.manual_disconnect = False
    await d.close()
    await d.connect()
    return web.json_response(d.info())


@routes.post("/api/devices/{id}/disconnect")
async def device_disconnect(req):
    d = rig.devs[req.match_info["id"]]
    d.manual_disconnect = True
    await d.blackout()
    await d.close()
    return web.json_response(d.info())


@routes.get("/api/devices/{id}/boxinfo")
async def device_boxinfo(req):
    d = rig.devs[req.match_info["id"]]
    if not hasattr(d, "box_info"):
        return web.json_response({"error": "not supported"})
    return web.json_response(await d.box_info())


@routes.post("/api/discover")
async def discover(_):
    return web.json_response(await taptap_discover())


@routes.post("/api/live")
async def live(req):
    b = await req.json()
    key = (b["device"], int(b["channel"]))
    if key[0] not in rig.devs or not 1 <= key[1] <= rig.devs[key[0]].channels:
        raise web.HTTPBadRequest(text="Unknown channel")
    if b.get("release") or (not b.get("override") and int(b.get("level", 0)) <= 0):
        engine.live.pop(key, None)
    else:
        engine.live[key] = int(b["level"])
    return web.json_response({"ok": True})


async def run_tool(*args):
    p = await asyncio.create_subprocess_exec(*args, cwd=str(ROOT),
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    out, _ = await p.communicate()
    if p.returncode:
        raise web.HTTPInternalServerError(text=out.decode(errors="replace")[-800:])
    return out.decode(errors="replace")


async def ensure_midi(song):
    notes = DATA / "midi" / f"{Path(song).stem}.notes.json"
    if notes.exists():
        return
    for py in (ROOT / ".venv-midi" / "Scripts" / "python.exe", ROOT / ".venv-midi" / "bin" / "python"):
        if py.exists():
            await run_tool(str(py), "tools/to_midi.py", song)
            return
    raise web.HTTPInternalServerError(text="MIDI tool not installed (.venv-midi missing)")


@routes.post("/api/compose")
async def compose(req):
    """MIDI-transcribe the song (cached) and compose a drums+melody show."""
    b = await req.json()
    song, name = safe_name(b["song"]), safe_name(b["name"])
    await ensure_midi(song)
    out = await run_tool(sys.executable, "tools/compose_midi.py", song, name)
    return web.json_response({"name": name, "log": out.strip()})


@routes.post("/api/improve")
async def improve(req):
    """Polish a hand-recorded show in the same style -> '<name> (improved)'."""
    name = safe_name((await req.json())["name"])
    show = json.loads((SHOWS / f"{name}.json").read_text())
    await ensure_midi(show["song"])
    out = await run_tool(sys.executable, "tools/improve.py", name)
    return web.json_response({"name": f"{name} (improved)", "log": out.strip()})


@routes.get("/api/sections")
async def sections(req):
    song = safe_name(req.query["song"])
    out = await run_tool(sys.executable, "tools/sections.py", song)
    return web.json_response(json.loads(out.strip().splitlines()[-1]))


# ---- stage (photo of the house + where each light is)
STAGE = DATA / "stage"


@routes.get("/api/stage")
async def stage_get(_):
    p = STAGE / "stage.json"
    st = json.loads(p.read_text()) if p.exists() else {"spots": {}}
    bg = next((f.name for f in sorted(STAGE.glob("background.*"))), None) if STAGE.exists() else None
    st["background"] = f"/stagefiles/{bg}?v={int((STAGE / bg).stat().st_mtime)}" if bg else None
    return web.json_response(st)


@routes.put("/api/stage")
async def stage_put(req):
    STAGE.mkdir(parents=True, exist_ok=True)
    b = await req.json()
    (STAGE / "stage.json").write_text(json.dumps({"spots": b.get("spots", {})}))
    return web.json_response({"ok": True})


@routes.post("/api/stage/background")
async def stage_bg(req):
    STAGE.mkdir(parents=True, exist_ok=True)
    rd = await req.multipart()
    f = await rd.next()
    ext = Path(f.filename or "x.jpg").suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".heic"):
        raise web.HTTPBadRequest(text="use a jpg/png photo")
    for old in STAGE.glob("background.*"):
        old.replace(STAGE / f"old_{int(time.time())}_{old.name}")
    with open(STAGE / f"background{ext}", "wb") as out:
        while chunk := await f.read_chunk():
            out.write(chunk)
    return web.json_response({"ok": True})


# ---- playlist
@routes.get("/api/playlist")
async def playlist_get(_):
    p = DATA / "playlist.json"
    return web.json_response(json.loads(p.read_text()) if p.exists()
                             else {"items": [], "start": "18:00", "stop": "23:00", "loop": True, "gap": 3})


@routes.put("/api/playlist")
async def playlist_put(req):
    (DATA / "playlist.json").write_text(json.dumps(await req.json()))
    return web.json_response({"ok": True})


# ---- rescue: read everything the TapTap will tell us and save it (read-only on the box)
@routes.post("/api/devices/{id}/rescue")
async def rescue(req):
    d = rig.devs[req.match_info["id"]]
    if d.kind != "taptap":
        raise web.HTTPBadRequest(text="rescue is for the TapTap")
    try:
        _, w = await asyncio.wait_for(asyncio.open_connection(d.ip, 80), 3)
        w.close()
    except Exception:
        raise web.HTTPServiceUnavailable(text=f"No answer from {d.ip or 'the box'}. Is it plugged in and on this Wi-Fi? Try Find TapTap.")
    info = await d.box_info()
    folder = DATA / "rescue" / time.strftime("%Y-%m-%d_%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "box_info.json").write_text(json.dumps(info, indent=2))
    found = await d.probe_files(folder, info)
    projs = (info.get("getBoxInfo") or {}).get("ProjList") or (info.get("getPlayerInfo") or {}).get("ProjList") or []
    return web.json_response({"folder": str(folder), "shows": len(projs),
                              "names": [p.get("ProjName") or p.get("SongName") for p in projs],
                              "files_downloaded": found})


@routes.get("/api/status")
async def status(_):
    return web.json_response({"pos_ms": engine.now_ms(), "playing": engine.playing,
                              "show": (engine.show or {}).get("name"),
                              "showbox_playing": showbox_player.is_playing,
                              "sent": {d.id: d.last for d in rig.devs.values()},
                              "models": engine.model_frame(),
                              "mode": engine.mode(),
                              "session": engine.preview_token,
                              "duration_ms": (engine.show or {}).get("durationMs", 0),
                              "levels": engine.frame(),
                              "audio": showbox_player.info(),
                              "playlist_next": playlist_state.get("next") if playlist_task is not None and not playlist_task.done() else None,
                              "playlist_running": playlist_task is not None and not playlist_task.done()})


@routes.post("/api/showbox/play")
async def api_showbox_play(req):
    b = await req.json()
    name = safe_name(b.get("show") or b.get("name"))
    await cancel_playlist()
    res = await start_show(name, "live")
    return web.json_response(res)


@routes.post("/api/showbox/stop")
async def api_showbox_stop(_):
    await cancel_playlist()
    res = await showbox_player.stop()
    return web.json_response(res)


@routes.post("/api/playback/start")
async def playback_start(req):
    async with playback_lock:
        b = await req.json()
        await cancel_playlist()
        return web.json_response(await start_show(b.get("show"), b.get("mode", "preview")))


@routes.post("/api/playback/stop")
async def playback_stop(_):
    async with playback_lock:
        await cancel_playlist()
        return web.json_response(await showbox_player.stop())


@routes.post("/api/playback/mode")
async def playback_mode(req):
    b = await req.json()
    if b.get("mode") not in ("live", "preview", "computer"):
        raise web.HTTPBadRequest(text="Unknown playback mode")
    if showbox_player.owns_clock or engine.playing:
        raise web.HTTPConflict(text="Stop playback before switching modes")
    engine.preview = b["mode"] == "preview"
    engine.local_audio = b["mode"] == "computer"
    return web.json_response({"ok": True})


@routes.post("/api/playlist/play-now")
async def playlist_play_now(_):
    global playlist_task
    async with playback_lock:
        await cancel_playlist()
        config = json.loads((DATA / "playlist.json").read_text(encoding="utf-8"))
        if not config.get("items"):
            raise web.HTTPBadRequest(text="Add a show to the playlist first")
        for name in config["items"]:
            if not (SHOWS / (safe_name(name) + ".json")).is_file():
                raise web.HTTPBadRequest(text=f"Show not found: {name}")
        await showbox_player.stop()
        engine.preview = False
        engine.local_audio = False
        playlist_task = asyncio.create_task(run_playlist(config))
        return web.json_response({"ok": True, "message": "Starting playlist now"})


@routes.get("/api/showbox/status")
async def api_showbox_status(_):
    return web.json_response({
        "playing": showbox_player.is_playing,
        "show": showbox_player.current_show,
        "speaker": showbox_player.get_showbox_ip()
    })


@routes.post('/api/system/check')
async def system_check(req):
    body = await req.json()
    names = body.get('shows') or [body.get('show')]
    result = []
    for raw in names:
        name = safe_name(raw or '')
        p = SHOWS/(name+'.json')
        if not p.is_file():
            result.append({'show':name,'level':'error','message':'Show file is missing'})
            continue
        show = json.loads(p.read_text(encoding='utf-8'))
        result.extend({'show':name, **check} for check in inspect_show(show,rig.devs,SONGS))
    if body.get('mode') == 'live':
        try:
            await showbox_player.soap('GetTransportInfo')
            result.append({'level':'ok','message':'ShowBox speaker responds'})
        except Exception:
            result.append({'level':'error','message':'ShowBox speaker unavailable. Check its power and home Wi-Fi.'})
    return web.json_response({'ready':not any(c['level']=='error' for c in result),'checks':result})


@routes.patch('/api/devices/{id}/preferences')
async def device_preferences(req):
    d = rig.devs.get(req.match_info['id'])
    if d is None: raise web.HTTPNotFound()
    body = await req.json()
    if 'channel_names' in body:
        names = body['channel_names']
        if not isinstance(names,list) or len(names)!=d.channels or any(not isinstance(n,str) or len(n)>60 for n in names):
            raise web.HTTPBadRequest(text='Provide one short name per channel')
        d.opts['channel_names'] = names
    if 'latency_ms' in body:
        try: value=float(body['latency_ms'])
        except (ValueError,TypeError): raise web.HTTPBadRequest(text='Timing must be a number')
        if not -2000<=value<=2000: raise web.HTTPBadRequest(text='Timing must be between -2000 and 2000 ms')
        d.opts['latency_ms']=value; d.latency_ms=value
    rig.save()
    return web.json_response(d.info())


@routes.post('/api/playback/pause')
async def playback_pause(_):
    if engine.preview or engine.local_audio: raise web.HTTPConflict(text='Pause from the computer or phone playing the music')
    async with playback_lock:
        if showbox_player.state=='paused':
            await showbox_player.soap('Play',Speed=1)
            showbox_player.state='buffering'
        elif showbox_player.is_playing:
            await showbox_player.soap('Pause')
            showbox_player.state='paused'
            engine.sync(engine.now_ms(),False)
            engine.live.clear()
            await asyncio.gather(*(d.blackout() for d in rig.devs.values()),return_exceptions=True)
        else: raise web.HTTPConflict(text='Start a show first')
    return web.json_response({'state':showbox_player.state})


@routes.post('/api/playlist/next')
async def playlist_next(_):
    global playlist_task
    async with playback_lock:
        config=json.loads((DATA/'playlist.json').read_text(encoding='utf-8'))
        items=playlist_state.get('items',[]) if playlist_task and not playlist_task.done() else config.get('items',[])
        if not items: raise web.HTTPBadRequest(text='Add a show to the playlist first')
        index=(playlist_state.get('index') or 0)+1 if playlist_task and not playlist_task.done() else 0
        if index>=len(items):
            if not config.get('loop'):
                await cancel_playlist();await showbox_player.stop()
                return web.json_response({'ok':True,'ended':True})
            index=0
        await cancel_playlist();await showbox_player.stop()
        config['items']=items[index:]+(items[:index] if config.get('loop') else [])
        engine.preview=False
        playlist_task=asyncio.create_task(run_playlist(config))
    return web.json_response({'ok':True})


@routes.get('/api/shows/{name}/versions')
async def show_versions(req):
    return web.json_response(versions(SHOWS,safe_name(req.match_info['name'])))


@routes.post('/api/shows/{name}/restore')
async def restore_version(req):
    name=safe_name(req.match_info['name']);body=await req.json()
    selected=next((v for v in versions(SHOWS,name) if v['id']==body.get('id')),None)
    if not selected:raise web.HTTPNotFound(text='Saved version not found')
    write_show(SHOWS,name,json.loads((SHOWS/'.backup'/selected['id']).read_text(encoding='utf-8')))
    return web.json_response({'ok':True})


@routes.post('/api/shows/cleanup-identical')
async def cleanup_identical(_):
    if engine.playing or showbox_player.owns_clock:raise web.HTTPConflict(text='Stop playback before organizing shows')
    seen={}; archived={}
    for p in sorted(SHOWS.glob('*.json'),key=lambda p:(len(p.stem),p.stem)):
        body=json.loads(p.read_text(encoding='utf-8'));key=content_key(body)
        if key in seen:
            canonical=seen[key]
            backup=SHOWS/'.backup';backup.mkdir(exist_ok=True)
            p.replace(backup/f'{canonical}.{time.time_ns()}.json')
            archived[p.stem]=canonical
        else:seen[key]=p.stem
    if archived:
        path=DATA/'playlist.json'
        config=json.loads(path.read_text(encoding='utf-8'))
        config['items']=[archived.get(n,n) for n in config.get('items',[])]
        path.write_text(json.dumps(config),encoding='utf-8')
    return web.json_response({'archived':archived})


class RecentEvents(logging.Handler):
    def __init__(self):super().__init__();self.events=deque(maxlen=80)
    def emit(self,record):
        self.events.append({'time':record.created,'level':record.levelname,'message':record.getMessage()})


recent_events=RecentEvents()
logging.getLogger('als').addHandler(recent_events)


@routes.get('/api/diagnostics')
async def diagnostics(_):
    response=await status(None)
    return web.json_response({'created':time.time(),'status':json.loads(response.body),
                             'devices':rig.info(),'events':list(recent_events.events),
                             'note':'Sent commands are not physical light feedback.'})


@routes.get("/api/songs")
async def songs(_):
    return web.json_response(song_list())


@routes.post("/api/songs")
async def song_upload(req):
    rd = await req.multipart()
    f = await rd.next()
    name = safe_name(Path(f.filename).name)
    with open(SONGS / name, "wb") as out:
        while chunk := await f.read_chunk():
            out.write(chunk)
    return web.json_response({"file": name})


@routes.get("/api/shows")
async def shows(_):
    out = []
    for p in sorted(SHOWS.glob("*.json")):
        if (SHOWS / "Skating.json").exists() and p.stem.startswith("Skating ("):
            continue  # old browser autosaves remain preserved, not listed as new shows
        try:
            s = json.loads(p.read_text())
            out.append({"name": p.stem, "song": s.get("song"), "updated": p.stat().st_mtime,
                        "lanes": len(s.get("lanes", [])), "duration_ms": s.get("durationMs",0)})
        except Exception:
            pass
    return web.json_response(out)


@routes.get("/api/shows/{name}")
async def show_get(req):
    p = SHOWS / (safe_name(req.match_info["name"]) + ".json")
    if not p.exists():
        raise web.HTTPNotFound()
    return web.FileResponse(p)


@routes.get("/api/shows/{name}/pixels")
async def show_pixels(req):
    name = safe_name(req.match_info["name"])
    bin_file = SHOWS / f"{name}_pixels.bin"
    if not bin_file.exists():
        if "skating" in name.lower():
            bin_file = SHOWS / "Skating_pixels.bin"
    if not bin_file.exists():
        raise web.HTTPNotFound()
    return web.FileResponse(bin_file)


@routes.put("/api/shows/{name}")
async def show_put(req):
    name = safe_name(req.match_info["name"])
    body = await req.json()
    p = SHOWS / (name + ".json")
    try:
        write_show(SHOWS, name, body)
    except ValueError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    return web.json_response({"ok": True})


@routes.delete("/api/shows/{name}")
async def show_del(req):
    name = safe_name(req.match_info["name"])
    p = SHOWS / (name + ".json")
    if p.exists():
        (SHOWS / ".backup").mkdir(exist_ok=True)
        p.replace(SHOWS / ".backup" / f"{name}.deleted.{int(time.time())}.json")
    return web.json_response({"ok": True})


@routes.get("/ws")
async def ws(req):
    """Browser <-> engine: {type:'load', show} / {type:'sync', pos, playing}."""
    w = web.WebSocketResponse(heartbeat=20)
    await w.prepare(req)
    async for m in w:
        if m.type != web.WSMsgType.TEXT:
            continue
        b = json.loads(m.data)
        t = b.get("type")
        if t in ("load", "patch", "sync", "stop") and b.get("token") != engine.preview_token:
            continue  # stale tabs and former helper apps cannot take the clock
        if t in ("load", "patch") and showbox_player.owns_clock:
            continue
        if t == "load":
            engine.show = b.get("show")
        elif t == "patch" and engine.show:      # one lane edited
            i = b["lane"]
            if 0 <= i < len(engine.show["lanes"]):
                engine.show["lanes"][i] = b["data"]
        elif t == "sync":
            if showbox_player.owns_clock:
                continue
            engine.sync(b.get("pos", 0), b.get("playing"))
            if not engine.playing:
                await asyncio.gather(*(d.blackout() for d in rig.devs.values()), return_exceptions=True)
        elif t == "stop":
            if showbox_player.owns_clock:
                continue
            engine.sync(b.get("pos", 0), False)
            engine.live.clear()
            await asyncio.gather(*(d.blackout() for d in rig.devs.values()), return_exceptions=True)
        await w.send_str(json.dumps({"type": "devices", "devices": rig.info()})) if t == "ping" else None
    return w


def lan_ips():
    ips = set()
    try:
        for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(i[4][0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


async def on_start(app):
    engine.task = asyncio.create_task(engine.run())
    app['recovery_task'] = asyncio.create_task(recover_devices())
    for d in rig.devs.values():
        if d.opts.get("auto_connect"):
            asyncio.create_task(d.connect())


async def on_stop(app):
    app['recovery_task'].cancel()
    await asyncio.gather(app['recovery_task'],return_exceptions=True)
    await cancel_playlist()
    await showbox_player.stop()
    if engine.task:
        engine.task.cancel()
        await asyncio.gather(engine.task,return_exceptions=True)
    for d in rig.devs.values():
        try:
            await d.blackout()
            await d.close()
        except Exception:
            pass


async def recover_devices():
    """Reconnect active outputs independently; the engine supplies fresh frames."""
    pending={}
    async def reconnect(d):
        try:
            log.info('Reconnecting %s',d.name)
            await d.close();await d.connect()
            if d.connected:
                d.last=[None]*d.channels
                log.info('%s reconnected; following current timeline',d.name)
        except Exception as exc:d.error=str(exc)
    try:
        while True:
            await asyncio.sleep(2)
            if engine.preview:continue
            active={key for (key,ch),value in engine.live.items()}
            if engine.playing:
                active.update(l.get('device') for l in (engine.show or {}).get('lanes',[]) if not l.get('mute'))
            for key in active:
                d=rig.devs.get(key)
                if not d or d.connected or getattr(d,'manual_disconnect',False):continue
                if d.kind=='showbox' and not d.opts.get('sequence_enabled') and not any(k==key for k,ch in engine.live):continue
                if not d.opts.get('ip'):continue
                keepalive=getattr(d,'_keepalive_task',None)
                if keepalive and not keepalive.done():continue
                task=pending.get(key)
                if not task or task.done():pending[key]=asyncio.create_task(reconnect(d))
    finally:
        for task in pending.values():task.cancel()
        await asyncio.gather(*pending.values(),return_exceptions=True)



@web.middleware
async def cors_middleware(request, handler):
    if request.path in ("/web/house3d.html", "/web/live.html"):
        raise web.HTTPFound("/")
    if request.method == "OPTIONS":
        resp = web.Response(status=200)
    else:
        resp = await handler(request)
    if request.path in ("/", "/editor") or request.path.startswith(("/api/", "/web/")):
        resp.headers["Cache-Control"] = "no-store"
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "*"
    return resp

def main():
    for p in (SHOWS, SONGS):
        p.mkdir(parents=True, exist_ok=True)
    app = web.Application(client_max_size=200 * 1024 * 1024, middlewares=[cors_middleware])
    app.add_routes(routes)
    app.router.add_static("/web/", ROOT / "web")
    app.router.add_static("/songs/", SONGS)
    (DATA / "stage").mkdir(parents=True, exist_ok=True)
    app.router.add_static("/stagefiles/", DATA / "stage")
    app.on_startup.append(on_start)
    app.on_shutdown.append(on_stop)
    print("\n  Anton Light Studio is running.")
    print(f"  On this PC:      http://localhost:{PORT}")
    for ip in lan_ips():
        print(f"  On your iPhone:  http://{ip}:{PORT}   (same Wi-Fi)")
    print("  Press Ctrl+C to stop.\n")
    web.run_app(app, port=PORT, print=None, access_log=None)


if __name__ == "__main__":
    main()
