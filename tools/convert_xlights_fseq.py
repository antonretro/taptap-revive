import struct
import json
import numpy as np

fseq_path = r'C:\Users\Anthony\Documents\01_Video_and_Media_Production\Show\Skating - Vince Guaraldi (auto-finished).fseq'
output_show_path = r'C:\Users\Anthony\Documents\Codex\2026-11-05\with\outputs\taptap-revive-showbox\data\shows\Skating (ShowBox and TapTap and Pixels).json'

with open(fseq_path, 'rb') as f:
    header = f.read(32)
    offset = struct.unpack('<H', header[4:6])[0]
    channel_count = struct.unpack('<I', header[10:14])[0]
    step_count = struct.unpack('<I', header[14:18])[0]
    step_ms = header[18]  # 50 ms in fseq
    
    f.seek(offset)
    raw = f.read(channel_count * step_count)
    data = np.frombuffer(raw, dtype=np.uint8).reshape((step_count, channel_count))

print(f"Loaded FSEQ: {step_count} steps @ {step_ms}ms, {channel_count} channels")

# Resample from 50ms to 25ms engine steps (double each step)
steps_25ms = step_count * 2
duration_ms = step_count * step_ms

def get_25ms_levels(ch_0idx):
    raw_col = data[:, ch_0idx]
    # Map 0..255 to 0..10
    levels_10 = (raw_col.astype(float) / 255.0 * 10.0).round().astype(int)
    # Double to 25ms
    return np.repeat(levels_10, 2).tolist()

lanes = []

# 1. Asante TapTap AC Channels 1 to 6 (Channels 1 to 6 in xLights / LOR)
# These are strictly on taptap1. SHOWBOX RELAYS ARE NEVER TOUCHED!
ac_colors = ["#02bac1", "#38d9c5", "#ffaa00", "#ff5500", "#55ff55", "#00b0ff"]
for ch in range(1, 7):
    levels = get_25ms_levels(ch - 1)
    lanes.append({
        "name": f"TapTap AC {ch}",
        "device": "taptap1",
        "channel": ch,
        "color": ac_colors[ch - 1],
        "levels": levels
    })

# 2. Pixel Models from xLights
# Helper to get average intensity across a model's channels
def get_model_levels(start_ch, num_channels):
    sub = data[:, (start_ch - 1):(start_ch - 1 + num_channels)].astype(float)
    avg_per_step = np.mean(sub, axis=1)
    levels_10 = (avg_per_step / 255.0 * 10.0).round().astype(int)
    # Clamp 0..10
    levels_10 = np.clip(levels_10, 0, 10)
    return np.repeat(levels_10, 2).tolist()

pixel_targets = [
    ("Arches", 512, 150, "#00e5ff"),
    ("Arches-2", 662, 150, "#00b0ff"),
    ("Arches-3", 812, 150, "#2979ff"),
    ("MegaTree1", 1901, 150, "#ff1744"),
    ("MegaTree2", 2051, 150, "#ff5252"),
    ("MegaTree3", 2201, 150, "#ff9100"),
    ("MegaTree4", 2351, 150, "#ffd600"),
    ("MegaTree5", 2501, 150, "#00e676"),
    ("MegaTree6", 2651, 150, "#1de9b6"),
    ("Star", 2805, 3, "#ffff00"),
]

for idx, (m_name, s_ch, n_ch, col) in enumerate(pixel_targets):
    lanes.append({
        "name": m_name,
        "device": "pixel_visualizer",
        "channel": idx + 1,
        "color": col,
        "levels": get_model_levels(s_ch, n_ch)
    })

show_data = {
    "version": 1,
    "name": "Skating (ShowBox and TapTap and Pixels)",
    "song": "997fbc74-5f0a-4b85-8f94-20c3091be797.mp3",
    "stepMs": 25,
    "durationMs": duration_ms,
    "lanes": lanes,
    "composer": "Imported directly from xLights Skating - Vince Guaraldi (auto-finished).fseq"
}

with open(output_show_path, 'w', encoding='utf-8') as f:
    json.dump(show_data, f)

print(f"Successfully exported {len(lanes)} lanes directly from xLights FSEQ into {output_show_path}!")
