// Shared pad/keyboard mapping for the web player and its node tests.
// NES byte: A=$80 B=$40 Select=$20 Start=$10 Up=$08 Down=$04 Left=$02 Right=$01
export const BTN = { A: 0x80, B: 0x40, SELECT: 0x20, START: 0x10, UP: 0x08, DOWN: 0x04, LEFT: 0x02, RIGHT: 0x01 };
export const COMBO = BTN.START | BTN.SELECT | BTN.A | BTN.B;

export const KEYMAP = {
  ArrowUp: [0, BTN.UP], ArrowDown: [0, BTN.DOWN], ArrowLeft: [0, BTN.LEFT], ArrowRight: [0, BTN.RIGHT],
  KeyX: [0, BTN.A], KeyZ: [0, BTN.B], Enter: [0, BTN.START], NumpadEnter: [0, BTN.START],
  ShiftLeft: [0, BTN.SELECT], ShiftRight: [0, BTN.SELECT], Space: [0, BTN.SELECT],
  KeyI: [1, BTN.UP], KeyK: [1, BTN.DOWN], KeyJ: [1, BTN.LEFT], KeyL: [1, BTN.RIGHT],
  KeyH: [1, BTN.A], KeyG: [1, BTN.B], KeyY: [1, BTN.START], KeyT: [1, BTN.SELECT],
};

// e.key fallbacks (some embeds / synthetic events fill key but not code)
const KEY_BY_KEY = {
  ArrowUp: [0, BTN.UP], ArrowDown: [0, BTN.DOWN], ArrowLeft: [0, BTN.LEFT], ArrowRight: [0, BTN.RIGHT],
  Enter: [0, BTN.START], ' ': [0, BTN.SELECT],
  x: [0, BTN.A], X: [0, BTN.A], z: [0, BTN.B], Z: [0, BTN.B],
  i: [1, BTN.UP], I: [1, BTN.UP], k: [1, BTN.DOWN], K: [1, BTN.DOWN],
  j: [1, BTN.LEFT], J: [1, BTN.LEFT], l: [1, BTN.RIGHT], L: [1, BTN.RIGHT],
  h: [1, BTN.A], H: [1, BTN.A], g: [1, BTN.B], G: [1, BTN.B],
  y: [1, BTN.START], Y: [1, BTN.START], t: [1, BTN.SELECT], T: [1, BTN.SELECT],
};

export function bindingForEvent(e) {
  if (!e) return null;
  if (e.code && KEYMAP[e.code]) return KEYMAP[e.code];
  if (e.key && KEY_BY_KEY[e.key]) return KEY_BY_KEY[e.key];
  if (e.key === 'Return' || e.keyCode === 13 || e.which === 13) return KEYMAP.Enter;
  return null;
}

export const swapBits = (v, swapAB) =>
  swapAB ? ((v & ~0xC0) | ((v & 0x80) >> 1) | ((v & 0x40) << 1)) : v;

function pressed(gp, i) {
  return !!(gp.buttons && gp.buttons[i] && gp.buttons[i].pressed);
}

export function padFromGamepad(gp) {
  if (!gp) return 0;
  const b = i => pressed(gp, i);
  const std = gp.mapping === 'standard';
  let v = 0;
  // W3C standard face: 0 bottom, 1 right, 2 left, 3 top.
  // NES: B left / A right, so right+top -> A, bottom+left -> B.
  if (b(1) || b(3)) v |= BTN.A;
  if (b(0) || b(2)) v |= BTN.B;

  // Select / Start. Standard is 8 / 9 (Switch Pro minus / plus in Chrome too).
  // Non-standard and some Chromium builds (Tesla, unmapped HID) still use 8/9,
  // but also expose plus/minus at 16/17 or, on unmapped Switch, 10/11.
  if (b(8) || b(16)) v |= BTN.SELECT;
  if (b(9) || b(17)) v |= BTN.START;
  if (!std) {
    if (b(10) && !b(8) && !b(16)) v |= BTN.SELECT;
    if (b(11) && !b(9) && !b(17)) v |= BTN.START;
  }

  const ax = (gp.axes && gp.axes[0]) || 0;
  const ay = (gp.axes && gp.axes[1]) || 0;
  const dz = 0.5;
  if (b(12) || ay < -dz) v |= BTN.UP;
  if (b(13) || ay > dz) v |= BTN.DOWN;
  if (b(14) || ax < -dz) v |= BTN.LEFT;
  if (b(15) || ax > dz) v |= BTN.RIGHT;

  // Unmapped hats often live on axes[9]: -1 idle, 0 up, 0.25 right, 0.5 down, 0.75 left.
  // Only axis 9, and only when it is not centred at -1, so analog triggers on 4/5 are ignored.
  if (!std && gp.axes && gp.axes.length > 9) {
    const h = gp.axes[9];
    if (h != null && h >= -0.5) {
      if (h >= -0.05 && h <= 0.05) v |= BTN.UP;
      else if (h > 0.15 && h < 0.35) v |= BTN.RIGHT;
      else if (h > 0.4 && h < 0.6) v |= BTN.DOWN;
      else if (h > 0.65 && h < 0.85) v |= BTN.LEFT;
    }
  }

  if ((v & 0x0C) === 0x0C) v &= ~0x0C;
  if ((v & 0x03) === 0x03) v &= ~0x03;
  return v;
}

/** Connected pads in index order (holes like index 0,2 are fine). */
export function connectedPads(list) {
  return (list || []).filter(g => g && g.connected).sort((a, b) => a.index - b.index);
}

/**
 * Sticky P1/P2 assignment: first connection order fills empty slots;
 * unplug leaves that slot empty (the other player is not shifted over);
 * the same device coming back (by id) reclaims its slot.
 */
export function createPadSlots() {
  const slots = [null, null]; // {id, index} | null
  const sameDev = (s, g) => s && g && s.id === g.id;
  function update(list) {
    const live = connectedPads(list);
    for (let i = 0; i < 2; i++) {
      if (!slots[i]) continue;
      const byIdx = live.find(g => g.index === slots[i].index && g.id === slots[i].id);
      const byId = live.find(g => sameDev(slots[i], g));
      if (byIdx) slots[i] = { id: byIdx.id, index: byIdx.index };
      else if (byId) slots[i] = { id: byId.id, index: byId.index };
      else slots[i] = null;
    }
    const taken = new Set(slots.filter(Boolean).map(s => `${s.index}\0${s.id}`));
    for (const g of live) {
      const key = `${g.index}\0${g.id}`;
      if (taken.has(key)) continue;
      const empty = slots[0] == null ? 0 : slots[1] == null ? 1 : -1;
      if (empty < 0) break;
      slots[empty] = { id: g.id, index: g.index };
      taken.add(key);
    }
    return slots.map(s => {
      if (!s) return null;
      return live.find(g => g.index === s.index && g.id === s.id) || null;
    });
  }
  return { update, slots };
}

export function combinePads(keyState, assigned, swapAB) {
  const a = assigned || [null, null];
  return [
    swapBits((keyState[0] || 0) | padFromGamepad(a[0]), swapAB),
    swapBits((keyState[1] || 0) | padFromGamepad(a[1]), swapAB),
  ];
}

/** Build a fake Gamepad-like object for tests. */
export function fakePad({ index = 0, id = 'pad', mapping = 'standard', buttons = {}, axes = [0, 0], connected = true } = {}) {
  const n = 18;
  const btns = Array.from({ length: n }, (_, i) => ({ pressed: !!buttons[i], value: buttons[i] ? 1 : 0 }));
  return { index, id, mapping, connected, buttons: btns, axes: axes.slice() };
}

/** Dedupe the SAME event object if several listeners see it (document/window/canvas).
 *  Distinct physical presses are never dropped, even if they share a timeStamp of 0
 *  (some embed / iframe paths do that).
 *
 *  Taps latch: a keydown sets a pending bit that stays until the next frame
 *  consumes it, so a down+up that both happen between two pad samples still
 *  registers as one press (fast taps in an itch iframe were otherwise lost). */
export function createKeyTracker() {
  const keyState = [0, 0];  // currently held
  const pending = [0, 0];   // pressed since last consume()
  const seenDown = new WeakSet();
  const seenUp = new WeakSet();
  function down(e) {
    if (!e) return null;
    if (seenDown.has(e)) return null;
    seenDown.add(e);
    const m = bindingForEvent(e);
    if (m) {
      keyState[m[0]] |= m[1];
      pending[m[0]] |= m[1];
    }
    return m;
  }
  function up(e) {
    if (!e) return null;
    if (seenUp.has(e)) return null;
    seenUp.add(e);
    const m = bindingForEvent(e);
    // pending keeps the bit until consume(), so a tap is not lost
    if (m) keyState[m[0]] &= ~m[1];
    return m;
  }
  function snapshot() {
    return [keyState[0] | pending[0], keyState[1] | pending[1]];
  }
  function consume() {
    const pads = snapshot();
    pending[0] = pending[1] = 0;
    return pads;
  }
  /** Release held keys (e.g. window blur) but keep a just-tapped latch for one frame. */
  function clearHeld() { keyState[0] = keyState[1] = 0; }
  function clear() { keyState[0] = keyState[1] = pending[0] = pending[1] = 0; }
  return { keyState, pending, down, up, snapshot, consume, clearHeld, clear };
}
