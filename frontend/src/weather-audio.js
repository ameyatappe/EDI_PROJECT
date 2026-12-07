/* ============================================================
   Weather Ambience & Acoustic Engine — Web Audio API Synthesizer
   Self-contained procedural weather sound synthesis with real-time
   acoustic ducking (rain audio automatically quiets during thunderclaps),
   photorealistic multi-layer thunder cracking, and dynamic rain intensity.
   ============================================================ */

let ctx = null;
let master = null;
let noiseBuffer = null;
let enabled = false;
let current = null; // { stop(), gain, duckGain }
let currentWeather = null;

function getCtx() {
  if (!ctx) {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    master = ctx.createGain();
    master.gain.value = 0.0001;
    master.connect(ctx.destination);
  }
  return ctx;
}

function getNoiseBuffer() {
  const c = getCtx();
  if (!noiseBuffer) {
    const len = c.sampleRate * 2;
    noiseBuffer = c.createBuffer(1, len, c.sampleRate);
    const data = noiseBuffer.getChannelData(0);
    for (let i = 0; i < len; i++) data[i] = Math.random() * 2 - 1;
  }
  return noiseBuffer;
}

function noiseSource() {
  const c = getCtx();
  const src = c.createBufferSource();
  src.buffer = getNoiseBuffer();
  src.loop = true;
  return src;
}

function fadeTo(gainNode, value, seconds) {
  const c = getCtx();
  const now = c.currentTime;
  gainNode.gain.cancelScheduledValues(now);
  gainNode.gain.setValueAtTime(Math.max(gainNode.gain.value, 0.0001), now);
  gainNode.gain.exponentialRampToValueAtTime(Math.max(value, 0.0001), now + seconds);
}

/* Duck ambient rain when thunder strikes so the lightning crack cuts through */
function duckAmbientForThunder(durationSec = 2.4) {
  if (!current || !current.duckGain) return;
  const c = getCtx();
  const now = c.currentTime;
  const g = current.duckGain.gain;
  g.cancelScheduledValues(now);
  g.setValueAtTime(g.value, now);
  // Fast attenuation (50ms) down to 20%
  g.linearRampToValueAtTime(0.2, now + 0.05);
  // Hold suppressed through thunderclap blast
  g.setValueAtTime(0.2, now + durationSec * 0.55);
  // Smoothly swell back up to normal volume
  g.exponentialRampToValueAtTime(1.0, now + durationSec);
}

/* ---- per-weather voice builders. Each returns { out, stop() } ---- */
function buildClearDay() {
  const c = getCtx();
  const out = c.createGain();
  out.gain.value = 0.22;
  const o1 = c.createOscillator();
  const o2 = c.createOscillator();
  o1.type = "sine"; o1.frequency.value = 220;
  o2.type = "sine"; o2.frequency.value = 330;
  const lfo = c.createOscillator();
  lfo.frequency.value = 0.08;
  const lfoGain = c.createGain();
  lfoGain.gain.value = 0.06;
  lfo.connect(lfoGain);
  const shimmer = c.createGain();
  shimmer.gain.value = 0.14;
  lfoGain.connect(shimmer.gain);
  o1.connect(shimmer); o2.connect(shimmer); shimmer.connect(out);
  [o1, o2, lfo].forEach((n) => n.start());
  return { out, stop: () => [o1, o2, lfo].forEach((n) => n.stop()) };
}

function buildClearNight() {
  const c = getCtx();
  const out = c.createGain();
  out.gain.value = 0.16;
  const pad = c.createOscillator();
  pad.type = "sine"; pad.frequency.value = 130;
  const padGain = c.createGain(); padGain.gain.value = 0.1;
  pad.connect(padGain); padGain.connect(out);
  pad.start();

  let cricketTimer;
  function chirp() {
    const src = noiseSource();
    const bp = c.createBiquadFilter();
    bp.type = "bandpass"; bp.frequency.value = 3200 + Math.random() * 900; bp.Q.value = 12;
    const g = c.createGain(); g.gain.value = 0;
    src.connect(bp); bp.connect(g); g.connect(out);
    const t = c.currentTime;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.05, t + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.18);
    src.start(t); src.stop(t + 0.25);
    cricketTimer = setTimeout(chirp, 1400 + Math.random() * 2600);
  }
  chirp();
  return { out, stop: () => { pad.stop(); clearTimeout(cricketTimer); } };
}

function buildCloudy() {
  const c = getCtx();
  const out = c.createGain();
  out.gain.value = 0.15;
  const src = noiseSource();
  const lp = c.createBiquadFilter();
  lp.type = "lowpass"; lp.frequency.value = 460;
  const lfo = c.createOscillator();
  lfo.frequency.value = 0.04;
  const lfoGain = c.createGain(); lfoGain.gain.value = 180;
  lfo.connect(lfoGain); lfoGain.connect(lp.frequency);
  src.connect(lp); lp.connect(out);
  src.start(); lfo.start();
  return { out, stop: () => { src.stop(); lfo.stop(); } };
}

function buildRain(intensity = 1.0) {
  const c = getCtx();
  const out = c.createGain();
  out.gain.value = 0.15 * Math.min(Math.max(intensity, 0.4), 2.2);

  /* steady body: soft broad filtered noise bed */
  const src = noiseSource();
  const hp = c.createBiquadFilter();
  hp.type = "highpass"; hp.frequency.value = 650;
  const lp = c.createBiquadFilter();
  lp.type = "lowpass"; lp.frequency.value = 4600;
  src.connect(hp); hp.connect(lp); lp.connect(out);
  src.start();

  let dropTimer;
  function drop() {
    const d = noiseSource();
    const f = c.createBiquadFilter();
    f.type = "bandpass"; f.frequency.value = 1200 + Math.random() * 1200; f.Q.value = 2.2;
    const dlp = c.createBiquadFilter();
    dlp.type = "lowpass"; dlp.frequency.value = 3200;
    const g = c.createGain(); g.gain.value = 0;
    d.connect(f); f.connect(dlp); dlp.connect(g); g.connect(out);
    const t = c.currentTime;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.028 * intensity, t + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.12);
    d.start(t); d.stop(t + 0.14);
    const cadence = (40 / Math.max(intensity, 0.5)) + Math.random() * 50;
    dropTimer = setTimeout(drop, cadence);
  }
  drop();
  return { out, stop: () => { src.stop(); clearTimeout(dropTimer); } };
}

function buildStorm() {
  const c = getCtx();
  const out = c.createGain();
  out.gain.value = 1.05;
  const rain = buildRain(1.4);
  rain.out.connect(out);

  /* continuous deep distant low-frequency rumble */
  const rumble = c.createOscillator();
  rumble.type = "sine"; rumble.frequency.value = 38;
  const rumbleGain = c.createGain(); rumbleGain.gain.value = 0.07;
  rumble.connect(rumbleGain); rumbleGain.connect(out);
  rumble.start();

  return { out, stop: () => { rain.stop(); rumble.stop(); } };
}

/* ============================================================
   Hyper-realistic Multi-Phase Thunderclap
   Phase 1: High-energy supersonic air ionization crack & snap
   Phase 2: Shockwave concussive air displacement (low frequency drop)
   Phase 3: Resonant secondary cloud rebound echo
   Phase 4: Deep rolling sub-bass boom (35-70Hz) with natural decay
   Coupled with automatic rain audio ducking.
   ============================================================ */
function playThunderCrack() {
  if (!enabled) return;
  const c = getCtx();
  const out = c.createGain();
  out.gain.value = 1.0;
  out.connect(master);
  const t = c.currentTime;

  // Duck rain audio down so the thunder burst cuts through with immense impact
  duckAmbientForThunder(2.5);

  /* 1. Sharp initial supersonic ionizing "crack" */
  const snapSrc = noiseSource();
  const snapHp = c.createBiquadFilter();
  snapHp.type = "highpass"; snapHp.frequency.value = 1100;
  const snapGain = c.createGain(); snapGain.gain.value = 0;
  snapSrc.connect(snapHp); snapHp.connect(snapGain); snapGain.connect(out);
  snapGain.gain.setValueAtTime(0, t);
  snapGain.gain.linearRampToValueAtTime(1.0, t + 0.003);
  snapGain.gain.exponentialRampToValueAtTime(0.0001, t + 0.08);
  snapSrc.start(t); snapSrc.stop(t + 0.09);

  /* 2. Concussive air shockwave (fast pitch-dropping resonant blast) */
  const shockOsc = c.createOscillator();
  shockOsc.type = "triangle";
  shockOsc.frequency.setValueAtTime(140, t);
  shockOsc.frequency.exponentialRampToValueAtTime(46, t + 0.28);
  const shockGain = c.createGain();
  shockGain.gain.setValueAtTime(0, t);
  shockGain.gain.linearRampToValueAtTime(0.85, t + 0.012);
  shockGain.gain.exponentialRampToValueAtTime(0.0001, t + 0.45);
  shockOsc.connect(shockGain);
  shockGain.connect(out);
  shockOsc.start(t);
  shockOsc.stop(t + 0.48);

  /* 3. Mid-frequency resonant body explosion (250Hz - 800Hz) */
  const crackSrc = noiseSource();
  const crackBp = c.createBiquadFilter();
  crackBp.type = "bandpass"; crackBp.frequency.value = 520; crackBp.Q.value = 1.2;
  const crackLp = c.createBiquadFilter();
  crackLp.type = "lowpass"; crackLp.frequency.value = 1800;
  const crackGain = c.createGain(); crackGain.gain.value = 0;
  crackSrc.connect(crackBp); crackBp.connect(crackLp); crackLp.connect(crackGain); crackGain.connect(out);
  crackGain.gain.setValueAtTime(0, t);
  crackGain.gain.linearRampToValueAtTime(0.95, t + 0.015);
  crackGain.gain.exponentialRampToValueAtTime(0.0001, t + 0.7);
  crackSrc.start(t); crackSrc.stop(t + 0.75);

  /* 4. Secondary delayed cloud reflection rebound */
  const echoSrc = noiseSource();
  const echoBp = c.createBiquadFilter();
  echoBp.type = "bandpass"; echoBp.frequency.value = 340; echoBp.Q.value = 1.8;
  const echoGain = c.createGain(); echoGain.gain.value = 0;
  echoSrc.connect(echoBp); echoBp.connect(echoGain); echoGain.connect(out);
  const tEcho = t + 0.22;
  echoGain.gain.setValueAtTime(0, tEcho);
  echoGain.gain.linearRampToValueAtTime(0.65, tEcho + 0.02);
  echoGain.gain.exponentialRampToValueAtTime(0.0001, tEcho + 0.85);
  echoSrc.start(tEcho); echoSrc.stop(tEcho + 0.9);

  /* 5. Deep acoustic sub-bass ground & sky rumble tail (35-80Hz) */
  const rumbleSrc = noiseSource();
  const rumbleLp = c.createBiquadFilter();
  rumbleLp.type = "lowpass"; rumbleLp.frequency.value = 110;
  const rumbleGain = c.createGain(); rumbleGain.gain.value = 0;
  rumbleSrc.connect(rumbleLp); rumbleLp.connect(rumbleGain); rumbleGain.connect(out);
  rumbleGain.gain.setValueAtTime(0, t);
  rumbleGain.gain.linearRampToValueAtTime(0.9, t + 0.14);
  rumbleGain.gain.exponentialRampToValueAtTime(0.0001, t + 3.8 + Math.random() * 1.0);
  rumbleSrc.start(t); rumbleSrc.stop(t + 5.0);

  setTimeout(() => {
    try { out.disconnect(); } catch {}
  }, 5200);
}

const BUILDERS = {
  "clear-day": buildClearDay,
  "clear-night": buildClearNight,
  cloudy: buildCloudy,
  rain: (intensity) => buildRain(intensity || 1.0),
  storm: buildStorm,
};

function playWeather(weather, rainIntensity = 1.0) {
  const c = getCtx();
  const prev = current;
  const voice = (BUILDERS[weather] || buildCloudy)(rainIntensity);

  const duckGain = c.createGain();
  duckGain.gain.value = 1.0;

  const gain = c.createGain();
  gain.gain.value = 0.0001;

  voice.out.connect(duckGain);
  duckGain.connect(gain);
  gain.connect(master);
  fadeTo(gain, 1, 1.6);

  current = { stop: voice.stop, gain, duckGain };
  currentWeather = weather;

  if (prev) {
    fadeTo(prev.gain, 0.0001, 1.4);
    setTimeout(() => {
      try { prev.stop(); } catch {}
    }, 1700);
  }
}

const WeatherAudio = {
  enable() {
    const c = getCtx();
    if (c.state === "suspended") c.resume();
    enabled = true;
    fadeTo(master, 0.5, 1.2);
    if (currentWeather) playWeather(currentWeather);
  },
  disable() {
    enabled = false;
    if (master) fadeTo(master, 0.0001, 0.8);
  },
  toggle() {
    if (enabled) this.disable();
    else this.enable();
    return enabled;
  },
  isEnabled() {
    return enabled;
  },
  setWeather(weather, rainIntensity = 1.0) {
    if (weather === currentWeather && current) return;
    currentWeather = weather;
    if (enabled && ctx) playWeather(weather, rainIntensity);
  },
  strikeThunder() {
    playThunderCrack();
  },
  playJetTakeoff() {
    if (!enabled && !ctx) return;
    try {
      const c = getCtx();
      if (c.state === "suspended") c.resume();
      const now = c.currentTime;

      const noise = c.createBufferSource();
      noise.buffer = getNoiseBuffer();
      const bp = c.createBiquadFilter();
      bp.type = "bandpass";
      bp.Q.value = 2.8;
      bp.frequency.setValueAtTime(280, now);
      bp.frequency.exponentialRampToValueAtTime(2200, now + 0.65);
      bp.frequency.exponentialRampToValueAtTime(360, now + 1.45);

      const gain = c.createGain();
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.linearRampToValueAtTime(0.38, now + 0.35);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 1.55);

      noise.connect(bp);
      bp.connect(gain);
      gain.connect(master || c.destination);
      noise.start(now);
      noise.stop(now + 1.6);
    } catch {}
  },
};

export default WeatherAudio;
