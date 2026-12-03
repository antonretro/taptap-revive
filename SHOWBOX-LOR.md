# LOR sequences on ShowBox

This local build adds an explicit Light-O-Rama LMS importer and ShowBox output
to the existing TapTap Revive player. No changes have been published to GitHub.

The PC streams plug commands while the browser plays music. The APK exposes
no custom sequence upload API; standalone playback from the box is unproven.
Hardware has not been available for verification. Manual relay commands may
interact with a running built-in Function; this still needs a real-box test.

## Existing converted TapTap sequence

From this folder, run (substitute actual file paths):

```powershell
python tools/lor_showbox.py "C:\path\converted-show.json" --song "C:\path\song.mp3"
```

All lanes are assigned to `showbox1`, retaining plug numbers. Levels become
on/off. Inputs must use the Studio 25 ms timeline. The source is unchanged.

## Original LOR LMS sequence

```powershell
python tools/lor_showbox.py "C:\path\sequence.lms" --list-channels
```

Create `mapping.json` with exact LOR channel names as keys and outlet numbers
as values. Example (replace these names with ones from your sequence):

```json
{"Roof red": 1, "Roof green": 1, "Tree left": 2, "Tree right": 3}
```

```powershell
python tools/lor_showbox.py "C:\path\sequence.lms" --map mapping.json --song "C:\path\song.mp3"
```

Mapped channels sharing a plug combine with logical OR. Unmapped channels are
omitted. Fades use a threshold (`--threshold 50` means 50 percent); shimmer and
twinkle become steady on/off envelopes. This does not reproduce dimming or
individual random flicker. Modern `.loredit` files are not supported.
Use `--outlets 3` for a three-plug box. The app's outlet-count branch assigns
six plugs to legacy firmware and three to the newer firmware branch; the
earlier protocol notes had this reversed.

## Connect and play

1. Install dependencies: `python -m pip install -r requirements.txt`.
2. Start: `python server.py`, then open http://localhost:8765.
3. Before starting the server, enter the box's LAN IP into the existing
   `showbox1` entry in `data/devices.json`. This preserves the ID used by the
   imported show. If adding a separate device through the UI instead, pass
   its generated ID to the importer with `--device ID` and reimport.
4. Press Connect; select the imported show and Play. Pause/Stop black out plugs.

New firmware uses framed TCP commands to the advertised `uart_pass_port`;
old firmware uses raw ASCII on port 959 and six outlets. A successful TCP
write alone does not prove a physical plug switched.

The driver defaults to at least 250 ms between changes on an individual plug.
This is an unvalidated filtering setting, not a manufacturer switching rating.
It can delay or omit short cues. `opts.min_switch_ms` in `data/devices.json`
controls it; zero disables filtering for a confirmed suitable output stage.
Stop bypasses this cue filter. Validate output type and timing on the real box
before attempting fast LOR effects.

## Verification

Run `python -m unittest discover -s tests -v` for synthetic LMS conversion and
local fake-device TCP framing/filtering checks. These do not test real hardware.

The prepared player has been checked through its HTTP endpoints and browser:
the song loads, the editor reports Ready, and all six lanes target ShowBox.
The included personal Wizards In Winter conversion is for local use; exclude
the `data` folder if sharing this source or publishing it to GitHub.
