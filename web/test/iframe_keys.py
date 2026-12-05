#!/usr/bin/env python3
"""Cross-origin iframe keyboard test (itch-like): parent page on one origin,
game zip on another, real CDP Input.dispatchKeyEvent after a canvas click.
Also checks gamepad Start.  Exits 0 on success.

  python3 web/test/iframe_keys.py [--game DIR] [--chrome PATH]
"""
from __future__ import annotations
import argparse, http.server, os, socketserver, sys, threading, time
from pathlib import Path

PARENT_HTML = """<!doctype html>
<meta charset="utf-8">
<title>embed host</title>
<body style="margin:0;background:#333">
<iframe id="game" src="{src}" style="width:900px;height:900px;border:0" allow="gamepad;fullscreen" allowfullscreen></iframe>
</body>
"""

def serve(root: Path, host: str, port: int):
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(root), **k)
        def log_message(self, fmt, *args):
            pass
    class S(socketserver.TCPServer):
        allow_reuse_address = True
    httpd = S((host, port), H)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd

def canvas_sig(frame):
    """Return (unique_colours, press_start_lit, has_menu_cyan) from the NES canvas."""
    return frame.evaluate("""() => {
      const c = document.getElementById('screen');
      if (!c) return { ok: false, why: 'no canvas' };
      const ctx = c.getContext('2d');
      const im = ctx.getImageData(0, 0, 256, 240);
      const d = im.data;
      const colours = new Set();
      let press = 0, cyan = 0, gold = 0;
      for (let i = 0; i < d.length; i += 4) {
        const r = d[i], g = d[i+1], b = d[i+2];
        colours.add((r<<16)|(g<<8)|b);
      }
      // PRESS START is near mid/lower on the title (around y=120-150, x=70-180)
      for (let y = 118; y < 150; y++) {
        for (let x = 70; x < 186; x++) {
          const i = (y*256+x)*4;
          if (d[i] > 180 && d[i+1] > 180 && d[i+2] > 180) press++;
        }
      }
      // menu 1P section uses cyan-ish text
      for (let y = 60; y < 120; y++) {
        for (let x = 40; x < 200; x++) {
          const i = (y*256+x)*4;
          const r = d[i], g = d[i+1], b = d[i+2];
          if (b > 140 && g > 80 && r < 80) cyan++;
        }
      }
      // title gold frame / letters
      for (let y = 24; y < 80; y++) {
        for (let x = 40; x < 216; x++) {
          const i = (y*256+x)*4;
          if (d[i] > 160 && d[i+1] > 100 && d[i+2] < 80) gold++;
        }
      }
      const dbg = window.msDebug;
      return {
        ok: true, colours: colours.size, press, cyan, gold,
        running: !!(window.msDebug && window.msDebug.running && window.msDebug.running()),
        mode: (dbg && dbg.mode) ? dbg.mode() : null,
        keys: (dbg && dbg.keys) ? dbg.keys() : null,
        pads: window.msLastPads || null,
        active: document.activeElement && document.activeElement.id,
        hasFocus: document.hasFocus(),
      };
    }""")

def classify(sig):
    if not sig or not sig.get('ok'):
        return 'unknown'
    if sig.get('mode') == 1:
        return 'menu'
    if sig.get('mode') == 2:
        return 'game'
    if sig.get('mode') == 0:
        return 'title'
    # pixel fallback (no debug hook)
    if sig['cyan'] > 80 and sig['press'] < 20:
        return 'menu'
    if sig['press'] > 30 and sig['gold'] > 50:
        return 'title'
    if sig['cyan'] > 80:
        return 'menu'
    return 'title' if sig['gold'] > 30 else 'unknown'

def press_enter(page, frame):
    """Focus the game canvas and send Enter into that iframe (OOPIF-safe)."""
    loc = frame.locator('#screen')
    loc.focus()
    loc.press('Enter')


def main():

    ap = argparse.ArgumentParser()
    ap.add_argument('--game', default='web/site', help='directory with index.html + ROM')
    ap.add_argument('--chrome', default='/usr/bin/google-chrome')
    ap.add_argument('--shots', default='web/test/out/iframe_keys')
    args = ap.parse_args()
    game = Path(args.game).resolve()
    if not (game / 'index.html').exists():
        sys.exit(f'no index.html in {game}')
    shots = Path(args.shots).resolve()
    shots.mkdir(parents=True, exist_ok=True)

    parent_dir = shots / '_parent'
    parent_dir.mkdir(parents=True, exist_ok=True)
    game_port, host_port = 18885, 18886
    (parent_dir / 'index.html').write_text(PARENT_HTML.format(src=f'http://127.0.0.1:{game_port}/index.html'))

    gserv = serve(game, '127.0.0.1', game_port)
    pserv = serve(parent_dir, '127.0.0.2', host_port)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                executable_path=args.chrome if Path(args.chrome).exists() else None,
                args=['--no-sandbox', '--disable-gpu', '--use-gl=swiftshader'],
            )
            page = browser.new_page(viewport={'width': 960, 'height': 960})
            page.goto(f'http://127.0.0.2:{host_port}/index.html', wait_until='networkidle')
            page.wait_for_timeout(800)
            frame = page.frame(url=lambda u: ':18885' in (u or ''))
            if frame is None:
                frames = page.frames
                print('frames:', [f.url for f in frames])
                sys.exit('game iframe not found')
            # wait for overlay ready / first draw
            for _ in range(50):
                try:
                    if frame.evaluate("() => !!document.getElementById('screen')"):
                        break
                except Exception:
                    pass
                page.wait_for_timeout(100)
            # click the canvas (user gesture, itch-style)
            box = frame.locator('#screen').bounding_box()
            if not box:
                sys.exit('canvas not visible')
            page.mouse.click(box['x'] + box['width']/2, box['y'] + box['height']/2)
            # wait until the title is actually up (wasm boot + first frames)
            sig0 = None
            screen0 = 'unknown'
            for _ in range(40):
                page.wait_for_timeout(200)
                sig0 = canvas_sig(frame)
                screen0 = classify(sig0)
                if screen0 in ('title', 'menu') and sig0.get('gold', 0) > 50:
                    break
            page.screenshot(path=str(shots / 'after_click.png'))
            print('after click:', screen0, sig0)

            # real CDP key events (Playwright keyboard uses Input.dispatchKeyEvent)
            press_enter(page, frame)
            page.wait_for_timeout(2500)  # the reported 2.5s of nothing
            sig1 = canvas_sig(frame)
            screen1 = classify(sig1)
            page.screenshot(path=str(shots / 'after_enter.png'))
            print('after Enter 2.5s:', screen1, sig1)

            checks = []
            def check(name, ok, info=''):
                checks.append(bool(ok))
                print(('PASS' if ok else 'FAIL') + f'  {name} {info}')

            check('click reached the title (or already past overlay)', screen0 in ('title', 'menu'), f'screen={screen0}')
            check('one Enter advances title -> stage select', screen1 == 'menu', f'screen={screen1} (want menu, not {screen0} stuck)')

            # gamepad Start: inject a connected standard pad for one press+release
            if screen1 == 'menu':
                # go back would need reset; instead test from a second load at the end
                pass

            # Second navigation: gamepad Start on title
            page.reload(wait_until='networkidle')
            page.wait_for_timeout(800)
            frame = page.frame(url=lambda u: ':18885' in (u or ''))
            for _ in range(50):
                try:
                    if frame.evaluate("() => !!document.getElementById('screen')"):
                        break
                except Exception:
                    pass
                page.wait_for_timeout(100)
            box = frame.locator('#screen').bounding_box()
            page.mouse.click(box['x'] + box['width']/2, box['y'] + box['height']/2)
            page.wait_for_timeout(500)
            # hold gamepad Start via getGamepads hook if the page exposes a test setter,
            # else patch getGamepads in the frame.
            frame.evaluate("""() => {
              const startBtn = { pressed: true, value: 1 };
              const off = { pressed: false, value: 0 };
              const buttons = Array.from({length: 18}, (_, i) => i === 9 ? startBtn : off);
              const pad = { index: 0, id: 'test-pad', mapping: 'standard', connected: true, buttons, axes: [0,0] };
              window._msTestPad = pad;
              const orig = navigator.getGamepads.bind(navigator);
              navigator.getGamepads = () => {
                const a = orig() ? Array.from(orig()) : [];
                a[0] = window._msTestPad;
                return a;
              };
              window.dispatchEvent(new Event('gamepadconnected'));
            }""")
            page.wait_for_timeout(200)  # a short Start pulse
            frame.evaluate("""() => {
              if (window._msTestPad) window._msTestPad.buttons[9] = { pressed: false, value: 0 };
            }""")
            page.wait_for_timeout(800)
            sigg = canvas_sig(frame)
            screeng = classify(sigg)
            page.screenshot(path=str(shots / 'after_pad_start.png'))
            print('after gamepad Start:', screeng, sigg)
            check('gamepad Start on title reaches stage select', screeng == 'menu', f'screen={screeng}')

            # Third navigation: itch-like blur-on-keydown (inc6 cleared keys
            # synchronously on blur and stayed on PRESS START for 2.5s).
            page.reload(wait_until='networkidle')
            page.wait_for_timeout(800)
            frame = page.frame(url=lambda u: ':18885' in (u or ''))
            for _ in range(50):
                try:
                    if frame.evaluate("() => !!document.getElementById('screen')"):
                        break
                except Exception:
                    pass
                page.wait_for_timeout(100)
            box = frame.locator('#screen').bounding_box()
            page.mouse.click(box['x'] + box['width']/2, box['y'] + box['height']/2)
            page.wait_for_timeout(500)
            frame.evaluate("""() => {
              window.addEventListener('keydown', () => { window.blur(); }, true);
            }""")
            press_enter(page, frame)
            page.wait_for_timeout(2500)
            sigb = canvas_sig(frame)
            screenb = classify(sigb)
            page.screenshot(path=str(shots / 'enter_with_blur.png'))
            print('after Enter+blur 2.5s:', screenb, sigb)
            check('Enter still reaches stage select when keydown blurs the window',
                  screenb == 'menu', f'screen={screenb}')

            browser.close()
    finally:
        gserv.shutdown(); pserv.shutdown()

    ok = all(checks)
    print(f"{sum(checks)}/{len(checks)} iframe key checks passed" if ok else "IFRAME KEY CHECKS FAILED")
    sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
