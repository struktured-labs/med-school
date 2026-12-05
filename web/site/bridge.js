// Mailbox bridge between the emulator (nes.wasm) and the coprocessor AI (ms_copro.wasm).
//
// The cart (iNES mapper 100) has one 512-byte mailbox window per player:
//   window 0 = P1 at $5000, window 1 = P2 at $5200 (offsets below are window-relative).
//   $00-$7F board, $80-$83 capsule colours / speed bytes, $89 style register,
//   $84 GO (cart write) / DONE (host answer), $85 done_col, $86 done_o4 ($FF = no answer yet),
//   $87 tuck_col, $88 tuck_row.
// nes.wasm keeps the bytes the cart writes in `cin` and serves cart reads of $84-$8F from
// `cout`; each cart write to $84 bumps a per-window GO counter.
//
// Call poll() once after every step_frame(). On a new GO it snapshots the 132 request bytes
// plus the style byte and hands them to `dispatch` (a Web Worker in the page, a direct call
// in the node smoke test). Whoever runs the search calls answer() when done; answers for
// a GO that has since been superseded are dropped.
// Used both by the page (main.js) and by web/test/smoke.mjs.

export const REQ_BYTES = 132;      // $00-$83
const OFF_GO = 0x84, OFF_COL = 0x85, OFF_O4 = 0x86, OFF_TCOL = 0x87, OFF_TROW = 0x88, OFF_STYLE = 0x89;

export class CoproBridge {
  /**
   * @param {WebAssembly.Instance} emu  nes.wasm instance (exports cin_ptr/cout_ptr/go_count/memory)
   * @param {(w:number, seq:number, req:Uint8Array, style:number) => void} dispatch
   */
  constructor(emu, dispatch) {
    this.x = emu.exports;
    this.dispatch = dispatch;
    this.lastGo = [this.x.go_count(0), this.x.go_count(1)];
    this.seq = [0, 0];
    this.goFrame = [0, 0];
    this.stats = {
      gos: 0, searches: 0, answers: 0, stale: 0,
      avgMs: 0, maxMs: 0, totalMs: 0,
      nodes: 0, lastNodes: 0, maxNodes: 0,
      avgLatFrames: 0, maxLatFrames: 0, totalLatFrames: 0,   // GO -> DONE, in emulated frames
      perWindow: [{ gos: 0, answers: 0 }, { gos: 0, answers: 0 }],
      last: [null, null],
    };
  }

  // Typed-array views are re-created on each use: memory growth detaches old ones.
  cin() { return new Uint8Array(this.x.memory.buffer, this.x.cin_ptr(), 0x400); }
  cout() { return new Uint8Array(this.x.memory.buffer, this.x.cout_ptr(), 0x400); }

  /** Check both windows for a new GO; call after every emulated frame. */
  poll() {
    for (let w = 0; w < 2; w++) {
      const g = this.x.go_count(w);
      if (g === this.lastGo[w]) continue;
      this.lastGo[w] = g;
      const base = w * 0x200;
      const cin = this.cin();
      const req = cin.slice(base, base + REQ_BYTES);
      const style = cin[base + OFF_STYLE];
      const cout = this.cout();
      cout[base + OFF_GO] = 0;      // GO clears DONE
      cout[base + OFF_O4] = 0xFF;   // no live best yet
      const seq = ++this.seq[w];
      this.goFrame[w] = this.x.frame_count();
      this.stats.gos++; this.stats.searches++; this.stats.perWindow[w].gos++;
      this.dispatch(w, seq, req, style);
    }
  }

  /**
   * Post a search result into window w.
   * @param {number} w
   * @param {number} seq   the seq passed to dispatch
   * @param {ArrayLike<number>} out  [col, o4, done_col, done_o4, tuck_col, tuck_row, tuck_rest]
   * @param {number} nodes search node count
   * @param {number} ms    search time (ms) as measured by the searcher
   * @returns {boolean} false if the answer was stale (a newer GO is pending) and was dropped
   */
  answer(w, seq, out, nodes, ms) {
    if (seq !== this.seq[w]) { this.stats.stale++; return false; }
    const base = w * 0x200;
    const cout = this.cout();
    cout[base + OFF_COL] = out[2];
    cout[base + OFF_O4] = out[3];
    cout[base + OFF_TCOL] = out[4];
    cout[base + OFF_TROW] = out[5];
    cout[base + OFF_GO] = 1;        // DONE
    const s = this.stats;
    s.answers++; s.perWindow[w].answers++;
    s.totalMs += ms; s.avgMs = s.totalMs / s.answers; s.maxMs = Math.max(s.maxMs, ms);
    const lat = this.x.frame_count() - this.goFrame[w];
    s.totalLatFrames += lat; s.avgLatFrames = s.totalLatFrames / s.answers; s.maxLatFrames = Math.max(s.maxLatFrames, lat);
    s.nodes += nodes; s.lastNodes = nodes; s.maxNodes = Math.max(s.maxNodes, nodes);
    s.last[w] = { done_col: out[2], done_o4: out[3], tuck_col: out[4], tuck_row: out[5], nodes, ms };
    return true;
  }
}

/** Instantiate ms_copro.wasm from bytes and return a synchronous search function. */
export async function makeCoproSearch(bytes) {
  const { instance } = await WebAssembly.instantiate(bytes, {});
  const x = instance.exports;
  if (x._initialize) x._initialize();
  return (req, style) => {
    new Uint8Array(x.memory.buffer, x.ms_in_ptr(), REQ_BYTES).set(req);
    const nodes = x.ms_search_s(style) >>> 0;
    const out = Array.from(new Uint8Array(x.memory.buffer, x.ms_out_ptr(), 7));
    return { out, nodes };
  };
}
