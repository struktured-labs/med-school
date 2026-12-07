// Frame dump of a hard slide + lock using the web build's own emulator (nes.wasm), headless.
// Hold LEFT+DOWN (1P or 2P), dump the bottle for every frame around each lock, and count the frames
// where the capsule is missing right after a lock.
//   node web/test/slide_frames.mjs --rom med-school.nes --labels medschool.labels.ref [--layout 1p|vs] [--dump out.bin] [--check]
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const arg = (n, d) => { const i = process.argv.indexOf(n); return i > 0 ? process.argv[i + 1] : d; };
const site = path.join(here, '..', 'site');
const ROM = arg('--rom', path.join(site, 'med-school.nes')), LABELS = arg('--labels', path.join(here, 'medschool.labels.ref'));
const layout = arg('--layout', '1p'), dump = arg('--dump', ''), check = process.argv.includes('--check');
const L = {};
for (const line of fs.readFileSync(LABELS, 'utf8').split('\n')) { const m = /^al ([0-9A-Fa-f]+) \.(\S+)/.exec(line); if (m) (L[m[2]] ??= []).push(parseInt(m[1], 16)); }
for (const k in L) L[k].sort((a, b) => a - b);
const { instance } = await WebAssembly.instantiate(fs.readFileSync(path.join(site, 'nes.wasm')), {});
const X = instance.exports; const rom = fs.readFileSync(ROM);
const p = X.alloc_rom(rom.length); new Uint8Array(X.memory.buffer, p, rom.length).set(rom);
if (X.load_rom(p, rom.length) !== 0) throw new Error('load_rom');
const ram = a => X.ram_read(a);
const step = (b0, b1 = 0) => { X.set_pad(0, b0); X.set_pad(1, b1); X.step_frame(); return new Uint8Array(X.memory.buffer, X.framebuffer_ptr(), 256 * 240 * 4); };
const run = (b, n) => { for (let i = 0; i < n; i++) step(b); };
run(0, 40); run(0x10, 2); run(0, 10);                      // title -> menu
if (layout === 'vs') { X.ram_write ? X.ram_write(0x305, 2) : null; }
run(0x10, 2); run(0, 60);                                   // start (1P)
const bx = layout === 'vs' ? 4 : 12;
const ST = L.state[0], TH = L.throw_t[0], PX = L.px[0];
const lit = fr => { let n = 0; for (let r = 0; r < 16; r++) for (let c = 0; c < 8; c++) { let mx = 0; for (let y = 2; y < 6; y++) for (let x = 2; x < 6; x++) { const o = (((10 + r) * 8 + y) * 256 + (bx + c) * 8 + x) * 4; mx = Math.max(mx, fr[o], fr[o + 1], fr[o + 2]); } if (mx > 60) n++; } return n; };
const crops = [];
let prev = 1, locks = 0, gaps = 0, frames = [], n = 0;
for (let f = 0; f < 6000 && locks < 12; f++) {
  const st = ram(ST);
  let b = (locks % 2 ? 0x01 : 0x02) | 0x04; if (st !== 1 || ram(TH)) b = 0;
  const fr = step(b); const s2 = ram(ST); const cnt = lit(fr);
  frames.push([s2, cnt, prev === 1 && s2 !== 1, Buffer.from(fr.slice()).subarray(0)]);
  if (prev === 1 && s2 !== 1) locks++;
  prev = s2;
}
for (let i = 2; i < frames.length - 6; i++) if (frames[i][2]) {
  const base = frames[i - 1][1]; let bad = 0;
  for (let j = 0; j < 5; j++) if (frames[i + j][1] < base && (frames[i + j][0] === 0 || frames[i + j][0] === 2)) bad++;
  if (bad) gaps++;
  if (dump && crops.length < 4 && bad) crops.push(i);
}
const total = frames.filter(f => f[2]).length;
console.log(`${path.basename(ROM)} ${layout}: locks ${total}, locks where the capsule vanishes for >=1 frame: ${gaps}`);
if (dump) {                                                 // raw RGBA crops of the bottle (64x128) for frames lock-2 .. lock+5 of the first bad locks
  const out = []; const idx = crops.length ? crops : [frames.findIndex(f => f[2])];
  for (const i of idx.slice(0, 2)) for (let j = -2; j < 6; j++) {
    const fr = frames[i + j][3]; const buf = Buffer.alloc(64 * 128 * 4);
    for (let y = 0; y < 128; y++) fr.copy ? fr.copy(buf, y * 256, (((10 * 8 + y) * 256) + bx * 8) * 4, (((10 * 8 + y) * 256) + bx * 8 + 64) * 4) : 0;
    out.push(buf);
  }
  fs.writeFileSync(dump, Buffer.concat(out));
}
if (check) { console.log(gaps === 0 ? 'PASS  capsule visible on every frame after a lock' : 'FAIL  capsule vanishes after a lock'); process.exit(gaps ? 1 : 0); }
