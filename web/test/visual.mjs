// Headless visual/audio/top-out probe for a Med School ROM (node >= 18, no browser):
//   node web/test/visual.mjs [--rom path.nes] [--labels path.labels] [--tag name] [--only a,b,...]
// Defaults: web/site/med-school.nes + web/test/medschool.labels.ref, tag "cur".
// Sections (all by default):
//   screens   title / menu / 1P HUD screenshots            -> out/<tag>_{title,menu,hud}.png
//   capsules  frozen board with same-colour neighbours     -> out/<tag>_capsules.png + _zoom.png (4x bottle crop)
//   audio     song id + 10 s WAV on the title and in game  -> out/<tag>_{title,battle}.wav, chroma similarity
//   topout    1P: spawn cells blocked; per-frame timeline of state / spawn-cell pixels / neck sprites (+ _danger.png)
//   garbage   1P vs CPU: garbage delivered into a blocked spawn column; frames it is visible before the loss
//   versus    1P vs CPU: P1 tops out -> round-over HUD     -> out/<tag>_vs_lose.png
// Writes out/<tag>_report.json. Exits non-zero only if the ROM fails to load.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { CoproBridge, makeCoproSearch } from '../site/bridge.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const site = path.join(here, '..', 'site');
const outDir = path.join(here, 'out');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const ROM = arg('--rom', path.join(site, 'med-school.nes'));
const LABELS = arg('--labels', path.join(here, 'medschool.labels.ref'));
const TAG = arg('--tag', 'cur');
const ONLY = arg('--only', 'screens,capsules,audio,topout,garbage,versus').split(',');
fs.mkdirSync(outDir, { recursive: true });

const L = {};
for (const line of fs.readFileSync(LABELS, 'utf8').split('\n')) {
  const m = /^al ([0-9A-Fa-f]+) \.(\S+)/.exec(line);
  if (m) (L[m[2]] ??= []).push(parseInt(m[1], 16));
}
for (const k in L) L[k].sort((a, b) => a - b);
const lab = (name, p = 0) => { if (!L[name]) throw new Error(`label ${name} missing`); return L[name][p]; };

// ---- PNG
const crcT = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc = b => { let c = -1; for (const v of b) c = crcT[(c ^ v) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
const chunk = (t, d) => {
  const len = Buffer.alloc(4); len.writeUInt32BE(d.length);
  const td = Buffer.concat([Buffer.from(t), d]);
  const c = Buffer.alloc(4); c.writeUInt32BE(crc(td));
  return Buffer.concat([len, td, c]);
};
function writePng(rgba, w, h, file) {
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) Buffer.from(rgba.buffer, rgba.byteOffset + y * w * 4, w * 4).copy(raw, y * (w * 4 + 1) + 1);
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 6;
  fs.writeFileSync(path.join(outDir, file), Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
}
const fbCopy = X => new Uint8Array(new Uint8Array(X.memory.buffer, X.framebuffer_ptr(), 256 * 240 * 4));
function crop(fb, x0, y0, w, h, s) {
  const o = new Uint8Array(w * s * h * s * 4);
  for (let y = 0; y < h * s; y++) for (let x = 0; x < w * s; x++) {
    const si = ((y0 + Math.floor(y / s)) * 256 + x0 + Math.floor(x / s)) * 4, di = (y * w * s + x) * 4;
    o[di] = fb[si]; o[di + 1] = fb[si + 1]; o[di + 2] = fb[si + 2]; o[di + 3] = 255;
  }
  return o;
}
// ---- WAV (16-bit mono, DC removed)
function writeWav(samples, rate, file) {
  let mean = 0; for (const v of samples) mean += v; mean /= samples.length || 1;
  const b = Buffer.alloc(44 + samples.length * 2);
  b.write('RIFF', 0); b.writeUInt32LE(36 + samples.length * 2, 4); b.write('WAVE', 8); b.write('fmt ', 12);
  b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(rate, 24);
  b.writeUInt32LE(rate * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(samples.length * 2, 40);
  samples.forEach((v, i) => b.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round((v - mean) * 40000))), 44 + i * 2));
  fs.writeFileSync(path.join(outDir, file), b);
}
// ---- chroma (pitch-class energy) via radix-2 FFT on 8192-sample windows
function fft(re, im) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) { let bit = n >> 1; for (; j & bit; bit >>= 1) j ^= bit; j ^= bit; if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; } }
  for (let len = 2; len <= n; len <<= 1) {
    const a = -2 * Math.PI / len, wr = Math.cos(a), wi = Math.sin(a);
    for (let i = 0; i < n; i += len) { let cr = 1, ci = 0;
      for (let k = 0; k < len / 2; k++) { const ur = re[i + k], ui = im[i + k], xr = re[i + k + len / 2] * cr - im[i + k + len / 2] * ci, xi = re[i + k + len / 2] * ci + im[i + k + len / 2] * cr;
        re[i + k] = ur + xr; im[i + k] = ui + xi; re[i + k + len / 2] = ur - xr; im[i + k + len / 2] = ui - xi; const t = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = t; } }
  }
}
function chroma(s, rate) {
  const N = 8192, c = new Float64Array(12);
  for (let o = 0; o + N <= s.length; o += N) {
    const re = new Float64Array(N), im = new Float64Array(N);
    for (let i = 0; i < N; i++) re[i] = s[o + i] * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / N));
    fft(re, im);
    for (let k = 1; k < N / 2; k++) { const f = k * rate / N; if (f < 60 || f > 2000) continue;
      c[((Math.round(12 * Math.log2(f / 440)) + 9) % 12 + 12) % 12] += re[k] * re[k] + im[k] * im[k]; }
  }
  const n = Math.hypot(...c) || 1; return Array.from(c, v => v / n);
}
const cos = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
// 64 log-spaced bands (60 Hz - 4 kHz) per video frame (hop 735, window 2048), L2-normalised; null = near silence
function bands(s) {
  const N = 2048, H = 735, out = [];
  for (let o = 0; o + N <= s.length; o += H) {
    const re = new Float64Array(N), im = new Float64Array(N);
    for (let i = 0; i < N; i++) re[i] = s[o + i] * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / N));
    fft(re, im);
    const b = new Float64Array(64);
    for (let k = 1; k < N / 2; k++) { const f = k * 44100 / N; if (f < 60 || f >= 4000) continue;
      b[Math.floor(64 * Math.log(f / 60) / Math.log(4000 / 60))] += Math.hypot(re[k], im[k]); }
    const n = Math.hypot(...b); out.push(n < 1 ? null : Array.from(b, v => v / n));
  }
  return out;
}
// best mean cosine over time lags (|lag| <= 400 frames, >= 120 non-silent aligned frames): 1 = same music
function alignedSim(a, b) {
  const A = bands(a), B = bands(b); let best = { sim: 0, lag: 0 };
  for (let lag = -400; lag <= 400; lag++) {
    let s = 0, n = 0;
    for (let i = 0; i < A.length; i++) { const j = i + lag; if (j < 0 || j >= B.length || !A[i] || !B[j]) continue; s += cos(A[i], B[j]); n++; }
    if (n >= 120 && s / n > best.sim) best = { sim: +(s / n).toFixed(3), lag, frames: n };
  }
  return best;
}

const START = 0x10, RIGHT = 0x01, DOWN = 0x04;
const nesBytes = fs.readFileSync(path.join(site, 'nes.wasm'));
const rom = fs.readFileSync(ROM);
const search = await makeCoproSearch(fs.readFileSync(path.join(site, 'ms_copro.wasm')));

async function boot() {
  const { instance } = await WebAssembly.instantiate(nesBytes, {});
  const X = instance.exports;
  const p = X.alloc_rom(rom.length);
  new Uint8Array(X.memory.buffer, p, rom.length).set(rom);
  if (X.load_rom(p, rom.length) !== 0) { console.error('load_rom failed'); process.exit(2); }
  const queue = [];
  const bridge = new CoproBridge(instance, (w, seq, req, style) => {
    const { out, nodes } = search(req, style);
    queue.push({ due: X.frame_count() + 2, w, seq, out, nodes });
  });
  const E = { X, audio: null, pre: null };
  E.ram = a => X.ram_read(a);
  E.poke = (a, v) => X.ram_write(a, v);
  E.frame = (p1 = 0, p2 = 0) => {
    if (E.pre) E.pre();
    X.set_pad(0, p1); X.set_pad(1, p2); X.step_frame();
    bridge.poll();
    for (let i = queue.length - 1; i >= 0; i--) if (queue[i].due <= X.frame_count()) { const q = queue.splice(i, 1)[0]; bridge.answer(q.w, q.seq, q.out, q.nodes, 0); }
    const n = X.audio_pull(8192);
    if (E.audio) E.audio.push(...new Float32Array(X.memory.buffer, X.audio_ptr(), n));
  };
  E.run = (n, p1 = 0, p2 = 0) => { for (let i = 0; i < n; i++) E.frame(p1, p2); };
  E.press = (b, hold = 2, gap = 8) => { E.run(hold, b); E.run(gap); };
  E.shot = file => { const fb = fbCopy(X); writePng(fb, 256, 240, file); return fb; };
  E.toGame = (mode = 0) => {
    E.run(60); E.press(START, 2, 20);
    for (let i = 0; i < mode; i++) E.press(RIGHT);
    E.press(START, 2, 4);
    let t = 0; while (E.ram(lab('mode')) !== 2 && t++ < 600) E.frame();
  };
  return E;
}
const report = { rom: ROM, tag: TAG };
const P1 = { state: lab('state', 0), throw_t: lab('throw_t', 0), px: lab('px', 0), py: lab('py', 0), po: lab('po', 0),
  pcnt: lab('pcnt', 0), nxt: lab('nxt_id', 0) };

if (ONLY.includes('screens') || ONLY.includes('audio')) {
  const E = await boot();
  E.audio = [];
  E.run(90);
  if (ONLY.includes('screens')) E.shot(`${TAG}_title.png`);
  const titleSongs = new Set();
  for (let i = 0; i < 510; i++) { E.frame(); titleSongs.add(E.ram(lab('song_cur'))); }
  const titleAudio = E.audio; E.audio = null;
  E.press(START, 2, 30);
  if (ONLY.includes('screens')) E.shot(`${TAG}_menu.png`);
  report.menuSong = E.ram(lab('song_cur'));
  E.press(START, 2, 4);
  let t = 0; while (E.ram(lab('mode')) !== 2 && t++ < 600) E.frame();
  E.audio = [];
  E.run(40);
  if (ONLY.includes('screens')) E.shot(`${TAG}_hud.png`);
  const gameSongs = new Set();
  for (let i = 0; i < 560; i++) { E.frame(); gameSongs.add(E.ram(lab('song_cur'))); }
  const battleAudio = E.audio; E.audio = null;
  const rate = E.X.audio_rate();
  report.titleSongs = [...titleSongs]; report.gameSongs = [...gameSongs];
  if (ONLY.includes('audio')) {
    writeWav(titleAudio, rate, `${TAG}_title.wav`); writeWav(battleAudio, rate, `${TAG}_battle.wav`);
    const ct = chroma(titleAudio, rate), cb = chroma(battleAudio, rate);
    report.chromaCos = +cos(ct, cb).toFixed(3);
    const top = c => c.map((v, i) => [v, ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'][i]]).sort((a, b) => b[0] - a[0]).slice(0, 4).map(x => x[1]).join(' ');
    report.titleChromaTop = top(ct); report.battleChromaTop = top(cb);
    report.titleVsBattleAligned = alignedSim(titleAudio, battleAudio);
    report.battleVsItselfShifted = alignedSim(battleAudio.slice(0, 220000), battleAudio.slice(220000));
    report.audioSamples = [titleAudio.length, battleAudio.length];
    // longest stretch of near-silence in the title clip (frames of 735 samples with peak-to-peak < 0.004)
    let run = 0, best = 0;
    for (let o = 0; o + 735 <= titleAudio.length; o += 735) {
      let lo = 1e9, hi = -1e9; for (let i = o; i < o + 735; i++) { lo = Math.min(lo, titleAudio[i]); hi = Math.max(hi, titleAudio[i]); }
      run = hi - lo < 0.004 ? run + 1 : 0; best = Math.max(best, run);
    }
    report.titleLongestSilenceFrames = best;
  }
}

if (ONLY.includes('capsules')) {
  const E = await boot();
  E.toGame(0);
  E.run(30);
  // cell byte = colour | germ<<2 | link<<4 (1 up = bottom half, 2 down = top half, 3 left = right half, 4 right = left half)
  const R = 1, Y = 2, B = 3, top = c => c | 0x20, bot = c => c | 0x10, lft = c => c | 0x40, rgt = c => c | 0x30, g = c => c | 4;
  const rows = {
    7:  [0, 0, 0, 0, 0, 0, 0, 0],
    8:  [0, g(B), 0, 0, 0, 0, g(R), 0],
    9:  [0, 0, 0, top(Y), 0, 0, 0, 0],
    10: [lft(R), rgt(R), 0, bot(Y), 0, R, R, 0],
    11: [top(R), top(R), 0, Y, Y, 0, top(B), 0],
    12: [bot(R), bot(R), lft(Y), rgt(Y), lft(Y), rgt(Y), bot(B), top(B)],
    13: [lft(B), rgt(B), lft(B), rgt(B), R, B, B, bot(B)],
    14: [top(Y), lft(R), rgt(R), lft(R), rgt(R), R, g(Y), top(Y)],
    15: [bot(Y), g(R), lft(B), rgt(B), lft(B), rgt(B), g(B), bot(Y)],
  };
  const board = new Array(128).fill(0);
  for (const r in rows) rows[r].forEach((v, c) => { board[r * 8 + c] = v; });
  E.pre = () => {
    board.forEach((v, i) => E.poke(0x400 + i, v));
    E.poke(P1.state, 1); E.poke(P1.throw_t, 0); E.poke(P1.pcnt, 0);
    E.poke(P1.px, 2); E.poke(P1.py, 4); E.poke(P1.po, 1);            // falling capsule (sprite), vertical
    E.poke(lab('cur_a', 0), R); E.poke(lab('cur_b', 0), R);
  };
  E.run(20);
  const fb = E.shot(`${TAG}_capsules.png`);
  writePng(crop(fb, 88, 64, 80, 152, 4), 320, 608, `${TAG}_capsules_zoom.png`);
}

// cell pixel sample: does the 8x8 cell at board (col,row) of the 1P bottle contain any non-backdrop pixel?
const cellLit = (fb, col, row, bx = 12) => {
  let lit = 0;
  const bg = [fb[0], fb[1], fb[2]];
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) {
    const i = (((10 + row) * 8 + y) * 256 + (bx + col) * 8 + x) * 4;
    if (fb[i] + fb[i + 1] + fb[i + 2] > 60) lit++;
  }
  return lit;
};

if (ONLY.includes('topout')) {
  // columns 3 and 4 filled from row 1 down with alternating single halves (no clears), rest empty
  // except one germ; the capsule in play locks in the spawn row and the next spawn must lose.
  const E = await boot();
  E.toGame(0);
  E.run(5);
  for (let r = 0; r < 16; r++) for (let c = 0; c < 8; c++) E.poke(0x400 + r * 8 + c, 0);
  for (let r = 1; r < 16; r++) { E.poke(0x400 + r * 8 + 3, 1 + (r % 3)); E.poke(0x400 + r * 8 + 4, 1 + ((r + 1) % 3)); }
  E.poke(0x400 + 15 * 8 + 0, 4 | 1);
  E.poke(lab('vcount', 0), 1);
  const tl = [];
  let lockF = -1, loseF = -1;
  for (let f = 0; f < 140; f++) {
    E.frame();
    const fb = fbCopy(E.X);
    const st = E.ram(P1.state), b3 = E.ram(0x403), b4 = E.ram(0x404);
    const oam = []; for (let s = 0; s < 64; s++) { const y = E.ram(0x200 + s * 4); if (y < 0xEF) { const x = E.ram(0x203 + s * 4); if (y >= 60 && y < 90 && x >= 112 && x < 144) oam.push(`${E.ram(0x201 + s * 4).toString(16)}@${x},${y}`); } }
    const row = { f, st, thr: E.ram(P1.throw_t), cell3: b3, cell4: b4, lit3: cellLit(fb, 3, 0), lit4: cellLit(fb, 4, 0), neck: oam.join(' ') };
    tl.push(row);
    if (lockF < 0 && (b3 || b4)) lockF = f;
    if (report.dangerShot === undefined && st === 1 && / 72@/.test(' ' + row.neck)) report.dangerShot = -1;   // OAM is shown next frame
    else if (report.dangerShot === -1) {
      report.dangerShot = f; writePng(fb, 256, 240, `${TAG}_danger.png`); writePng(crop(fb, 88, 56, 80, 64, 4), 320, 256, `${TAG}_danger_zoom.png`);
    }
    if (loseF < 0 && st === 6) { loseF = f; writePng(fb, 256, 240, `${TAG}_topout_lose_frame.png`); }
    if (loseF >= 0 && f === loseF + 40) { writePng(fb, 256, 240, `${TAG}_topout_after.png`); writePng(crop(fb, 88, 56, 80, 64, 4), 320, 256, `${TAG}_topout_zoom.png`); }
  }
  report.topout = { lockFrame: lockF, loseFrame: loseF,
    firstLitSpawnCell: tl.find(r => r.lit3 || r.lit4)?.f ?? -1,
    timeline: tl.filter(r => r.f >= lockF - 3 && r.f <= loseF + 12) };
}

if (ONLY.includes('garbage')) {
  // 1P vs CPU: P1's column 3 is full from row 1 down; two garbage singles (cols 3 and 6) are queued
  // for P1. They are delivered at P1's next spawn into row 0; the one in column 3 cannot fall.
  const E = await boot();
  E.toGame(1);
  E.run(30);
  for (let r = 1; r < 16; r++) E.poke(0x400 + r * 8 + 3, 1 + (r % 3));
  E.poke(0x392, 3); E.poke(0x393, 6); E.poke(0x39A, 1); E.poke(0x39B, 2); E.poke(0x390, 2);
  E.poke(P1.state, 0);                    // the capsule in play is dropped; P1 spawns (= takes delivery) now
  const tl = []; let land = -1, lose = -1;
  for (let f = 0; f < 400 && lose < 0; f++) {
    E.frame();
    const fb = fbCopy(E.X), st = E.ram(P1.state), c3 = E.ram(0x403);
    if (land < 0 && c3) land = f;
    if (land >= 0) tl.push({ f, st, cell3: c3, lit3: cellLit(fb, 3, 0, 4) });
    if (st === 6) { lose = f; writePng(fb, 256, 240, `${TAG}_garbage_lose.png`); }
  }
  const vis = tl.filter(r => r.lit3 > 0).length;
  report.garbage = { landFrame: land, loseFrame: lose, framesGarbageInSpawnCell: lose - land, framesSpawnCellLit: vis,
    states: [...new Set(tl.map(r => r.st))] };
}

if (ONLY.includes('versus')) {
  const E = await boot();
  E.toGame(1);           // 1P vs CPU
  E.run(30);
  for (let r = 1; r < 16; r++) { E.poke(0x400 + r * 8 + 3, 1 + (r % 3)); E.poke(0x400 + r * 8 + 4, 1 + ((r + 1) % 3)); }
  let f = 0; while (E.ram(lab('mstate')) === 0 && f++ < 600) E.frame();
  E.run(45);
  E.shot(`${TAG}_vs_lose.png`);
  report.versus = { framesToRoundOver: f, mstate: E.ram(lab('mstate')), winner: E.ram(lab('round_winner')) };
}

fs.writeFileSync(path.join(outDir, `${TAG}_report.json`), JSON.stringify(report, null, 1));
const brief = { ...report }; if (brief.topout) brief.topout = { ...brief.topout, timeline: `${brief.topout.timeline.length} rows` };
console.log(JSON.stringify(brief, null, 1));
