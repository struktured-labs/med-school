// Frame pacing for the emulator loop (pure logic, no DOM; unit-tested in web/test/pacing.mjs).
//
// The NES runs at 60.0988 Hz. A display runs at its own rate (usually 60.00 Hz). The old loop
// kept an accumulator (acc += dt; while (acc >= 16.639 ms) step) which is exact on average but
// fragile at 60 Hz: the margin between a 16.667 ms vsync and a 16.639 ms emulated frame is only
// 0.03 ms, so ordinary rAF jitter (+-0.1..0.3 ms) turned into a tick with 0 steps (a repeated
// image) followed by a tick with 2 steps (a skipped one) several times a second, plus one
// forced skip every ~10 s from the 0.16% rate difference. A hard slide to the wall shows that as
// a hitch in the capsule's motion.
//
// Now the pacer measures the display refresh (median of recent rAF intervals) and locks to it
// when it is a whole divisor of the emulated rate: 1 step per rAF at ~60 Hz, 1 step every 2nd rAF
// at ~120 Hz, every 4th at ~240 Hz (emulation then runs at refresh/N: within 0.2% of real time;
// audio is stretched by the same factor, see setSpeed in main.js). Other refresh rates (75, 144,
// 165 Hz, VRR) keep the accumulator. A missed vsync (interval > 1.5x) catches up with extra
// steps; a long stall (tab hidden) drops time instead of fast-forwarding.
export const NES_FPS = 60.0988;
const FRAME_MS = 1000 / NES_FPS;

export function createPacer({ fps = NES_FPS, maxCatchup = 4, lockTol = 0.02 } = {}) {
  const frameMs = 1000 / fps;
  const dts = [];
  let last = 0, acc = 0, phase = 0, mode = 'acc', div = 1, refresh = frameMs;
  function median() {
    const s = dts.slice().sort((a, b) => a - b);
    const m = s[s.length >> 1];
    // trimmed mean around the median: timestamps are often quantised (0.1 ms), the mean is not
    const near = s.filter(d => Math.abs(d - m) < 0.05 * m);
    return near.reduce((x, y) => x + y, 0) / near.length;
  }
  function classify() {
    if (dts.length < 12) return;
    refresh = median();
    const prevMode = mode;
    mode = 'acc'; div = 1;
    for (const d of [1, 2, 4]) {
      if (Math.abs(refresh * d - frameMs) / frameMs < lockTol) { mode = 'lock'; div = d; break; }
    }
    if (mode !== prevMode) phase = 0;
  }
  return {
    /** now = rAF timestamp (ms). Returns the number of emulated frames to run this tick. */
    tick(now) {
      if (!last) { last = now; return 1; }
      const dt = now - last; last = now;
      if (dt <= 0) return 0;
      if (dt > frameMs * maxCatchup) { acc = frameMs; dts.length = 0; mode = 'acc'; div = 1; phase = 0; return 1; }  // stall
      dts.push(dt); if (dts.length > 32) dts.shift();
      classify();
      if (mode === 'lock') {
        // whole refresh intervals since the last tick (1 normally; 2+ = missed vsync)
        const n = Math.max(1, Math.round(dt / refresh));
        phase += n;
        let steps = 0;
        while (phase >= div) { phase -= div; steps++; }
        return Math.min(steps, maxCatchup);
      }
      acc += dt;
      if (acc > frameMs * maxCatchup) acc = frameMs;
      let steps = 0;
      while (acc >= frameMs) { acc -= frameMs; steps++; }
      return steps;
    },
    /** emulated frames per second right now (for stretching the audio to match) */
    stepHz() { return mode === 'lock' ? 1000 / (refresh * div) : fps; },
    get mode() { return mode + (mode === 'lock' ? div : '') ; },
    reset() { last = 0; acc = 0; phase = 0; dts.length = 0; mode = 'acc'; div = 1; },
  };
}

/** The pre-fix loop, kept for before/after measurements in the test. */
export function createOldPacer({ fps = NES_FPS, maxCatchup = 4 } = {}) {
  const frameMs = 1000 / fps; let last = 0, acc = 0;
  return { tick(now) {
    if (!last) last = now;
    acc += now - last; last = now;
    if (acc > frameMs * maxCatchup) acc = frameMs;
    let s = 0; while (acc >= frameMs) { acc -= frameMs; s++; } return s;
  }, stepHz() { return fps; }, mode: 'old', reset() { last = 0; acc = 0; } };
}
