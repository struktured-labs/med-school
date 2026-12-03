//! Med School web build: the vendored nes-rust core (../emu) behind plain C-ABI exports.
//!
//! No wasm-bindgen: the page instantiates nes.wasm with no imports and talks to it through
//! the exports below plus typed-array views on the exported `memory`.
//! (Views must be re-created if `memory.buffer` changes, i.e. after memory growth.)
//!
//! Typical frame (see web/site/main.js):
//!   set_pad(0, p1); set_pad(1, p2); step_frame();
//!   blit framebuffer_ptr() (RGBA 256x240); n = audio_pull(N) -> n f32 at audio_ptr();
//!   poll go_count(w) and service the coprocessor window via cin_ptr()/cout_ptr().
#![allow(static_mut_refs)]

use nes_rust::audio::Audio;
use nes_rust::button;
use nes_rust::display::Display;
use nes_rust::input::Input;
use nes_rust::rom::Rom;
use nes_rust::Nes;

pub const WIDTH: usize = 256;
pub const HEIGHT: usize = 240;
const FB_BYTES: usize = WIDTH * HEIGHT * 4;
const AUDIO_RING: usize = 16384; // ~370 ms at 44.1 kHz
const AUDIO_OUT: usize = 8192;

static mut FB: [u8; FB_BYTES] = [0; FB_BYTES];
static mut RING: [f32; AUDIO_RING] = [0.0; AUDIO_RING];
static mut RING_W: usize = 0; // total samples written (monotonic)
static mut RING_R: usize = 0; // total samples read (monotonic)
static mut AOUT: [f32; AUDIO_OUT] = [0.0; AUDIO_OUT];
static mut NES: Option<Box<Nes>> = None;
static mut STAGING: Vec<u8> = Vec::new();
static mut FRAMES: u32 = 0;

/// Display that writes RGBA straight into the static framebuffer.
struct FbDisplay;
impl Display for FbDisplay {
	fn render_pixel(&mut self, x: u16, y: u16, c: u32) {
		// nes-rust palette entries are 0x00BBGGRR
		let i = (y as usize * WIDTH + x as usize) * 4;
		if i + 3 < FB_BYTES {
			unsafe {
				FB[i] = (c & 0xff) as u8;
				FB[i + 1] = ((c >> 8) & 0xff) as u8;
				FB[i + 2] = ((c >> 16) & 0xff) as u8;
				FB[i + 3] = 255;
			}
		}
	}
	fn vblank(&mut self) {}
	fn copy_to_rgba_pixels(&self, pixels: &mut [u8]) {
		unsafe { pixels[..FB_BYTES].copy_from_slice(&FB) }
	}
}

/// Audio sink: ring buffer; when full the oldest samples are dropped (keeps latency bounded
/// when the page is not pulling, e.g. before the first click starts the AudioContext).
struct RingAudio;
impl Audio for RingAudio {
	fn push(&mut self, value: f32) {
		unsafe {
			RING[RING_W % AUDIO_RING] = value;
			RING_W += 1;
			if RING_W - RING_R > AUDIO_RING {
				RING_R = RING_W - AUDIO_RING;
			}
		}
	}
	fn copy_sample_buffer(&mut self, _buf: &mut [f32]) {}
}

/// Pads are driven with set_pad (full state each frame), so the event queue is unused.
struct NoInput;
impl Input for NoInput {
	fn get_input(&mut self) -> Option<(button::Button, button::Event)> {
		None
	}
	fn press(&mut self, _b: button::Button) {}
	fn release(&mut self, _b: button::Button) {}
}

fn nes() -> Option<&'static mut Nes> {
	unsafe { NES.as_deref_mut() }
}

/// Creates the console (idempotent). Called implicitly by load_rom.
#[no_mangle]
pub extern "C" fn init() {
	unsafe {
		if NES.is_none() {
			NES = Some(Box::new(Nes::new(Box::new(NoInput), Box::new(FbDisplay), Box::new(RingAudio))));
		}
	}
}

/// Returns a pointer to a `len`-byte staging buffer for the ROM image (write it, then load_rom).
#[no_mangle]
pub extern "C" fn alloc_rom(len: u32) -> *mut u8 {
	unsafe {
		STAGING = vec![0u8; len as usize];
		STAGING.as_mut_ptr()
	}
}

/// Loads an iNES image from (ptr, len) (normally the alloc_rom buffer) and powers on.
/// Returns 0 = ok, 1 = not an iNES image, 2 = unsupported mapper, 3 = truncated image.
#[no_mangle]
pub extern "C" fn load_rom(ptr: *const u8, len: u32) -> i32 {
	let data = unsafe { std::slice::from_raw_parts(ptr, len as usize) }.to_vec();
	if data.len() < 16 || &data[0..4] != b"NES\x1a" {
		return 1;
	}
	let mapper = (data[7] & 0xF0) | (data[6] >> 4);
	match mapper {
		0 | 1 | 2 | 3 | 4 | 100 => {}
		_ => return 2,
	}
	let need = 16 + data[4] as usize * 0x4000 + data[5] as usize * 0x2000;
	if data.len() < need {
		return 3;
	}
	init();
	let n = nes().unwrap();
	n.set_rom(Rom::new(data));
	n.bootup();
	unsafe {
		FRAMES = 0;
		RING_R = RING_W;
		STAGING = Vec::new();
	}
	0
}

/// Runs the emulator until the PPU finishes a frame.
#[no_mangle]
pub extern "C" fn step_frame() {
	if let Some(n) = nes() {
		n.step_frame();
		unsafe { FRAMES = FRAMES.wrapping_add(1) }
	}
}

#[no_mangle]
pub extern "C" fn frame_count() -> u32 {
	unsafe { FRAMES }
}

/// Soft reset (the console's reset button).
#[no_mangle]
pub extern "C" fn reset() {
	if let Some(n) = nes() {
		n.reset();
	}
}

/// RGBA, 256x240, row-major, 4 bytes per pixel.
#[no_mangle]
pub extern "C" fn framebuffer_ptr() -> *const u8 {
	unsafe { FB.as_ptr() }
}

#[no_mangle]
pub extern "C" fn audio_rate() -> u32 {
	nes_rust::apu::SAMPLE_RATE as u32
}

/// Samples waiting in the ring.
#[no_mangle]
pub extern "C" fn audio_available() -> u32 {
	unsafe { (RING_W - RING_R) as u32 }
}

/// Moves up to `max` mono f32 samples (range 0..~1, not DC-centred) to audio_ptr(); returns count.
#[no_mangle]
pub extern "C" fn audio_pull(max: u32) -> u32 {
	unsafe {
		let n = (RING_W - RING_R).min(max as usize).min(AUDIO_OUT);
		for i in 0..n {
			AOUT[i] = RING[(RING_R + i) % AUDIO_RING];
		}
		RING_R += n;
		n as u32
	}
}

#[no_mangle]
pub extern "C" fn audio_ptr() -> *const f32 {
	unsafe { AOUT.as_ptr() }
}

/// Full button state for pad `port` (0 = P1, 1 = P2):
/// A=$80 B=$40 Select=$20 Start=$10 Up=$08 Down=$04 Left=$02 Right=$01.
#[no_mangle]
pub extern "C" fn set_pad(port: u32, state: u32) {
	if let Some(n) = nes() {
		n.set_pad(port as u8, state as u8);
	}
}

/// Coprocessor input register file (1 KiB: window 0 at +0, window 1 at +0x200).
#[no_mangle]
pub extern "C" fn cin_ptr() -> *const u8 {
	init();
	nes().unwrap().copro().cin.as_ptr()
}

/// Coprocessor output register file (1 KiB, same layout). The host writes answers here.
#[no_mangle]
pub extern "C" fn cout_ptr() -> *mut u8 {
	init();
	nes().unwrap().copro_mut().cout.as_mut_ptr()
}

/// Pointer to the two u32 GO counters (window 0, window 1).
#[no_mangle]
pub extern "C" fn go_ptr() -> *const u32 {
	init();
	nes().unwrap().copro().go.as_ptr()
}

/// GO counter of window `w` (0 or 1); bumps each time the cart writes W+$84.
#[no_mangle]
pub extern "C" fn go_count(w: u32) -> u32 {
	match nes() {
		Some(n) => n.copro().go[(w & 1) as usize],
		None => 0,
	}
}

/// Debug: internal RAM read ($0000-$07FF, mirrored); no side effects.
#[no_mangle]
pub extern "C" fn ram_read(addr: u32) -> u32 {
	match nes() {
		Some(n) => n.peek_ram(addr as u16) as u32,
		None => 0,
	}
}

/// Debug/test only: internal RAM write.
#[no_mangle]
pub extern "C" fn ram_write(addr: u32, value: u32) {
	if let Some(n) = nes() {
		n.poke_ram(addr as u16, value as u8);
	}
}
