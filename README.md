# TapTap Revive 🎄

**Keep your Asante TapTap light show box working, now that the Asante app and cloud are gone.**

## 🛑 Don't throw your TapTap away. It still works.

**Asante's app and cloud are gone, but the box isn't broken.** We tested one on November 4, 2026: it still
joined home Wi-Fi, and a computer on the same Wi-Fi turned the lights on and off **with no app, no account
and no internet**.

**If you have a TapTap in a closet or a donation pile, keep it.** Here's what still works:

- ✅ The box joins your Wi-Fi and listens for commands
- ✅ Live light control, outlet by outlet, from a computer or phone on your Wi-Fi
- ✅ Light shows synced to music, with the music playing from **any speaker you like**
  (Bluetooth, a plug-in speaker, or an FM transmitter for a drive-by show)
- ❌ Saving new songs onto the box itself, so it plays with no computer running (we're working on it)
- ✅ Or let a small light controller run the whole night for you, with no computer on (see **Show brain** below)

> 🧪 **Status: first test version.** It runs a real show every night on our own display (TapTap + ShowBox +
> pixels on a Kulp controller). It hasn't been tested on many other setups yet, so expect rough edges and
> please [tell us](../../issues) what happens on yours.
> Click **Watch → Custom → Releases** (top right) to hear about new versions.

## 🎄 Just have a TapTap? Start here

You need three things: your **TapTap** plugged in, a **Windows or Mac computer** on the same Wi-Fi, and
**your own music** (MP3 files). Nothing to buy, no account.

1. Install **Python 3.10 or newer** from [python.org](https://www.python.org/downloads/) (on Windows, tick
   *Add Python to PATH*).
2. Download the [latest test release](../../releases) (**Source code (zip)**) and unzip it.
3. Double-click **Start Light Studio.bat** (Windows) or **Start Light Studio (Mac).command** (Mac).
4. Click **Open editor window**, then **🔌 Devices** → **Find TapTap**. It finds your box on the Wi-Fi.
5. Make a show from one of your songs: tap along on **A S D F G H**, or let it compose from the music.
6. Back on the player, choose **Real lights + this computer's speaker** and press **Play show now**.

**Where does the music come from?** From the computer, so plug in or pair any speaker you like: the computer's
own speakers, a Bluetooth speaker, or an FM transmitter so people can listen in their car. (The TapTap has a
speaker inside, but nobody has found a way to use it yet.)

**Does the computer have to stay on?** Yes, while the show plays. The box used to get its shows from Asante's
cloud, and saving new shows onto it isn't possible yet. An old laptop works well. Want it to run every night
by itself? See **Show brain** below.

**Is it safe?** It only talks to your box over your own Wi-Fi. Nothing is sent to the internet, and it never
changes the box's software.

## What happened

On **February 28, 2026** Asante shut down all of its cloud services. The TapTap app can no longer log in,
and the *Light Show Creator* stopped working.

**The boxes themselves are fine.** They still join your home Wi-Fi and listen for commands. Asante's cloud
was only used for logging in and for delivering new shows to the box. Live light control and playback
work over your home network, with no internet involved.

**TapTap Revive** is a free, open-source replacement app that talks to your TapTap directly over your home
Wi-Fi, with **no account, no login and no cloud**.

## ✅ Confirmed on a real TapTap (November 4, 2026)

We tested a 1st-gen TapTap on a home network, months after the cloud shutdown:

- The box **still joins home Wi-Fi** on its own after power-up.
- **Live light control works with no cloud.** We turned outlets on and off from a computer on the same
  Wi-Fi, and the lights followed every command.
- **Full brightness is level `80`.** The box ignored `90`, so anything that sends `90` for "full on" will
  look broken.
- The box has its own built-in control page (it calls it *Jamboree Amigo!*). Its pads only react to
  **finger taps on a touch screen**, not mouse clicks, so on a computer it can look like it does nothing.
- The box makes **no clicking sound** when it switches. That's normal: it dims lights electronically.
  Plug in a light to test it, and don't listen for a click.

**Not working yet:** putting **new songs and shows onto the box** so it plays with no computer running.
The box used to download those from Asante's cloud. Until that's solved, a computer or spare phone on
your Wi-Fi runs the show live, and the music plays from **any speaker you like**.

## Quick start: Light Studio (TapTap, ShowBox, WLED)

1. Install **Python 3.10 or newer** from [python.org](https://www.python.org/downloads/) (on Windows, tick *Add Python to PATH*).
2. Download this project (green **Code** button → **Download ZIP**) and unzip it.
3. Double-click **Start Light Studio.bat** (Windows) or **Start Light Studio (Mac).command** (Mac).
   The first start installs what it needs, then opens `http://localhost:8765/` in your browser.
4. Click **Open editor window**, then **🔌 Devices** → **Find TapTap**: it looks for your box on the Wi-Fi.
5. Load a song (your own MP3) and make a show: tap along on **A S D F G H**, or let it compose from the music.

On your phone: open the address shown under **Use on my phone** (same Wi-Fi). Full guide: [LIGHT_STUDIO_GUIDE.md](LIGHT_STUDIO_GUIDE.md).

## 🧠 Show brain (optional, for pixel displays)

If you also have **pixels** (smart RGB lights) on an **FPP controller** (a Kulp K-series board, a Falcon, or a
Raspberry Pi / BeagleBone running [FPP](https://github.com/FalconChristmas/fpp)), the show brain runs your whole night
**on the controller itself**, so it keeps going with your computer off:

- 🎵 **Songs on a timer**, every 1, 2, 3 or 5 minutes, with a **3-2-1 countdown** on the lights first.
  The music plays on a Wi-Fi speaker (ShowBox/LinkPlay over UPnP) and **the lights wait until the speaker is really
  playing**, then follow its clock, so they stay in sync.
- 🎄 **Intermissions that never repeat the same way twice**: 56 patterns (snow, candy canes, swirls, bouncing
  water blobs with physics, bubbles, a shooting star that lights the topper, a wreath, a nativity scene, a cross with
  angels, flying reindeer, a cat, a black cat in front of the moon, houses slowly buried in snow, pixel-art pictures
  like a snowman and Santa, and smiley emojis), shuffled at random with smooth blends, never the same kind twice in a
  row. About half the time a pattern comes out in **different colours** (icy, gold, pink, purple...); pictures keep theirs.
- 🔉 **Gets quieter as it gets late**, music stops at a set time, then a **good night** sequence puts the lights to
  sleep one by one before they turn off.
- 🎆 **Holiday specials**: a countdown to midnight with fireworks on **New Year's Eve**, and a Christmas Eve midnight show
  (music made from public-domain tunes, included).
- 🎮 **Games on the tree**: visitors scan a QR code on your lawn sign, play a game on their phone, and it shows up on
  the tree. When they lose, the countdown and a song start. One player at a time, with a line.
  **Only people at the show can play or vote**: the phone shares its location once (it isn't kept), so someone
  in another town who finds the link can't run your lights. Your home's spot stays on your server, is never shown,
  and checks are rate-limited so nobody can hunt for it by guessing.
- 🗳 **Vote for the next song** from the same page.
- 📱 **Control it from your phone**: song now, volume, show hours, timing, holiday tests.
- 💡 **TapTap house lights and the star follow the show**, too.
- 🌲 **Any number of tree strands**: everything stretches or fits to your setup (tested for 10 and 12 strands).

**Setup:**

1. Copy `data/kulp_setup.example.json` to `data/kulp_setup.json` and list what's plugged into each port.
2. Optional: your songs in `data/kulp_songs.json` (see the example) and a show name in `data/show.json`.
3. Run `python tools/fpp_deploy.py --install`. It finds the controller on your Wi-Fi (or add `--host 192.168.x.x`),
   builds the patterns and installs the show brain as a service that starts on boot.
4. Controls: `http://<controller address>:8790/lights.html`. Later changes: `python tools/fpp_deploy.py`
   (it waits for a playing song to finish first).

**Letting visitors play from their own phones (not on your Wi-Fi):** run `tools/lights_relay.py` on any small web
server (it needs `aiohttp`), put its address and a long random key in `data/relay.json` (see the example), and build
the visitors' page with `python tools/build_visitor.py`. Your controller connects *out* to the relay, so nothing on
your home network is opened to the internet.

> 🎵 **No music is included.** Songs are copyrighted, so bring your own MP3s. The only audio here is what the
> scripts make themselves from public-domain tunes (Auld Lang Syne, Jingle Bells).

## Supported devices

| Device | Status |
|---|---|
| Asante TapTap (1st gen) | 🟢 **Live light control works on real hardware** (our own show uses it). Storing new shows on the box: not yet |
| Asante TapTap II | 🟡 Has **Wi-Fi like the 1st gen** (which we control) **plus Bluetooth**. Wi-Fi control should work the same way: **testers wanted**. Bluetooth control: not yet |
| Asante TapTap 3 | 🔴 **Wi-Fi + Bluetooth**, but its Wi-Fi commands are different from the older boxes: **being worked on**. TapTap 3 owners: [issue #1](../../issues/1) |
| ShowBox (WiiMu/LinkPlay, 6 outlets + speaker) | 🟢 Music and outlets, used in our show |
| FPP controllers (Kulp, Falcon, Pi/BeagleBone) | 🟢 Pixels + the show brain, tested on a Kulp K16 |
| WLED RGB controllers | 🟡 Supported (DDP), testers wanted |

## Made with AI

This project was built by one person working with an AI coding assistant ([Claude](https://claude.com/claude-code)):
working out the TapTap's network commands, the show editor, the pixel patterns, the games and the show brain.
Every part was tested on a real display in a real front yard.

## What's inside (from the public FCC filing)

The TapTap's FCC ID is **TFJ-TAPTAP** (Uniform Industrial Corp., "RF Music Player", approved December 2016).
The filing is public, including photos of the inside: **[fccid.io/TFJ-TAPTAP](https://fccid.io/TFJ-TAPTAP)**.

What the photos show:

- **A built-in speaker.** The box can play songs on its own; that's how stored shows played music.
- **How it's built:** a white top shell, with a bottom plate that holds the circuit board, the speaker and the
  Wi-Fi antenna. The seal is around that bottom plate. There are no outside screws.
- **The board:** a main processor next to EtronTech memory, a small 8-pin chip that is very likely the
  firmware storage, and several rows of pin headers.
- **Not public:** the schematics and block diagram are kept confidential in the filing.

From the network side, the box runs **embedded Linux** (it uses `udhcpc` 1.12.1 for Wi-Fi addresses and a
`lighttpd` 1.4.32 web server).

⚠️ **Please don't open your box or flash firmware based on this.** It switches mains power (120 V), the case
is sealed, and nobody has a safe way back yet if a firmware change goes wrong.

## The plan

**Classic mode (default):** looks and works like the TapTap app you know, so there's nothing new to learn.
- My Projects, Light Show Creator, the 6-channel editor, Player, Live Show, Party Mode and Schedule
- **Opens and plays your existing TapTap shows**, in the original show format
- Works on PC and Mac, and on your iPhone or Android phone over home Wi-Fi

**Studio mode (optional switch):** extra features for people who want more.
- Tap along on the keyboard (A S D F G H) and have it **cleaned up onto the beat**
- **Compose from the music**: listens to the song's notes and builds a show
- Song sections (build one chorus, copy it to all of them), a stage view on a photo of your house, playlists
- Mix several boxes in one show: TapTap + ShowBox + WLED RGB strips

## Help wanted

**Own a TapTap, TapTap II or TapTap 3?** Open an [issue](../../issues) and say which model you have.
You'll be first to try it, and testing takes about 5 minutes.

## Legal

Independent, open-source project. **Not affiliated with or endorsed by Asante.** "Asante" and "TapTap"
are trademarks of their owners and are used only to say which devices this works with.
No Asante code, images or files are included. MIT licensed, see [LICENSE](LICENSE).

---

*Search keywords: Asante TapTap app not working, my TapTap stopped working, TapTap won't connect,
TapTap app replacement, TapTap Light Show Creator not working, TapTap login error, Asante app shut down,
Asante cloud shut down, Asante TapTap II, Asante TapTap 3, TapTap light show box, ShowBox light show,
Christmas light show box, light show to music controller, FPP auto show, Kulp light show, Falcon Player
intermission patterns, interactive Christmas lights, Christmas light games, vote for the next song.*
