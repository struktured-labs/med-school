# Vendored NES core (nes-rust)

`src/` is vendored from [takahirox/nes-rust](https://github.com/takahirox/nes-rust)
(MIT, see `LICENSE`), upstream commit `31cc8fa1df44d069f2e18148184520a4c29dbeaf`
(2020-08-27). Upstream's `cli/` and `wasm/` (wasm-bindgen) front ends are not vendored;
`../emu-wasm/` is our own plain C-ABI wasm front end.

## Med School patches (all marked `med-school patch` in the source)
| File | Change |
|---|---|
| `mapper.rs` | iNES mapper 100 is created as MMC1 instead of panicking. The cart programs MMC1 into an NROM-equivalent layout (32K PRG, 8K CHR, vertical mirroring). |
| `copro.rs` (new) | Coprocessor mailbox window `$5000-$57FF`: `cin`/`cout` register files and per-window GO counters (see the file header for the exact read/write rules). |
| `cpu.rs` | CPU bus routes `$5000-$57FF` to the window before the generic `$4020-$5FFF` RAM; window cleared on power-on; `set_pad` (full pad byte for either port; upstream only routed Start/Select to pad 1), `peek_ram`/`poke_ram` for debugging. |
| `joypad.rs` | `set_state(byte)`: A=$80 B=$40 Select=$20 Start=$10 Up=$08 Down=$04 Left=$02 Right=$01. |
| `apu.rs` | Output at exactly 44100 Hz (fractional phase vs the 1789773 Hz CPU clock) with the mixer averaged over each sample period. Upstream point-sampled every 40 CPU cycles (~44744 Hz, aliased). |
| `ppu.rs` | Pixel for dot `cycle` is drawn at x = `cycle - 2` (dots 2..=257). Upstream used `cycle - 1` (its own TODO noted -2 looked right), which shifted the picture 1 px right and wrapped garbage into column 0. Edge columns now match the fceux reference shots. |
| `lib.rs` | `Nes::set_pad`, `copro()`, `copro_mut()`, `peek_ram()`, `poke_ram()`. |
| `Cargo.toml` | New, local (edition 2015, same as upstream). |
