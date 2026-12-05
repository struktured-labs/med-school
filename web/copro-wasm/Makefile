# Builds ms_copro.wasm: the coprocessor AI as its own WebAssembly module.
# CPORT = the C reference port of the coprocessor search (same one copro/Makefile uses).
CPORT ?= $(HOME)/projects/grok-pushes/copro-styles-wt/c_port
ZIGCC ?= python3 -m ziglang cc
OUT ?= ../site/ms_copro.wasm
$(OUT): ms_copro_wasm.c $(CPORT)/drm_copro.c $(CPORT)/drm_copro.h
	$(ZIGCC) -target wasm32-wasi -O3 -mexec-model=reactor -I$(CPORT) \
	  -Wl,--export=ms_search_s -Wl,--export=ms_in_ptr -Wl,--export=ms_out_ptr \
	  -Wl,-z,stack-size=1048576 \
	  ms_copro_wasm.c $(CPORT)/drm_copro.c -o $@
