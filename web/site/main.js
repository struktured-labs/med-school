// Med School web player: nes.wasm (emulator) + copro-worker.js (ms_copro.wasm AI) + bridge.js.
// All asset paths are relative so the folder works from a zip root / any static host.
import { CoproBridge, makeCoproSearch } from './bridge.js';
import { createPacer } from './pacing.js';
import { COMBO, bindingForEvent, createPadSlots, combinePads, createKeyTracker } from './input.js';

const pacer = createPacer();         // NTSC 60.0988 Hz emulation locked to the display refresh when it matches (pacing.js)
let pacerHz = 0;
const W = 256, H = 240;

const $ = id => document.getElementById(id);
const canvas = $('screen');
const ctx = canvas.getContext('2d', { alpha: false });
const image = ctx.createImageData(W, H);
const overlay = $('overlay');
const dbg = $('debug');

// ------------------------------------------------------------------ input
// Pad byte: A=$80 B=$40 Select=$20 Start=$10 Up=$08 Down=$04 Left=$02 Right=$01
const keys = createKeyTracker();
const padSlots = createPadSlots();
let resetHold = 0;          // page Reset button: inject the NES soft-reset chord, then release

const SWAP_KEY = 'medschool.swapAB';
let swapAB = false;
try { swapAB = localStorage.getItem(SWAP_KEY) === '1'; } catch { /* storage blocked (e.g. sandboxed iframe) */ }

function pollGamepads() {
  const list = navigator.getGamepads ? navigator.getGamepads() : [];
  return padSlots.update(list);
}

// Soft-reset chord (Select+Start+A+B): SR_HOLD is 30 frames, plus a 5-frame
// bounce grace. After the ROM hits the threshold it blanks the PPU and spins
// until both ports read 0; that wait happens inside the same step_frame whose
// pads are still the chord, so we must then hold a clean release for several
// frames (not just one) or the screen can stay black until another click.
const RESET_HOLD = 42;
const RESET_RELEASE = 12;

function readPads(consumeKeys = true) {
  const ks = consumeKeys ? keys.consume() : keys.snapshot();
  let pads = combinePads(ks, pollGamepads(), swapAB);
  if (resetHold > 0) {
    pads = resetHold > RESET_RELEASE ? [pads[0] | COMBO, pads[1]] : [0, 0];
    resetHold--;
  }
  return pads;
}

function requestReset() {
  // Prefer the wasm console reset: it jumps to the reset vector immediately,
  // re-enables the PPU through the game's enter_title/screen_on path, and
  // avoids the in-ROM "wait for every button released" spin that can hang a
  // frame (and show a black canvas) when pads still hold the chord.
  if (X && typeof X.reset === 'function') {
    resetHold = 0;
    X.reset();
    for (let i = 0; i < 8; i++) emulateFrame([0, 0]);
    try { draw(); } catch { /* emulator not fully booted */ }
  } else {
    resetHold = RESET_HOLD + RESET_RELEASE;
  }
  focusGame();
}

// ------------------------------------------------------------------ audio
let audio = null;     // { ctx, push(Float32Array) }
async function startAudio(rate) {
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return null;
  let ac;
  try { ac = new AC({ sampleRate: rate, latencyHint: 'interactive' }); } catch { ac = new AC(); }
  // resample (linear) if the browser refused the emulator's rate
  const baseRatio = rate / ac.sampleRate;
  let speed = 1;                      // emulated frames/s over 60.0988: when video is locked to a 60.00 Hz display the
                                      // emulator makes 0.16% fewer samples; stretch them so the queue never starves
  let phase = 0, prev = 0;
  const resample = src => {
    const ratio = baseRatio * speed;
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
      return { ctx: ac, kind: 'worklet', setSpeed: v => { speed = v; }, push: s => { const r = resample(s); node.port.postMessage(r, [r.buffer]); } };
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
  return { ctx: ac, kind: 'scriptprocessor', setSpeed: v => { speed = v; }, push: s => { q.push(resample(s)); while (q.length > 8) q.shift(); } };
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
  window.msDebug = { pacer: () => pacer.mode + ' ' + pacer.stepHz().toFixed(3), ram: a => X.ram_read(a), frame: () => X.frame_count(), running: () => running, keys: () => keys.snapshot() };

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

let fpsFrames = 0, fpsT0 = 0, fps = 0;
function tick(now) {
  if (!running) return;
  requestAnimationFrame(tick);
  const stepped = pacer.tick(now);
  for (let i = 0; i < stepped; i++) emulateFrame(readPads());
  const hz = pacer.stepHz();
  if (audio && audio.setSpeed && Math.abs(hz - pacerHz) > 0.01) { pacerHz = hz; audio.setSpeed(hz / 60.0988); }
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
  pacer.reset(); pacerHz = 0; fpsT0 = performance.now();
  requestAnimationFrame(tick);
  focusGame();
  // Audio can take a moment (or be blocked); don't leave the canvas black meanwhile.
  try { audio = await startAudio(X.audio_rate()); } catch (e) { console.warn('audio failed', e); audio = null; }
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
  focusGame();
});
applySwapUI();
window.msSwapAB = () => swapAB;
window.msRequestReset = requestReset;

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
  focusGame();
}
document.addEventListener('fullscreenchange', layout);
document.addEventListener('webkitfullscreenchange', layout);
window.addEventListener('resize', layout);
$('fsbtn').addEventListener('click', () => {
  toggleFullscreen();
  if (!running && X) start();
  // button takes focus on click; give it back so later keys reach the game
  queueMicrotask(focusGame);
  requestAnimationFrame(focusGame);
});
const rst = $('rstbtn');
if (rst) rst.addEventListener('click', () => {
  const go = (!running && X) ? start() : Promise.resolve();
  Promise.resolve(go).then(() => { requestReset(); focusGame(); });
  queueMicrotask(focusGame);
  requestAnimationFrame(focusGame);
});
window.msFullscreen = { toggle: toggleFullscreen, active: () => fsElement() === wrap };

// ------------------------------------------------------------------ events
// Itch embeds (and some in-car browsers) often deliver keys only after the iframe /
// canvas actually has focus. Capture on document, focus the canvas on any pointer
// down inside the page, and accept both e.code and e.key (Enter included).
function focusGame() {
  try { window.focus(); } catch { /* ignore */ }
  if (canvas) canvas.focus();
}

function onKeyDown(e) {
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
  const m = keys.down(e);
  if (m) { e.preventDefault(); focusGame(); }
}
function onKeyUp(e) {
  const m = keys.up(e);
  if (m) e.preventDefault();
}

// Listen on document, window, and the canvas (capture). The same Event is
// applied once via WeakSet in the key tracker. inc6 used document only and
// cleared keys synchronously on blur; in an itch iframe a real Enter can
// blur the game window in the same tick and wipe Start before the next frame.
document.addEventListener('keydown', onKeyDown, true);
document.addEventListener('keyup', onKeyUp, true);
window.addEventListener('keydown', onKeyDown, true);
window.addEventListener('keyup', onKeyUp, true);
canvas.addEventListener('keydown', onKeyDown, true);
canvas.addEventListener('keyup', onKeyUp, true);

window.addEventListener('blur', () => {
  // In an OOPIF, hasFocus() can be briefly false during in-page focus shifts.
  // Only drop held keys, and keep a just-tapped latch until the next frame.
  setTimeout(() => {
    if (document.hidden) { keys.clearHeld(); return; }
    if (!document.hasFocus() && document.activeElement === document.body) keys.clearHeld();
    else if (!document.hasFocus() && document.activeElement !== canvas) {
      // iframe lost focus to the parent page: release held keys, keep latch
      keys.clearHeld();
    }
  }, 80);
});
const onPointer = ev => {
  // Chrome clicks (Reset/Fullscreen) steal focus; those handlers refocus.
  // Anything else (canvas, overlay, empty page) focuses the game immediately.
  if (ev.target && ev.target.closest && ev.target.closest('#bar')) {
    return;
  }
  focusGame();
  if (!running && X) start();
};
document.addEventListener('pointerdown', onPointer, true);
overlay.addEventListener('click', () => { focusGame(); X && start(); });
canvas.addEventListener('click', () => { focusGame(); X && start(); });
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
  if (X && readPads(false).some(v => v)) { start(); return; }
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
