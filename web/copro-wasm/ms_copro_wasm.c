/* ms_copro_wasm.c: WebAssembly entry point for the Med School coprocessor AI.
 * Same contract as copro/ms_copro_shim.c (the native harness shim), compiled with the
 * unmodified C reference port of the coprocessor search into its own .wasm module.
 * The page never links this into the emulator: JS copies the cart's mailbox bytes in,
 * calls ms_search_s, and writes the answer back into the emulator's mailbox.
 *   in[0..127]  = window $00-$7F (board), in[128..131] = $80-$83 (pill colours / speed)
 *   styreg      = window $89 byte ($A1..$A5 = personality, else exact search)
 *   out[0..6]   = col, o4, done_col, done_o4, tuck_col, tuck_row, tuck_rest
 *   returns search node count. */
#include "drm_copro.h"
#include <string.h>

static unsigned char g_in[256];
static unsigned char g_out[16];
unsigned char *ms_in_ptr(void) { return g_in; }
unsigned char *ms_out_ptr(void) { return g_out; }

static const unsigned char TUCK_O4[4] = { 2, 1, 3, 0 };

unsigned ms_search_s(int styreg)
{
	drm_cfg cfg; drm_cfg_shipped(&cfg);
	cfg.style = drm_style_decode(styreg);
	drm_in di; drm_out o;
	memcpy(di.board, g_in, 128);
	di.ca = g_in[128]; di.cb = g_in[129]; di.na = g_in[130]; di.nb = g_in[131];
	drm_search(&cfg, &di, &o);
	unsigned char *out = g_out;
	out[0] = o.col; out[1] = o.o4; out[2] = o.done_col; out[3] = o.done_o4;
	out[4] = o.tuck_col; out[5] = o.tuck_row; out[6] = 0xFF;
	if (o.tuck_col != 0xFF)
		for (int k = 0; k < o.tcnt; k++)
			if (o.cand[k].approach == o.tuck_col && o.cand[k].trigger == o.tuck_row &&
			    o.cand[k].target == o.done_col && TUCK_O4[o.cand[k].orient] == o.done_o4) { out[6] = o.cand[k].rest; break; }
	return o.nodes;
}
