"""The show running by itself on the Kulp (Anthony 2026-12-02): the Christmas patterns play, and every
few minutes a 3-2-1 countdown, then a song with the ShowBox music, then back to the patterns.
When someone plays a game (Tree Arcade) the show waits; when the game ends, the countdown + song start.
Only runs between show_on and show_off (data/kulp_setup.json "auto": {...}); outside those hours the
lights go off and no music plays.
"""
import datetime, json, socket, threading, time

import numpy as np

import kulp_setup as ks

DEFAULT = {"on": True, "every_min": 2, "show_on": "16:30", "show_off": "23:00",
           "songs": list(ks.ROTATION),
           "volume": 60, "quiet_from": "21:00", "music_until": "22:00"}


def _mins(hm):
    h, m = hm.split(":")
    return int(h) * 60 + int(m)


def _rel(a, m):
    """minutes since the show started tonight (so 00:30 comes after 23:00)"""
    return (m - _mins(a["show_on"])) % (24 * 60)


def volume_now(a, now=None):
    """the set volume until quiet_from, then 10 lower every half hour (never below 30);
    None after music_until (patterns only, no music)"""
    now = now or datetime.datetime.now()
    t = _rel(a, now.hour * 60 + now.minute)
    if t >= _rel(a, _mins(a["music_until"])):
        return None
    late = t - _rel(a, _mins(a["quiet_from"]))
    v = int(a["volume"])
    return v if late < 0 else max(30, v - 10 * (late // 30 + 1))


def settings():
    try:
        a = json.loads(ks.SETUP_FILE.read_text()).get("auto") or {}
    except Exception:
        a = {}
    return {**DEFAULT, **a}


def save(**kw):
    s = json.loads(ks.SETUP_FILE.read_text())
    s["auto"] = {**settings(), **kw}
    ks.SETUP_FILE.write_text(json.dumps(s, indent=1))


# special nights (the date the evening started): New Year's Eve and Christmas Eve run past midnight
# with a countdown show at twelve; Christmas and New Year's have their own intermission patterns
HOLIDAYS = {(12, 24): {"patterns": "christmas-day", "midnight": "xmasmid",
                       "show_off": "00:45", "music_until": "00:35", "quiet_from": "00:20"},
            (12, 25): {"patterns": "christmas-day"},
            (12, 31): {"patterns": "new-years", "midnight": "newyear",
                       "show_off": "00:45", "music_until": "00:35", "quiet_from": "00:20"},
            (1, 1): {"patterns": "new-years"}}
GOODNIGHT_S = 150                  # the good night sequence (tools/kulp_goodnight.py) ends as the lights go off
MIDNIGHT_AT = 60.0                 # seconds into a midnight show when it strikes twelve
STARTUP = 1.5                      # the ShowBox takes about this long to start playing


def show_day(now=None):
    """the evening this moment belongs to (00:30 on the 1st is still New Year's Eve)"""
    now = now or datetime.datetime.now()
    return (now - datetime.timedelta(hours=6)).date()


def effective(a, now=None):
    d = show_day(now)
    h = HOLIDAYS.get((d.month, d.day), {})
    return {**a, "patterns": "christmas-shuffle", "midnight": None, **h, "holiday": bool(h)}


def off_time(a, now=None):
    """when tonight's lights go off (a datetime)"""
    d = show_day(now)
    h, m = (int(x) for x in a["show_off"].split(":"))
    off = datetime.datetime.combine(d, datetime.time(h, m))
    return off + datetime.timedelta(days=1) if a["show_off"] < a["show_on"] else off


def in_hours(a, now=None):
    now = now or datetime.datetime.now()
    hm = now.strftime("%H:%M")
    on, off = a["show_on"], a["show_off"]
    return on <= hm < off if on < off else (hm >= on or hm < off)


class Director:
    def __init__(self, player, star, start_patterns, game_last, stop_all, play_once=None):
        self.player, self.star, self.start_patterns, self.play_once = player, star, start_patterns, play_once
        self.goodnight_done, self.goodnight_until = None, 0.0
        self.game_last, self.stop_all = game_last, stop_all
        self.state = {"phase": "starting", "next_song": None, "next_in": None, "last_song": None}
        self.idx = int(settings().get("next_idx", 0))   # carry on with the next song after a restart
        self.pick = None
        self.special = None               # a midnight show to play right now (test from the phone)
        self.midnight_done = None         # the date whose midnight show has played
        self.patterns_now = None
        self.votes = {}                   # visitors' votes for the next song (from the public relay)
        self.slot = 0                     # counts songs started (the relay restarts voting on each)
        self.next_at = time.time() + settings()["every_min"] * 60   # a restart is not a reason for a song
        self.manual_until = 0.0           # a phone button was pressed: leave the lights alone a while
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        threading.Thread(target=self._run, daemon=True).start()

    # --- phone ----------------------------------------------------------------------------------
    def manual(self, minutes=10):
        """someone picked an effect/song by hand: the auto show steps aside for a while"""
        self.manual_until = time.time() + minutes * 60

    def idx_song(self, key):
        """a song picked on the phone: countdown, then that song, then back to the patterns"""
        self.pick = key
        self.song_now()

    def special_now(self, key):
        """test a midnight show now (it starts straight away, no 3-2-1)"""
        self.manual_until = 0
        self.special = key

    def song_now(self):
        self.manual_until = 0
        self.next_at = time.time()

    def public(self):
        """what visitors may see (the relay shows it on your-website/lights)"""
        st = self.status()
        return {"phase": st["phase"], "song": self.player().state.get("song"), "next_in": st["next_in"],
                "songs": settings()["songs"], "slot": self.slot, "votes_here": self.votes}

    def status(self):
        a = effective(settings())
        st = dict(self.state, on=a["on"], hours=f'{a["show_on"]}-{a["show_off"]}', every_min=a["every_min"])
        st["next_in"] = max(0, int(self.next_at - time.time())) if volume_now(a) is not None else None   # no songs late at night
        st["next_song"] = a["songs"][self.idx % len(a["songs"])] if a["songs"] else None
        st["volume_now"] = volume_now(a)
        st["volume"], st["quiet_from"], st["music_until"] = a["volume"], a["quiet_from"], a["music_until"]
        st["patterns"], st["midnight_show"] = a["patterns"], a["midnight"]
        st["paused_for_phone_min"] = max(0, round((self.manual_until - time.time()) / 60, 1))
        return st

    # --- the show ---------------------------------------------------------------------------------
    def _run(self):
        time.sleep(8)                                  # let FPP + the network settle after boot
        phase, was_game = None, False
        while True:
            try:
                a = effective(settings())
                now = time.time()
                clock = datetime.datetime.now()
                if a["midnight"] and a["on"] and self.midnight_done != show_day(clock):
                    twelve = datetime.datetime.combine(show_day(clock) + datetime.timedelta(days=1), datetime.time())
                    start = twelve - datetime.timedelta(seconds=MIDNIGHT_AT + STARTUP)
                    if start <= clock < twelve:          # MIDNIGHT SHOW: drop everything, it's time
                        self.midnight_done = show_day(clock)
                        self.special = a["midnight"]
                    elif start - datetime.timedelta(minutes=5) <= clock < start:
                        self.next_at = max(self.next_at, now + 600)      # no new song in the last minutes
                gn = off_time(a, clock) - datetime.timedelta(seconds=GOODNIGHT_S)
                if (a["on"] and self.play_once and in_hours(a, clock) and self.goodnight_done != show_day(clock)
                        and gn <= clock and not self.special and phase != "midnight"):
                    self.goodnight_done = show_day(clock)     # GOOD NIGHT: once, then the lights go off
                    self.stop_all(keep_auto=True)
                    self.play_once("goodnight")
                    self.goodnight_until = now + GOODNIGHT_S
                    phase = "goodnight"
                    self.state["phase"] = phase
                elif a["on"] and gn - datetime.timedelta(minutes=5) <= clock < gn:
                    self.next_at = max(self.next_at, now + 600)    # no song that would run into it
                if phase == "goodnight" and now < self.goodnight_until:
                    time.sleep(1)
                    continue
                if self.special:
                    key, self.special = self.special, None
                    self.stop_all(keep_auto=True)
                    try:
                        import show_player
                        show_player.set_volume(max(int(a["volume"]), 60))
                    except Exception:
                        pass
                    phase = "midnight"
                    self.slot += 1
                    self.state.update(phase=phase, last_song=key)
                    self.player().play(key, then=self._after_song)
                    time.sleep(3)
                    continue
                game = now - self.game_last() < 4
                song_on = bool(self.player().state.get("song"))
                if not a["on"] or now < self.manual_until:
                    phase = "manual" if a["on"] else "off (auto show turned off)"
                elif phase == "midnight" and song_on:
                    pass
                elif not in_hours(a) and not self.pick:
                    if phase != "night":
                        self.stop_all()
                    phase = "night"
                elif game:
                    phase, was_game = "game", True
                elif was_game:                         # the game just ended: "the song is starting now"
                    was_game = False
                    self.next_at = now
                elif song_on:
                    phase = "song"
                elif now >= self.next_at and not self.pick and volume_now(a) is None:
                    self.next_at = now + 60                    # late: patterns only, no music
                    if phase != "patterns" or self.patterns_now != a["patterns"]:
                        self._patterns(a)
                        phase = "patterns"
                elif now >= self.next_at and (a["songs"] or self.pick):
                    if self.pick:
                        key, self.pick = self.pick, None
                    elif any(self.votes.get(k) for k in a["songs"]):      # the visitors' favourite
                        key = max(a["songs"], key=lambda k: self.votes.get(k, 0))
                        self.votes = {}
                    else:
                        key = a["songs"][self.idx % len(a["songs"])]
                        self.idx += 1
                        save(next_idx=self.idx % len(a["songs"]))
                    phase = "countdown"
                    self.state.update(phase=phase)
                    self.countdown()
                    self.state["last_song"] = key
                    self.slot += 1
                    try:
                        import show_player
                        show_player.set_volume(volume_now(a) or max(30, int(a["volume"]) - 20))
                    except Exception:
                        pass
                    phase = "song"
                    self.player().play(key, then=self._after_song)
                    time.sleep(3)
                elif phase != "patterns" or self.patterns_now != a["patterns"]:
                    self._patterns(a)
                    phase = "patterns"
                self.state["phase"] = phase
            except Exception as e:
                self.state["error"] = str(e)
            time.sleep(1)

    def _patterns(self, a):
        self.start_patterns(a["patterns"])
        self.patterns_now = a["patterns"]

    def _after_song(self):
        self.next_at = time.time() + settings()["every_min"] * 60
        self._patterns(effective(settings()))
        self.state["phase"] = "patterns"

    def countdown(self):
        """3 - 2 - 1: each beat lights one arch and a third of the tree (warm white, soft), the house
        lights step up with it, then a moment of dark before the music starts"""
        self.stop_all(keep_auto=True)
        setup = ks.check(ks.load())
        host = ks.kulp().split("//")[1]
        warm = np.array([150, 110, 60], np.uint8)
        star = self.star()
        seq = 0
        t0 = time.time()
        total = 3 * 1.0 + 0.8
        while (t := time.time() - t0) < total:
            f = np.zeros((1, 901, 3), np.uint8)
            beat = min(3, int(t) + 1) if t < 3 else 4
            for k in range(min(beat, 3)):
                f[0, k * 100:(k + 1) * 100] = (60, 0, 0) if k != 1 else (0, 60, 0)   # red, green, red
                for s in range(12):                                                  # tree, from the bottom
                    base = 300 + s * 50
                    f[0, base + k * 16: base + (k + 1) * 16 + (2 if k == 2 else 0)] = warm // 2
            if beat <= 3:
                fade = max(0.25, 1 - (t % 1.0) * 0.6)                               # each beat pulses
                f = (f * fade).astype(np.uint8)
                if beat == 3:
                    f[0, 900] = warm
            else:
                f[:] = 0
            out = ks.layout(lambda p: ks.prop_slice(f, p), setup)[0].tobytes()
            for off in range(0, len(out), 1440):
                seq = seq % 15 + 1
                ch = out[off:off + 1440]
                fl = 0x40 | (0x01 if off + 1440 >= len(out) else 0)
                self.sock.sendto(bytes([fl, seq, 1, 1]) + off.to_bytes(4, "big") + len(ch).to_bytes(2, "big") + ch,
                                 (host, 4048))
            lv = [0] * 6
            if beat <= 3:
                for c in range(beat * 2):
                    lv[c] = 4
                if beat == 3:
                    lv[2] = 10
            star.set_all(lv)
            time.sleep(1 / 30)
