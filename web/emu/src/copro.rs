// med-school patch: coprocessor mailbox window for iNES mapper 100.
//
// The cart talks to one coprocessor per player through a 512-byte window:
//   window 0 (P1) at $5000-$51FF, window 1 (P2) at $5200-$53FF.
// CPU writes to $5000-$53FF land in the input register file `cin`. A write to
// window offset $84 is GO: it clears DONE (cout[$84]) and bumps that window's GO
// counter so the host notices a new search request.
// CPU reads of window offsets $84-$8F come from the output register file `cout`
// (DONE + answers, filled in by the host); every other offset reads back `cin`.
// $5400-$57FF is a direct view of `cout` (used by test harnesses to post answers).
//
// The host (JS) owns the actual search: it polls `go`, copies `cin`, and writes
// the answer into `cout` some frames later, like the FPGA coprocessor would.

pub const WINDOW_BYTES: usize = 0x400;

pub struct CoproWindow {
	pub cin: [u8; WINDOW_BYTES],
	pub cout: [u8; WINDOW_BYTES],
	/// GO counters, one per window (wrapping).
	pub go: [u32; 2]
}

impl CoproWindow {
	pub fn new() -> Self {
		CoproWindow {
			cin: [0; WINDOW_BYTES],
			cout: [0; WINDOW_BYTES],
			go: [0; 2]
		}
	}

	pub fn clear(&mut self) {
		self.cin = [0; WINDOW_BYTES];
		self.cout = [0; WINDOW_BYTES];
	}

	/// True if this CPU address belongs to the window.
	pub fn claims(address: u16) -> bool {
		address >= 0x5000 && address < 0x5800
	}

	pub fn load(&self, address: u16) -> u8 {
		match address < 0x5400 {
			true => {
				let off = (address - 0x5000) as usize;
				let loc = off & 0x1FF;
				match loc >= 0x84 && loc < 0x90 {
					true => self.cout[off],
					false => self.cin[off]
				}
			},
			false => self.cout[(address - 0x5400) as usize]
		}
	}

	pub fn store(&mut self, address: u16, value: u8) {
		match address < 0x5400 {
			true => {
				let off = (address - 0x5000) as usize;
				self.cin[off] = value;
				match (off & 0x1FF) == 0x84 {
					true => {
						self.cout[off] = 0;
						let w = off >> 9;
						self.go[w] = self.go[w].wrapping_add(1);
					},
					false => {}
				}
			},
			false => self.cout[(address - 0x5400) as usize] = value
		}
	}
}
