"""Rotate the first-snow reading and both choices. Check all sixteen walking poses.

Use --missing for the shared backup pictures, --fallback for the old drawing.
"""
import argparse
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import shutil
import threading

from playwright.sync_api import sync_playwright

from kirsty_bow_saves import PlayerFiles
from kirsty_greeting_layout import VIEWS
from kirsty_hold import ROOM
from kirsty_pictures import AVIF
from kirsty_spruce import set_size

ROOT = Path(__file__).resolve().parents[1]


def check(browser, server, args):
    origin = f'http://127.0.0.1:{server.server_port}'
    p = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True,
                         service_workers='block', reduced_motion='reduce')
    p.set_default_timeout(60000)
    errors = []

    def local(route):
        if route.request.method == 'GET' and route.request.url.startswith(origin + '/'):
            return route.continue_()
        errors.append(route.request.url[:120])
        route.abort()

    p.route('**/*', local)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    ev, wait, press = p.evaluate, p.wait_for_function, p.keyboard.press
    cv, box = p.locator('#cv'), p.locator('#box')

    def command(text):
        wait('__gp.idle()')
        p.fill('#cmdin', text)
        press('Enter')

    def rotate(label, choices=False):
        wait('__gp.opts().length' if choices else '__gp.msg()')
        original = box.inner_text()
        for w, h in VIEWS:
            p.set_viewport_size(dict(width=w, height=h))
            ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
            size = label, w, h
            image = cv.bounding_box()
            assert ev("""() => {
                const a=cv.getBoundingClientRect(), b=box.getBoundingClientRect()
                const d=document.documentElement, rail=document.querySelector('#status').getBoundingClientRect()
                return Math.max(b.left-a.right,b.top-a.bottom)>=5 &&
                    Math.min(a.left,b.left,rail.top)>=0 && Math.min(a.top,b.top)>=rail.bottom &&
                    Math.max(a.right,b.right)<=innerWidth && Math.max(a.bottom,b.bottom)<=innerHeight &&
                    d.scrollHeight<=innerHeight && d.scrollWidth<=innerWidth &&
                    !box.scrollTop && box.scrollWidth<=box.clientWidth
            }"""), (size, image, box.bounding_box())
            if args.capture:
                p.screenshot(path=args.capture / f'{label}-{w}-{h}.jpg', quality=90)
            if choices:
                assert ev('box.scrollHeight<=box.clientHeight'), size
                for key, button in [('Tab','o1'), ('Shift+Tab','o0')]:
                    press(key)
                    assert ev("""name => {
                        const t=document.activeElement, r=t.getBoundingClientRect(), b=box.getBoundingClientRect()
                        return t.dataset.a===name && r.height>=44 && r.top>=b.top && r.bottom<=b.bottom+1 &&
                            document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===t
                    }""", button), (size, button)
            elif ev('box.scrollHeight>box.clientHeight'):
                press('End')
                assert ev('box.scrollTop+box.clientHeight>=box.scrollHeight-1'), size
                press('Home')
                assert ev('!box.scrollTop'), size
            assert cv.bounding_box() == image and box.inner_text() == original, size
        print(label, 'passed', VIEWS, flush=True)
        if choices:
            p.tap('#box [data-a=o1]')
        else:
            press('End')
            press('Enter')
        wait('__gp.idle()')

    try:
        p.goto(origin + ROOM)
        p.tap('#bnew')
        wait('__gp.msg()')
        ev('__gp.dismiss()')
        set_size(p, p.tap, 'largest')
        command('teacher')
        p.tap('#box [data-a=c_p21]')
        wait('__gp.msg() && !__gp.carding() && __gp.scene()==="p21"')
        if args.fallback:
            assert ev('!art.active && cv.width===320 && cv.height===190')
        else:
            wait('art.active && cv.width===1344 && cv.height===798')
            assert ev('!!art.walk.hems') == args.missing
            # Scaling two adjacent rows can draw a line below the boots.
            # Require solid fabric, plus a clear bottom row in every frame.
            assert ev("""() => Array.from({length:16},(_,n)=>{
                const c=art.walk.stride(n+4,n<4?0:n<8?1:2), g=c.getContext('2d')
                return !g.getImageData(0,623,384,1).data.some((a,i)=>i%4===3 && a>=8) &&
                    g.getImageData(0,390,384,100).data.some((a,i)=>i%4===3 && a>=200)
            }).every(Boolean)""")
        rotate('opening')
        for cmd, label in [('look shelter','shelter'), ('look tracks','tracks'),
                           ('use tracks','follow'), ('use shelter','stay')]:
            command(cmd)
            rotate(label, cmd.startswith('use'))
        assert ev('[__gp.scene(),__gp.S().score,__told.untold(21)]') == ['p21',4,[]]
        assert not errors and not ev('__told.left.length'), errors
    finally:
        p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--capture', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--missing', action='store_true')
    mode.add_argument('--fallback', action='store_true')
    args = parser.parse_args()
    if args.capture:
        args.capture.mkdir(parents=True, exist_ok=True)
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    source = source.replace(b'window.__gp={', b'window.art=snow21;window.__gp={')
    if args.missing or args.fallback:
        pattern = rb"this\.(snow|kin|wrap|girl)\.src='data:image/webp;[^']+'"
        source, count = re.subn(pattern, rb"this.\1.src='data:image/webp;base64,MA=='", source)
        assert count == 4
    if args.fallback:
        pattern = rb"(case '(?:snow|kin|wrap|hems)':image\.src=)" + AVIF
        source, count = re.subn(pattern, rb"\1'data:image/avif;base64,MA=='", source)
        assert count == 4
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets.resolve()
        server.game = source
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio','--disable-gpu','--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        try:
            check(browser, server, args)
        finally:
            browser.close()
            server.shutdown()
