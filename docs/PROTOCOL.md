# Local protocols (no cloud)

Written for interoperability, so owners can keep using hardware they bought.
Everything here happens on your home network. **Status: confirmed from the app's behaviour,
not yet confirmed on every hardware model** — corrections welcome.

## Asante TapTap (1st gen) and TapTap II

### Finding the box
- Send a UDP broadcast to `255.255.255.255`, port **8985**.
  Payload: the 3 ASCII bytes `APP` followed by your computer's IPv4 address as 4 raw bytes.
- A TapTap answers from port 8985. Its reply starts with `TT`.
  Bytes 6–11 are its MAC address; bytes 46–49 (little-endian) are a device type number.
- Some routers block broadcasts. If nothing answers, type the box's IP address
  (your router's "connected devices" list shows it).

### Commands
- Plain **HTTP on port 80**, JSON bodies, path `http://<box>/app/<command>`.
  Success replies contain `"code": 1`. No login or token is needed on the local network.
- Useful read-only calls: `getBoxInfo` (name, storage, stored shows), `getPlayerInfo`
  (playlist, volume, what is playing), `liveShowInfo`, `getBoxFwVer`.
- Player control exists for play/pause/next/volume/playlist/schedule.

### Live light control
1. `POST /app/liveShowEnable` with `{"enable":1}` → the reply contains a `masterCode`.
2. Open a WebSocket to `ws://<box>/wsLiveShow` and send the `masterCode` as the first text message.
3. Send one text message per change: channel number (1–6) followed by a 2-digit level,
   e.g. `"680"` = channel 6 on, `"600"` = channel 6 off.
   (The exact brightness scale is still being confirmed — the app has a setting to switch format.)

Fallback ("party mode"): `POST /app/setChannel?<channel><digit 0-9>` with an empty body.

### Show format
6 channels, one value per **25 ms** step (40 per second), brightness **0–10**.

### What used the cloud (gone since Feb 28 2026)
Login, finding the box's address, and **uploading new shows/songs** (the box downloaded them
from Asante's server). Shows already stored on the box are still on the box.

## ShowBox (WiiMu / LinkPlay based)
- Status: `GET http://<box>/httpapi.asp?command=getStatus` (JSON with `firmware` and `uart_pass_port`).
- Lights: open a TCP connection to `uart_pass_port` (newer firmware) and send framed text commands:
  a 20-byte header (`18 96 18 20`, payload length as 4 bytes little-endian, then 12 zero bytes) followed by
  e.g. `MCU+PAS+SET+RELAY+03+ON&`. Older firmware (≤ 3.0) takes plain `FFAA RELAY 03 ON BB` on port 959.
- 6 outlets, on/off only.

## TapTap 3
Uses a different app. Not documented yet — help welcome.
