// Behavioural equivalence of two ms_copro.wasm builds on random boards and every style byte:
//   node web/test/copro_equiv.mjs A.wasm B.wasm   (exit 1 if any request differs)
import fs from 'node:fs';
import { makeCoproSearch } from '../site/bridge.js';
const a = await makeCoproSearch(fs.readFileSync(process.argv[2]));
const b = await makeCoproSearch(fs.readFileSync(process.argv[3]));
let s = 1, diff = 0, n = 0;
const r = () => (s = (s * 1103515245 + 12345) >>> 0) >>> 16;
const cells = [0xFF, 0xD0, 0xD1, 0xD2, 0x40, 0x41, 0x42, 0x50, 0x51, 0x52, 0x60, 0x70, 0x80];
for (let t = 0; t < 300; t++) {
  const req = new Uint8Array(132);
  const top = 4 + (r() % 10);
  for (let i = 0; i < 128; i++) req[i] = (i >> 3) < top ? 0xFF : cells[r() % cells.length];
  req[128] = r() % 3; req[129] = r() % 3; req[130] = 0x08 | (r() % 3); req[131] = 0x80 | (r() % 3);
  const style = [0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5][t % 6];
  const x = a(req, style), y = b(req, style); n++;
  if (x.nodes !== y.nodes || x.out.join() !== y.out.join()) diff++;
}
console.log(`compared ${n} random requests: ${diff} differ`);
process.exit(diff ? 1 : 0);
