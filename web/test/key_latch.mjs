// Unit test: a down+up between two consume() calls still registers as one press.
import { createKeyTracker, BTN } from '../site/input.js';

const ev = (type, code, key) => ({ type, code, key });
const t = createKeyTracker();
const checks = [];
const check = (n, ok, info='') => { checks.push(ok); console.log(`${ok ? 'PASS' : 'FAIL'}  ${n} ${info}`); };

// held: down then consume while held, then up
t.down(ev('keydown', 'ArrowRight', 'ArrowRight'));
check('held appears in snapshot', (t.snapshot()[0] & BTN.RIGHT) === BTN.RIGHT);
const c1 = t.consume();
check('consume sees held Right', (c1[0] & BTN.RIGHT) === BTN.RIGHT);
check('second consume still held', (t.consume()[0] & BTN.RIGHT) === BTN.RIGHT);
t.up(ev('keyup', 'ArrowRight', 'ArrowRight'));
check('after up, consume is 0', t.consume()[0] === 0);

// tap between frames: down+up then consume
t.down(ev('keydown', 'Enter', 'Enter'));
t.up(ev('keyup', 'Enter', 'Enter'));
check('held is 0 after tap', t.keyState[0] === 0);
check('snapshot still has Start', (t.snapshot()[0] & BTN.START) === BTN.START);
const c2 = t.consume();
check('first consume gets the tap', (c2[0] & BTN.START) === BTN.START);
check('second consume is 0 (one-frame latch)', t.consume()[0] === 0);

// blur clearHeld keeps the latch
t.down(ev('keydown', 'KeyX', 'x'));
t.up(ev('keyup', 'KeyX', 'x'));
t.clearHeld();
check('clearHeld keeps pending A', (t.snapshot()[0] & BTN.A) === BTN.A);
t.consume();
check('consume then clear', t.snapshot()[0] === 0);

// full clear drops latch
t.down(ev('keydown', 'Enter', 'Enter'));
t.up(ev('keyup', 'Enter', 'Enter'));
t.clear();
check('clear drops pending too', t.snapshot()[0] === 0);

const ok = checks.every(Boolean);
console.log(ok ? `${checks.length}/${checks.length} latch checks passed` : 'LATCH CHECKS FAILED');
process.exit(ok ? 0 : 1);
