// Frame pacing regression (item 7, Dec 2026): simulated rAF timestamps for several displays.
// Counts ticks that repeat an image (0 steps) and ticks that skip one (>= 2 steps) for the old
// accumulator loop and for site/pacing.js, and checks the emulation rate stays real-time.
//   node web/test/pacing.mjs [--report]
import { createPacer, createOldPacer, NES_FPS } from '../site/pacing.js';

let seed = 12345; const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
const gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());

function sim(mk, hz, sigma, seconds, extra = null) {
  const p = mk(); const dt0 = 1000 / hz; let t = 1000, steps = 0, ticks = 0, dup = 0, skip = 0, emuMs = 0;
  const hist = {};
  for (let i = 0; i < hz * seconds; i++) {
    t += dt0 + gauss() * sigma; if (extra) t += extra(i);
    const s = p.tick(t); ticks++; steps += s;
    hist[s] = (hist[s] || 0) + 1;
    if (i > 40) { if (s === 0) dup++; else if (s >= 2) skip++; }
  }
  return { ticks, steps, dup, skip, hist, rate: steps / ((t - 1000) / 1000), mode: p.mode };
}
const rows = [];
const cases = [["60.00 Hz  sigma 0.05 ms", 60, 0.05], ["60.00 Hz  sigma 0.30 ms", 60, 0.3], ["59.94 Hz  sigma 0.10 ms", 59.94, 0.1],
  ["120 Hz    sigma 0.10 ms", 120, 0.1], ["144 Hz    sigma 0.10 ms", 144, 0.1], ["75 Hz     sigma 0.10 ms", 75, 0.1]];
let fails = 0; const check = (n, ok, info = "") => { if (!ok) fails++; console.log(`${ok ? "PASS" : "FAIL"}  ${n} ${info}`); };
for (const [name, hz, sg] of cases) {
  const o = sim(createOldPacer, hz, sg, 120), n = sim(createPacer, hz, sg, 120);
  rows.push(`${name}: old dup ${o.dup} skip ${o.skip} rate ${o.rate.toFixed(3)} | new dup ${n.dup} skip ${n.skip} rate ${n.rate.toFixed(3)} (${n.mode})`);
  if (hz === 60 || hz === 59.94) {
    check(`${name}: no repeated or skipped image in 120 s`, n.dup === 0 && n.skip === 0, `old ${o.dup}/${o.skip} new ${n.dup}/${n.skip}`);
    check(`${name}: emulation within 0.3% of real time`, Math.abs(n.rate / NES_FPS - 1) < 0.003, `${n.rate.toFixed(3)} fps`);
  } else if (hz === 120) {
    check(`${name}: exactly every 2nd tick steps`, n.skip === 0 && n.hist[0] > 0 && !n.hist[2] && Math.abs(n.rate / NES_FPS - 1) < 0.003, `rate ${n.rate.toFixed(3)} skip ${n.skip}`);
  } else {
    check(`${name}: accumulator keeps real-time rate and never steps more than 2`, Math.abs(n.rate / NES_FPS - 1) < 0.0005 && !n.hist[3], `rate ${n.rate.toFixed(3)}`);
  }
}
// a missed vsync (one 33 ms interval) must catch up with 2 steps, a stall must not fast-forward
{
  const p = createPacer(); let t = 0; for (let i = 0; i < 100; i++) p.tick(t += 16.667);
  const s = p.tick(t += 33.33); check("missed vsync catches up (2 steps)", s === 2, `steps ${s}`);
  const s2 = p.tick(t += 5000); check("long stall drops time (1 step)", s2 === 1, `steps ${s2}`);
  check("steady again after a stall", [1, 2, 3].every(() => p.tick(t += 16.667) <= 2));
}
if (process.argv.includes("--report")) console.log("\n" + rows.join("\n"));
console.log(fails ? "PACING CHECKS FAILED" : "pacing checks passed");
process.exit(fails ? 1 : 0);
