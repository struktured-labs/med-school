// AudioWorklet sink for the emulator's mono f32 samples (0..~1, not DC-centred).
// The main thread posts Float32Array chunks every emulated frame; this plays them in order,
// removes DC with a one-pole high-pass, and trims the queue if it grows past MAX_QUEUE so
// latency stays bounded. On underrun it holds the last value (no clicks).
const MAX_QUEUE = 4096; // samples (~90 ms at 44.1 kHz)

class EmuSink extends AudioWorkletProcessor {
  constructor() {
    super();
    this.chunks = [];
    this.pos = 0;
    this.queued = 0;
    this.last = 0;
    this.x1 = 0;
    this.y1 = 0;
    this.port.onmessage = e => {
      this.chunks.push(e.data);
      this.queued += e.data.length;
      while (this.queued - this.pos > MAX_QUEUE && this.chunks.length > 1) {
        this.queued -= this.chunks[0].length;
        this.chunks.shift();
        this.pos = 0;
      }
    };
  }
  process(_inputs, outputs) {
    const out = outputs[0][0];
    for (let i = 0; i < out.length; i++) {
      let v = this.last;
      if (this.chunks.length) {
        const c = this.chunks[0];
        v = c[this.pos++];
        if (this.pos >= c.length) { this.chunks.shift(); this.queued -= c.length; this.pos = 0; }
        this.last = v;
      }
      const y = v - this.x1 + 0.995 * this.y1;   // DC blocker
      this.x1 = v; this.y1 = y;
      out[i] = y * 0.9;
    }
    for (let ch = 1; ch < outputs[0].length; ch++) outputs[0][ch].set(out);
    return true;
  }
}
registerProcessor('emu-sink', EmuSink);
