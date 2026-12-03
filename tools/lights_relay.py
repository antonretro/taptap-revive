"""Public relay for the light show (runs on the web server behind your-website/lights).
(Anthony 2026-12-02: visitors on their own phone data, not on the home Wi-Fi, must be able to play.)

    visitors' phones  --wss-->  this relay  <--wss--  the Kulp (connects OUT, so the home router
                                                       stays closed and the Kulp's address can change)

Visitors can only: play a game on the tree (one player at a time, others wait their turn), see what's
playing, and vote for the next song (one vote per phone per song slot). Nothing else reaches the Kulp.

Only people AT the show can play or vote (Anthony 2026-12-02: someone in another town who finds the link
shouldn't be able to run his lights). Once the owner has set the show's spot (home.json, set from
/lights/?sethome=<key>), a phone has to share its location once; if it's near, it gets a pass for 3 hours.
Anyone can still see what's playing.

    python3 lights_relay.py            (port 8791; the web server forwards /lights/ to it)
Needs: python3 + aiohttp.  The Kulp's key is in relay_key.txt next to this file (made on first run).
"""
import asyncio, json, math, secrets, time
from pathlib import Path

from aiohttp import web, WSMsgType

HERE = Path(__file__).resolve().parent
PORT = 8791
FRAME_LEN = 1500 + 6 + 144                # the arcade's frame: tree 10x50 RGB, star 6, arches 3x16 RGB
KEY_FILE = HERE / "relay_key.txt"
if not KEY_FILE.exists():
    KEY_FILE.write_text(secrets.token_urlsafe(24))
KEY = KEY_FILE.read_text().strip()

HOME_FILE = HERE / "home.json"            # {"lat": .., "lon": .., "radius_m": 300} - where the show is
PASS_HOURS = 3
PASSES = {}                                # pass -> expiry time
# Nobody may use the location check to hunt for the house (send made-up spots until one says "yes"):
# each phone/IP gets a few checks an hour, and if lots of checks fail all over, checks pause for everyone.
CHECKS_PER_IP_HOUR = 4
FAILS_ALL_HOUR = 30
CHECKS = {}                                # ip -> [times]
FAILS = []                                 # times of "too far" answers


def home():
    try:
        return json.loads(HOME_FILE.read_text())
    except Exception:
        return None


def metres(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def has_pass(token):
    if home() is None:                     # no spot set yet: everyone may play
        return True
    exp = PASSES.get(token or "")
    return exp is not None and exp > time.time()


S = {"kulp": None, "status": {}, "kulp_seen": 0.0,
     "player": None, "player_last": 0.0, "queue": [],          # websockets of visitors
     "votes": {}, "voted": {}, "slot": None}
PLAYER_IDLE = 6.0                          # a player who stops sending for this long gives up the tree
MAX_FPS = 30


def ip_of(req):
    return req.headers.get("X-Real-IP") or req.headers.get("X-Forwarded-For", "").split(",")[0].strip() or req.remote


async def tell(ws, obj):
    try:
        await ws.send_str(json.dumps(obj))
    except Exception:
        pass


async def update_queue():
    """the first in line gets the tree; everyone else hears their place"""
    now = time.time()
    if S["player"] is not None and (S["player"].closed or now - S["player_last"] > PLAYER_IDLE):
        await tell(S["player"], {"type": "turn", "yours": False, "timeout": True})
        S["player"] = None
    S["queue"] = [w for w in S["queue"] if not w.closed]
    if S["player"] is None and S["queue"]:
        S["player"] = S["queue"].pop(0)
        S["player_last"] = now
        await tell(S["player"], {"type": "turn", "yours": True})
    for i, w in enumerate(S["queue"]):
        await tell(w, {"type": "turn", "yours": False, "place": i + 1})


def public_state():
    st = dict(S["status"])
    st["online"] = S["kulp"] is not None and not S["kulp"].closed and time.time() - S["kulp_seen"] < 15
    st["votes"] = S["votes"]
    st["playing_now"] = S["player"] is not None
    st["waiting"] = len(S["queue"])
    st["need_location"] = home() is not None
    return st


# ------------------------------------------------------------------ visitors
async def ws_play(req):
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=4096)
    await ws.prepare(req)
    last = 0.0
    try:
        async for msg in ws:
            if msg.type == WSMsgType.BINARY:
                now = time.time()
                if ws is not S["player"] or len(msg.data) != FRAME_LEN or now - last < 1 / MAX_FPS:
                    continue
                last = now
                S["player_last"] = now
                k = S["kulp"]
                if k is not None and not k.closed:
                    try:
                        await k.send_bytes(msg.data)
                    except Exception:
                        pass
            elif msg.type == WSMsgType.TEXT and msg.data.split(":")[0] == "want":   # pressed Play: get in line
                if not has_pass(msg.data.partition(":")[2]):
                    await tell(ws, {"type": "turn", "yours": False, "need_location": True})
                    continue
                if ws is not S["player"] and ws not in S["queue"]:
                    S["queue"].append(ws)
                await update_queue()
            elif msg.type == WSMsgType.TEXT and msg.data == "done":   # game over: the next one's turn
                if ws is S["player"]:
                    S["player"] = None
                if ws in S["queue"]:
                    S["queue"].remove(ws)
                await update_queue()
    finally:
        if S["player"] is ws:
            S["player"] = None
        if ws in S["queue"]:
            S["queue"].remove(ws)
        await update_queue()
    return ws


async def api_state(req):
    return web.json_response(public_state(), headers={"Cache-Control": "no-cache"})


async def api_vote(req):
    try:
        body = await req.json()
        song = body.get("song")
    except Exception:
        return web.json_response({"ok": False}, status=400)
    if not has_pass(body.get("pass")):
        return web.json_response({"ok": False, "need_location": True,
                                  "error": "Voting is for people at the light show - share your location to vote"})
    songs = S["status"].get("songs") or []
    if song not in songs:
        return web.json_response({"ok": False, "error": "unknown song"}, status=400)
    who = ip_of(req)
    if S["voted"].get(who):
        return web.json_response({"ok": False, "error": "You already voted for the next song", "votes": S["votes"]})
    S["voted"][who] = song
    S["votes"][song] = S["votes"].get(song, 0) + 1
    k = S["kulp"]
    if k is not None and not k.closed:
        await tell(k, {"type": "votes", "votes": S["votes"]})
    return web.json_response({"ok": True, "votes": S["votes"]})


async def api_here(req):
    """a phone says where it is: near the show -> a pass for a few hours (the location isn't kept)"""
    h = home()
    if h is None:
        return web.json_response({"ok": True, "pass": ""})
    now = time.time()
    who = ip_of(req)
    mine = [x for x in CHECKS.get(who, []) if now - x < 3600]
    FAILS[:] = [x for x in FAILS if now - x < 3600]
    if len(mine) >= CHECKS_PER_IP_HOUR or len(FAILS) >= FAILS_ALL_HOUR:
        return web.json_response({"ok": False, "error": "later"})
    CHECKS[who] = mine + [now]
    if len(CHECKS) > 5000:
        CHECKS.clear()
    try:
        b = await req.json()
        d = metres(float(b["lat"]), float(b["lon"]), h["lat"], h["lon"])
        acc = min(max(float(b.get("acc") or 0), 0.0), 100.0)
    except Exception:
        return web.json_response({"ok": False}, status=400)
    if d - acc > h.get("radius_m", 300):
        FAILS.append(now)
        return web.json_response({"ok": False, "error": "far"})
    for k in [k for k, e in PASSES.items() if e < now]:
        PASSES.pop(k, None)
    tok = secrets.token_urlsafe(16)
    PASSES[tok] = now + PASS_HOURS * 3600
    return web.json_response({"ok": True, "pass": tok, "hours": PASS_HOURS})


async def api_sethome(req):
    """the owner, standing at the show, sets its spot (needs the Kulp's key)"""
    try:
        b = await req.json()
        if not secrets.compare_digest(str(b.get("key", "")), KEY):
            raise web.HTTPForbidden()
        if b.get("off"):
            HOME_FILE.unlink(missing_ok=True)
            return web.json_response({"ok": True, "off": True})
        HOME_FILE.write_text(json.dumps({"lat": float(b["lat"]), "lon": float(b["lon"]),
                                         "radius_m": int(b.get("radius_m", 300))}))
    except web.HTTPForbidden:
        raise
    except Exception:
        return web.json_response({"ok": False}, status=400)
    return web.json_response({"ok": True})


# ------------------------------------------------------------------ the Kulp
async def ws_kulp(req):
    if not secrets.compare_digest(req.query.get("key", ""), KEY):
        raise web.HTTPForbidden()
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=65536)
    await ws.prepare(req)
    if S["kulp"] is not None and not S["kulp"].closed:
        await S["kulp"].close()
    S["kulp"], S["kulp_seen"] = ws, time.time()
    await tell(ws, {"type": "votes", "votes": S["votes"]})
    async for msg in ws:
        if msg.type == WSMsgType.TEXT:
            try:
                st = json.loads(msg.data)
            except Exception:
                continue
            S["status"], S["kulp_seen"] = st, time.time()
            slot = st.get("slot")
            if slot != S["slot"]:                        # a song started: the voting starts again
                S["slot"], S["votes"], S["voted"] = slot, {}, {}
    return ws


async def ticker(app):
    async def run():
        while True:
            await asyncio.sleep(1)
            await update_queue()
    app["tick"] = asyncio.create_task(run())


def main():
    app = web.Application()
    app.router.add_get("/lights/ws/play", ws_play)
    app.router.add_get("/lights/ws/kulp", ws_kulp)
    app.router.add_get("/lights/api/state", api_state)
    app.router.add_post("/lights/api/vote", api_vote)
    app.router.add_post("/lights/api/here", api_here)
    app.router.add_post("/lights/api/sethome", api_sethome)
    app.router.add_get("/lights", lambda r: web.HTTPFound("/lights/"))
    app.router.add_get("/lights/", lambda r: web.FileResponse(HERE / "web" / "index.html"))
    app.router.add_static("/lights/", HERE / "web")
    app.on_startup.append(ticker)
    web.run_app(app, host="127.0.0.1", port=PORT)


if __name__ == "__main__":
    main()
