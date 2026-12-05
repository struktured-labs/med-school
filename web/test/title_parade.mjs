// Title-parade / petri-dish cycle (node): dump frames and assert metasprites stay intact.
//   node web/test/title_parade.mjs [--rom p] [--out dir] [--frames N]
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const site = path.join(here, '..', 'site');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const ROM = arg('--rom', path.join(site, 'med-school.nes'));
const OUT = arg('--out', path.join(here, 'out', 'title_parade'));
const N = parseInt(arg('--frames', '256'), 10);
const ASSERT = !process.argv.includes('--capture-only');
fs.mkdirSync(OUT, { recursive: true });

const { instance } = await WebAssembly.instantiate(fs.readFileSync(path.join(site, 'nes.wasm')), {});
const X = instance.exports;
const rom = fs.readFileSync(ROM);
const p = X.alloc_rom(rom.length); new Uint8Array(X.memory.buffer, p, rom.length).set(rom);
if (X.load_rom(p, rom.length) !== 0) throw new Error('load_rom failed');

function pngRGB(w, h, rgba, file) {
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) {
    raw[y * (w * 3 + 1)] = 0;
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4, o = y * (w * 3 + 1) + 1 + x * 3;
      raw[o] = rgba[i]; raw[o + 1] = rgba[i + 1]; raw[o + 2] = rgba[i + 2];
    }
  }
  const chunk = (t, d) => {
    const b = Buffer.alloc(8 + d.length + 4);
    b.writeUInt32BE(d.length, 0); b.write(t, 4);
    d.copy(b, 8);
    b.writeUInt32BE(zlib.crc32(Buffer.concat([Buffer.from(t), d])) >>> 0, 8 + d.length);
    return b;
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 2;
  const buf = Buffer.concat([
    Buffer.from([137,80,78,71,13,10,26,10]),
    chunk('IHDR', ihdr),
    chunk('IDAT', zlib.deflateSync(raw)),
    chunk('IEND', Buffer.alloc(0)),
  ]);
  fs.writeFileSync(file, buf);
}

const ram = a => X.ram_read(a);
for (let i = 0; i < 40; i++) { X.set_pad(0, 0); X.set_pad(1, 0); X.step_frame(); }

const NCHARS = 5;
let split = 0, overflow = 0;
const fails = [];
const bands = [];
const Y0 = 160, Y1 = 208, BW = 256, BH = Y1 - Y0;

for (let f = 0; f < N; f++) {
  X.set_pad(0, 0); X.set_pad(1, 0); X.step_frame();
  const fb = new Uint8Array(X.memory.buffer, X.framebuffer_ptr(), 256 * 240 * 4);
  const spr = [];
  for (let i = 0; i < 64; i++) {
    const y = ram(0x200 + i * 4), tile = ram(0x201 + i * 4), attr = ram(0x202 + i * 4), x = ram(0x203 + i * 4);
    spr.push({ y, tile, attr, x, i });
  }
  const counts = Array(240).fill(0);
  for (const s of spr) {
    if (s.y >= 0xEF) continue;
    for (let y = s.y; y < Math.min(240, s.y + 8); y++) counts[y]++;
  }
  const ov = counts.map((c, y) => c > 8 ? y : -1).filter(y => y >= 0);
  if (ov.length) { overflow++; if (fails.length < 10) fails.push(`f${String(f).padStart(3, '0')} overflow ${ov.slice(0, 6).join(',')}`); }
  for (let c = 0; c < NCHARS; c++) {
    const pcs = spr.slice(16 + c * 4, 16 + c * 4 + 4).filter(s => s.y < 0xEF);
    if (!pcs.length) continue;
    const xs = [...new Set(pcs.map(s => s.x))].sort((a, b) => a - b);
    const ys = [...new Set(pcs.map(s => s.y))].sort((a, b) => a - b);
    if (xs.length >= 2 && xs[xs.length - 1] - xs[0] > 8) {
      split++;
      if (fails.length < 12) fails.push(`f${String(f).padStart(3, '0')} char${c} wrap-split xs=${xs.join(',')}`);
    }
  }
  if (f % 4 === 0) {
    const band = Buffer.alloc(BW * BH * 4);
    for (let y = 0; y < BH; y++) band.set(fb.subarray((Y0 + y) * 256 * 4, (Y0 + y) * 256 * 4 + 256 * 4), y * 256 * 4);
    bands.push(band);
    if (f % 8 === 0) pngRGB(256, BH, band, path.join(OUT, `f${String(f).padStart(3, '0')}.png`));
  }
}
// long strip
if (bands.length) {
  const w = bands.length * 258 - 2, h = BH;
  const rgba = Buffer.alloc(w * h * 4, 0);
  for (let i = 0; i < bands.length; i++) {
    const ox = i * 258;
    for (let y = 0; y < h; y++) {
      rgba.set(bands[i].subarray(y * 256 * 4, y * 256 * 4 + 256 * 4), (y * w + ox) * 4);
    }
  }
  pngRGB(w, h, rgba, path.join(OUT, 'strip_long.png'));
}
console.log(`web title parade: ${N} frames split=${split} overflow=${overflow} -> ${OUT}`);
for (const line of fails) console.log(' ', line);
if (ASSERT && (split || overflow || fails.length)) {
  console.log('FAIL');
  process.exit(1);
}
console.log(ASSERT ? 'PASS' : 'CAPTURE_ONLY');
