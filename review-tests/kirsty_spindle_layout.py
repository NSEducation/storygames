"""Read both lessons at the largest size and return to a saved turn.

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

    def rotate(label):
        wait('__gp.msg()')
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
            if ev('box.scrollHeight>box.clientHeight'):
                press('End')
                assert ev('box.scrollTop+box.clientHeight>=box.scrollHeight-1'), size
                press('Home')
                assert ev('!box.scrollTop'), size
            assert cv.bounding_box() == image and box.inner_text() == original, size
        print(label, 'passed', VIEWS, flush=True)
        press('End')
        press('Enter')

    def read(words):
        wait('__gp.msg()')
        assert words in ev('__gp.msg()'), ev('__gp.msg()')
        ev('__gp.dismiss()')

    def saved():
        wait('__gp.idle()')
        return ev('[__gp.scene(),__gp.S().score,__gp.S().f.q_25,__told.untold(25),__gp.xy()]')

    def ready():
        if args.fallback:
            wait('art.lesson && !art.active && cv.width===320 && cv.height===190')
        else:
            wait('art.lesson && art.active && cv.width===1344 && cv.height===798')
            assert ev('!!art.walk.hems') == args.missing

    try:
        p.goto(origin + ROOM)
        p.tap('#bnew')
        wait('__gp.msg()')
        ev('__gp.dismiss()')
        set_size(p, p.tap, 'largest')
        command('teacher')
        p.tap('#box [data-a=c_p24]')
        read('It is moose')
        for cmd, words in [('look toboggan','piled with meat'), ('talk girl','kwe'),
                           ('talk girl','Fàilte'), ('talk girl','history of Pictou')]:
            command(cmd)
            read(words)
        p.tap('#box [data-a=o0]')
        wait('__gp.msg() && !__gp.carding() && __gp.scene()==="p25"')
        ready()
        assert 'set it turning' in ev('__gp.msg()')
        rotate('opening')
        assert saved()[2:4] == [0,[1,2,3,4]]
        command('use spindle on girl')
        wait('__gp.msg()')
        assert 'Her first thread' in ev('__gp.msg()')
        rotate('thread')
        original = saved()
        assert original[2:4] == [1,[2,3,4]]
        command('save')
        read('Game saved')
        command('restore')
        read('Game restored')
        assert saved() == original
        p.goto(origin + ROOM)
        p.tap('#bcont')
        ready()
        assert saved() == original and ev('__gp.fs()') == 2
        if not args.fallback:
            assert ev('__aud.inside().seated && __aud.tapPoint("root").share')
        for label, cmd, words in [('root','look root','splits spruce root'),
                                  ('gift','talk girl','pair of small snowshoes'),
                                  ('name','talk girl','She tells you her name')]:
            command(cmd)
            wait('__gp.msg()')
            assert words in ev('__gp.msg()')
            rotate(label)
            if label=='gift':
                read('She ties them')
                wait('__gp.idle()')
                assert ev('__gp.S().inv.includes("snowshoes")')
                if not args.fallback:
                    assert ev('__aud.tapPoint("shoes25").share')
        read('By the end')
        assert saved()[0] == 'p28'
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
    source = source.replace(b'window.__gp={', b'window.art=inside23;window.__gp={')
    if args.missing or args.fallback:
        pattern = rb"this\.(kin|wrap|girl)\.src='data:image/webp;[^']+'"
        source, count = re.subn(pattern, rb"this.\1.src='data:image/webp;base64,MA=='", source)
        assert count == 3
    if args.fallback:
        pattern = rb"(case '(?:kin|wrap|hems)':image\.src=)" + AVIF
        source, count = re.subn(pattern, rb"\1'data:image/avif;base64,MA=='", source)
        assert count == 3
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
