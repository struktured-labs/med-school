// Held-DOWN carry-over probe (node, no browser): 1P game, DOWN held the whole time.
// For each capsule: frames from the end of the throw (capsule in play) to its lock, and rows fallen.
// With the old release gate, capsules after the first fall at gravity speed while DOWN stays held.
//   node web/test/downhold.mjs [--rom path] [--labels path]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const site = path.join(here, '..', 'site');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const ROM = arg('--rom', path.join(site, 'med-school.nes'));
const LABELS = arg('--labels', path.join(here, 'medschool.labels.ref'));
const L = {};
for (const line of fs.readFileSync(LABELS, 'utf8').split('\n')) {
  const m = /^al ([0-9A-Fa-f]+) \.(\S+)/.exec(line);
  if (m) (L[m[2]] ??= []).push(parseInt(m[1], 16));
}
for (const k in L) L[k].sort((a, b) => a - b);
const lab = n => { if (!L[n]) throw new Error(`label ${n} missing`); return L[n][0]; };
const { instance } = await WebAssembly.instantiate(fs.readFileSync(path.join(site, 'nes.wasm')), {});
const X = instance.exports;
const rom = fs.readFileSync(ROM);
const p = X.alloc_rom(rom.length); new Uint8Array(X.memory.buffer, p, rom.length).set(rom);
if (X.load_rom(p, rom.length) !== 0) throw new Error('load_rom failed');
const ram = a => X.ram_read(a);
const run = (n, b = 0) => { for (let i = 0; i < n; i++) { X.set_pad(0, b); X.set_pad(1, 0); X.step_frame(); } };
const START = 0x10, DOWN = 0x04;
run(60); run(2, START); run(20);
X.ram_write(0x0305, 0);  // 1P
X.ram_write(0x0300, 2);  // level 2 (few viruses, long falls)
X.ram_write(0x0301, 0);  // speed LOW (slow gravity makes the difference obvious)
run(10); run(2, START);
let t = 0; while (ram(lab('mode')) !== 2 && t++ < 600) run(1);
const ST = lab('state'), PY = lab('py'), TH = lab('throw_t');
const caps = []; let cur = null, prevState = ram(ST);
for (let f = 0; f < 3000 && caps.length < 6; f++) {
  run(1, DOWN);
  const st = ram(ST), py = ram(PY), th = ram(TH);
  if (st === 1 && th === 0 && !cur) cur = { start: f, py0: py };
  if (cur && prevState === 1 && st !== 1) { caps.push({ frames: f - cur.start, rows: py - cur.py0 + 1 }); cur = null; }
  prevState = st;
  if (ram(lab('mode')) !== 2) break;
}
const fpr = caps.map(c => +(c.frames / Math.max(1, c.rows)).toFixed(2));
console.log(JSON.stringify({ rom: path.basename(ROM), capsules: caps, framesPerRow: fpr }));
const later = fpr.slice(1);
const ok = later.length >= 3 && later.every(v => v <= 2.5);
console.log(ok ? 'PASS  held DOWN soft-drops every capsule (<= 2.5 frames/row)' : 'FAIL  held DOWN does not soft-drop later capsules');
process.exit(ok ? 0 : 1);
