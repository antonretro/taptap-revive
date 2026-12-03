"""The Kulp's line out to the public relay (your-website/lights): it connects OUT (the home router
stays closed), sends what's playing every 2 s, and gets back visitors' game lights and song votes.
Settings: data/relay.json {"url": "wss://your-website/lights/ws/kulp", "key": "..."} - no file, no relay.
"""
import asyncio, json, threading, time

import kulp_setup as ks


def config():
    try:
        return json.loads((ks.ROOT / "data" / "relay.json").read_text())
    except Exception:
        return None


class RelayClient:
    def __init__(self, status, on_frame, on_votes):
        self.status, self.on_frame, self.on_votes = status, on_frame, on_votes
        self.connected, self.error = False, ""
        threading.Thread(target=lambda: asyncio.run(self._main()), daemon=True).start()

    async def _main(self):
        import aiohttp
        while True:
            cfg = config()
            if not cfg:
                self.error = "no data/relay.json"
                await asyncio.sleep(30)
                continue
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.ws_connect(f'{cfg["url"]}?key={cfg["key"]}', heartbeat=20, timeout=10) as ws:
                        self.connected, self.error = True, ""

                        async def sender():
                            while True:
                                try:
                                    await ws.send_str(json.dumps(self.status()))
                                except Exception:
                                    return
                                await asyncio.sleep(2)
                        task = asyncio.create_task(sender())
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.BINARY:
                                try:
                                    self.on_frame(msg.data)
                                except Exception:
                                    pass
                            elif msg.type == aiohttp.WSMsgType.TEXT:
                                m = json.loads(msg.data)
                                if m.get("type") == "votes":
                                    self.on_votes(m.get("votes") or {})
                        task.cancel()
            except Exception as e:
                self.error = str(e)[:200]
            self.connected = False
            await asyncio.sleep(5)
