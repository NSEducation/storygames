"""Check local image selection and the effect of a late WebP on a winter visit."""
import argparse
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import shutil
import threading

from playwright.sync_api import sync_playwright

from kirsty_bow_saves import PlayerFiles

ROOT = Path(__file__).resolve().parents[1]
LAYERS = ('snow', 'kin', 'girls', 'loadSled', 'wrap', 'girl', 'handover')


def check(browser, server, fault):
    origin = f'http://127.0.0.1:{server.server_port}'
    p = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True,
                         reduced_motion='reduce', service_workers='block')
    p.set_default_timeout(90000)
    errors = []

    def local(route):
        if route.request.method == 'GET' and route.request.url.startswith(origin + '/'):
            return route.continue_()
        errors.append(route.request.url[:80])
        route.abort()

    p.route('**/*', local)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    p.add_init_script("""{
        const held = new Map()
        window.holdImage = (name,im,url) => {
            Object.defineProperty(im,'complete',{configurable:true,value:false})
            held.set(name, () => {delete im.complete; im.src=url; return im.decode()})
        }
        window.release = name => held.get(name)()
    }""")
    try:
        p.goto(origin + '/milling-table/kirsty-adventure/')
        p.tap('#bnew')
        wait('__gp.msg()')
        ev('__gp.dismiss()')

        def jump(number):
            wait('__gp.idle()')
            ev('__gp.parse("teacher")')
            p.tap(f'#box [data-a=c_p{number}]')
            wait('__gp.msg()')

        jump(24)
        wait('art.active && cv.width===1344 && cv.height===798')
        assert 'It is moose' in ev('__gp.msg()')
        # The normal path never decodes a spare. A wrong-sized original
        # affects only the offer, even though the other sheets are valid.
        expected = [] if fault == 'normal' else ['handover'] if fault == 'size' else [
            'snow','kin','girls','loadSled','wrap','hems','handover']
        assert ev('Object.keys(art.spare).sort()') == sorted(expected)
        if fault == 'late':
            wait('art.prints && art.walk.hems')
            ev('window.initial = {prints:art.prints, walk:art.walk}; 0')
            state = '[__gp.xy(),__gp.msg(),__gp.S().score,__told.untold(24)]'
            before = ev(state)
            for name, image in zip(LAYERS[:-1], ['snow','kin','friends','loadArt','walk.wrap','walk.hems']):
                ev('name=>release(name)', name)
                wait('!art.walk.hems' if name == 'girl' else f'art.{image}.src.startsWith("data:image/webp")')
                assert ev(state) == before
                assert ev('art.prints !== initial.prints && !!art.prints')
                assert ev('art.walk !== initial.walk') == (name in ('wrap', 'girl'))
            assert ev('art.offer===art.spare.handover')
            ev('__gp.dismiss()')
            jump(32)
            wait('__gp.scene()==="p32" && !art.active')
            before = ev(state)
            ev('release("handover")')
            ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
            assert ev(state) == before and not ev('art.active')
            ev('__gp.dismiss()')
            jump(24)
            wait('art.active && art.offer===art.handover')
        assert not errors, errors
        print('24 passed', fault, flush=True)
    finally:
        p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=ROOT)
    args = parser.parse_args()
    source = (args.page or args.assets/'milling-table/kirsty-adventure/index.html').read_bytes()
    # Observe the selected layers in the test copy only.
    source = source.replace(b'window.__gp={', b'window.art=greeting24;window.__gp={')
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets.resolve()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        try:
            for fault in ['normal','size','late']:
                server.game = source
                if fault == 'size':
                    server.game = re.sub(rb"this.handover.src='[^']+'", b"this.handover.src='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=='", source)
                if fault == 'late':
                    pattern = rb"this\.(" + '|'.join(LAYERS).encode() + rb")\.src=('data:image/webp;[^']+')"
                    server.game, count = re.subn(pattern, rb"holdImage('\1',this.\1,\2)", source)
                    assert count == len(LAYERS)
                check(browser, server, fault)
        finally:
            browser.close()
            server.shutdown()
