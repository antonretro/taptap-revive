"""Import LMS with an explicit channel map, or retarget a Studio JSON show."""
import argparse
import json
import math
import re
import shutil
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEP = 25


def convert_lms(path, mapping, outlets, threshold):
    root = ET.parse(path).getroot()
    channels = root.findall('./channels/channel')
    names = [c.get('name', '') for c in channels]
    unknown = set(mapping) - set(names)
    if unknown:
        raise ValueError('Unknown LOR channels: ' + ', '.join(sorted(unknown)))
    if not mapping:
        raise ValueError('Channel map is empty')
    for outlet in mapping.values():
        if type(outlet) is not int or not 1 <= outlet <= outlets:
            raise ValueError('Map outlets must be integers from 1 to ' + str(outlets))
    duration = max([int(c.get('centiseconds', 0)) * 10 for c in channels] +
                   [int(e.get('endCentisecond', 0)) * 10 for c in channels for e in c.findall('effect')] + [0])
    if duration <= 0:
        raise ValueError('Sequence contains no duration')
    levels = [[0] * math.ceil(duration / STEP) for _ in range(outlets)]
    for c in channels:
        if c.get('name') not in mapping:
            continue
        lane = levels[mapping[c.get('name')] - 1]
        for e in c.findall('effect'):
            kind = e.get('type', 'intensity')
            if kind not in ('intensity', 'shimmer', 'twinkle'):
                raise ValueError('Unsupported effect: ' + kind)
            start = int(e.get('startCentisecond', 0)) * 10
            end = int(e.get('endCentisecond', 0)) * 10
            a = float(e.get('intensity', e.get('startIntensity', 100)))
            b = float(e.get('intensity', e.get('endIntensity', a)))
            # Shimmer/twinkle become a steady envelope, not rapid relay flicker.
            for i in range(max(0, math.ceil(start / STEP)), min(len(lane), math.ceil(end / STEP))):
                pct = a + (b-a) * (i*STEP-start) / max(1, end-start)
                if pct > 0 and pct >= threshold:
                    lane[i] = 10
    return {'version': 1, 'name': path.stem, 'stepMs': STEP,
            'durationMs': len(levels[0])*STEP,
            'lanes': [{'name': f'Plug {i+1}', 'channel': i+1, 'levels': lv,
                       'color': '#02bac1'} for i, lv in enumerate(levels)]}


def retarget(show, device, outlets, threshold):
    if show.get('stepMs', STEP) != STEP:
        raise ValueError('This player requires 25 ms Studio shows')
    for lane in show.get('lanes', []):
        ch = lane.get('channel', 1)
        if type(ch) is not int or not 1 <= ch <= outlets:
            raise ValueError(f'Channel {ch} does not fit {outlets} outlets')
        lane['device'] = device
        lane['levels'] = [10 if float(v) > 0 and float(v)*10 >= threshold else 0
                          for v in lane['levels']]
    return show


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('sequence', type=Path)
    p.add_argument('--map', type=Path, help='JSON object mapping exact LMS channel names to plug numbers')
    p.add_argument('--list-channels', action='store_true')
    p.add_argument('--song', type=Path, help='Music file to copy into the player')
    p.add_argument('--device', default='showbox1')
    p.add_argument('--outlets', type=int, choices=(3, 6), default=6)
    p.add_argument('--threshold', type=float, default=1, help='On threshold in percent (0-100)')
    p.add_argument('--name')
    args = p.parse_args()
    if not 0 <= args.threshold <= 100:
        p.error('threshold must be 0-100')
    if args.sequence.suffix.lower() == '.lms':
        if args.list_channels:
            for c in ET.parse(args.sequence).getroot().findall('./channels/channel'):
                print(c.get('name', ''))
            return
        if not args.map:
            p.error('LMS requires --map; use --list-channels to see names')
        show = convert_lms(args.sequence, json.loads(args.map.read_text(encoding='utf-8-sig')),
                           args.outlets, args.threshold)
    elif args.sequence.suffix.lower() == '.json':
        show = json.loads(args.sequence.read_text(encoding='utf-8-sig'))
    else:
        p.error('Supported formats: .lms and Studio .json; .loredit is not supported')
    show = retarget(show, args.device, args.outlets, args.threshold)
    if args.name:
        show['name'] = args.name
    songs = ROOT/'data/songs'
    songs.mkdir(parents=True, exist_ok=True)
    if args.song:
        song_id = str(uuid.uuid4()) + args.song.suffix.lower()
        shutil.copyfile(args.song, songs/song_id)
        show['song'] = song_id
        titles_path = songs/'titles.json'
        titles = json.loads(titles_path.read_text(encoding='utf-8')) if titles_path.exists() else {}
        titles[song_id] = show['name']
        titles_path.write_text(json.dumps(titles), encoding='utf-8')
    elif show.get('song') and not (songs/show['song']).is_file():
        p.error('Music is missing in this player; provide --song')
    stem = re.sub(r"[^\w\- ()'&,!]", '_', show['name']).strip() or 'ShowBox sequence'
    target = ROOT/'data/shows'/(stem+'.json')
    if target.exists():
        target = target.with_stem(stem+' '+str(uuid.uuid4())[:8])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(show), encoding='utf-8')
    print(f'Imported {show["name"]}: {target}')


if __name__ == '__main__':
    main()
