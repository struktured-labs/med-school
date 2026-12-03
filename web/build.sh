#!/usr/bin/env bash
# Builds the two WebAssembly modules of the web player into web/site/:
#   nes.wasm       emulator (web/emu-wasm -> vendored nes-rust core in web/emu), Rust
#   ms_copro.wasm  coprocessor AI (web/copro-wasm + the C port at $CPORT), zig cc
# then runs the headless smoke test (skip with NOTEST=1).
# The copro is built to web/copro-wasm/build/ and compared with the committed, verified
# web/site/ms_copro.wasm; it replaces it only with COPRO_INSTALL=1. The step is skipped with
# a message if $CPORT or zig is missing.
#   CPORT=/path/to/c_port  ZIGCC="zig cc"  COPRO_INSTALL=1  NOTEST=1  web/build.sh
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$here/.." && pwd)"
[ -f "$repo/setenv.sh" ] && source "$repo/setenv.sh"
site="$here/site"

# ---- emulator (needs the rustup toolchain with the wasm32-unknown-unknown target)
export PATH="$HOME/.cargo/bin:$PATH"
if ! rustup target list --installed 2>/dev/null | command grep -qx wasm32-unknown-unknown; then
  echo "error: rust target wasm32-unknown-unknown missing (rustup target add wasm32-unknown-unknown)" >&2
  exit 1
fi
echo "== nes.wasm"
( cd "$here/emu-wasm" && cargo build --quiet --target wasm32-unknown-unknown --release )
cp "$here/emu-wasm/target/wasm32-unknown-unknown/release/medschool_emu_wasm.wasm" "$site/nes.wasm"
echo "   $(stat -c %s "$site/nes.wasm") bytes"

# ---- coprocessor AI
CPORT="${CPORT:-$HOME/projects/grok-pushes/copro-styles-wt/c_port}"
if [ -z "${ZIGCC:-}" ]; then
  if command -v zig >/dev/null; then ZIGCC="zig cc"
  elif python3 -m ziglang version >/dev/null 2>&1; then ZIGCC="python3 -m ziglang cc"
  elif command -v uv >/dev/null && uv run -q --no-project --with ziglang python -m ziglang version >/dev/null 2>&1; then
    ZIGCC="uv run -q --no-project --with ziglang python -m ziglang cc"
  fi
fi
echo "== ms_copro.wasm"
if [ ! -f "$CPORT/drm_copro.c" ]; then
  echo "   skipped: C port not found at CPORT=$CPORT (using committed site/ms_copro.wasm)"
elif [ -z "${ZIGCC:-}" ]; then
  echo "   skipped: no zig (zig / python ziglang / uv) found (using committed site/ms_copro.wasm)"
else
  out="$here/copro-wasm/build/ms_copro.wasm"
  mkdir -p "$(dirname "$out")"
  make -s -B -C "$here/copro-wasm" CPORT="$CPORT" ZIGCC="$ZIGCC" OUT="$out"
  echo "   built $out ($(stat -c %s "$out") bytes)"
  if cmp -s "$out" "$site/ms_copro.wasm"; then
    echo "   byte-identical to committed site/ms_copro.wasm"
  else
    echo "   bytes differ from committed site/ms_copro.wasm (zig version?); behavioural check:"
    node "$here/test/copro_equiv.mjs" "$site/ms_copro.wasm" "$out" | sed 's/^/   /'
    if [ -n "${COPRO_INSTALL:-}" ]; then cp "$out" "$site/ms_copro.wasm"; echo "   installed (COPRO_INSTALL=1)"
    else echo "   kept the committed module (set COPRO_INSTALL=1 to replace it)"; fi
  fi
fi

# ---- smoke test
if [ -z "${NOTEST:-}" ]; then
  echo "== smoke test"
  node "$here/test/smoke.mjs"
fi
