// Beat / tempo analysis in the browser (no internet, no installs).
// analyze(audioBuffer) -> {bpm, offset, beats:[sec], onsets:[{t,strength,band}], energy:{low,mid,high}[]}
// Method: spectral-flux onsets in 3 bands, tempo by autocorrelation of the
// onset curve (70-180 BPM), phase by best alignment, beat grid from that.
(function () {
  const HOP = 512, WIN = 1024;

  function fft(re, im) {
    const n = re.length;
    for (let i = 1, j = 0; i < n; i++) {
      let bit = n >> 1;
      for (; j & bit; bit >>= 1) j ^= bit;
      j ^= bit;
      if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; }
    }
    for (let len = 2; len <= n; len <<= 1) {
      const ang = -2 * Math.PI / len, wr = Math.cos(ang), wi = Math.sin(ang);
      for (let i = 0; i < n; i += len) {
        let cr = 1, ci = 0;
        for (let k = 0; k < len / 2; k++) {
          const a = i + k, b = a + len / 2;
          const tr = re[b] * cr - im[b] * ci, ti = re[b] * ci + im[b] * cr;
          re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti;
          const nr = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = nr;
        }
      }
    }
  }

  function mono(buf) {
    const n = buf.length, out = new Float32Array(n);
    for (let c = 0; c < buf.numberOfChannels; c++) {
      const d = buf.getChannelData(c);
      for (let i = 0; i < n; i++) out[i] += d[i] / buf.numberOfChannels;
    }
    return out;
  }

  async function analyze(buf, progress) {
    const sr = buf.sampleRate, x = mono(buf);
    const frames = Math.floor((x.length - WIN) / HOP);
    const hann = new Float32Array(WIN).map((_, i) => 0.5 - 0.5 * Math.cos(2 * Math.PI * i / WIN));
    const binHz = sr / WIN;
    const bands = [[30, 180], [180, 2500], [2500, 10000]].map(([a, b]) => [Math.round(a / binHz), Math.round(b / binHz)]);
    let prev = new Float32Array(WIN / 2);
    const flux = [new Float32Array(frames), new Float32Array(frames), new Float32Array(frames)];
    const energy = [new Float32Array(frames), new Float32Array(frames), new Float32Array(frames)];
    const re = new Float32Array(WIN), im = new Float32Array(WIN);
    for (let f = 0; f < frames; f++) {
      const o = f * HOP;
      for (let i = 0; i < WIN; i++) { re[i] = x[o + i] * hann[i]; im[i] = 0; }
      fft(re, im);
      const mag = new Float32Array(WIN / 2);
      for (let k = 0; k < WIN / 2; k++) mag[k] = Math.log1p(10 * Math.hypot(re[k], im[k]));
      bands.forEach(([a, b], bi) => {
        let s = 0, e = 0;
        for (let k = a; k < b; k++) { const d = mag[k] - prev[k]; if (d > 0) s += d; e += mag[k]; }
        flux[bi][f] = s; energy[bi][f] = e / (b - a);
      });
      prev = mag;
      if (progress && f % 2000 === 0) { progress(f / frames); await new Promise(r => setTimeout(r)); }
    }
    const fps = sr / HOP;
    // combined onset curve, normalised
    const onset = new Float32Array(frames);
    for (let f = 0; f < frames; f++) onset[f] = flux[0][f] * 1.4 + flux[1][f] + flux[2][f] * 0.6;
    norm(onset);
    // tempo: autocorrelation over 70..180 bpm, prefer 90-140
    let best = 0, bestLag = 0;
    const minLag = Math.round(fps * 60 / 180), maxLag = Math.round(fps * 60 / 70);
    for (let lag = minLag; lag <= maxLag; lag++) {
      let s = 0;
      for (let i = lag; i < frames; i++) s += onset[i] * onset[i - lag];
      const bpm = 60 * fps / lag;
      s *= Math.exp(-0.5 * Math.pow(Math.log2(bpm / 120) / 0.6, 2)); // gentle prior
      if (s > best) { best = s; bestLag = lag; }
    }
    // refine lag to sub-frame using parabola
    const ac = l => { let s = 0; for (let i = l; i < frames; i++) s += onset[i] * onset[i - l]; return s; };
    const a0 = ac(bestLag - 1), a1 = ac(bestLag), a2 = ac(bestLag + 1);
    const lagF = bestLag + 0.5 * (a0 - a2) / (a0 - 2 * a1 + a2 || 1);
    const period = lagF / fps, bpm = 60 / period;
    // phase: offset that best lines up with onsets
    let bestOff = 0, bestS = -1;
    for (let p = 0; p < lagF; p += 0.25) {
      let s = 0;
      for (let t = p; t < frames; t += lagF) s += onset[Math.round(t)] || 0;
      if (s > bestS) { bestS = s; bestOff = p; }
    }
    const offset = bestOff / fps;
    const beats = [];
    for (let t = offset; t < buf.duration; t += period) beats.push(t);
    // individual onsets per band (peak picking)
    const onsets = [];
    flux.forEach((fl, bi) => {
      const c = Float32Array.from(fl); norm(c);
      for (let f = 3; f < frames - 3; f++) {
        let m = 0; for (let k = -8; k <= 8; k++) m += c[Math.max(0, Math.min(frames - 1, f + k))]; m /= 17;
        if (c[f] > m + 0.12 && c[f] >= c[f - 1] && c[f] > c[f + 1] && c[f] > 0.15) onsets.push({ t: f / fps, s: c[f], band: bi });
      }
    });
    energy.forEach(norm);
    progress && progress(1);
    return { bpm: Math.round(bpm * 10) / 10, period, offset, beats, onsets, energy, fps };
  }

  function norm(a) {
    let mx = 0; for (const v of a) if (v > mx) mx = v;
    if (mx > 0) for (let i = 0; i < a.length; i++) a[i] /= mx;
  }

  // waveform peaks for drawing: n columns of max |sample|
  function peaks(buf, n) {
    const x = mono(buf), step = x.length / n, out = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      let m = 0; const a = Math.floor(i * step), b = Math.floor((i + 1) * step);
      for (let j = a; j < b; j++) { const v = Math.abs(x[j]); if (v > m) m = v; }
      out[i] = m;
    }
    return out;
  }

  window.Beats = { analyze, peaks };
})();
