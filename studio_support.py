"""Readiness reports and recoverable show storage. No hardware writes here."""
import hashlib
import json
import time
from pathlib import Path


def write_show(folder, name, body):
    folder = Path(folder)
    if not isinstance(body, dict) or not isinstance(body.get('lanes'), list):
        raise ValueError('A show must contain a list of channels')
    if body.get('stepMs', 25) != 25:
        raise ValueError('Shows must use a 25 ms timeline')
    text = json.dumps({**body, 'name': name}, ensure_ascii=False)
    json.loads(text)
    target = folder / (name+'.json')
    backup = folder / '.backup'
    backup.mkdir(exist_ok=True)
    if target.exists():
        (backup / f'{name}.{time.time_ns()}.json').write_bytes(target.read_bytes())
    temporary = folder / (name+'.pending')
    temporary.write_text(text, encoding='utf-8')
    temporary.replace(target)


def versions(folder, name):
    backup = Path(folder)/'.backup'
    result = []
    for p in backup.glob('*.json'):
        # A name may itself contain dots; match the suffix as a revision number.
        prefix = name+'.'
        if p.name.startswith(prefix) and p.name[len(prefix):-5].isdigit():
            result.append({'id': p.name, 'saved': p.stat().st_mtime})
    return sorted(result, key=lambda v:v['saved'], reverse=True)[:40]


def inspect_show(show, devices, songs):
    checks=[]
    def add(level, message): checks.append({'level':level,'message':message})
    song = show.get('song','')
    if not song or Path(song).name != song or not (Path(songs)/song).is_file():
        add('error','Music file is missing: '+str(song))
    else: add('ok','Music file is available')
    used=set()
    for lane in show.get('lanes',[]):
        if lane.get('mute'): continue
        key=lane.get('device'); d=devices.get(key)
        if key=='pixel_visualizer':
            if key not in used:add('warning','Pixel preview lanes are not assigned to physical Kulp ports yet')
            used.add(key);continue
        if not d:
            add('error',f"{lane.get('name','Channel')}: assigned device does not exist");continue
        if d.kind=='showbox' and not d.opts.get('sequence_enabled',False):continue
        try:valid=1<=int(lane.get('channel',1))<=d.channels
        except (TypeError,ValueError):valid=False
        if not valid:add('error',f"{lane.get('name','Channel')}: channel number is outside {d.name}'s range")
        if not isinstance(lane.get('levels'),list):add('error',f"{lane.get('name','Channel')}: sequence data is missing")
        if key not in used:
            if not d.opts.get('ip') and d.kind not in ('sim',):add('error',d.name+': network IP is not set')
            elif not d.connected:add('warning',d.name+': disconnected; playback will attempt to connect')
            else:add('ok',d.name+': connection is ready')
            used.add(key)
    if not show.get('lanes'):add('warning','This show has no light channels')
    return checks


def content_key(show):
    """Only merge exact show content, never different edits of the same song."""
    body={k:v for k,v in show.items() if k not in ('name','updated','created')}
    return hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
