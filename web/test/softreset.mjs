// Soft-reset probe (node, no browser): SELECT+START+A+B held on either pad for ~0.5 s returns to
// the title from mid-match, a short chord does not, and a new 1P-vs-CPU game works afterwards
// (copro mailbox requests answered again). Also: Start-first (pause then hold), menu / paused
// / title, a 2-frame bounce in the chord, and a Switch-Pro-like non-standard mapping.
//   node web/test/softreset.mjs [--rom p] [--labels p]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CoproBridge, makeCoproSearch } from '../site/bridge.js';
import { BTN, COMBO as PAD_COMBO, padFromGamepad, fakePad, combinePads, createPadSlots } from '../site/input.js';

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
const lab = n => Math.min(...L[n]);
const search = await makeCoproSearch(fs.readFileSync(path.join(site, 'ms_copro.wasm')));
const { instance } = await WebAssembly.instantiate(fs.readFileSync(path.join(site, 'nes.wasm')), {});
const X = instance.exports;
const rom = fs.readFileSync(ROM);
const p = X.alloc_rom(rom.length); new Uint8Array(X.memory.buffer, p, rom.length).set(rom);
if (X.load_rom(p, rom.length) !== 0) throw new Error('load_rom failed');
const bridge = new CoproBridge(instance, (w, seq, req, style) => { const r = search(req, style); bridge.answer(w, seq, r.out, r.nodes, 0); });
const ram = a => X.ram_read(a);
const run = (n, a = 0, b = 0) => { for (let i = 0; i < n; i++) { X.set_pad(0, a); X.set_pad(1, b); X.step_frame(); bridge.poll(); } };
const START = 0x10, SELECT = 0x20, A = 0x80, B = 0x40, RIGHT = 0x01, DOWN = 0x04;
const COMBO = START | SELECT | A | B, MODE = lab('mode');
const checks = []; const check = (n, ok, info = '') => { checks.push(ok); console.log(`${ok ? 'PASS' : 'FAIL'}  ${n} ${info}`); };
const toVsCpu = () => {
  run(60); run(2, START); run(20); run(2, RIGHT); run(6); run(2, START); run(4);
  let t = 0; while (ram(MODE) !== 2 && t++ < 600) run(1);
  return ram(MODE) === 2;
};
const waitMode = (want, max = 180) => { let t = 0; while (ram(MODE) !== want && t++ < max) run(1); return ram(MODE) === want; };

check('first 1P vs CPU game started', toVsCpu());
run(600);
const gos1 = bridge.stats.gos;
check('AI answering in game 1', gos1 > 2 && bridge.stats.answers >= gos1 - 1, `gos=${gos1} answers=${bridge.stats.answers}`);
run(12, 0, COMBO); run(10);
check('short chord (12 frames, P2 pad) does not reset', ram(MODE) === 2, `mode=${ram(MODE)}`);
run(40, COMBO); run(1);
let t = 0; while (ram(MODE) !== 0 && t++ < 120) run(1);
check('held chord (P1 pad) returns to the title', ram(MODE) === 0, `after release +${t} frames`);
run(30); check('title theme playing after reset', ram(lab('song_cur')) === 3, `song_cur=${ram(lab('song_cur'))}`);
check('copro re-detected after reset', ram(lab('copro_ok')) === 3, `copro_ok=${ram(lab('copro_ok'))}`);
check('second 1P vs CPU game started', toVsCpu());
run(600);
const gos2 = bridge.stats.gos - gos1;
check('AI answering after reset', gos2 > 2 && bridge.stats.stale === 0, `new gos=${gos2} answers=${bridge.stats.answers} stale=${bridge.stats.stale}`);
run(40, 0, COMBO); t = 0; while (ram(MODE) !== 0 && t++ < 120) run(1);
check('held chord on P2 pad also resets', ram(MODE) === 0);

// --- Start first (pauses), then the rest of the chord, from mid-game
check('third game (for pause-then-combo)', toVsCpu());
run(120);
run(2, START); run(4); // tap Start -> pause
check('Start first paused the game', ram(lab('paused')) === 1, `paused=${ram(lab('paused'))} mode=${ram(MODE)}`);
run(40, COMBO); run(2);
check('combo from paused returns to title', waitMode(0), `mode=${ram(MODE)}`);

// --- from the menu
run(60); run(2, START); run(20);
check('on menu', ram(MODE) === 1, `mode=${ram(MODE)}`);
run(40, COMBO); run(2);
check('combo from menu returns to title', waitMode(0), `mode=${ram(MODE)}`);

// --- bounce: 25 frames held, 2-frame drop of one button, then 10 more (needs grace)
check('fourth game (for bounce)', toVsCpu());
run(80);
run(25, COMBO);
run(2, START | SELECT | A); // B bounced off for 2 frames
run(15, COMBO);
run(2);
check('combo survives a 2-frame bounce', waitMode(0), `mode=${ram(MODE)} hold=${ram(lab('sr_hold'))}`);

// --- Switch-Pro-like unmapped pad: minus/plus at 8/9 (and 10/11) through padFromGamepad
{
  const slots = createPadSlots();
  const swCombo = fakePad({ index: 1, id: 'Pro Controller', mapping: '', buttons: { 0: 1, 1: 1, 8: 1, 9: 1 } });
  const v = padFromGamepad(swCombo);
  check('Switch-Pro-like mapping decodes to NES combo', v === COMBO, `v=${v.toString(16)}`);
  check('fifth game (for Switch mapping)', toVsCpu());
  run(80);
  for (let i = 0; i < 40; i++) {
    const pads = combinePads([0, 0], slots.update([swCombo]), false);
    X.set_pad(0, pads[0]); X.set_pad(1, pads[1]); X.step_frame(); bridge.poll();
  }
  run(2);
  check('Switch-Pro-like P1 chord resets', waitMode(0), `mode=${ram(MODE)}`);

  const alt = fakePad({ index: 2, id: 'Pro Controller', mapping: '', buttons: { 0: 1, 1: 1, 10: 1, 11: 1 } });
  check('unmapped plus/minus at 10/11 decodes', padFromGamepad(alt) === COMBO, `v=${padFromGamepad(alt).toString(16)}`);
}

const ok = checks.every(Boolean); console.log(ok ? `${checks.length}/${checks.length} soft-reset checks passed` : 'SOFT RESET CHECKS FAILED');
process.exit(ok ? 0 : 1);
