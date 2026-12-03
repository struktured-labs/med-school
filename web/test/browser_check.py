"""Headless-browser check of web/site (optional; needs Playwright's Chromium):
    uv run --with playwright python web/test/browser_check.py [seconds]
Serves web/site on a local port, loads index.html headless, clicks the overlay, uses the
keyboard to go title -> menu -> CPU vs CPU (RIGHT x3) -> game, lets it run, then reads
window.msStats, the on-page debug line and console errors, and screenshots the canvas.
SITE_DIR=/path serves another copy instead (e.g. an unzipped release zip).
"""
import functools, http.server, json, os, pathlib, sys, threading, time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE, OUT = pathlib.Path(os.environ.get("SITE_DIR", ROOT / "site")), ROOT / "test" / "out"
SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://localhost:{srv.server_address[1]}/index.html"
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_page(viewport={"width": 900, "height": 1000})
        pg.on("console", lambda m: m.type in ("error", "warning") and errors.append(f"{m.type}: {m.text}"))
        pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        pg.goto(url)
        pg.wait_for_function("document.querySelector('#overlay .msg').textContent.includes('start')", timeout=15000)
        pg.click("#overlay")
        time.sleep(1.5)
        key = lambda k, hold=0.08, gap=0.25: (pg.keyboard.down(k), time.sleep(hold), pg.keyboard.up(k), time.sleep(gap))
        key("Enter", gap=0.6)                       # title -> menu
        for _ in range(3):
            key("ArrowRight")                       # 1P -> 1P vs CPU -> 2P -> CPU vs CPU
        key("Enter", gap=0.5)                       # start
        key("Backquote")                            # debug line on
        time.sleep(SECONDS)
        stats = pg.evaluate("JSON.stringify(window.msStats)")
        dbg = pg.inner_text("#debug")
        pg.locator("#screen").screenshot(path=str(OUT / "browser_canvas.png"))
        pg.screenshot(path=str(OUT / "browser_page.png"))
        b.close()
    srv.shutdown()
    s = json.loads(stats)
    print("debug line:", dbg)
    print("msStats:", json.dumps({k: v for k, v in s.items() if k != "last"}))
    print("console errors/warnings:", errors or "none")
    ok = s["gos"] > 5 and s["answers"] >= s["gos"] - 2 and s["perWindow"][0]["gos"] > 0 and s["perWindow"][1]["gos"] > 0 \
        and not any(e.startswith(("error", "pageerror")) for e in errors)
    print("RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
