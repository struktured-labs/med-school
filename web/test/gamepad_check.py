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
CFG_MODE = 0x305


def labels(path=ROOT / "test" / "medschool.labels.ref"):
    """label -> sorted addresses (P1 copy first), like p2pad.mjs. Never hard-code RAM addresses:
    the old (0x64, 0xA6) went stale when the RAM layout moved and read P2 state, not P2 px."""
    L = {}
    for line in open(path):
        f = line.split()
        if len(f) == 3 and f[0] == "al" and f[2].startswith("."):
            L.setdefault(f[2][1:], []).append(int(f[1], 16))
    return {k: sorted(v) for k, v in L.items()}


_L = labels()
MODE, PX = _L["mode"][0], (_L["px"][0], _L["px"][1])
STATE, THROW = (_L["state"][0], _L["state"][1]), (_L["throw_t"][0], _L["throw_t"][1])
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
        t0 = time.time()                         # title -> menu; the title may still be booting
        while ram(MODE) != 1 and time.time() - t0 < 8:   # (slow under load): retry Start
            if ram(MODE) == 0:
                tap(0, 9, gap=0.8)
            else:
                time.sleep(0.1)
        check("pad 1 Start -> menu", ram(MODE) == 1, f"mode={ram(MODE)}")
        tap(0, 15); tap(0, 15)                   # d-pad right x2 -> 2P
        check("pad 1 d-pad RIGHT -> 2P mode", ram(CFG_MODE) == 2, f"cfg_mode={ram(CFG_MODE)}")
        tap(0, 9, gap=1.5)                       # start game
        t0 = time.time()
        while ram(MODE) == 1 and time.time() - t0 < 6:   # menu needs a fresh Start under load
            tap(0, 9, gap=1.0)
        check("game started", ram(MODE) == 2, f"mode={ram(MODE)}")
        def ready(i, t=6.0):
            # press only while player i's capsule is falling, out of the throw, high in the
            # bottle (a press that lands in the 24-frame throw or across a lock is lost --
            # that was the "px 3 -> 3" flake)
            t0 = time.time()
            while time.time() - t0 < t:
                if ram(STATE[i]) == 1 and ram(THROW[i]) == 0 and ram(PX[i] + 1) <= 6:
                    return True
                time.sleep(0.02)
            return False
        def hold(i, press, release, secs=0.35):
            """hold a direction on pad i; return (px before, px values seen while the same capsule
            is in play). Sampling matters: with an idle player the stack is high and the capsule
            can lock mid-hold, after which px resets to the spawn column."""
            for attempt in range(3):
                ready(i)
                p0 = ram(PX[i]); seen = []
                press(); t0 = time.time()
                while time.time() - t0 < secs:
                    if ram(STATE[i]) == 1 and ram(THROW[i]) == 0:
                        seen.append(ram(PX[i]))
                    else:
                        break
                    time.sleep(0.01)
                release(); time.sleep(0.1)
                if seen:
                    return p0, seen
            return p0, seen
        time.sleep(0.5)
        p2a, seen = hold(1, lambda: btn(1, 14, True), lambda: btn(1, 14, False))
        check("pad 2 d-pad LEFT moves P2", min(seen, default=p2a) < p2a, f"px {p2a} -> {seen[-1:] }")
        p2b, seen = hold(1, lambda: pg.evaluate("window.__pads[1].axes[0] = 1"), lambda: pg.evaluate("window.__pads[1].axes[0] = 0"))
        check("pad 2 left stick RIGHT moves P2", max(seen, default=p2b) > p2b, f"px {p2b} -> {seen[-1:]}")
        p1a, seen = hold(0, lambda: btn(0, 15, True), lambda: btn(0, 15, False))
        check("pad 1 d-pad RIGHT moves P1", max(seen, default=p1a) > p1a, f"px {p1a} -> {seen[-1:]}")
        b.close()
    srv.shutdown()
    print("RESULT:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
