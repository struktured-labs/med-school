// Headless smoke test for the web build (node >= 18, no browser):
//   node web/test/smoke.mjs [frames] [--poke]
// Loads web/site/nes.wasm + ms_copro.wasm, boots web/site/med-school.nes, goes title -> menu
// with real button presses, picks "1P vs CPU" with RIGHT on the mode row (or pokes the menu
// RAM with --poke), starts a game and plays it with a simple P1 input pattern while the copro
// bridge (same code as the page, web/site/bridge.js) serves the CPU's mailbox. Answers are
// delivered LAT frames after GO to mimic the Web Worker / FPGA latency.
// Then repeats with "CPU vs CPU" (both windows). Writes web/test/out/*.png; exits non-zero on a failed check.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { CoproBridge, makeCoproSearch } from '../site/bridge.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const site = path.join(here, '..', 'site');
const outDir = path.join(here, 'out');
const FRAMES = parseInt(process.argv.find(a => /^\d+$/.test(a)) ?? '1200', 10);
const POKE = process.argv.includes('--poke');
const LAT = parseInt(process.env.LAT ?? '3', 10);

// ---- labels (ca65 "al ADDR .name"; per-player names appear twice, lower = P1)
const L = {};
for (const line of fs.readFileSync(path.join(here, 'medschool.labels.ref'), 'utf8').split('\n')) {
  const m = /^al ([0-9A-Fa-f]+) \.(\S+)/.exec(line);
  if (m) (L[m[2]] ??= []).push(parseInt(m[1], 16));
}
for (const k in L) L[k].sort((a, b) => a - b);
const lab = (name, p = 0) => L[name][p];

// RGBA framebuffer -> PNG (no deps); returns the number of distinct colours (blank-screen check)
const crcT = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc = b => { let c = -1; for (const v of b) c = crcT[(c ^ v) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
const chunk = (t, d) => {
  const len = Buffer.alloc(4); len.writeUInt32BE(d.length);
  const td = Buffer.concat([Buffer.from(t), d]);
  const c = Buffer.alloc(4); c.writeUInt32BE(crc(td));
  return Buffer.concat([len, td, c]);
};
function png(X, file) {
  const fb = new Uint8Array(X.memory.buffer, X.framebuffer_ptr(), 256 * 240 * 4);
  const raw = Buffer.alloc(1025 * 240);
  for (let y = 0; y < 240; y++) Buffer.from(fb.buffer, fb.byteOffset + y * 1024, 1024).copy(raw, y * 1025 + 1);
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(256, 0); ihdr.writeUInt32BE(240, 4); ihdr[8] = 8; ihdr[9] = 6;
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(path.join(outDir, file), Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
  const seen = new Set();
  for (let i = 0; i < fb.length; i += 4) seen.add((fb[i] << 16) | (fb[i + 1] << 8) | fb[i + 2]);
  return seen.size;
}

const checks = [];
const check = (name, ok, info = '') => { checks.push({ name, ok }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${info ? '  ' + info : ''}`); };
const START = 0x10, RIGHT = 0x01, DOWN = 0x04, LEFT = 0x02, A = 0x80;
const MODE = lab('mode');
const nesBytes = fs.readFileSync(path.join(site, 'nes.wasm'));
const rom = fs.readFileSync(path.join(site, 'med-school.nes'));
const search = await makeCoproSearch(fs.readFileSync(path.join(site, 'ms_copro.wasm')));

async function scenario(tag, cfgMode, p1Input) {
  console.log(`\n=== ${tag} ===`);
  const { instance: emu } = await WebAssembly.instantiate(nesBytes, {});
  const X = emu.exports;
  const romPtr = X.alloc_rom(rom.length);
  new Uint8Array(X.memory.buffer, romPtr, rom.length).set(rom);
  const rc = X.load_rom(romPtr, rom.length);
  if (rc !== 0) throw new Error(`load_rom failed: ${rc}`);

  // copro: synchronous search, answer delivered LAT frames after GO
  const queue = [];
  let nonzeroNodes = 0;
  const reqLog = [];
  const bridge = new CoproBridge(emu, (w, seq, req, style) => {
    const t0 = performance.now();
    const { out, nodes } = search(req, style);
    const ms = performance.now() - t0;
    if (nodes > 0) nonzeroNodes++;
    if (reqLog.length < 3) reqLog.push({ w, seq, style: style.toString(16), regs: Array.from(req.slice(128)).map(b => b.toString(16)), out, nodes });
    queue.push({ due: X.frame_count() + LAT, w, seq, out, nodes, ms });
  });

  let audioSamples = 0;
  const ram = a => X.ram_read(a);
  const frame = (p1 = 0, p2 = 0) => {
    X.set_pad(0, p1); X.set_pad(1, p2);
    X.step_frame();
    bridge.poll();
    for (let i = queue.length - 1; i >= 0; i--) {
      if (queue[i].due <= X.frame_count()) {
        const q = queue.splice(i, 1)[0];
        bridge.answer(q.w, q.seq, q.out, q.nodes, q.ms);
      }
    }
    audioSamples += X.audio_pull(8192);
  };
  const run = (n, p1 = 0, p2 = 0) => { for (let i = 0; i < n; i++) frame(p1, p2); };
  const press = (btn, hold = 2, gap = 6) => { run(hold, btn); run(gap); };
  const shot = file => png(X, `${tag}_${file}`);

  // boot to title
  run(60);
  const titleColours = shot('title.png');
  check(`[${tag}] title screen drawn`, titleColours > 3, `${titleColours} colours, mode=${ram(MODE)}`);
  check(`[${tag}] copro detected (copro_ok == 3)`, ram(lab('copro_ok')) === 3, `copro_ok=${ram(lab('copro_ok'))}`);
  // title -> menu (real press)
  press(START, 2, 20);
  check(`[${tag}] menu reached by START`, ram(MODE) === 1, `mode=${ram(MODE)}`);
  if (POKE) X.ram_write(0x0305, cfgMode);           // cfg_mode
  else for (let i = 0; i < cfgMode; i++) press(RIGHT); // mode row: 1P -> 1P vs CPU -> 2P -> CPU vs CPU
  check(`[${tag}] mode row = ${cfgMode}`, ram(0x0305) === cfgMode, `cfg_mode=${ram(0x0305)} level=${ram(0x0300)} speed=${ram(0x0301)}${POKE ? ' (poked)' : ' (RIGHT presses)'}`);
  run(10);
  shot('menu.png');
  press(START, 2, 4);
  let t = 0;
  while (ram(MODE) !== 2 && t++ < 600) frame();
  check(`[${tag}] game started (mode == 2)`, ram(MODE) === 2, `after ${t} frames`);

  const boards0 = Array.from({ length: 256 }, (_, i) => ram(0x400 + i));
  for (let f = 0; f < FRAMES; f++) {
    frame(p1Input(f), 0);
    if (f === 300) shot('game_300.png');
  }
  const gameColours = shot('game_last.png');
  const changed = base => Array.from({ length: 128 }, (_, i) => ram(base + i)).filter((v, i) => v !== boards0[base - 0x400 + i]).length;

  const s = bridge.stats;
  console.log('request samples:', JSON.stringify(reqLog));
  console.log(`copro: gos=${s.gos} searches=${s.searches} answers=${s.answers} stale=${s.stale} ` +
    `per-window gos=[${s.perWindow.map(p => p.gos)}] answers=[${s.perWindow.map(p => p.answers)}] ` +
    `avg=${s.avgMs.toFixed(2)}ms max=${s.maxMs.toFixed(2)}ms nodes(total)=${s.nodes} maxNodes=${s.maxNodes} nonzero-node searches=${nonzeroNodes}`);
  console.log(`frames=${X.frame_count()} audio=${audioSamples} samples (${X.audio_rate()} Hz, ${(audioSamples / X.frame_count()).toFixed(1)}/frame) mode=${ram(MODE)} colours=${gameColours}`);
  const cpuWins = cfgMode === 3 ? [0, 1] : [1];
  for (const w of cpuWins) {
    check(`[${tag}] window ${w} got GOs`, s.perWindow[w].gos > 3, `${s.perWindow[w].gos}`);
    check(`[${tag}] CPU board ${w} changed`, changed(0x400 + w * 0x100) > 0, `${changed(0x400 + w * 0x100)} cells`);
  }
  if (cfgMode === 1) check(`[${tag}] no GOs from human window 0`, s.perWindow[0].gos === 0, `${s.perWindow[0].gos}`);
  check(`[${tag}] answers delivered`, s.answers > 3 && s.answers + s.stale >= s.gos - 2, `${s.answers}/${s.gos} stale=${s.stale}`);
  check(`[${tag}] searches had nonzero nodes`, nonzeroNodes > 0, `${nonzeroNodes}/${s.searches}`);
  check(`[${tag}] audio ~734 samples/frame`, Math.abs(audioSamples / X.frame_count() - 733.8) < 3);
}

// P1 human stand-in: each ~45-frame block holds LEFT or RIGHT for a random 0-30 frames, then soft-drops
let seed = 12345;
const rnd = () => (seed = (seed * 1103515245 + 12345) >>> 0) / 2 ** 32;
let dir = 0, hold = 0;
const p1Spread = f => {
  const k = f % 45;
  if (k === 0) { dir = rnd() < 0.5 ? LEFT : RIGHT; hold = Math.floor(rnd() * 30); }
  if (k === 2 && rnd() < 0.5) return A;
  return k < hold ? dir : k > 38 ? DOWN : 0;
};
await scenario('1p_vs_cpu', 1, p1Spread);
await scenario('cpu_vs_cpu', 3, () => 0);
const failed = checks.filter(c => !c.ok).length;
console.log(`\n${checks.length - failed}/${checks.length} checks passed; PNGs in ${path.relative(process.cwd(), outDir)}/`);
process.exit(failed ? 1 : 0);
