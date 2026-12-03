"""ShowBox UPnP Audio Player & Studio Engine Synchronizer.
Controls ShowBox speaker playback and keeps Anton Light Studio in sync.
"""
import asyncio
import json
import logging
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse
from xml.sax.saxutils import escape

import aiohttp
from audio_clock import AudioClock

SERVICE = 'urn:schemas-upnp-org:service:AVTransport:1'
log = logging.getLogger("als.showbox")


def parse_seconds(value):
    if not value or value == 'NOT_IMPLEMENTED':
        return 0.0
    try:
        parts = value.split(':')
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    except Exception:
        pass
    return 0.0


class ShowBoxPlayer:
    def __init__(self, rig, engine, shows_dir, port=8766):
        self.rig = rig
        self.engine = engine
        self.shows_dir = shows_dir
        self.port = port
        self.task = None
        self.current_show = None
        self.is_playing = False
        self.on_track_end = None
        self.state = "stopped"
        self.error = ""
        self.last_check = None
        self.correction_ms = 0
        self.clock_source = "speaker"
        self.clock_request_ms = 0
        self._play_lock = asyncio.Lock()

    @property
    def owns_clock(self):
        return self.state in ("preparing", "buffering", "playing", "paused")

    def info(self):
        return {"state": self.state, "error": self.error,
                "checked_ago_ms": None if self.last_check is None else round((time.monotonic()-self.last_check)*1000),
                "correction_ms": round(self.correction_ms), "speaker": self.get_showbox_ip(),
                "clock_source": self.clock_source, "request_ms": round(self.clock_request_ms)}


    def get_showbox_ip(self):
        sb = self.rig.devs.get("showbox1")
        if sb and sb.opts.get("ip"):
            return sb.opts["ip"]
        return "10.0.0.76"

    def get_local_lan_ip(self):
        import socket
        ips = []
        try:
            for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = i[4][0]
                if not ip.startswith("127."):
                    ips.append(ip)
        except OSError:
            pass
        # Prefer IP in the 10.0.0.x subnet if ShowBox is on 10.0.0.x
        for ip in ips:
            if ip.startswith("10.0.0."):
                return ip
        return ips[0] if ips else "127.0.0.1"

    async def soap(self, action, **values):
        try:
            return await self._soap(action, **values)
        except (aiohttp.ClientConnectionError, asyncio.TimeoutError):
            await self.discover_audio_service()
            return await self._soap(action, **values)

    async def discover_audio_service(self):
        import socket
        ip = self.get_showbox_ip()
        loop = asyncio.get_running_loop()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setblocking(False)
        try:
            local = self.get_local_lan_ip()
            sock.bind((local, 0))
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(local))
            message = (b'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\n'
                       b'MAN: "ssdp:discover"\r\nMX: 1\r\n'
                       b'ST: urn:schemas-upnp-org:service:AVTransport:1\r\n\r\n')
            await loop.sock_sendto(sock, message, ('239.255.255.250',1900))
            deadline = loop.time()+3
            location = None
            while loop.time()<deadline:
                data, source = await asyncio.wait_for(loop.sock_recvfrom(sock,12000),deadline-loop.time())
                if source[0] != ip:
                    continue
                for line in data.decode(errors='replace').replace('\r','').split('\n'):
                    if line.lower().startswith('location:'):
                        location=line.split(':',1)[1].strip()
                if location and urlparse(location).hostname == ip:
                    break
            if not location or urlparse(location).hostname != ip:
                raise RuntimeError('ShowBox audio service was not discovered')
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as session:
                async with session.get(location) as response:
                    response.raise_for_status()
                    root=ET.fromstring(await response.read())
            ns={'d':'urn:schemas-upnp-org:device-1-0'}
            for service in root.findall('.//d:service',ns):
                if service.findtext('d:serviceType',namespaces=ns)==SERVICE:
                    control=urljoin(location,service.findtext('d:controlURL',namespaces=ns))
                    if urlparse(control).hostname != ip:
                        raise RuntimeError('Unexpected speaker control address')
                    self.rig.devs['showbox1'].opts['audio_control_url']=control
                    if hasattr(self.rig,'save'):
                        self.rig.save()
                    return control
            raise RuntimeError('ShowBox did not advertise audio playback')
        finally:
            sock.close()

    async def _soap(self, action, **values):
        ip = self.get_showbox_ip()
        device = self.rig.devs.get("showbox1")
        url = device.opts.get("audio_control_url") if device else None
        url = url or f"http://{ip}:49153/upnp/control/rendertransport1"
        fields = {'InstanceID': 0, **values}
        body = ''.join(f'<{k}>{escape(str(v))}</{k}>' for k, v in fields.items())
        data = (f'<?xml version="1.0" encoding="utf-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
                f's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
                f'<s:Body><u:{action} xmlns:u="{SERVICE}">{body}</u:{action}></s:Body></s:Envelope>')
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as session:
            async with session.post(url, data=data.encode('utf-8'), headers={
                'Content-Type': 'text/xml; charset="utf-8"',
                'SOAPAction': f'"{SERVICE}#{action}"'
            }) as resp:
                raw = await resp.read()
                if resp.status != 200:
                    raise RuntimeError(f'{action} failed: HTTP {resp.status}')
                root = ET.fromstring(raw)
                return {e.tag.split('}')[-1]: e.text for e in root.iter() if not list(e)}

    async def play(self, show_name, not_before=None):
        async with self._play_lock:
            return await self._play(show_name, not_before)

    async def _play(self, show_name, not_before=None):
        await self.stop()

        show_file = self.shows_dir / f"{show_name}.json"
        if not show_file.exists():
            raise FileNotFoundError(f"Show '{show_name}' not found")

        show = json.loads(show_file.read_text(encoding="utf-8"))
        if not (self.shows_dir.parent / "songs" / show.get("song", "")).is_file():
            raise ValueError("Music file is missing")
        self.current_show = show_name
        self.state, self.error = "preparing", ""
        self.engine.preview = False
        self.engine.sync(0, False)

        # Connect ONLY light devices (TapTap). NEVER connect ShowBox relays!
        for d in self.rig.devs.values():
            if d.kind == "showbox" and not d.opts.get("sequence_enabled", False):
                continue  # STRICTLY NO RELAYS: ShowBox is 100% audio only
            if not d.connected:
                try:
                    await d.connect()
                except Exception as e:
                    log.warning(f"Failed to connect {d.id}: {e}")
            used = any(l.get("device") == d.id and not l.get("mute") for l in show.get("lanes", []))
            if used: d.manual_disconnect = False
            if used and not d.connected:
                self.state = "error"
                raise RuntimeError(f"{d.name} could not connect: {d.error}")
            if used and hasattr(d, "prepare_for_play"):
                await d.prepare_for_play()

        # Set show in engine
        self.engine.show = show

        # Build media URL
        lan_ip = self.get_local_lan_ip()
        audio_url = f"http://{lan_ip}:{self.port}/songs/{quote(show['song'])}"
        log.info(f"Streaming to ShowBox from: {audio_url}")

        # Command ShowBox to play
        try:
            await self.soap('Stop')
            await asyncio.sleep(0.25)
        except Exception:
            pass
        await self.soap('SetAVTransportURI', CurrentURI=audio_url, CurrentURIMetaData='')
        await asyncio.sleep(0.15)
        if not_before is not None:
            await asyncio.sleep(max(0, not_before-time.monotonic()))
        await self.soap('Play', Speed=1)

        self.is_playing = True
        self.state = "buffering"
        self.task = asyncio.create_task(self._sync_loop(show))
        return {"ok": True, "show": show_name, "speaker": self.get_showbox_ip()}

    async def _sync_loop(self, show):
        began = time.monotonic()
        anchor_time = began
        anchor_position = None
        advanced_at = began
        seen_playing = False
        natural_end = False
        clock = AudioClock()
        combined_status = True
        try:
            while time.monotonic()-began < show.get("durationMs", 180000)/1000+45:
                try:
                    t0 = time.monotonic()
                    if combined_status:
                        try:
                            info = await self.soap("GetInfoEx")
                        except RuntimeError:
                            combined_status = False
                            info = await self.soap("GetTransportInfo")
                    else:
                        info = await self.soap("GetTransportInfo")
                    state = info.get("CurrentTransportState")
                    if state in ('PAUSED_PLAYBACK','PAUSED'):
                        self.engine.sync(self.engine.now_ms(),False)
                        self.state='paused'
                        advanced_at=time.monotonic()
                        clock=AudioClock()
                        began += time.monotonic()-t0+.15
                        await asyncio.sleep(.15)
                        continue
                    if seen_playing and state in ("STOPPED", "NO_MEDIA_PRESENT"):
                        natural_end = True
                        break
                    if state != "PLAYING":
                        self.engine.sync(self.engine.now_ms(), False)
                        self.state = "buffering"
                        if time.monotonic()-advanced_at > 45:   # was 20 s
                            raise RuntimeError("Speaker did not begin or resume playback")
                        await asyncio.sleep(.15)
                        continue
                    raw = info.get("RelTime") if combined_status else (await self.soap("GetPositionInfo")).get("RelTime")
                    if not raw or raw == "NOT_IMPLEMENTED":
                        raise RuntimeError("Speaker did not report a usable playback clock")
                    pos = parse_seconds(raw)
                    now = time.monotonic()
                    self.last_check = now
                    self.clock_request_ms = (now-t0)*1000
                    self.clock_source = "ShowBox GetInfoEx" if combined_status else "ShowBox UPnP position"
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    # Speaker didn't answer (Wi-Fi drop). The music keeps playing from its buffer, so
                    # the lights keep running on our own clock and re-sync when it answers again
                    # (2026-11-21; this used to pause and black out the lights).
                    self.state = "buffering"
                    if time.monotonic()-advanced_at > 30:   # was 8 s; outdoor Wi-Fi drops (2026-11-21)
                        raise RuntimeError("Lost speaker timing; outputs stopped")
                    await asyncio.sleep(.15)
                    continue
                estimate = clock.observe(pos, (t0+now)/2)*1000
                advanced_at = clock.advanced_at
                seen_playing = True
                if clock.stalled(now):
                    self.state = "buffering"
                    self.engine.sync(self.engine.now_ms(), False)
                    if now-advanced_at > 30:   # was 8 s
                        raise RuntimeError("Speaker clock stopped advancing")
                else:
                    current = self.engine.now_ms()
                    self.correction_ms = estimate-current
                    if not self.engine.playing or abs(self.correction_ms) > 1000:
                        self.engine.sync(estimate, True)          # start, or far off: jump
                    elif abs(self.correction_ms) < 50:
                        # Close enough: leave the PC's own clock alone so steady chases stay
                        # perfectly even (constant small nudges made 1-2-3-4 feel uneven).
                        pass
                    else:
                        # Small error: nudge gradually instead of jumping. Jumping back a few tenths
                        # of a second replayed the previous bar ("2, 2" on Skating; 2026-11-21).
                        step = self.correction_ms * 0.15
                        step = max(step, -40.0)                    # never step back more than 40 ms
                        self.engine.sync(current + step, True)
                    self.state = "playing"
                await asyncio.sleep(.15)
            else:
                raise RuntimeError("Playback exceeded its expected duration")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.state, self.error = "error", str(exc)
            log.warning("Playback stopped: %s", exc)
            try:
                await self.soap("Stop")
            except Exception:
                pass
        finally:
            self.is_playing = False
            if self.state != "error":
                self.state = "stopped"
            self.engine.sync(0, False)
            await asyncio.gather(*(d.blackout() for d in self.rig.devs.values()), return_exceptions=True)
            if natural_end and self.on_track_end:
                asyncio.create_task(self.on_track_end())

    async def stop(self):
        sb = self.rig.devs.get("showbox1")
        ours = bool(sb and sb.opts.get("ip")) and (self.is_playing or (self.task is not None and not self.task.done())
                                                  or self.state in ("playing", "buffering", "paused", "preparing", "error"))
        self.state, self.error = "stopped", ""
        self.is_playing = False
        if self.task and not self.task.done():
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
            self.task = None

        if ours:   # only stop a ShowBox that is set up and that this player started (never someone else's music)
            try:
                await self.soap('Stop')
            except Exception:
                pass

        self.engine.sync(0, False)
        self.engine.live.clear()
        await asyncio.gather(*(d.blackout() for d in self.rig.devs.values()), return_exceptions=True)
        return {"ok": True}
