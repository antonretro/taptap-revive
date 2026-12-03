// Anton Light Studio - editor UI
(() => {
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const STEP = 25;                         // ms per step (same as TapTap)
const RULER = 46;                        // px ruler height
const LANE_COLORS = ['#02bac1','#5ea6ff','#b77bff','#ff6fa8','#ffb300','#6be38a','#ff7a45','#36cfc9','#9254de','#f759ab','#ffd666','#95de64'];

let devices = [], songs = [];
let show = null, showName = null, dirty = false;
let analysis = null, peaks = null;
let tool = 'draw', level = 10, zoom = 120;        // zoom = px per second
let selection = null;                             // {l0,l1,s0,s1}
let clip = null;
let undoStack = [], redoStack = [];
let recording = false;
const audio = $('#audio');
let savedVol = 40; try { savedVol = +(localStorage.getItem('als.vol') ?? 40); } catch {}
audio.volume = savedVol / 100; $('#vol').value = savedVol;
$('#vol').oninput = e => { audio.volume = e.target.value / 100; try { localStorage.setItem('als.vol', e.target.value); } catch {} };

// ------------------------------------------------------------ util
const api = async (path, opt = {}) => {
  const r = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...opt,
    body: opt.body && typeof opt.body !== 'string' && !(opt.body instanceof FormData) ? JSON.stringify(opt.body) : opt.body });
  if (!r.ok) throw new Error(await r.text());
  return r.headers.get('content-type')?.includes('json') ? r.json() : r.text();
};
function toast(msg, ms = 1800) { const t = $('#toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove('show'), ms); }
function modal(html) { $('#modalCard').innerHTML = html; $('#modal').hidden = false; $$('#modalCard [data-close]').forEach(b => b.onclick = closeModal); setTimeout(() => $('#modalCard input,#modalCard select')?.focus(), 30); }
function closeModal() { $('#modal').hidden = true; }
$('#modal').addEventListener('pointerdown', e => { if (e.target.id === 'modal') closeModal(); });
const fmt = s => { s = Math.max(0, s); const m = Math.floor(s / 60); return `${m}:${(s % 60).toFixed(1).padStart(4, '0')}`; };
function go(id) { $$('.screen').forEach(e => e.classList.toggle('active', e.id === id)); if (id === 'home') loadHome(); if (id === 'devices') loadDevices(); }
$$('[data-go]').forEach(b => b.onclick = () => go(b.dataset.go));

// ------------------------------------------------------------ socket to engine
let ws, wsReady = false;
function connectWS() {
  ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onopen = () => { wsReady = true; if (show) sendShow(); };
  ws.onclose = () => { wsReady = false; setTimeout(connectWS, 1500); };
}
const wsSend = o => wsReady && ws.send(JSON.stringify(o));
let sendT;
function sendShow() { clearTimeout(sendT); sendT = setTimeout(() => wsSend({ type: 'load', show }), 150); }
function sendSync() { wsSend({ type: 'sync', pos: audio.currentTime * 1000, playing: !audio.paused }); }
setInterval(() => { if (!audio.paused) sendSync(); }, 250);
['play', 'pause', 'seeked', 'ended'].forEach(e => audio.addEventListener(e, () => { sendSync(); $('#tPlay').classList.toggle('on', !audio.paused); }));
connectWS();

// ------------------------------------------------------------ home
async function loadHome() {
  const list = await api('/api/shows');
  songs = await api('/api/songs');
  const el = $('#showList'); el.innerHTML = '';
  if (!list.length) el.innerHTML = '<p class="muted">No shows yet. Your old TapTap songs are ready to use under “New light show”.</p>';
  for (const s of list) {
    const song = songs.find(x => x.file === s.song);
    const t = document.createElement('div'); t.className = 'tile';
    t.innerHTML = `<div class="n"></div><div class="s"></div><div class="acts"><button class="ghost small" data-a="open">Open</button><button class="ghost small" data-a="del">Delete</button></div>`;
    t.querySelector('.n').textContent = s.name;
    t.querySelector('.s').textContent = (song ? song.title : s.song || 'no song') + ` · ${s.lanes} channels`;
    t.querySelector('[data-a=open]').onclick = () => openShow(s.name);
    t.onclick = e => { if (!e.target.closest('button')) openShow(s.name); };
    t.querySelector('[data-a=del]').onclick = async () => { if (confirm(`Delete “${s.name}”? (a backup copy is kept)`)) { await api('/api/shows/' + encodeURIComponent(s.name), { method: 'DELETE' }); loadHome(); } };
    el.appendChild(t);
  }
}
$('#newShow').onclick = async () => {
  songs = await api('/api/songs');
  devices = await api('/api/devices');
  $('#nsSong').innerHTML = songs.map(s => `<option value="${encodeURIComponent(s.file)}">${esc(s.title)}</option>`).join('');
  go('newshow');
};
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
$('#nsUpload').onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  const fd = new FormData(); fd.append('file', f, f.name.replace(/[^\w\-. ()'&,!]/g, '_'));
  toast('Uploading song…');
  const r = await fetch('/api/songs', { method: 'POST', body: fd }).then(r => r.json());
  songs = await api('/api/songs');
  $('#nsSong').innerHTML = songs.map(s => `<option value="${encodeURIComponent(s.file)}" ${s.file === r.file ? 'selected' : ''}>${esc(s.title)}</option>`).join('');
  toast('Song added');
};
$$('.choice').forEach(btn => btn.onclick = async () => {
  const how = btn.dataset.start;
  const file = decodeURIComponent($('#nsSong').value || '');
  if (!file) return toast('Pick a song first');
  const title = songs.find(s => s.file === file)?.title || file;
  let name = ($('#nsName').value.trim() || title).replace(/[^\w\- .()'&,!]/g, '');
  if (how === 'midi') {
    name += ' (MIDI)';
    const span = btn.querySelector('span'), was = span.textContent;
    $$('.choice').forEach(c => c.disabled = true); span.textContent = 'Listening to the song… (up to a minute)';
    try { await api('/api/compose', { method: 'POST', body: { song: file, name } }); await openShow(name); }
    catch (e) { toast('MIDI compose failed: ' + e.message.slice(0, 120), 5000); }
    finally { $$('.choice').forEach(c => c.disabled = false); span.textContent = was; }
    return;
  }
  showName = name;
  const dev = devices.find(d => d.kind === 'taptap') || devices[0];
  show = { version: 1, name, song: file, stepMs: STEP, durationMs: 0, lanes: [] };
  for (let i = 0; i < 6; i++) show.lanes.push({ name: `Channel ${i + 1}`, device: dev?.id || 'sim1', channel: i + 1, color: LANE_COLORS[i], levels: [] });
  await openEditor(true, how === 'auto');
  if (how === 'blank') { $('#snap').value = '0'; toast('Press ● Rec taps, then hold A S D F G H along with the song', 4500); }
});

// ------------------------------------------------------------ open / save
async function openShow(name) {
  show = await api('/api/shows/' + encodeURIComponent(name));
  showName = name;
  let recovered=false;
  try{const draft=JSON.parse(localStorage.getItem('als.draft.'+name)||'null');if(draft?.show&&confirm('Recover unsaved edits from '+new Date(draft.time).toLocaleString()+'?')){show=draft.show;recovered=true}}catch(_){}
  await openEditor(false, false);
  if(recovered){markDirty();toast('Recovered draft — save when ready',4000)}
}
async function openEditor(isNew, auto) {
  devices = await api('/api/devices');
  go('editor');
  $('#edTitle').textContent = show.name;
  undoStack = []; redoStack = []; selection = null;
  audio.src = '/songs/' + encodeURIComponent(show.song);
  toast('Loading song…', 4000);
  const buf = await fetch(audio.src).then(r => r.arrayBuffer());
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const ab = await ctx.decodeAudioData(buf);
  show.durationMs = Math.round(ab.duration * 1000);
  const steps = Math.ceil(show.durationMs / STEP);
  for (const l of show.lanes) { if (!l.levels || l.levels.length < steps) l.levels = Array.from({ length: steps }, (_, i) => (l.levels && l.levels[i]) || 0); }
  peaks = Beats.peaks(ab, 4000);
  if (show.beat) analysis = rebuildBeats(show.beat, ab.duration);
  else {
    toast('Finding the beats…', 8000);
    const a = await Beats.analyze(ab);
    analysis = a; show.beat = { bpm: a.bpm, period: a.period, offset: a.offset };
    analysis.onsetsSaved = a.onsets;
  }
  if (!analysis.onsets) { const a = await Beats.analyze(ab); analysis.onsets = a.onsets; analysis.energy = a.energy; analysis.fps = a.fps; }
  ctx.close();
  $('#songInfo').textContent = `${Math.round(show.beat.bpm)} BPM · ${fmt(ab.duration)}`;
  if (auto) autoCreate();
  sections = null; $('#secBar').hidden = true; if (sectionsOn) loadSections();
  buildLaneHeads(); buildPads(); buildPreview(); layout(); sendShow();
  if (isNew) { dirty = true; await save(); } else markSaved();
  toast('Ready');
}
function rebuildBeats(b, dur) { const beats = []; for (let t = b.offset; t < dur; t += b.period) beats.push(t); return { ...b, beats }; }
async function save() {
  const name=showName, snapshot=JSON.stringify(show);
  await api('/api/shows/' + encodeURIComponent(name), { method: 'PUT', body: snapshot });
  if(showName===name&&JSON.stringify(show)===snapshot)markSaved();
}
function markSaved() { try{localStorage.removeItem('als.draft.'+showName)}catch(_){} dirty = false; $('#saveState').textContent = 'saved to PC'; }
function markDirty() { try{localStorage.setItem('als.draft.'+showName,JSON.stringify({time:Date.now(),show}))}catch(_){} dirty = true; $('#saveState').textContent = 'unsaved'; sendShow(); clearTimeout(markDirty.t); markDirty.t = setTimeout(() => dirty && save().catch(e=>toast('Autosave failed. Draft kept on this device. '+e.message,5000)), 4000); }
$('#edSave').onclick = () => save().then(() => toast('Saved on this PC')).catch(e=>toast(e.message,5000));
$('#edExport').onclick = async () => { if(!show)return;await save();const blob=new Blob([JSON.stringify(show,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=(show.name||'Light show').replace(/[<>:"/\\|?*]/g,'_')+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);toast('Show file exported. Music is stored separately.'); };
window.addEventListener('beforeunload',event=>{if(dirty){event.preventDefault();event.returnValue=''}});
$('#edBack').onclick = async () => { audio.pause();
  if (recording) $('#recBtn').click(); if (dirty) await save(); wsSend({ type: 'load', show: null }); go('home'); };

// ------------------------------------------------------------ lanes header
function buildLaneHeads() {
  const h = $('#lanesHead'); h.innerHTML = '';
  show.lanes.forEach((l, i) => {
    const d = devices.find(x => x.id === l.device);
    const r = document.createElement('div'); r.className = 'lane-h';
    r.innerHTML = `<span class="dot" style="background:${l.color}"></span><span class="nm"></span><button class="${l.mute ? 'on' : ''}" title="Mute">M</button>`;
    r.querySelector('.nm').innerHTML = `${esc(d?.opts.channel_names?.[l.channel-1]||l.name)}<small>${esc(d ? d.name : l.device)} · ch ${l.channel}</small>`;
    r.querySelector('.nm').onclick = () => editLane(i);
    r.querySelector('button').onclick = () => { l.mute = !l.mute; buildLaneHeads(); markDirty(); draw(); };
    h.appendChild(r);
  });
  const add = document.createElement('div'); add.className = 'lane-h';
  add.innerHTML = '<button style="width:100%;padding:6px">+ add channel</button>';
  add.querySelector('button').onclick = addLane;
  h.appendChild(add);
}
function editLane(i) {
  const l = show.lanes[i];
  const devOpts = devices.map(d => `<option value="${d.id}" ${d.id === l.device ? 'selected' : ''}>${esc(d.name)} (${d.kind})</option>`).join('');
  modal(`<h3>Channel ${i + 1}</h3>
    <label>Name<input id="mlName" value="${esc(l.name)}"></label>
    <label>Box<select id="mlDev">${devOpts}</select></label>
    <label>Output on that box<select id="mlCh"></select></label>
    <label>Colour<input type="color" id="mlCol" value="${l.color}"></label>
    <div class="row-btns"><button class="ghost danger" id="mlDel">Remove channel</button><span></span>
    <button class="ghost" data-close>Cancel</button><button class="primary" id="mlOk">OK</button></div>`);
  const fillCh = () => { const d = devices.find(x => x.id === $('#mlDev').value) || devices[0];
    $('#mlCh').innerHTML = Array.from({ length: d.channels }, (_, k) => `<option ${k + 1 === l.channel ? 'selected' : ''}>${k + 1}</option>`).join(''); };
  fillCh(); $('#mlDev').onchange = fillCh;
  $('#mlDel').onclick = () => { if (!confirm('Remove this channel?')) return; pushUndo(); show.lanes.splice(i, 1); closeModal(); afterStructural(); };
  $('#mlOk').onclick = () => { Object.assign(l, { name: $('#mlName').value || l.name, device: $('#mlDev').value, channel: +$('#mlCh').value, color: $('#mlCol').value }); closeModal(); afterStructural(); };
}
function addLane() {
  pushUndo();
  const steps = show.lanes[0]?.levels.length || Math.ceil(show.durationMs / STEP);
  const i = show.lanes.length;
  const d = devices.find(x => x.kind === 'showbox') || devices[0];
  const used = show.lanes.filter(l => l.device === d.id).map(l => l.channel);
  let ch = 1; while (used.includes(ch) && ch < d.channels) ch++;
  show.lanes.push({ name: `Channel ${i + 1}`, device: d.id, channel: ch, color: LANE_COLORS[i % LANE_COLORS.length], levels: new Array(steps).fill(0) });
  buildLaneHeads(); buildPads(); buildPreview(); layout(); markDirty();
  editLane(i);
}

// ------------------------------------------------------------ toolbar
const lv = $('#levels');
for (let i = 1; i <= 10; i++) {
  const b = document.createElement('button'); b.innerHTML = `<i style="height:${i * 10}%"></i>${i}`;
  b.onclick = () => setLevel(i); lv.appendChild(b);
}
function setLevel(i) { level = i; [...lv.children].forEach((b, k) => b.classList.toggle('on', k + 1 === i)); }
setLevel(10);
$$('#tools button').forEach(b => b.onclick = () => setTool(b.dataset.tool));
function setTool(t) { tool = t; $$('#tools button').forEach(b => b.classList.toggle('on', b.dataset.tool === t)); $('#tl').style.touchAction = t === 'pan' ? 'auto' : 'none'; }
if (matchMedia('(pointer:coarse)').matches) {
  const b = document.createElement('button'); b.dataset.tool = 'pan'; b.textContent = '✋ Scroll'; b.onclick = () => setTool('pan');
  $('#tools').prepend(b); setTool('pan');
}
$('#zoom').oninput = e => { const c = viewCenter(); zoom = +e.target.value; layout(); scrollToTime(c); };
$('#tPlay').onclick = togglePlay;
$('#tBegin').onclick = () => { audio.currentTime = 0; scrollToTime(0); };
$('#undoBtn').onclick = undo; $('#redoBtn').onclick = redo;
$('#qBtn').onclick = quantize;
$('#autoBtn').onclick = () => { if (confirm('Replace this show with an automatic draft made from the beats?')) { autoCreate(); markDirty(); draw(); } };
$('#recBtn').onclick = () => { recording = !recording; $('#recBtn').classList.toggle('rec', recording); $('#recBtn').textContent = recording ? '● Recording' : '● Rec taps'; if (recording) { toast('Hold A S D F G H (channels 1-6) or the pads'); if (audio.paused) togglePlay(); } };
function togglePlay() { if (audio.paused) audio.play(); else audio.pause(); }

// ------------------------------------------------------------ geometry
const scroller = $('#scroller'), cv = $('#tl'), g = cv.getContext('2d');
let spacer;
const laneH = () => parseInt(getComputedStyle(document.documentElement).getPropertyValue('--lane')) || 52;
const pxPerStep = () => zoom * STEP / 1000;
const totalSteps = () => show.lanes[0]?.levels.length || Math.ceil(show.durationMs / STEP);
function layout() {
  if (!show) return;
  if (!spacer) { spacer = document.createElement('div'); scroller.appendChild(spacer); }
  const W = Math.ceil(totalSteps() * pxPerStep()) + 200, H = RULER + show.lanes.length * laneH() + 10;
  spacer.style.cssText = `width:${W}px;height:${H}px`;
  cv.style.position = 'sticky'; cv.style.left = '0'; cv.style.top = '0'; cv.style.marginBottom = `-${H}px`;
  resize();
}
function resize() {
  const dpr = devicePixelRatio || 1, w = scroller.clientWidth, h = Math.max(scroller.clientHeight, RULER + show.lanes.length * laneH() + 10);
  cv.width = w * dpr; cv.height = h * dpr; cv.style.width = w + 'px'; cv.style.height = h + 'px';
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw();
}
addEventListener('resize', () => show && resize());
scroller.addEventListener('scroll', () => { $('#lanesHead').style.transform = `translateY(${-scroller.scrollTop}px)`; draw(); });
const xOfStep = s => s * pxPerStep() - scroller.scrollLeft;
const stepOfX = x => Math.floor((x + scroller.scrollLeft) / pxPerStep());
const laneOfY = y => Math.floor((y + scroller.scrollTop - RULER) / laneH());
const viewCenter = () => (scroller.scrollLeft + scroller.clientWidth / 2) / zoom;
function scrollToTime(t) { scroller.scrollLeft = Math.max(0, t * zoom - scroller.clientWidth / 2); }

// beat grid helpers
function gridSteps() {
  const n = +$('#snap').value; if (!n || !analysis) return 0;
  return analysis.period * 1000 / n / STEP;           // steps per grid cell (float)
}
function snapStep(s, mode = 'round') {
  const gs = gridSteps(); if (!gs) return s;
  const o = analysis.offset * 1000 / STEP;
  return Math.max(0, Math[mode]((s - o) / gs) * gs + o) | 0;
}

// ------------------------------------------------------------ drawing
function draw() {
  if (!show) return;
  const w = cv.width / (devicePixelRatio || 1), h = cv.height / (devicePixelRatio || 1);
  const pps = pxPerStep(), LH = laneH(), sy = scroller.scrollTop;
  const s0 = Math.max(0, stepOfX(0)), s1 = Math.min(totalSteps(), stepOfX(w) + 1);
  g.clearRect(0, 0, w, h);
  g.fillStyle = 'rgba(14,16,26,.55)'; g.fillRect(0, 0, w, h);
  // lanes
  show.lanes.forEach((l, i) => {
    const y = RULER + i * LH - sy; if (y > h || y + LH < RULER) return;
    g.fillStyle = i % 2 ? 'rgba(22,26,41,.55)' : 'rgba(17,20,33,.55)'; g.fillRect(0, y, w, LH);
    const lev = l.levels; g.fillStyle = l.color; g.globalAlpha = l.mute ? .25 : 1;
    // merge runs for speed
    let s = s0;
    while (s < s1) {
      const v = lev[s]; if (!v) { s++; continue; }
      let e = s + 1; while (e < s1 && lev[e] === v) e++;
      const bh = (LH - 8) * v / 10;
      g.globalAlpha = (l.mute ? .25 : 1) * (0.35 + 0.065 * v);
      g.fillRect(xOfStep(s), y + LH - 4 - bh, Math.max(1, (e - s) * pps - (pps > 3 ? 1 : 0)), bh);
      s = e;
    }
    g.globalAlpha = 1;
    g.fillStyle = 'rgba(42,48,68,.7)'; g.fillRect(0, y + LH - 1, w, 1);
  });
  // beat grid
  if (analysis) {
    const n = +$('#snap').value || 1, sub = analysis.period / n;
    const t0 = scroller.scrollLeft / zoom, t1 = t0 + w / zoom;
    let k = Math.ceil((t0 - analysis.offset) / sub);
    for (let t = analysis.offset + k * sub; t < t1; t += sub, k++) {
      const x = t * zoom - scroller.scrollLeft, beatIdx = Math.round((t - analysis.offset) / analysis.period);
      const onBeat = Math.abs((t - analysis.offset) / analysis.period - beatIdx) < 1e-6;
      if (!onBeat && sub * zoom < 6) continue;
      g.fillStyle = onBeat ? (beatIdx % 4 === 0 ? 'rgba(2,186,193,.45)' : 'rgba(255,255,255,.14)') : 'rgba(255,255,255,.05)';
      g.fillRect(Math.round(x), RULER, 1, h);
    }
  }
  // ruler + waveform
  g.fillStyle = 'rgba(11,13,22,.95)'; g.fillRect(0, 0, w, RULER);
  if (peaks) {
    g.fillStyle = 'rgba(2,186,193,.35)';
    const dur = show.durationMs / 1000;
    for (let x = 0; x < w; x += 2) {
      const t = (x + scroller.scrollLeft) / zoom; if (t > dur) break;
      const p = peaks[Math.floor(t / dur * peaks.length)] || 0, ph = p * (RULER - 16);
      g.fillRect(x, RULER - 4 - ph, 1.5, ph);
    }
  }
  g.fillStyle = '#8a92a6'; g.font = '11px Helvetica Neue, Arial';
  const stepT = zoom > 200 ? 1 : zoom > 60 ? 5 : 10;
  for (let t = Math.floor(scroller.scrollLeft / zoom / stepT) * stepT; t * zoom - scroller.scrollLeft < w; t += stepT) {
    const x = t * zoom - scroller.scrollLeft; g.fillRect(x, 0, 1, 8); g.fillText(fmt(t).replace(/\.\d$/, ''), x + 3, 11);
  }
  // selection
  if (selection) {
    const x0 = xOfStep(selection.s0), x1 = xOfStep(selection.s1), y0 = RULER + selection.l0 * LH - sy, y1 = RULER + (selection.l1 + 1) * LH - sy;
    g.fillStyle = 'rgba(2,186,193,.12)'; g.fillRect(x0, y0, x1 - x0, y1 - y0);
    g.strokeStyle = '#02bac1'; g.setLineDash([4, 3]); g.strokeRect(x0 + .5, y0 + .5, x1 - x0, y1 - y0); g.setLineDash([]);
  }
  // sections
  if (sections) {
    for (const sct of sections) {
      const x0 = sct.start * zoom - scroller.scrollLeft, x1 = sct.end * zoom - scroller.scrollLeft;
      if (x1 < 0 || x0 > w) continue;
      const c = SEC_COL[sct.label] || '#8a92a6';
      g.fillStyle = hexA(c, .28); g.fillRect(x0 + 1, 14, x1 - x0 - 2, 10);
      g.fillStyle = c; g.font = '10px Helvetica Neue, Arial'; g.fillText(sct.label, Math.max(x0 + 3, 3), 22);
    }
  }
  // playhead
  const px = audio.currentTime * zoom - scroller.scrollLeft;
  g.fillStyle = '#ffb300'; g.fillRect(px - 1, 0, 2, h);
  g.beginPath(); g.moveTo(px - 6, 0); g.lineTo(px + 6, 0); g.lineTo(px, 8); g.fill();
}

// ------------------------------------------------------------ preview + pads
function buildPreview() {
  const p = $('#preview'); p.innerHTML = '';
  show.lanes.forEach((l, i) => { const b = document.createElement('div'); b.className = 'bulb'; b.innerHTML = `<small>${i + 1}</small>`; p.appendChild(b); });
}
function updatePreview() {
  const s = Math.floor(audio.currentTime * 1000 / STEP);
  [...$('#preview').children].forEach((b, i) => {
    const l = show.lanes[i]; if (!l) return;
    const v = l.mute ? 0 : (padsDown.has(i) ? level : (l.levels[s] || 0)) / 10;
    b.style.background = v ? hexA(l.color, 0.15 + 0.85 * v) : 'transparent';
    b.style.boxShadow = v ? `0 0 ${6 + 22 * v}px ${hexA(l.color, v)}` : 'none';
  });
}
const hexA = (h, a) => { const n = parseInt(h.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
const padsDown = new Map();      // lane -> start step
function buildPads() {
  const p = $('#pads'); p.innerHTML = '';
  show.lanes.slice(0, 12).forEach((l, i) => {
    const b = document.createElement('button'); b.className = 'pad'; b.textContent = i < 10 ? PAD_KEYS[i].toUpperCase() : '';
    b.style.borderColor = l.color;
    b.onpointerdown = e => { e.preventDefault(); padDown(i); b.classList.add('down'); };
    b.onpointerup = b.onpointerleave = b.onpointercancel = () => { if (padsDown.has(i)) { padUp(i); b.classList.remove('down'); } };
    p.appendChild(b);
  });
}
function padDown(i) {
  if (padsDown.has(i)) return;
  const l = show.lanes[i]; if (!l) return;
  padsDown.set(i, Math.floor(audio.currentTime * 1000 / STEP));
  api('/api/live', { method: 'POST', body: { device: l.device, channel: l.channel, level } });
}
function padUp(i) {
  const l = show.lanes[i], st = padsDown.get(i); padsDown.delete(i);
  api('/api/live', { method: 'POST', body: { device: l.device, channel: l.channel, level: 0 } });
  if (recording && !audio.paused) {
    let a = st, b = Math.floor(audio.currentTime * 1000 / STEP);
    if (gridSteps()) { a = snapStep(a); b = Math.max(snapStep(b), a + Math.round(gridSteps())); }
    if (b <= a) b = a + 4;
    pushUndo();
    for (let s = a; s < b && s < l.levels.length; s++) l.levels[s] = level;
    markDirty(); draw();
  }
}

// ------------------------------------------------------------ editing
function pushUndo() { undoStack.push(show.lanes.map(l => ({ ...l, levels: l.levels.slice() }))); if (undoStack.length > 60) undoStack.shift(); redoStack = []; }
function undo() { if (!undoStack.length) return; redoStack.push(show.lanes.map(l => ({ ...l, levels: l.levels.slice() }))); show.lanes = undoStack.pop(); afterStructural(); }
function redo() { if (!redoStack.length) return; undoStack.push(show.lanes.map(l => ({ ...l, levels: l.levels.slice() }))); show.lanes = redoStack.pop(); afterStructural(); }
function afterStructural() { buildLaneHeads(); buildPads(); buildPreview(); layout(); markDirty(); }

let drag = null;
cv.addEventListener('pointerdown', e => {
  if (!show || tool === 'pan') return;
  const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  if (y < RULER) { // seek
    audio.currentTime = Math.max(0, (x + scroller.scrollLeft) / zoom); drag = { seek: true }; cv.setPointerCapture(e.pointerId); draw(); return;
  }
  const lane = laneOfY(y); if (lane < 0 || lane >= show.lanes.length) return;
  cv.setPointerCapture(e.pointerId);
  const s = stepOfX(x);
  if (tool === 'select') { drag = { sel: true, l: lane, s }; selection = { l0: lane, l1: lane, s0: s, s1: s }; draw(); return; }
  pushUndo();
  drag = { lane, s, last: s, orig: show.lanes[lane].levels.slice() };
  paint(lane, s, s);
});
cv.addEventListener('pointermove', e => {
  if (!drag) return;
  const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  if (drag.seek) { audio.currentTime = Math.max(0, (x + scroller.scrollLeft) / zoom); draw(); return; }
  const s = Math.max(0, stepOfX(x));
  if (drag.sel) {
    const ln = Math.max(0, Math.min(show.lanes.length - 1, laneOfY(y)));
    selection = { l0: Math.min(drag.l, ln), l1: Math.max(drag.l, ln), s0: snapStep(Math.min(drag.s, s), 'floor'), s1: snapStep(Math.max(drag.s, s), 'ceil') || Math.max(drag.s, s) };
    draw(); return;
  }
  paint(drag.lane, drag.s, s);
});
const endDrag = () => { if (drag && !drag.seek && !drag.sel) markDirty(); if (drag?.sel && selection && selection.s1 - selection.s0 < 2) selection = null; drag = null; draw(); };
cv.addEventListener('pointerup', endDrag); cv.addEventListener('pointercancel', endDrag);

function paint(lane, a, b) {
  const l = show.lanes[lane], lev = l.levels;
  if(tool==='ramp' && devices.find(d=>d.id===l.device)?.dimmable===false){toast('This relay channel supports on/off only. Fade a TapTap or pixel channel instead.',4000);return;}
  lev.splice(0, lev.length, ...drag.orig);           // redraw from original so drags can shrink
  let lo = Math.min(a, b), hi = Math.max(a, b) + 1;
  if (gridSteps()) { lo = snapStep(lo, 'floor'); hi = Math.max(snapStep(hi, 'ceil'), lo + 1); }
  hi = Math.min(hi, lev.length);
  if (tool === 'draw') for (let s = lo; s < hi; s++) lev[s] = level;
  else if (tool === 'erase') for (let s = lo; s < hi; s++) lev[s] = 0;
  else if (tool === 'ramp') {           // fade: from level to 0 in drag direction
    const n = hi - lo; const fwd = b >= a;
    for (let s = lo; s < hi; s++) { const k = (s - lo) / Math.max(1, n - 1); lev[s] = Math.round(level * (fwd ? 1 - k : k)); }
  }
  draw();
}

function quantize() {
  const gs = gridSteps(); if (!gs) return toast('Turn Snap on first (pick ½ beat etc.)');
  pushUndo();
  const lanes = selection ? show.lanes.slice(selection.l0, selection.l1 + 1) : show.lanes;
  const [S0, S1] = selection ? [selection.s0, selection.s1] : [0, totalSteps()];
  for (const l of lanes) {
    const src = l.levels, runs = [];
    for (let s = S0; s < S1;) { if (!src[s]) { s++; continue; } let e = s; let mx = 0; while (e < S1 && src[e]) { mx = Math.max(mx, src[e]); e++; } runs.push([s, e, mx]); s = e; }
    for (let s = S0; s < S1; s++) src[s] = 0;
    for (const [s, e, mx] of runs) {
      const a = snapStep(s), b = Math.max(snapStep(e), a + Math.round(gs));
      for (let k = a; k < b && k < src.length; k++) src[k] = Math.max(src[k], mx);
    }
  }
  markDirty(); draw(); toast(selection ? 'Selection quantized' : 'Whole show quantized');
}

function autoCreate() {
  pushUndo();
  const steps = totalSteps(), A = analysis, P = A.period * 1000 / STEP;
  const st = t => Math.round(t * 1000 / STEP);
  const en = (band, t) => { const e = A.energy?.[band]; if (!e) return 1; return e[Math.min(e.length - 1, Math.round(t * A.fps))] || 0; };
  const L = show.lanes.map(l => (l.levels = new Array(steps).fill(0)));
  const flash = (arr, s, len, top, decay = true) => { for (let k = 0; k < len && s + k < steps; k++) arr[s + k] = Math.max(arr[s + k], Math.round(decay ? top * (1 - k / len) : top)); };
  const loud = t => 0.4 + 0.6 * Math.max(en(0, t), en(1, t));
  // 1: kick-ish (low band onsets)   2: snare/mid   3: hats/high
  for (const o of A.onsets || []) {
    const i = o.band; if (!L[i]) continue;
    flash(L[i], st(o.t), i === 2 ? 4 : 7, Math.max(4, Math.round(10 * o.s * loud(o.t))));
  }
  // 4/5: alternate beats   6: downbeat holds with fade
  A.beats.forEach((t, k) => {
    const s = st(t), top = Math.max(3, Math.round(10 * loud(t)));
    if (L[3] && k % 2 === 0) flash(L[3], s, Math.round(P * 0.6), top);
    if (L[4] && k % 2 === 1) flash(L[4], s, Math.round(P * 0.6), top);
    if (L[5] && k % 4 === 0) flash(L[5], s, Math.round(P * 3.5), top);
  });
  // extra lanes (other boxes) mirror the first six
  for (let i = 6; i < L.length; i++) { const src = L[i % 6]; for (let s = 0; s < steps; s++) L[i][s] = src[s]; }
}

function copySel() { if (!selection) return; clip = show.lanes.slice(selection.l0, selection.l1 + 1).map(l => l.levels.slice(selection.s0, selection.s1)); toast('Copied'); }
function pasteAtPlayhead() {
  if (!clip) return; pushUndo();
  const at = snapStep(Math.floor(audio.currentTime * 1000 / STEP)), l0 = selection ? selection.l0 : 0;
  clip.forEach((row, k) => { const l = show.lanes[l0 + k]; if (!l) return; row.forEach((v, j) => { if (at + j < l.levels.length) l.levels[at + j] = v; }); });
  markDirty(); draw(); toast('Pasted at playhead');
}
function clearSel() { if (!selection) return; pushUndo(); for (let i = selection.l0; i <= selection.l1; i++) for (let s = selection.s0; s < selection.s1; s++) show.lanes[i].levels[s] = 0; markDirty(); draw(); }

// ------------------------------------------------------------ keyboard
const PAD_KEYS = ['a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l', ';'];
const keyLane = k => { k = k.toLowerCase(); const i = PAD_KEYS.indexOf(k); return i >= 0 ? i : k >= '1' && k <= '9' ? +k - 1 : k === '0' ? 9 : -1; };
addEventListener('keydown', e => {
  if (!$('#editor').classList.contains('active') || e.target.matches('input,select,textarea')) return;
  const k = e.key;
  if (k === ' ') { e.preventDefault(); togglePlay(); }
  else if (e.ctrlKey || e.metaKey) {
    if (k === 'z') { e.preventDefault(); undo(); } else if (k === 'y') { e.preventDefault(); redo(); }
    else if (k === 's') { e.preventDefault(); save().then(() => toast('Saved')); }
    else if (k === 'c') copySel(); else if (k === 'v') pasteAtPlayhead();
  }
  else if (keyLane(k) >= 0 && !e.repeat) { padDown(keyLane(k)); $('#pads').children[keyLane(k)]?.classList.add('down'); }
  else if (k === 'w') setTool('draw'); else if (k === 'e') setTool('erase'); else if (k === 'r') setTool('ramp'); else if (k === 'x') setTool('select');
  else if (k === 'q') quantize();
  else if (k === 'Delete' || k === 'Backspace') clearSel();
  else if (k === 'Home') { audio.currentTime = 0; scrollToTime(0); }
  else if (k === 'Escape') { selection = null; draw(); }
});
addEventListener('keyup', e => { const i = keyLane(e.key); if (i >= 0 && padsDown.has(i)) { padUp(i); $('#pads').children[i]?.classList.remove('down'); } });

// ------------------------------------------------------------ frame loop
function frame() {
  if (show && $('#editor').classList.contains('active')) {
    $('#tTime').textContent = `${fmt(audio.currentTime)} / ${fmt(show.durationMs / 1000).replace(/\.\d$/, '')}`;
    if (!audio.paused) {
      const px = audio.currentTime * zoom - scroller.scrollLeft;
      if (px > scroller.clientWidth * 0.8 || px < 0) scroller.scrollLeft = audio.currentTime * zoom - scroller.clientWidth * 0.2;
    }
    draw(); updatePreview();
  }
  updateStage(); updateSecNow();
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

// ------------------------------------------------------------ devices page
async function loadDevices() {
  devices = await api('/api/devices');
  const el = $('#devList'); el.innerHTML = '';
  for (const d of devices) {
    const r = document.createElement('div'); r.className = 'dev';
    r.innerHTML = `<span class="st ${d.connected ? 'ok' : d.error ? 'bad' : ''}"></span>
      <div class="nm"></div>
      <div class="acts">
        <button class="ghost small" data-a="con">${d.connected ? 'Reconnect' : 'Connect'}</button>
        <button class="ghost small" data-a="test">Test lights</button>
        ${d.kind === 'taptap' ? '<button class="ghost small accent" data-a="rescue">🛟 Rescue my shows</button><button class="ghost small" data-a="info">What’s on it?</button>' : ''}
        <button class="ghost small" data-a="mode">Settings</button>
        <button class="ghost small" data-a="ip">Change IP</button>
        <button class="ghost small" data-a="del">Remove</button>
      </div>`;
    r.querySelector('.nm').innerHTML = `${esc(d.name)}<small>${esc(d.kind)} · ${d.channels} ch${d.opts.ip ? ' · ' + esc(d.opts.ip) : ''}${d.kind === 'taptap' ? ' · ' + esc(d.opts.transport || 'live') + ' / ' + esc(d.opts.level_mode || 'tens') : ''}${d.error ? ' · ' + esc(d.error) : ''}</small>`;
    const A = a => r.querySelector(`[data-a=${a}]`);
    A('con').onclick = async () => { toast('Connecting…'); await api(`/api/devices/${d.id}/connect`, { method: 'POST' }); loadDevices(); };
    A('test').onclick = () => testLights(d);
    A('del').onclick = async () => { if (confirm(`Remove ${d.name}?`)) { await api(`/api/devices/${d.id}`, { method: 'DELETE' }); loadDevices(); } };
    A('ip').onclick = () => {
      modal(`<h3>${esc(d.name)} address</h3><label>IP address<input id="mdIp" value="${esc(d.opts.ip || '')}" placeholder="192.168.1.50"></label>
        <p class="muted small">Find it with “Find TapTap”, or in your router’s list of connected devices.</p>
        <div class="row-btns"><span></span><button class="ghost" data-close>Cancel</button><button class="primary" id="mdOk">Save</button></div>`);
      $('#mdOk').onclick = async () => { await api('/api/devices', { method: 'POST', body: { ...d, opts: { ...d.opts, ip: $('#mdIp').value.trim() } } }); closeModal(); loadDevices(); };
    };
    if (A('info')) A('info').onclick = async () => { $('#boxInfo').textContent = 'Asking the box (read-only)…'; try { $('#boxInfo').textContent = JSON.stringify(await api(`/api/devices/${d.id}/boxinfo`), null, 2); } catch (e) { $('#boxInfo').textContent = 'Error: ' + e.message; } };
    A('mode').onclick = () => {
      const tt = d.kind === 'taptap';
      modal(`<h3>${esc(d.name)} settings</h3>
        <label>Name<input id="mdN" value="${esc(d.name)}"></label>
        ${tt ? `<label>Connection<select id="mdT"><option value="live">Live (best)</option><option value="party">Party mode (fallback)</option></select></label>
        <label>Brightness format<select id="mdL"><option value="tens">Tens 00–90 (default)</option><option value="percent">Percent 00–99</option></select></label>` : ''}
        <label>Delay correction (ms)<input type="number" id="mdLat" value="${d.latency_ms || 0}" step="10"></label>
        <label class="chk"><input type="checkbox" id="mdAuto" ${d.opts.auto_connect ? 'checked' : ''}> Connect automatically when the app starts</label>
        <p class="muted small">${tt ? 'If dimming looks wrong, try the other brightness format. ' : ''}If lights are late compared with the music, raise the delay.</p>
        <div class="row-btns"><span></span><button class="ghost" data-close>Cancel</button><button class="primary" id="mdOk">Save</button></div>`);
      if (tt) { $('#mdT').value = d.opts.transport || 'live'; $('#mdL').value = d.opts.level_mode || 'tens'; }
      $('#mdOk').onclick = async () => {
        const opts = { ...d.opts, latency_ms: +$('#mdLat').value, auto_connect: $('#mdAuto').checked };
        if (tt) Object.assign(opts, { transport: $('#mdT').value, level_mode: $('#mdL').value });
        await api('/api/devices', { method: 'POST', body: { ...d, name: $('#mdN').value || d.name, opts } }); closeModal(); loadDevices();
      };
    };
    if (A('rescue')) A('rescue').onclick = async () => {
      $('#boxInfo').textContent = 'Reading everything the box will share (nothing is changed on it)…';
      try {
        const r = await api(`/api/devices/${d.id}/rescue`, { method: 'POST' });
        const files = r.files_downloaded || [];
        $('#boxInfo').textContent = `Saved to ${r.folder}\nShows on the box: ${r.shows}\n${(r.names || []).map(n => ' • ' + n).join('\n')}\nFiles the box handed over: ${files.length}` +
          (files.length ? '\n' + files.map(f => ' • ' + f.path + ' (' + f.bytes + ' bytes)').join('\n') : '\n(the show data itself may need the memory-chip backup)');
      } catch (e) { $('#boxInfo').textContent = 'Could not reach the box: ' + e.message.slice(0, 200) + '\nIs it plugged in and on this Wi-Fi?'; }
    };
    el.appendChild(r);
  }
}
async function testLights(d) {
  toast(`Testing ${d.name}: each channel in turn`, 4000);
  for (let ch = 1; ch <= d.channels; ch++) {
    await api('/api/live', { method: 'POST', body: { device: d.id, channel: ch, level: 10 } });
    await new Promise(r => setTimeout(r, 500));
    await api('/api/live', { method: 'POST', body: { device: d.id, channel: ch, level: 0 } });
    await new Promise(r => setTimeout(r, 150));
  }
}
$('#adAdd').onclick = async () => {
  const kind = $('#adKind').value, name = $('#adName').value.trim() || $('#adKind').selectedOptions[0].text.split(' (')[0];
  await api('/api/devices', { method: 'POST', body: { kind, name, channels: 6, opts: { ip: $('#adIp').value.trim() } } });
  $('#adName').value = $('#adIp').value = ''; loadDevices();
};
$('#findBtn').onclick = async () => {
  toast('Looking for TapTap boxes…', 4000);
  const found = await api('/api/discover', { method: 'POST' });
  $('#boxInfo').textContent = found.length ? 'Found:\n' + found.map(f => `${f.ip}  (MAC ${f.mac}, type ${f.type})`).join('\n') + '\n\nUse “Change IP” on the TapTap to point at it.' : 'No TapTap answered. Is it on and on this Wi-Fi? Some routers block the search — you can still type its IP.';
};

// ------------------------------------------------------------ ✨ improve
$('#improveBtn').onclick = async () => {
  const taps = show.lanes.reduce((n, l) => n + l.levels.filter((v, i) => v && !l.levels[i - 1]).length, 0);
  if (taps < 8) return toast('Record some taps first (● Rec taps), then Improve');
  if (dirty) await save();
  const b = $('#improveBtn'); b.disabled = true; b.textContent = '✨ Working… (up to a minute)';
  try { const r = await api('/api/improve', { method: 'POST', body: { name: showName } }); toast('Made “' + r.name + '” — your original is untouched', 3500); await openShow(r.name); }
  catch (e) { toast('Improve failed: ' + e.message.slice(0, 140), 5000); }
  finally { b.disabled = false; b.textContent = '✨ Improve'; }
};

// ------------------------------------------------------------ 🧩 sections
let sections = null, sectionsOn = false;
const SEC_COL = { A: '#02bac1', B: '#ffb300', C: '#b77bff', D: '#ff6fa8', E: '#6be38a', F: '#5ea6ff', G: '#ff7a45' };
async function loadSections() {
  $('#secBar').hidden = false; $('#secNow').textContent = '…';
  try { sections = await api('/api/sections?song=' + encodeURIComponent(show.song)); draw(); }
  catch (e) { toast('Could not find sections: ' + e.message.slice(0, 80)); $('#secBar').hidden = true; }
}
$('#secBtn').onclick = () => { sectionsOn = !sectionsOn; $('#secBtn').classList.toggle('on', sectionsOn); if (sectionsOn) loadSections(); else { sections = null; $('#secBar').hidden = true; draw(); } };
function updateSecNow() { if (!sections || !show) return; const s = secAt(audio.currentTime); const t = s ? s.label + ' · ' + fmt(s.start).replace(/\.\d$/, '') + '–' + fmt(s.end).replace(/\.\d$/, '') : '–'; if ($('#secNow').textContent !== t) { $('#secNow').textContent = t; $('#secNow').style.borderColor = s ? SEC_COL[s.label] : ''; } }
const secAt = t => sections?.find(s => t >= s.start && t < s.end);
$('#secSelect').onclick = () => { const s = secAt(audio.currentTime); if (!s) return; selection = { l0: 0, l1: show.lanes.length - 1, s0: Math.round(s.start * 1000 / STEP), s1: Math.round(s.end * 1000 / STEP) }; setTool('select'); draw(); };
$('#secCopy').onclick = () => {
  const src = secAt(audio.currentTime); if (!src) return toast('Move the playhead into a section first');
  const same = sections.filter(s => s.label === src.label && s !== src);
  if (!same.length) return toast(`No other “${src.label}” sections in this song`);
  if (!confirm(`Copy the lights from this “${src.label}” section onto ${same.length} other “${src.label}” section(s)?`)) return;
  pushUndo();
  const a = Math.round(src.start * 1000 / STEP), n = Math.round((src.end - src.start) * 1000 / STEP);
  for (const dst of same) {
    const b = Math.round(dst.start * 1000 / STEP), m = Math.min(n, Math.round((dst.end - dst.start) * 1000 / STEP));
    for (const l of show.lanes) for (let k = 0; k < m && b + k < l.levels.length; k++) l.levels[b + k] = l.levels[a + k];
  }
  markDirty(); draw(); toast(`Copied to ${same.length} matching section(s)`);
};

// ------------------------------------------------------------ 🏠 stage view (photo of the house)
let stage = { spots: {} }, stageOpen = false;
const spotKey = l => `${l.device}:${l.channel}`;
async function openStage() {
  stage = await api('/api/stage');
  const pic = $('#stagePic');
  pic.style.backgroundImage = stage.background ? `url(${stage.background})` : 'none';
  pic.classList.toggle('empty', !stage.background);
  pic.innerHTML = stage.background ? '' : '<p class="muted">Add a photo of your house with “📷 New photo”.</p>';
  const lanes = show ? show.lanes : [];
  lanes.forEach((l, i) => {
    const k = spotKey(l), sp = stage.spots[k] || { x: 0.1 + 0.8 * i / Math.max(1, lanes.length - 1), y: 0.85 };
    stage.spots[k] = sp;
    const b = document.createElement('div'); b.className = 'spot'; b.dataset.lane = i;
    b.style.left = sp.x * 100 + '%'; b.style.top = sp.y * 100 + '%'; b.style.setProperty('--c', l.color);
    b.innerHTML = `<i></i><small>${i + 1}</small>`;
    b.onpointerdown = e => {
      e.preventDefault(); b.setPointerCapture(e.pointerId);
      const r = pic.getBoundingClientRect();
      b.onpointermove = ev => { sp.x = Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width)); sp.y = Math.min(1, Math.max(0, (ev.clientY - r.top) / r.height)); b.style.left = sp.x * 100 + '%'; b.style.top = sp.y * 100 + '%'; };
      b.onpointerup = () => { b.onpointermove = null; api('/api/stage', { method: 'PUT', body: { spots: stage.spots } }); };
    };
    pic.appendChild(b);
  });
  $('#stageView').hidden = false; stageOpen = true;
}
function updateStage() {
  if (!stageOpen || !show) return;
  const s = Math.floor(audio.currentTime * 1000 / STEP);
  $$('#stagePic .spot').forEach(b => {
    const l = show.lanes[+b.dataset.lane]; if (!l) return;
    const v = l.mute ? 0 : (padsDown.has(+b.dataset.lane) ? level : (l.levels[s] || 0)) / 10;
    b.style.setProperty('--v', v);
  });
}
$('#stageBtn').onclick = openStage;
$('#homeStage').onclick = () => { if (!show) toast('Open a show to see it play on the stage — you can still place lights now'); openStage(); };
$('#stageClose').onclick = () => { $('#stageView').hidden = true; stageOpen = false; };
$('#stageFile').onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  const fd = new FormData(); fd.append('file', f, f.name);
  await fetch('/api/stage/background', { method: 'POST', body: fd }); openStage();
};

// ------------------------------------------------------------ ? help
function showHelp() {
  modal(`<h3>Keys & tips</h3>
  <table class="keys">
    <tr><td><kbd>Space</kbd></td><td>Play / pause</td></tr>
    <tr><td><kbd>A S D F G H</kbd></td><td>Light channels 1–6 while held (records when ● Rec is on)</td></tr>
    <tr><td><kbd>J K L ;</kbd></td><td>Channels 7–10</td></tr>
    <tr><td><kbd>W</kbd> <kbd>E</kbd> <kbd>R</kbd> <kbd>X</kbd></td><td>Draw · Erase · Fade · Select</td></tr>
    <tr><td><kbd>Q</kbd></td><td>Quantize (snap lights to the beat)</td></tr>
    <tr><td><kbd>Ctrl Z</kbd> / <kbd>Ctrl Y</kbd></td><td>Undo / redo</td></tr>
    <tr><td><kbd>Ctrl C</kbd> / <kbd>Ctrl V</kbd></td><td>Copy selection / paste at the playhead</td></tr>
    <tr><td><kbd>Del</kbd></td><td>Clear selection</td></tr>
    <tr><td><kbd>Home</kbd></td><td>Back to the start</td></tr>
  </table>
  <p class="muted small">Workflow: ✋ blank show → ● Rec taps → ✨ Improve. Click the top ruler to jump. Click a channel name to rename it or move it to another box.</p>
  <div class="row-btns"><span></span><button class="primary" data-close>Got it</button></div>`);
}
$('#helpBtn').onclick = showHelp;
addEventListener('keydown', e => { if (e.key === '?' && !e.target.matches('input,select,textarea')) showHelp(); if (e.key === 'Escape') { closeModal(); } });

// ------------------------------------------------------------ 📋 playlist
let pl = null, plTimer = null, plRunning = false, plIndex = 0;
async function loadPlaylist() {
  pl = await api('/api/playlist');
  const all = await api('/api/shows');
  $('#plStart').value = pl.start; $('#plStop').value = pl.stop; $('#plGap').value = pl.gap; $('#plLoop').checked = pl.loop;
  const items = $('#plItems'); items.innerHTML = pl.items.length ? '' : '<p class="muted">Empty — add shows below.</p>';
  pl.items.forEach((n, i) => {
    const r = document.createElement('div'); r.className = 'dev';
    r.innerHTML = `<span class="nm">${i + 1}. ${esc(n)}</span><div class="acts"><button class="ghost small" data-a="up">↑</button><button class="ghost small" data-a="down">↓</button><button class="ghost small" data-a="rm">Remove</button></div>`;
    r.querySelector('[data-a=up]').onclick = () => { if (i) { [pl.items[i - 1], pl.items[i]] = [pl.items[i], pl.items[i - 1]]; savePl(); } };
    r.querySelector('[data-a=down]').onclick = () => { if (i < pl.items.length - 1) { [pl.items[i + 1], pl.items[i]] = [pl.items[i], pl.items[i + 1]]; savePl(); } };
    r.querySelector('[data-a=rm]').onclick = () => { pl.items.splice(i, 1); savePl(); };
    items.appendChild(r);
  });
  $('#plAll').innerHTML = '';
  all.forEach(sh => { const b = document.createElement('button'); b.className = 'chipbtn'; b.textContent = '+ ' + sh.name; b.onclick = () => { pl.items.push(sh.name); savePl(); }; $('#plAll').appendChild(b); });
}
async function savePl() { Object.assign(pl, { start: $('#plStart').value, stop: $('#plStop').value, gap: +$('#plGap').value || 0, loop: $('#plLoop').checked }); await api('/api/playlist', { method: 'PUT', body: pl }); loadPlaylist(); }
['#plStart', '#plStop', '#plGap', '#plLoop'].forEach(id => $(id).onchange = savePl);
const nowHM = () => { const d = new Date(); return d.getHours() * 60 + d.getMinutes(); };
const hm = s => { const [h, m] = (s || '0:0').split(':').map(Number); return h * 60 + m; };
function inWindow() { const n = nowHM(), a = hm(pl.start), b = hm(pl.stop); return a <= b ? n >= a && n < b : n >= a || n < b; }
async function plStep() {
  if (!plRunning) return;
  if (!pl.items.length) { stopPl(); return toast('Playlist is empty'); }
  if (!inWindow()) { $('#plNow').textContent = `Waiting for ${pl.start}…`; plTimer = setTimeout(plStep, 20000); return; }
  if (plIndex >= pl.items.length) { if (!pl.loop) return stopPl(); plIndex = 0; }
  const name = pl.items[plIndex++];
  $('#plNow').textContent = `Now playing: ${name}`;
  try {
    const s = await api('/api/shows/' + encodeURIComponent(name));
    show = s; showName = name; wsSend({ type: 'load', show });
    audio.src = '/songs/' + encodeURIComponent(s.song); audio.currentTime = 0; await audio.play();
    audio.onended = () => { audio.onended = null; plTimer = setTimeout(plStep, (pl.gap || 0) * 1000); };
  } catch (e) { toast('Skipped ' + name + ': ' + e.message.slice(0, 60)); plTimer = setTimeout(plStep, 1000); }
}
function stopPl() { plRunning = false; clearTimeout(plTimer); audio.pause(); audio.onended = null; $('#plPlay').textContent = '▶ Start show night'; $('#plNow').textContent = ''; }
$('#plPlay').onclick = () => { if (plRunning) return stopPl(); plRunning = true; plIndex = 0; $('#plPlay').textContent = '■ Stop'; plStep(); };

// ------------------------------------------------------------ home extras
const TIPS = [
  'Tip: make a ✋ blank show, press ● Rec taps and play along with A S D F G H — then ✨ Improve.',
  'Tip: 🧩 Sections finds the chorus — build it once, then “Copy to all matching”.',
  'Tip: 🏠 Stage shows your lights glowing on a photo of your house.',
  'Tip: open this page on your iPhone (same Wi-Fi) and “Add to Home Screen”.',
  'Tip: 📋 Playlist runs a whole show night by itself from a start time.',
];
$('#tips').textContent = TIPS[Math.floor(Math.random() * TIPS.length)];
$('#search').oninput = () => { const q = $('#search').value.toLowerCase(); $$('#showList .tile').forEach(t => t.hidden = !t.textContent.toLowerCase().includes(q)); };
async function devStatus() { try { const d = await api('/api/devices'); const real = d.filter(x => x.kind !== 'sim'); $('#devDot').className = 'st ' + (real.some(x => x.connected) ? 'ok' : real.some(x => x.error) ? 'bad' : ''); } catch {} }
setInterval(devStatus, 5000); devStatus();
const _go = go;
go = id => { _go(id); if (id === 'playlist') loadPlaylist(); };

const requestedShow = new URLSearchParams(location.search).get('show');
if (requestedShow) openShow(requestedShow).catch(e=>toast(e.message,5000)); else go('home');
if(new URLSearchParams(location.search).has('embedded')) { $('#edBack').textContent='Close editor'; $('#edBack').onclick=async()=>{audio.pause();if(dirty){if(!confirm('Save your changes before closing the editor?'))return;await save()}parent.postMessage({type:'close-editor'},location.origin)}; $('#tPlay').title='Preview audio in editor'; }
if(new URLSearchParams(location.search).has('window')) { $('#edBack').textContent='Close editor'; $('#edBack').onclick=async()=>{audio.pause();if(dirty){if(!confirm('Save your changes before closing the editor?'))return;await save();if(dirty)return}window.close()}; }
})();
