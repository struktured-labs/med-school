// Med School web player: nes.wasm (emulator) + copro-worker.js (ms_copro.wasm AI) + bridge.js.
// All asset paths are relative so the folder works from a zip root / any static host.
import { CoproBridge, makeCoproSearch } from './bridge.js';

const FPS = 60.0988;                 // NTSC frame rate
const FRAME_MS = 1000 / FPS;
const MAX_CATCHUP = 4;               // frames per animation tick before we drop time
const W = 256, H = 240;

const $ = id => document.getElementById(id);
const canvas = $('screen');
const ctx = canvas.getContext('2d', { alpha: false });
const image = ctx.createImageData(W, H);
const overlay = $('overlay');
const dbg = $('debug');

// ------------------------------------------------------------------ input
// Pad byte: A=$80 B=$40 Select=$20 Start=$10 Up=$08 Down=$04 Left=$02 Right=$01
const BTN = { A: 0x80, B: 0x40, SELECT: 0x20, START: 0x10, UP: 0x08, DOWN: 0x04, LEFT: 0x02, RIGHT: 0x01 };
const KEYMAP = {
  // P1
  ArrowUp: [0, BTN.UP], ArrowDown: [0, BTN.DOWN], ArrowLeft: [0, BTN.LEFT], ArrowRight: [0, BTN.RIGHT],
  KeyX: [0, BTN.A], KeyZ: [0, BTN.B], Enter: [0, BTN.START], NumpadEnter: [0, BTN.START],
  ShiftLeft: [0, BTN.SELECT], ShiftRight: [0, BTN.SELECT], Space: [0, BTN.SELECT],
  // P2
  KeyI: [1, BTN.UP], KeyK: [1, BTN.DOWN], KeyJ: [1, BTN.LEFT], KeyL: [1, BTN.RIGHT],
  KeyH: [1, BTN.A], KeyG: [1, BTN.B], KeyY: [1, BTN.START], KeyT: [1, BTN.SELECT],
};
const keyState = [0, 0];

// A/B swap option (saved). Default = NES feel: B on the bottom/left face button, A on the right.
const SWAP_KEY = 'medschool.swapAB';
let swapAB = false;
try { swapAB = localStorage.getItem(SWAP_KEY) === '1'; } catch { /* storage blocked (e.g. sandboxed iframe) */ }
const swapBits = v => swapAB ? ((v & ~0xC0) | ((v & 0x80) >> 1) | ((v & 0x40) << 1)) : v;

function padFromGamepad(gp) {
  if (!gp) return 0;
  const b = i => gp.buttons[i] && gp.buttons[i].pressed;
  let v = 0;
  // W3C standard mapping: 0 = bottom, 1 = right, 2 = left, 3 = top face button.
  // NES pad has B on the left and A on the right, so right/top -> A, bottom/left -> B.
  if (b(1) || b(3)) v |= BTN.A;
  if (b(0) || b(2)) v |= BTN.B;
  if (b(8)) v |= BTN.SELECT;
  if (b(9)) v |= BTN.START;
  const ax = gp.axes[0] || 0, ay = gp.axes[1] || 0, dz = 0.5;
  if (b(12) || ay < -dz) v |= BTN.UP;
  if (b(13) || ay > dz) v |= BTN.DOWN;
  if (b(14) || ax < -dz) v |= BTN.LEFT;
  if (b(15) || ax > dz) v |= BTN.RIGHT;
  // the cart treats opposite directions as noise; drop them like a real d-pad can't send them
  if ((v & 0x0C) === 0x0C) v &= ~0x0C;
  if ((v & 0x03) === 0x03) v &= ~0x03;
  return v;
}

function readPads() {
  const pads = (navigator.getGamepads ? Array.from(navigator.getGamepads()) : []).filter(g => g && g.connected);
  return [swapBits(keyState[0] | padFromGamepad(pads[0])), swapBits(keyState[1] | padFromGamepad(pads[1]))];
}

// ------------------------------------------------------------------ audio
let audio = null;     // { ctx, push(Float32Array) }
async function startAudio(rate) {
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return null;
  let ac;
  try { ac = new AC({ sampleRate: rate, latencyHint: 'interactive' }); } catch { ac = new AC(); }
  // resample (linear) if the browser refused the emulator's rate
  const ratio = rate / ac.sampleRate;
  let phase = 0, prev = 0;
  const resample = src => {
    if (ratio === 1) return src;
    const out = [];
    while (phase < src.length) {
      const i = Math.floor(phase), f = phase - i;
      const a = i === 0 ? prev : src[i - 1], b = src[i];
      out.push(a + (b - a) * f);
      phase += ratio;
    }
    phase -= src.length; prev = src[src.length - 1];
    return Float32Array.from(out);
  };
  if (ac.audioWorklet) {
    try {
      await ac.audioWorklet.addModule('audio-worklet.js');
      const node = new AudioWorkletNode(ac, 'emu-sink', { numberOfInputs: 0, outputChannelCount: [1] });
      node.connect(ac.destination);
      await ac.resume();
      return { ctx: ac, kind: 'worklet', push: s => { const r = resample(s); node.port.postMessage(r, [r.buffer]); } };
    } catch (e) { console.warn('AudioWorklet unavailable, using ScriptProcessor', e); }
  }
  // fallback: ScriptProcessor (deprecated but universal)
  const q = []; let qpos = 0, last = 0, x1 = 0, y1 = 0;
  const sp = ac.createScriptProcessor(1024, 0, 1);
  sp.onaudioprocess = e => {
    const out = e.outputBuffer.getChannelData(0);
    for (let i = 0; i < out.length; i++) {
      if (q.length) { last = q[0][qpos++]; if (qpos >= q[0].length) { q.shift(); qpos = 0; } }
      const y = last - x1 + 0.995 * y1; x1 = last; y1 = y; out[i] = y * 0.9;
    }
  };
  sp.connect(ac.destination);
  await ac.resume();
  return { ctx: ac, kind: 'scriptprocessor', push: s => { q.push(resample(s)); while (q.length > 8) q.shift(); } };
}

// ------------------------------------------------------------------ boot
async function fetchBytes(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r.arrayBuffer();
}

let X = null, bridge = null, worker = null, running = false, showDebug = false;
const view = { fb: null, audio: null, buf: null };

async function boot() {
  const [nesBytes, romBytes] = await Promise.all([fetchBytes('nes.wasm'), fetchBytes('med-school.nes')]);
  const { instance } = await WebAssembly.instantiate(nesBytes, {});
  X = instance.exports;
  const rom = new Uint8Array(romBytes);
  const p = X.alloc_rom(rom.length);
  new Uint8Array(X.memory.buffer, p, rom.length).set(rom);
  const rc = X.load_rom(p, rom.length);
  if (rc !== 0) throw new Error(`load_rom failed (${rc})`);
  // debugging aid (console): msDebug.ram(0x14), msDebug.frame()
  window.msDebug = { ram: a => X.ram_read(a), frame: () => X.frame_count() };

  // coprocessor: Web Worker; falls back to a main-thread search if workers are unavailable
  let syncSearch = null;
  const dispatch = (w, seq, req, style) => {
    if (worker) worker.postMessage({ w, seq, req, style }, [req.buffer]);
    else if (syncSearch) { const t0 = performance.now(); const r = syncSearch(req, style); bridge.answer(w, seq, r.out, r.nodes, performance.now() - t0); }
  };
  bridge = new CoproBridge(instance, dispatch);
  window.msStats = bridge.stats;
  try {
    worker = new Worker('copro-worker.js');
    worker.onmessage = e => {
      const m = e.data;
      if (m.error) { console.error('copro worker:', m.error); bridge.stats.workerError = m.error; return; }
      if (m.ready) { bridge.stats.worker = 'ready'; return; }
      bridge.answer(m.w, m.seq, m.out, m.nodes, m.ms);
    };
    worker.onerror = e => { console.error('copro worker error', e); bridge.stats.workerError = e.message || 'error'; };
  } catch (e) {
    console.warn('Worker unavailable, running the copro search on the main thread', e);
    worker = null;
    syncSearch = await makeCoproSearch(await fetchBytes('ms_copro.wasm'));
    bridge.stats.worker = 'main-thread';
  }
}

function emulateFrame(pads) {
  window.msLastPads = pads;   // debug/test hook
  X.set_pad(0, pads[0]);
  X.set_pad(1, pads[1]);
  X.step_frame();
  bridge.poll();
  const n = X.audio_pull(4096);
  if (audio && n) audio.push(new Float32Array(X.memory.buffer, X.audio_ptr(), n).slice());
}

function draw() {
  image.data.set(new Uint8Array(X.memory.buffer, X.framebuffer_ptr(), W * H * 4));
  ctx.putImageData(image, 0, 0);
}

let last = 0, acc = 0, fpsFrames = 0, fpsT0 = 0, fps = 0;
function tick(now) {
  if (!running) return;
  requestAnimationFrame(tick);
  if (!last) last = now;
  acc += now - last;
  last = now;
  if (acc > FRAME_MS * MAX_CATCHUP) acc = FRAME_MS;   // tab was hidden / long stall: don't fast-forward
  let stepped = 0;
  while (acc >= FRAME_MS) {
    emulateFrame(readPads());
    acc -= FRAME_MS;
    stepped++;
  }
  if (stepped) draw();
  fpsFrames += stepped;
  if (now - fpsT0 >= 1000) { fps = fpsFrames * 1000 / (now - fpsT0); fpsFrames = 0; fpsT0 = now; }
  if (showDebug) {
    const s = bridge.stats;
    dbg.textContent = `emu ${fps.toFixed(1)} fps | copro gos ${s.gos} ans ${s.answers} stale ${s.stale} ` +
      `| ${s.avgMs.toFixed(1)}/${s.maxMs.toFixed(1)} ms avg/max | lat ${s.avgLatFrames.toFixed(1)}/${s.maxLatFrames} fr | nodes ${s.lastNodes} (max ${s.maxNodes}) ` +
      `| worker ${s.worker || 'loading'}${s.workerError ? ' ERR ' + s.workerError : ''} | audio ${audio ? audio.kind + ' ' + audio.ctx.sampleRate + 'Hz' : 'off'}`;
  }
}

async function start() {
  if (running) return;
  running = true;
  overlay.classList.add('hidden');
  try { audio = await startAudio(X.audio_rate()); } catch (e) { console.warn('audio failed', e); audio = null; }
  last = 0; acc = 0; fpsT0 = performance.now();
  requestAnimationFrame(tick);
  canvas.focus();
}

// ------------------------------------------------------------------ swap A/B + fullscreen UI
const swapBox = $('swapab');
function applySwapUI() {
  swapBox.checked = swapAB;
  $('k1ab').textContent = swapAB ? 'Z / X' : 'X / Z';
  $('k2ab').textContent = swapAB ? 'G / H' : 'H / G';
}
swapBox.addEventListener('change', () => {
  swapAB = swapBox.checked;
  try { localStorage.setItem(SWAP_KEY, swapAB ? '1' : '0'); } catch { /* ignore */ }
  applySwapUI();
  canvas.focus();
});
applySwapUI();
window.msSwapAB = () => swapAB;

const wrap = $('wrap');
const fsElement = () => document.fullscreenElement || document.webkitFullscreenElement || null;
function layout() {
  if (fsElement() === wrap) {
    // largest integer scale that fits; fall back to fractional (aspect kept) on tiny screens
    const fit = Math.min(window.innerWidth / W, window.innerHeight / H);
    const s = fit >= 1 ? Math.floor(fit) : fit;
    canvas.style.width = `${W * s}px`;
    canvas.style.height = `${H * s}px`;
  } else {
    canvas.style.width = '';
    canvas.style.height = '';
  }
}
async function toggleFullscreen() {
  try {
    if (fsElement()) {
      await (document.exitFullscreen ? document.exitFullscreen() : document.webkitExitFullscreen());
    } else if (wrap.requestFullscreen) {
      await wrap.requestFullscreen({ navigationUI: 'hide' });
    } else if (wrap.webkitRequestFullscreen) {
      wrap.webkitRequestFullscreen();
    } else {
      throw new Error('Fullscreen API unavailable');
    }
  } catch (e) {
    console.warn('fullscreen failed (the embedding page may not allow it):', e);
  }
  canvas.focus();
}
document.addEventListener('fullscreenchange', layout);
document.addEventListener('webkitfullscreenchange', layout);
window.addEventListener('resize', layout);
$('fsbtn').addEventListener('click', () => { toggleFullscreen(); if (!running && X) start(); });
window.msFullscreen = { toggle: toggleFullscreen, active: () => fsElement() === wrap };

// ------------------------------------------------------------------ events
window.addEventListener('keydown', e => {
  if (e.code === 'Backquote' || e.code === 'F2') {
    showDebug = !showDebug;
    dbg.classList.toggle('hidden', !showDebug);
    e.preventDefault();
    return;
  }
  if (e.code === 'KeyF' && !e.ctrlKey && !e.metaKey && !e.altKey) {
    e.preventDefault();
    toggleFullscreen();
    if (!running && X) start();
    return;
  }
  if (!running && X) { start(); }
  const m = KEYMAP[e.code];
  if (m) { keyState[m[0]] |= m[1]; e.preventDefault(); }
});
window.addEventListener('keyup', e => {
  const m = KEYMAP[e.code];
  if (m) { keyState[m[0]] &= ~m[1]; e.preventDefault(); }
});
window.addEventListener('blur', () => { keyState[0] = keyState[1] = 0; });
overlay.addEventListener('click', () => X && start());
canvas.addEventListener('click', () => X && start());
window.addEventListener('gamepadconnected', e => console.log('gamepad', e.gamepad.index, e.gamepad.id));
document.addEventListener('visibilitychange', () => {
  if (audio && audio.ctx) (document.hidden ? audio.ctx.suspend() : audio.ctx.resume()).catch(() => {});
});
// any later click/key resumes audio if the browser kept it suspended (e.g. started from a gamepad)
const resumeAudio = () => { if (audio && audio.ctx.state !== 'running' && !document.hidden) audio.ctx.resume().catch(() => {}); };
window.addEventListener('pointerdown', resumeAudio);
window.addEventListener('keydown', resumeAudio);

// a gamepad button also dismisses the overlay (audio may need a click/key afterwards)
function waitForPad() {
  if (running) return;
  if (X && readPads().some(v => v)) { start(); return; }
  requestAnimationFrame(waitForPad);
}

boot().then(() => {
  overlay.querySelector('.msg').textContent = 'Click or press a key to start';
  // first frame behind the overlay so the page is not blank
  emulateFrame([0, 0]);
  draw();
  waitForPad();
}).catch(e => {
  console.error(e);
  overlay.querySelector('.msg').textContent = `Failed to load: ${e.message}` +
    (location.protocol === 'file:' ? ' (open it through a web server, not file://)' : '');
});
