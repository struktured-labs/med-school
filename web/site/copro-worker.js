// Web Worker that runs the coprocessor AI (ms_copro.wasm) off the main thread.
// in : { w, seq, req: Uint8Array(132), style }   (window $00-$83 bytes + $89 style register)
// out: { w, seq, out: [col, o4, done_col, done_o4, tuck_col, tuck_row, tuck_rest], nodes, ms }
//   or { error } if the module failed to load.
'use strict';
let x = null;
const backlog = [];

function handle(m) {
  const t0 = performance.now();
  new Uint8Array(x.memory.buffer, x.ms_in_ptr(), 132).set(m.req);
  const nodes = x.ms_search_s(m.style) >>> 0;
  const out = Array.from(new Uint8Array(x.memory.buffer, x.ms_out_ptr(), 7));
  postMessage({ w: m.w, seq: m.seq, out, nodes, ms: performance.now() - t0 });
}

onmessage = e => (x ? handle(e.data) : backlog.push(e.data));

fetch('ms_copro.wasm')
  .then(r => { if (!r.ok) throw new Error(`ms_copro.wasm: HTTP ${r.status}`); return r.arrayBuffer(); })
  .then(b => WebAssembly.instantiate(b, {}))
  .then(({ instance }) => {
    x = instance.exports;
    if (x._initialize) x._initialize();
    postMessage({ ready: true });
    backlog.splice(0).forEach(handle);
  })
  .catch(err => postMessage({ error: String(err) }));
