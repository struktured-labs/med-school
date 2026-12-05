// P2 pad regression (node, no browser): two fake pads with sparse indices and
// mixed mappings drive a short 2P VS sequence; unplug/replug must not swap sides.
//   node web/test/p2pad.mjs [--rom p] [--labels p]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CoproBridge, makeCoproSearch } from '../site/bridge.js';
import { BTN, COMBO, createPadSlots, combinePads, padFromGamepad, fakePad, swapBits } from '../site/input.js';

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
const checks = [];
const check = (n, ok, info = '') => { checks.push(!!ok); console.log(`${ok ? 'PASS' : 'FAIL'}  ${n} ${info}`); };

// --- mapping unit checks (no ROM)
{
  const std = fakePad({ mapping: 'standard', buttons: { 1: 1, 9: 1, 15: 1 } });
  const v = padFromGamepad(std);
  check('standard P2-like: A+Start+Right', v === (BTN.A | BTN.START | BTN.RIGHT), `v=${v.toString(16)}`);
  const sw = fakePad({ mapping: '', buttons: { 0: 1, 1: 1, 8: 1, 9: 1 } }); // unmapped Switch: B,A,minus,plus
  check('Switch-like unmapped A+B+Minus+Plus -> combo', padFromGamepad(sw) === COMBO, `v=${padFromGamepad(sw).toString(16)}`);
  const alt = fakePad({ mapping: '', buttons: { 0: 1, 1: 1, 10: 1, 11: 1 } });
  check('unmapped plus/minus at 10/11 still combo', padFromGamepad(alt) === COMBO, `v=${padFromGamepad(alt).toString(16)}`);
  const swapped = swapBits(padFromGamepad(fakePad({ buttons: { 1: 1 } })), true);
  check('Swap A/B flips A to B', swapped === BTN.B, `v=${swapped.toString(16)}`);
  const stick = fakePad({ mapping: 'standard', axes: [0, 0.9] });
  check('left stick down', padFromGamepad(stick) === BTN.DOWN, `v=${padFromGamepad(stick).toString(16)}`);
}

// --- sparse assignment + sticky slots
{
  const slots = createPadSlots();
  const p1 = fakePad({ index: 0, id: 'pad-p1', buttons: { 1: 1 } });
  const p2 = fakePad({ index: 2, id: 'pad-p2', mapping: '', buttons: { 15: 1 } });
  let a = slots.update([null, null, p1, null, p2].map((g, i) => {
    // sparse getGamepads(): indices 0 and 2
    return null;
  }));
  // actually construct a holey list
  const list = [];
  list[0] = p1;
  list[2] = p2;
  a = slots.update(list);
  const bits = combinePads([0, 0], a, false);
  check('sparse 0+2: P1 gets pad0, P2 gets pad2', (bits[0] & BTN.A) && (bits[1] & BTN.RIGHT), `p1=${bits[0].toString(16)} p2=${bits[1].toString(16)}`);

  // unplug P1: P2 must stay P2, slot 0 empty
  a = slots.update([list[2]]);
  check('unplug P1: P2 stays P2 (right still on port 2)', (combinePads([0, 0], a, false)[1] & BTN.RIGHT) && combinePads([0, 0], a, false)[0] === 0,
    `pads=${combinePads([0,0],a,false).map(v=>v.toString(16))}`);

  // replug P1 at a new index (3): reclaims P1
  const p1b = fakePad({ index: 3, id: 'pad-p1', buttons: { 1: 1 } });
  a = slots.update([p2, p1b]);
  const b2 = combinePads([0, 0], a, false);
  check('replug P1 at index 3: still P1, P2 unchanged', (b2[0] & BTN.A) && (b2[1] & BTN.RIGHT),
    `pads=${b2.map(v => v.toString(16))}`);
}

// --- in-game: 2P VS, P2 inputs from a fake non-standard pad at index 2
const slots = createPadSlots();
let live = [];
const setLive = list => { live = list; };
const padsNow = (keys = [0, 0]) => combinePads(keys, slots.update(live), false);
const run = (n, keys = [0, 0]) => {
  for (let i = 0; i < n; i++) {
    const pds = padsNow(keys);
    X.set_pad(0, pds[0]); X.set_pad(1, pds[1]); X.step_frame(); bridge.poll();
  }
};

const P1 = fakePad({ index: 0, id: 'pad-p1', mapping: 'standard' });
const P2std = (buttons, axes) => fakePad({ index: 2, id: 'pad-p2', mapping: '', buttons, axes });
setLive([P1, P2std({})]);

run(60);
// title: P1 Start (standard btn 9)
setLive([fakePad({ index: 0, id: 'pad-p1', buttons: { 9: 1 } }), P2std({})]);
run(2);
setLive([P1, P2std({})]);
run(20);
// menu: default mode -> 2P VS is two Rights (0=1P, 1=VS CPU, 2=2P)
setLive([fakePad({ index: 0, id: 'pad-p1', buttons: { 15: 1 } }), P2std({})]);
run(2); run(6);
setLive([P1, P2std({})]);
run(4);
setLive([fakePad({ index: 0, id: 'pad-p1', buttons: { 15: 1 } }), P2std({})]);
run(2); run(6);
setLive([P1, P2std({})]);
run(4);
setLive([fakePad({ index: 0, id: 'pad-p1', buttons: { 9: 1 } }), P2std({})]);
run(2);
setLive([P1, P2std({})]);
let t = 0;
while (ram(lab('mode')) !== 2 && t++ < 700) run(1);
check('2P VS started', ram(lab('mode')) === 2, `mode=${ram(lab('mode'))} t=${t}`);

// wait until P2 has a falling capsule
const ST_FALL = 1;
t = 0;
while (!(ram(lab('state', 1)) === ST_FALL && ram(lab('throw_t', 1)) === 0) && t++ < 800) run(1);
check('P2 capsule in play', ram(lab('state', 1)) === ST_FALL, `state=${ram(lab('state', 1))} throw=${ram(lab('throw_t', 1))} t=${t}`);
const px0 = ram(lab('px', 1)), po0 = ram(lab('po', 1)), py0 = ram(lab('py', 1));

// P2 left (unmapped d-pad 14, or we use button 14 even if mapping is "")
setLive([P1, P2std({ 14: 1 })]);
run(8);
setLive([P1, P2std({})]);
run(2);
check('P2 moved left', ram(lab('px', 1)) !== px0, `px ${px0} -> ${ram(lab('px', 1))}`);

// P2 rotate (A = button 1). After the left move the capsule is at columns 2-3; in row 0 a vertical
// capsule only fits the neck (cols 3-4) and there is no right kick (NES rule), so wait for row 1.
t = 0;
while (ram(lab('py', 1)) < 1 && t++ < 200) run(1);
setLive([P1, P2std({ 1: 1 })]);
run(2);
setLive([P1, P2std({})]);
run(4);
check('P2 rotated', ram(lab('po', 1)) !== po0, `po ${po0} -> ${ram(lab('po', 1))}`);

// P2 soft drop: first capsule ignores held-Down until it has been released once
setLive([P1, P2std({})]);
run(4);
setLive([P1, P2std({ 13: 1 })]);
run(2);
setLive([P1, P2std({})]);
run(4);
const py1 = ram(lab('py', 1));
let maxPy = py1;
setLive([P1, P2std({ 13: 1 })]);
for (let i = 0; i < 12; i++) {
  run(1);
  const y = ram(lab('py', 1));
  if (y > maxPy) maxPy = y;
}
check('P2 soft-dropped', maxPy > py1, `py ${py1} -> max ${maxPy} end ${ram(lab('py', 1))}`);
setLive([P1, P2std({})]);
run(2);

// P2 Start pauses
setLive([P1, P2std({ 9: 1 })]);
run(2);
setLive([P1, P2std({})]);
run(2);
check('P2 Start pauses', ram(lab('paused')) === 1, `paused=${ram(lab('paused'))}`);
// unpause
setLive([P1, P2std({ 9: 1 })]);
run(2);
setLive([P1, P2std({})]);
run(2);
check('P2 Start unpauses', ram(lab('paused')) === 0, `paused=${ram(lab('paused'))}`);

const ok = checks.every(Boolean);
console.log(ok ? `${checks.length}/${checks.length} p2pad checks passed` : 'P2PAD CHECKS FAILED');
process.exit(ok ? 0 : 1);
