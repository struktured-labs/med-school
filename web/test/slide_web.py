#!/usr/bin/env python3
"""Headless web slide probe (item 7): hold LEFT to the wall and RIGHT back in a 1P game and record,
for every requestAnimationFrame, the emulated frame counter, the capsule column in RAM and the
bottle pixels on the canvas. Reports repeated images (0 emulated frames in a tick), skipped
images (>=2), the pacer mode, and writes a frame strip PNG.

  python3 web/test/slide_web.py [--site DIR] [--labels FILE] [--out DIR] [--chrome PATH] [--check]
"""
import argparse, base64, functools, http.server, json, pathlib, sys, threading, time
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent

def labels(path):
    L = {}
    for line in open(path):
        f = line.split()
        if len(f) == 3 and f[0] == "al" and f[2].startswith("."): L.setdefault(f[2][1:], []).append(int(f[1], 16))
    return {k: sorted(v) for k, v in L.items()}

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

JS = """
(a) => new Promise(res => {
  const out = [], c = document.getElementById('screen'), g = c.getContext('2d');
  let prevF = window.msDebug.frame(), n = 0;
  function t(now) {
    const f = window.msDebug.frame();
    const im = g.getImageData(96, 80, 64, 128).data;     // 1P bottle: tiles 12..19 x rows 10..25
    let h = 0; for (let i = 0; i < im.length; i += 4) h = (h * 31 + im[i] + 3 * im[i + 1] + 7 * im[i + 2]) | 0;
    out.push([now, f - prevF, window.msDebug.ram(a.px), window.msDebug.ram(a.state), window.msDebug.ram(a.throw), h, n < 30 ? btoa(String.fromCharCode(...im.slice(0, 0))) : '']);
    prevF = f; n++;
    if (n < a.n) requestAnimationFrame(t); else res(out);
  }
  requestAnimationFrame(t);
})
"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=str(ROOT / "site")); ap.add_argument("--labels", default=str(ROOT / "test" / "medschool.labels.ref"))
    ap.add_argument("--out", default=str(ROOT / "test" / "out" / "slide_web")); ap.add_argument("--chrome", default="/usr/bin/google-chrome")
    ap.add_argument("--check", action="store_true"); ap.add_argument("--ticks", type=int, default=300)
    args = ap.parse_args()
    L = labels(args.labels); A = dict(px=L["px"][0], state=L["state"][0], throw=L["throw_t"][0], mode=L["mode"][0])
    srv = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(Quiet, directory=args.site))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = pathlib.Path(args.out); out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        exe = args.chrome if pathlib.Path(args.chrome).exists() else None
        b = p.chromium.launch(headless=True, executable_path=exe, args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_page(viewport={"width": 960, "height": 960})
        pg.goto(f"http://localhost:{srv.server_address[1]}/index.html"); pg.wait_for_timeout(1200)
        pg.mouse.click(400, 400); pg.wait_for_timeout(1500)
        ram = lambda a: pg.evaluate(f"window.msDebug.ram({a})")
        def tap(k, ms=90): pg.keyboard.down(k); pg.wait_for_timeout(ms); pg.keyboard.up(k); pg.wait_for_timeout(250)
        tap("Enter"); pg.wait_for_timeout(500)
        assert ram(A["mode"]) == 1, "not on the menu"
        tap("Enter"); pg.wait_for_timeout(900)
        t0 = time.time()
        while not (ram(A["state"]) == 1 and ram(A["throw"]) == 0) and time.time() - t0 < 5: pg.wait_for_timeout(20)
        pg.evaluate("window.__slide = null")
        pg.keyboard.down("ArrowLeft")
        res = pg.evaluate(JS.replace("(a) =>", "() =>", 1).replace("a.px", str(A["px"])).replace("a.state", str(A["state"])).replace("a.throw", str(A["throw"])).replace("a.n", str(args.ticks)))
        pg.keyboard.up("ArrowLeft")
        pacer = pg.evaluate("window.msDebug.pacer ? window.msDebug.pacer() : 'old accumulator'")
        b.close()
    ticks = res[1:]
    dts = [ticks[i][0] - ticks[i - 1][0] for i in range(1, len(ticks))]
    steps = [t[1] for t in ticks]
    dup = sum(1 for s in steps if s == 0); skip = sum(1 for s in steps if s >= 2)
    pxs = [t[2] for t in ticks if t[3] == 1 and t[4] == 0]
    back = sum(1 for i in range(1, len(pxs)) if pxs[i] > pxs[i - 1] and pxs[i - 1] != 0 and pxs[i] - pxs[i - 1] < 3)
    rate = sum(steps) / ((ticks[-1][0] - ticks[0][0]) / 1000)
    hist = {}
    for s in steps: hist[s] = hist.get(s, 0) + 1
    print(json.dumps(dict(ticks=len(ticks), dt_mean=round(sum(dts) / len(dts), 3), dt_max=round(max(dts), 2), steps_hist=hist, repeated_images=dup, skipped_images=skip, emu_fps=round(rate, 3), pacer=pacer, px_back_moves=back)))
    json.dump(ticks, open(out / "ticks.json", "w"))
    if args.check:
        # a skipped image is only legitimate when the tab missed a vsync (interval > 25 ms): catch-up
        late = [ticks[i][0] - ticks[i - 1][0] for i in range(1, len(ticks))]
        skip = sum(1 for i in range(1, len(ticks)) if ticks[i][1] >= 2 and late[i - 1] < 25)
        ok = dup == 0 and skip == 0 and abs(rate / 60.0988 - 1) < 0.01
        print("PASS" if ok else "FAIL", "web slide: one emulated frame per animation frame (no repeated/skipped images)", f"dup={dup} skip={skip}")
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
