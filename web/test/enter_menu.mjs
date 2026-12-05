// One physical Enter on the title lands on stage select (not in a match).
// One Down moves the cursor exactly one row, even if the event is delivered 3 times.
//   node web/test/enter_menu.mjs [--rom p] [--labels p]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CoproBridge, makeCoproSearch } from '../site/bridge.js';
import { createKeyTracker, combinePads, createPadSlots } from '../site/input.js';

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
const lab = (n, p = 0) => L[n][p];

const search = await makeCoproSearch(fs.readFileSync(path.join(site, 'ms_copro.wasm')));
const { instance } = await WebAssembly.instantiate(fs.readFileSync(path.join(site, 'nes.wasm')), {});
const X = instance.exports;
const rom = fs.readFileSync(ROM);
const p = X.alloc_rom(rom.length); new Uint8Array(X.memory.buffer, p, rom.length).set(rom);
if (X.load_rom(p, rom.length) !== 0) throw new Error('load_rom failed');
const bridge = new CoproBridge(instance, (w, seq, req, style) => {
  const r = search(req, style); bridge.answer(w, seq, r.out, r.nodes, 0);
});
const ram = a => X.ram_read(a);
const keys = createKeyTracker();
const slots = createPadSlots();
const ev = (type, code, key, timeStamp) => ({ type, code, key, timeStamp });
const deliver = (kind, e, n = 3) => { // emulate inc5's 3 listeners
  for (let i = 0; i < n; i++) kind === 'down' ? keys.down(e) : keys.up(e);
};
const step = (n = 1) => {
  for (let i = 0; i < n; i++) {
    const pads = combinePads(keys.keyState, slots.update([]), false);
    X.set_pad(0, pads[0]); X.set_pad(1, pads[1]); X.step_frame(); bridge.poll();
  }
};

const checks = [];
const check = (n, ok, info = '') => { checks.push(!!ok); console.log(`${ok ? 'PASS' : 'FAIL'}  ${n} ${info}`); };

// unit: same timeStamp is ignored after the first down/up
{
  const t = createKeyTracker();
  const e = ev('keydown', 'Enter', 'Enter', 1001);
  t.down(e); t.down(e); t.down({ ...e });
  check('dedupe: 3 identical downs set Start once', t.keyState[0] === 0x10, `st=${t.keyState[0].toString(16)}`);
  const u = ev('keyup', 'Enter', 'Enter', 1002);
  t.up(u); t.up(u);
  check('dedupe: 3 identical ups release Start', t.keyState[0] === 0, `st=${t.keyState[0].toString(16)}`);
}

step(80);
check('on title', ram(lab('mode')) === 0, `mode=${ram(lab('mode'))}`);

// one physical Enter, delivered 3 times (same timeStamp), held a few frames, released 3 times
const t0 = 5000;
deliver('down', ev('keydown', 'Enter', 'Enter', t0), 3);
step(8); // short tap, long enough for the title to see the edge
deliver('up', ev('keyup', 'Enter', 'Enter', t0 + 8), 3);
step(12);
check('one Enter on title lands on stage select', ram(lab('mode')) === 1, `mode=${ram(lab('mode'))}`);
check('did not skip into a match', ram(lab('mode')) !== 2, `mode=${ram(lab('mode'))}`);

const row0 = ram(lab('menu_row'));
const t1 = 6000;
deliver('down', ev('keydown', 'ArrowDown', 'ArrowDown', t1), 3);
step(2);
deliver('up', ev('keyup', 'ArrowDown', 'ArrowDown', t1 + 2), 3);
step(4);
const row1 = ram(lab('menu_row'));
check('one Down moves the cursor exactly one row', row1 === row0 + 1, `row ${row0} -> ${row1}`);

// a second Enter (fresh press) from the menu starts the game
const t2 = 7000;
deliver('down', ev('keydown', 'Enter', 'Enter', t2), 3);
step(4);
deliver('up', ev('keyup', 'Enter', 'Enter', t2 + 4), 3);
let t = 0;
while (ram(lab('mode')) !== 2 && t++ < 400) step(1);
check('a fresh Enter from the menu starts the game', ram(lab('mode')) === 2, `mode=${ram(lab('mode'))} t=${t}`);

const ok = checks.every(Boolean);
console.log(ok ? `${checks.length}/${checks.length} enter_menu checks passed` : 'ENTER_MENU CHECKS FAILED');
process.exit(ok ? 0 : 1);
