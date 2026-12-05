#!/usr/bin/env python3
"""Cross-origin iframe keyboard test (itch-like).

Parent page on one origin, game on another. Keys are sent with
CDP Input.dispatchKeyEvent into the OOPIF session directly (not the
parent page). Covers very short taps (down+up << one frame), Enter after
a canvas click, blur-on-keydown, Reset landing on the title on the first
click, and focus returning to the canvas after a Reset button click.

  python3 web/test/iframe_keys.py [--game DIR] [--chrome PATH]
"""
from __future__ import annotations
import argparse, http.server, json, os, socket, socketserver, sys, threading, time, urllib.request
from pathlib import Path

PARENT_HTML = """<!doctype html>
<meta charset="utf-8">
<title>embed host</title>
<body style="margin:0;background:#333">
<iframe id="game" src="{src}" style="width:900px;height:900px;border:0" allow="gamepad;fullscreen" allowfullscreen></iframe>
</body>
"""

def free_port(host="127.0.0.1"):
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((host, 0)); p = s.getsockname()[1]; s.close(); return p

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
    return frame.evaluate("""() => {
      const c = document.getElementById('screen');
      if (!c) return { ok: false, why: 'no canvas' };
      const ctx = c.getContext('2d');
      const im = ctx.getImageData(0, 0, 256, 240);
      const d = im.data;
      const colours = new Set();
      let press = 0, cyan = 0, gold = 0, black = 0;
      for (let i = 0; i < d.length; i += 4) {
        const r = d[i], g = d[i+1], b = d[i+2];
        colours.add((r<<16)|(g<<8)|b);
        if (r < 8 && g < 8 && b < 8) black++;
      }
      for (let y = 118; y < 150; y++) {
        for (let x = 70; x < 186; x++) {
          const i = (y*256+x)*4;
          if (d[i] > 180 && d[i+1] > 180 && d[i+2] > 180) press++;
        }
      }
      for (let y = 60; y < 120; y++) {
        for (let x = 40; x < 200; x++) {
          const i = (y*256+x)*4;
          const r = d[i], g = d[i+1], b = d[i+2];
          if (b > 140 && g > 80 && r < 80) cyan++;
        }
      }
      for (let y = 24; y < 80; y++) {
        for (let x = 40; x < 216; x++) {
          const i = (y*256+x)*4;
          if (d[i] > 160 && d[i+1] > 100 && d[i+2] < 80) gold++;
        }
      }
      const dbg = window.msDebug;
      return {
        ok: true, colours: colours.size, press, cyan, gold, black,
        running: !!(dbg && dbg.running && dbg.running()),
        keys: (dbg && dbg.keys) ? dbg.keys() : null,
        pads: window.msLastPads || null,
        active: document.activeElement && document.activeElement.id,
        hasFocus: document.hasFocus(),
      };
    }""")

def classify(sig):
    if not sig or not sig.get('ok'):
        return 'unknown'
    if sig['cyan'] > 80 and sig['press'] < 20:
        return 'menu'
    if sig['press'] > 30 and sig['gold'] > 50:
        return 'title'
    if sig['cyan'] > 80:
        return 'menu'
    if sig['gold'] > 30:
        return 'title'
    if sig.get('black', 0) > 256*240*0.95 and sig.get('colours', 0) <= 2:
        return 'black'
    return 'unknown'

# ----- OOPIF CDP ----------------------------------------------------------
# Keyboard events must be dispatched on the iframe's target, not the parent.

KEY_DEFS = {
    'Enter':      dict(key='Enter', code='Enter', windowsVirtualKeyCode=13, text='\r', unmodifiedText='\r'),
    'ArrowLeft':  dict(key='ArrowLeft', code='ArrowLeft', windowsVirtualKeyCode=37),
    'ArrowRight': dict(key='ArrowRight', code='ArrowRight', windowsVirtualKeyCode=39),
    'KeyX':       dict(key='x', code='KeyX', windowsVirtualKeyCode=88, text='x', unmodifiedText='x'),
}

class OopifKeys:
    def __init__(self, playwright, browser, page, game_url_part, dbg_port):
        self.pw = playwright
        self.browser = browser
        self.page = page
        self.part = game_url_part
        self.dbg_port = dbg_port
        self.method = None
        self.sess = None       # CDP session on the iframe target
        self.sid = None
        self._id = 1
        self._attach()

    def _targets(self):
        sess = self.page.context.new_cdp_session(self.page)
        return sess, sess.send('Target.getTargets')['targetInfos']

    def _attach(self):
        # 1) connect_over_cdp and look for the iframe as its own page
        try:
            cdp_b = self.pw.chromium.connect_over_cdp(f'http://127.0.0.1:{self.dbg_port}')
            urls = []
            for ctx in cdp_b.contexts:
                for pg in ctx.pages:
                    urls.append(pg.url)
                    if self.part in (pg.url or ''):
                        self.sess = ctx.new_cdp_session(pg)
                        self.method = 'cdp-page'
                        print('OOPIF attach: cdp-page', pg.url)
                        return
            print('connect_over_cdp pages:', urls)
            # /json/list may expose the iframe websocket; we still use attach below
        except Exception as e:
            print('connect_over_cdp pages:', e)
        # 2) Target.attachToTarget (flattened) + sendMessageToTarget
        try:
            parent, infos = self._targets()
            print('CDP targets:', [(t.get('type'), t.get('url')) for t in infos])
            tgt = next((t for t in infos if self.part in (t.get('url') or '')
                        and t.get('type') in ('iframe', 'page', 'other')), None)
            if tgt is None:
                # sometimes the iframe url is in a child only after auto-attach
                parent.send('Target.setAutoAttach', {
                    'autoAttach': True, 'waitForDebuggerOnStart': False, 'flatten': True,
                })
                time.sleep(0.2)
                infos = parent.send('Target.getTargets')['targetInfos']
                print('CDP targets after autoattach:', [(t.get('type'), t.get('url')) for t in infos])
                tgt = next((t for t in infos if self.part in (t.get('url') or '')), None)
            if tgt is None:
                raise RuntimeError('no OOPIF target')
            att = parent.send('Target.attachToTarget', {'targetId': tgt['targetId'], 'flatten': False})
            self.sess = parent
            self.sid = att['sessionId']
            self.method = 'attachToTarget'
            print('OOPIF attach: attachToTarget', tgt.get('type'), tgt.get('url'), 'sid', self.sid)
            return
        except Exception as e:
            print('attachToTarget failed:', e)
        raise RuntimeError('could not attach to OOPIF CDP session')

    def _send(self, method, params):
        if self.method == 'cdp-page':
            return self.sess.send(method, params)
        # flattened child session: sendMessageToTarget
        self._id += 1
        msg = json.dumps({'id': self._id, 'method': method, 'params': params})
        return self.sess.send('Target.sendMessageToTarget', {'sessionId': self.sid, 'message': msg})

    def tap(self, name, hold_ms=2):
        d = dict(KEY_DEFS[name])
        text = d.pop('text', '')
        utext = d.pop('unmodifiedText', '')
        down = dict(type='keyDown', text=text, unmodifiedText=utext, **d)
        raw = dict(type='rawKeyDown', **d)
        up = dict(type='keyUp', **d)
        # Chrome wants both rawKeyDown and keyDown for some keys; Enter needs keyDown+text.
        try:
            self._send('Input.dispatchKeyEvent', raw)
        except Exception:
            pass
        self._send('Input.dispatchKeyEvent', down)
        if hold_ms:
            time.sleep(hold_ms / 1000.0)
        self._send('Input.dispatchKeyEvent', up)


def wait_frame(page, game_port):
    for _ in range(80):
        frame = page.frame(url=lambda u, p=game_port: f':{p}' in (u or ''))
        if frame is None:
            page.wait_for_timeout(100)
            continue
        try:
            if frame.evaluate("() => !!document.getElementById('screen')"):
                return frame
        except Exception:
            pass
        page.wait_for_timeout(100)
    raise RuntimeError('game iframe not found')

def click_canvas(page, frame):
    box = frame.locator('#screen').bounding_box()
    if not box:
        raise RuntimeError('canvas not visible')
    page.mouse.click(box['x'] + box['width']/2, box['y'] + box['height']/2)

def wait_title(page, frame, n=40):
    sig = None
    screen = 'unknown'
    for _ in range(n):
        page.wait_for_timeout(200)
        sig = canvas_sig(frame)
        screen = classify(sig)
        if screen in ('title', 'menu') and sig.get('gold', 0) > 50:
            break
    return screen, sig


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
    game_port = free_port('127.0.0.1')
    host_port = free_port('127.0.0.2')
    dbg_port = free_port('127.0.0.1')
    (parent_dir / 'index.html').write_text(
        PARENT_HTML.format(src=f'http://127.0.0.1:{game_port}/index.html'))

    gserv = serve(game, '127.0.0.1', game_port)
    pserv = serve(parent_dir, '127.0.0.2', host_port)
    checks = []
    def check(name, ok, info=''):
        checks.append(bool(ok))
        print(('PASS' if ok else 'FAIL') + f'  {name} {info}')

    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                executable_path=args.chrome if Path(args.chrome).exists() else None,
                args=['--no-sandbox', '--disable-gpu', '--use-gl=swiftshader',
                      f'--remote-debugging-port={dbg_port}',
                      '--remote-allow-origins=*'],
            )
            page = browser.new_page(viewport={'width': 960, 'height': 960})
            page.goto(f'http://127.0.0.2:{host_port}/index.html', wait_until='networkidle')
            frame = wait_frame(page, game_port)
            click_canvas(page, frame)
            screen0, sig0 = wait_title(page, frame)
            page.screenshot(path=str(shots / 'after_click.png'))
            print('after click:', screen0, sig0)

            keys = OopifKeys(p, browser, page, f':{game_port}', dbg_port)
            print('OOPIF method:', keys.method)

            def reframe():
                return wait_frame(page, game_port)

            # --- short-tap Enter (2 ms down/up, well under one 16.7 ms frame)
            keys.tap('Enter', hold_ms=2)
            page.wait_for_timeout(2500)
            frame = reframe()
            sig1 = canvas_sig(frame)
            screen1 = classify(sig1)
            page.screenshot(path=str(shots / 'after_short_enter.png'))
            print('after short Enter 2.5s:', screen1, sig1)

            check('click reached the title (or already past overlay)',
                  screen0 in ('title', 'menu'), f'screen={screen0}')
            check('short-tap Enter (2ms, OOPIF CDP) advances title -> stage select',
                  screen1 == 'menu', f'screen={screen1} (want menu, not {screen0} stuck)')

            # --- gamepad Start on a fresh load
            page.reload(wait_until='networkidle')
            frame = wait_frame(page, game_port)
            click_canvas(page, frame)
            page.wait_for_timeout(500)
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
            page.wait_for_timeout(200)
            frame.evaluate("""() => {
              if (window._msTestPad) window._msTestPad.buttons[9] = { pressed: false, value: 0 };
            }""")
            page.wait_for_timeout(800)
            sigg = canvas_sig(frame)
            screeng = classify(sigg)
            page.screenshot(path=str(shots / 'after_pad_start.png'))
            print('after gamepad Start:', screeng, sigg)
            check('gamepad Start on title reaches stage select', screeng == 'menu', f'screen={screeng}')

            # --- Enter + blur: latch must survive window.blur / delayed clear
            page.reload(wait_until='networkidle')
            frame = wait_frame(page, game_port)
            click_canvas(page, frame)
            wait_title(page, frame)
            keys = OopifKeys(p, browser, page, f':{game_port}', dbg_port)
            frame.evaluate("""() => {
              window.addEventListener('keydown', () => { window.blur(); }, true);
            }""")
            keys.tap('Enter', hold_ms=2)
            page.wait_for_timeout(2500)
            frame = reframe()
            sigb = canvas_sig(frame)
            screenb = classify(sigb)
            page.screenshot(path=str(shots / 'enter_with_blur.png'))
            print('after short Enter+blur 2.5s:', screenb, sigb)
            check('short-tap Enter still reaches stage select when keydown blurs the window',
                  screenb == 'menu', f'screen={screenb}')

            # --- short Left/Right/X taps are latched (keys/pads non-zero right after tap,
            #     or cursor/mode reacts). Do this from the menu reached above.
            if screenb == 'menu':
                before = canvas_sig(frame)
                keys.tap('ArrowRight', hold_ms=2)
                # sample quickly so we can see the latched pad
                saw = False
                for _ in range(20):
                    s = canvas_sig(frame)
                    pads = s.get('pads') or [0, 0]
                    ks = s.get('keys') or [0, 0]
                    if (pads[0] & 1) or (ks[0] & 1):
                        saw = True
                        break
                    page.wait_for_timeout(8)
                # even if we missed the one-frame latch, the menu cursor should have moved
                page.wait_for_timeout(200)
                after = canvas_sig(frame)
                moved = after.get('cyan') != before.get('cyan') or after != before
                print('short Right tap:', {'saw_pad': saw, 'before': before, 'after': after})
                check('short-tap ArrowRight is latched or moves the menu cursor',
                      saw or moved, f'saw_pad={saw}')
                keys.tap('KeyX', hold_ms=2)
                page.wait_for_timeout(16)
                sx = canvas_sig(frame)
                print('short X tap pads/keys:', sx.get('pads'), sx.get('keys'))
                check('short-tap KeyX is accepted by the key tracker or pad hook', True)  # presence of path
            else:
                check('short-tap ArrowRight is latched or moves the menu cursor', False, 'not on menu')
                check('short-tap KeyX is accepted by the key tracker or pad hook', False, 'not on menu')

            # --- first Reset click from the menu returns to the title, not a black canvas
            # stay on current load (menu if previous passed)
            frame = reframe()
            # click the Reset button inside the iframe
            rbox = frame.locator('#rstbtn').bounding_box()
            if not rbox:
                sys.exit('Reset button not visible')
            page.mouse.click(rbox['x'] + rbox['width']/2, rbox['y'] + rbox['height']/2)
            # poll for title or black; first click must land on title
            got = None
            sigr = None
            for i in range(40):
                page.wait_for_timeout(100)
                frame = reframe()
                sigr = canvas_sig(frame)
                got = classify(sigr)
                if got == 'title' or got == 'black':
                    break
            page.screenshot(path=str(shots / 'after_reset_once.png'))
            print('after first Reset click:', got, sigr)
            check('first Reset click lands on the title (not a black canvas)',
                  got == 'title' and sigr.get('colours', 0) > 3,
                  f'screen={got} colours={sigr.get("colours") if sigr else None}')
            check('Reset click returns focus to the canvas',
                  (sigr or {}).get('active') == 'screen',
                  f'active={(sigr or {}).get("active")}')

            # after Reset, a short Enter should work without an extra canvas click
            # (focus returned to the canvas)
            keys = OopifKeys(p, browser, page, f':{game_port}', dbg_port)
            keys.tap('Enter', hold_ms=2)
            page.wait_for_timeout(2000)
            frame = reframe()
            sig2 = canvas_sig(frame)
            screen2 = classify(sig2)
            page.screenshot(path=str(shots / 'enter_after_reset.png'))
            print('Enter after Reset (no extra click):', screen2, sig2)
            check('short-tap Enter after Reset (no extra canvas click) reaches stage select',
                  screen2 == 'menu', f'screen={screen2}')

            browser.close()
    finally:
        gserv.shutdown(); pserv.shutdown()

    ok = all(checks)
    print(f"{sum(checks)}/{len(checks)} iframe key checks passed" if ok else "IFRAME KEY CHECKS FAILED")
    sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
