# Light Studio

Double-click the Light Studio desktop shortcut. Keep the program folder intact.

- Computer: http://localhost:8765/
- Phone or another computer: open Use on my phone for this PC's current home-network address. This PC must stay on.
- **Practice: on screen only** plays the music in the browser that starts it and shows the lights on screen. Nothing is sent to your boxes.
- **Real lights + this computer's speaker** plays the music in that browser and sends the lights to your boxes in time with it. Use this if you have a TapTap and no ShowBox. Keep that browser tab open while the show plays.
- **Real lights + ShowBox speaker** uses ShowBox audio and the shared light timeline. Connections prepare before each track. The playlist gap includes preparation time; slower preparation can extend the gap.

## Everyday controls

Check system verifies playlist music and assignments and, in Live mode, contacts the speaker. Pixel-preview warnings mean those lanes still need assignment to Kulp outputs.

Name and test channels saves outlet labels. Choose Live mode and connect the device before toggling an outlet. Tests override its sequence. Use sequence releases an individual override; Stop all tests stops playback and clears overrides.

Adjust timing saves a separate advance for each device without reconnecting it. Increase advance for lights that appear late. This is visual calibration, not physical light sensing.

Pause/Resume controls the current audio source. Computer preview must be controlled on the browser playing its audio. Live Pause depends on the ShowBox accepting its UPnP command. Next song advances the active playlist. Stop all remains available on the player.

## Editing and recovery

Edit selected show opens the timeline in a separate window. Allow local pop-ups if your browser blocks it. Undo/redo and fades are available in the editor; relay channels remain on/off only. Unsaved drafts are retained in that browser and offered for recovery when reopening the show. Save to PC writes the server's show file; Export downloads a separate JSON copy (music is separate).

Saved versions can restore earlier saves. Close the editor before restoring, so its autosave cannot overwrite the restored version. Organize shows archives only identical duplicates; different sequences remain separate. Playlist entries for archived duplicates are updated.

Diagnostics displays connection errors and recent events and can download a report. Reports contain local network addresses.

## Reliability and limits

Each device sends independently, with at most one active send per device. On supported reconnection paths, playback follows the current timeline rather than queued old cues. A lost speaker clock stops outputs rather than inventing audio progress. Indicators describe commands sent, not measured outlet power. Physical timing and device-specific pause behavior still require live verification.

ShowBox relays remain manual-only by default. Kulp output still requires FPP bridge configuration and hardware testing; pixel preview lanes are not automatically physical pixel outputs. This app is currently PC-hosted, not an installed Kulp/FPP master bridge.
