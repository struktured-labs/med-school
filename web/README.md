# Med School: browser build (itch.io HTML5)

`web/site/` is a self-contained static site. Zip its *contents* (so `index.html` sits at the
zip root) and upload it as an HTML5 game:

```sh
cd web/site && zip -r ../med-school-web.zip . && cd -
```

It plays `med-school.nes`, the copro ROM (md5 `8012db39c65e642972ba05e528b9641a`, iNES
mapper 100). The emulator and the coprocessor AI are two separate WebAssembly modules.

| File | What it is |
|---|---|
| `index.html` | Page: 3x integer-scaled pixelated canvas (2x on small viewports), "click to start" overlay, controls legend |
| `main.js` | Fixed-timestep loop, input, audio, worker wiring |
| `bridge.js` | Coprocessor mailbox bridge (shared with the node smoke test) |
| `copro-worker.js` | Web Worker that runs `ms_copro.wasm` |
| `audio-worklet.js` | AudioWorklet sink (DC blocker, bounded queue) |
| `nes.wasm` | Emulator: vendored nes-rust core + Med School patches (~54 KB, no imports) |
| `ms_copro.wasm` | Coprocessor AI: the unmodified C port of the search (~160 KB, no imports) |
| `med-school.nes` | The cart |

## Architecture

```
            main thread                                         Web Worker
 ┌──────────────────────────────────────────┐            ┌──────────────────────┐
 │ nes.wasm (6502 + PPU + APU + MMC1)       │            │ copro-worker.js       │
 │   cart writes $5000-$53FF -> cin[]       │  postMessage│   ms_copro.wasm       │
 │   cart write W+$84 (GO) -> go[w]++       │ ─────────▶ │   ms_search_s(style)  │
 │   cart reads W+$84..$8F <- cout[]        │ {w,seq,    │   ~5-10 ms avg,       │
 │                                          │  132 bytes,│   ~20-25 ms worst     │
 │ bridge.js, after every step_frame():     │  style}    │                       │
 │   go[w] changed? snapshot cin[W+0..131]  │            │                       │
 │   + style cin[W+$89], cout[W+$84]=0,     │ ◀───────── │ {w,seq,out[7],nodes,ms}│
 │   cout[W+$86]=$FF, send to worker        │            └──────────────────────┘
 │ on answer (dropped if seq is stale):     │
 │   cout[W+$85..$88] = done_col, done_o4,  │
 │   tuck_col, tuck_row; cout[W+$84] = 1    │
 └──────────────────────────────────────────┘
```

* Windows: `W = $5000` for P1 (window 0) and `$5200` for P2 (window 1). The window rules
  follow `tools/cynes_copro_window.patch` and are implemented in `web/emu/src/copro.rs`.
* Call rate: the cart raises GO **once per capsule per CPU-controlled player**. In the smoke
  test, CPU vs CPU makes 12-17 GOs per window in 1500 frames (about one every 40-50 frames at
  level 11, low speed). 1P vs CPU raises GOs only on window 1.
* Latency: in headless Chromium the answer reached the cart 0.3 frames after GO on average,
  1 frame at most (`msStats.avgLatFrames`/`maxLatFrames`). The search takes 8-10 ms of
  the 16.7 ms frame. The smoke test delays answers by `LAT` frames (default 3) and also
  passes with 0 and 10. The FPGA also live-publishes its running best at `$85/$86` while it searches. The
  web bridge posts only the final answer. The cart's driver waits for DONE (or a non-$FF
  `$86`) before it soft-drops, so the result is the same.
* Detection: the cart reads `$5085/$5285` and compares them with the open-bus high byte. With
  this window both reads return 0, so `copro_ok = 3`.
* If Web Workers are unavailable, the search runs on the main thread instead, with the same
  bridge (`window.msStats.worker === 'main-thread'`).

`window.msStats` exposes `gos, searches, answers, stale, avgMs, maxMs, nodes, lastNodes,
maxNodes, perWindow[], last[]`. Press **`** (backquote) or **F2** to show the debug line.
`window.msDebug.ram(addr)` reads CPU RAM.

## Controls

| | Player 1 | Player 2 |
|---|---|---|
| Move | Arrow keys | I / J / K / L |
| Rotate A / B | X / Z | H / G |
| Start | Enter | Y |
| Select | Shift or Space | T |

Gamepads use the standard mapping. The first connected pad is P1 and the second is P2. Pads
work alongside the keyboard (their inputs are OR-ed). Buttons 0/3 = A, 1/2 = B, 8 = Select,
9 = Start; the d-pad (12-15) and the left stick both move.

## Build

```sh
web/build.sh            # nes.wasm + ms_copro.wasm, then the node smoke test
NOTEST=1 web/build.sh   # skip the test
```

* `nes.wasm`: `web/emu-wasm` is a `cdylib` with plain `#[no_mangle] extern "C"` exports and no
  wasm-bindgen. It is built with the rustup toolchain (`~/.cargo/bin`) for
  `wasm32-unknown-unknown`.
  Exports: `init, alloc_rom, load_rom, step_frame, frame_count, reset, framebuffer_ptr`
  (RGBA 256x240), `audio_rate` (44100), `audio_available, audio_pull, audio_ptr` (mono f32),
  `set_pad(port, byte)` (A=$80 B=$40 Sel=$20 Start=$10 Up=$08 Down=$04 Left=$02 Right=$01),
  `cin_ptr, cout_ptr, go_ptr, go_count, ram_read, ram_write`.
* `ms_copro.wasm`: `web/copro-wasm/Makefile` compiles the C port at `$CPORT` (default
  `~/projects/grok-pushes/copro-styles-wt/c_port`) with zig cc. It looks for `zig`, then
  `python3 -m ziglang`, then `uv --with ziglang`. The output goes to
  `web/copro-wasm/build/` and is compared with the committed, verified `site/ms_copro.wasm`.
  The committed module is replaced only when `COPRO_INSTALL=1` is set. If the C port or zig is
  missing, the step is skipped.
  Different zig versions emit different bytes. `web/test/copro_equiv.mjs` checks that two
  builds give identical answers and node counts on 300 random boards across all style bytes.
  zig 0.17.1 differs in bytes from the committed build but passes 300/300.

## Tests

```sh
node web/test/smoke.mjs [frames] [--poke]                              # headless, node >= 18
uv run --no-project --with playwright python web/test/browser_check.py  # headless Chromium
uv run --no-project --with playwright python web/test/gamepad_check.py  # fake Gamepad API
node web/test/visual.mjs [--rom R.nes --labels R.labels --tag T]       # screenshots, WAVs, top-out probes
```

* `smoke.mjs`: boots the ROM, goes title → menu → mode with real START/RIGHT presses
  (`--poke` writes `$0305` instead), then plays "1P vs CPU" and "CPU vs CPU". It checks copro
  detection, GO/answer flow on the right windows, nonzero search nodes, board changes and
  ~734 audio samples per frame. It writes PNGs to `web/test/out/` (gitignored). It needs
  `web/test/medschool.labels.ref` (a copy of the build's ca65 label file).
* `visual.mjs`: renders any ROM and writes `out/<tag>_*`. It saves title, menu and HUD
  screenshots, a frozen board of same-coloured capsules (plus a 4x bottle crop), and a 10 s WAV of
  the title and of the game with their song ids and a time-aligned similarity score. It also runs
  top-out and garbage-in-spawn-cell timelines (state, spawn-cell pixels, neck sprites) and a 1P vs
  CPU round-over screen. Use it to compare a build with an older one.
* `browser_check.py`: serves `site/`, clicks the overlay, starts CPU vs CPU from the keyboard,
  then checks `msStats`, the debug line and the console for errors.
* `gamepad_check.py`: injects two fake pads. It checks that pad 1 Start dismisses the overlay
  and navigates the menu, and that pad 2's d-pad and stick move P2's capsule.

## Known caveats

* **Needs http(s).** `fetch` of the wasm/ROM, module scripts and Workers do not work from
  `file://`. Use itch.io, any static host, or `python3 -m http.server -d web/site`.
* **AudioWorklet** needs a secure context (https or localhost). Elsewhere the page falls
  back to ScriptProcessor. If the browser refuses a 44100 Hz context, the page resamples
  linearly.
* Starting from a **gamepad** dismisses the overlay, but some browsers keep audio suspended
  until a click or key press. Any later click or key resumes it.
* **Emulator accuracy.** nes-rust is not cycle-exact. It has an approximate APU frame
  sequencer, does mid-scanline sprite evaluation in one go, and has no open bus. The ROM
  needs none of these. One upstream PPU bug was fixed: the picture was shifted 1 px right
  with garbage in column 0. The output now matches the fceux reference at both edges.
* The loop is a fixed 60.0988 Hz timestep driven by `requestAnimationFrame`. On a 50 Hz
  display some ticks run two frames. If the tab stalls for more than 4 frames, the time is
  dropped rather than fast-forwarded.
* There is no reset button, no save states and no PAL mode.
* `nes.wasm` holds its state in statics, so use one instance per page. Create a new
  `WebAssembly.Instance` for a second console, as the smoke test does.
