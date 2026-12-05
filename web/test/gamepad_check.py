"""Headless check of the Gamepad API path (optional; needs Playwright's Chromium):
    uv run --with playwright python web/test/gamepad_check.py
Injects two fake standard-mapping gamepads, then: pad 1 Start dismisses the overlay and
opens the menu, pad 1 d-pad RIGHT x2 selects 2P, Start starts; pad 2 d-pad LEFT and left
stick RIGHT must move P2's capsule, pad 1 d-pad must move P1's (read via window.msDebug.ram).
"""
import functools, http.server, pathlib, sys, threading, time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
MODE, CFG_MODE, PX = 0x14, 0x305, (0x64, 0xA6)   # from web/test/medschool.labels.ref (.mode, .px P1/P2)
FAKE = """
window.__pads = [0, 1].map(() => ({ b: new Array(17).fill(false), axes: [0, 0, 0, 0] }));
navigator.getGamepads = () => window.__pads.map((p, i) => ({ index: i, id: 'fake' + i, connected: true,
  mapping: 'standard', axes: p.axes, buttons: p.b.map(x => ({ pressed: x, value: x ? 1 : 0 })) }));
"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    srv = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    fails = []
    def check(name, ok, info=""):
        print(("PASS" if ok else "FAIL"), name, info)
        ok or fails.append(name)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.add_init_script(FAKE)
        pg.goto(f"http://localhost:{srv.server_address[1]}/index.html")
        pg.wait_for_function("document.querySelector('#overlay .msg').textContent.includes('start')", timeout=15000)
        ram = lambda a: pg.evaluate(f"msDebug.ram({a})")
        def btn(pad, i, on):
            pg.evaluate(f"window.__pads[{pad}].b[{i}] = {str(on).lower()}")
        def tap(pad, i, hold=0.1, gap=0.3):
            btn(pad, i, True); time.sleep(hold); btn(pad, i, False); time.sleep(gap)
        tap(0, 9, gap=1.0)                       # Start: dismiss overlay (emulation starts)
        check("overlay dismissed by gamepad", pg.evaluate("document.getElementById('overlay').classList.contains('hidden')"))
        if ram(MODE) != 1:
            tap(0, 9, gap=0.8)                   # title -> menu
        check("pad 1 Start -> menu", ram(MODE) == 1, f"mode={ram(MODE)}")
        tap(0, 15); tap(0, 15)                   # d-pad right x2 -> 2P
        check("pad 1 d-pad RIGHT -> 2P mode", ram(CFG_MODE) == 2, f"cfg_mode={ram(CFG_MODE)}")
        tap(0, 9, gap=1.5)                       # start game
        check("game started", ram(MODE) == 2, f"mode={ram(MODE)}")
        time.sleep(1.5)                          # capsule throw (24 frames) + settle
        p2a = ram(PX[1]); btn(1, 14, True); time.sleep(0.6); btn(1, 14, False); p2b = ram(PX[1])
        check("pad 2 d-pad LEFT moves P2", p2b < p2a, f"px {p2a} -> {p2b}")
        pg.evaluate("window.__pads[1].axes[0] = 1"); time.sleep(0.6); pg.evaluate("window.__pads[1].axes[0] = 0")
        p2c = ram(PX[1])
        check("pad 2 left stick RIGHT moves P2", p2c > p2b, f"px {p2b} -> {p2c}")
        p1a = ram(PX[0]); btn(0, 15, True); time.sleep(0.6); btn(0, 15, False); p1b = ram(PX[0])
        check("pad 1 d-pad RIGHT moves P1", p1b > p1a, f"px {p1a} -> {p1b}")
        b.close()
    srv.shutdown()
    print("RESULT:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
