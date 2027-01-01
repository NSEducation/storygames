"""Check Kirsty's painted walk on both routes from chapter 17 and on cold Continue.

Run with local Chromium and Playwright. Use --page FILE for a staged adventure.
"""
import argparse
from http.server import ThreadingHTTPServer
from pathlib import Path
import shutil
import threading

from playwright.sync_api import sync_playwright

from kirsty_bow import HEIGHT, ROOM, bow_page
from kirsty_bow_saves import PlayerFiles

FAULTS = {
    'missing': dict(bow_backup='girl'),
    'wrong': dict(bow_size='girl'),
    'both': dict(deck_failure='girl'),
    'normal': {},
    'late': dict(bow_backup='girl', bow_delay=True),
}


def check(browser, server, source, width, n):
    phone = width == 390
    p = browser.new_page(viewport=dict(width=width, height=HEIGHT[width]),
                         is_mobile=phone, has_touch=phone, service_workers='block',
                         reduced_motion='reduce' if phone else 'no-preference')
    p.set_default_timeout(60000)
    base = f'http://127.0.0.1:{server.server_port}'
    errors = []
    p.route('**/*', lambda r: r.continue_() if r.request.url.startswith(base + '/') else r.abort())
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    p.add_init_script("""window.holdBow = (image,url) => {
        Object.defineProperty(image,'complete',{configurable:true,value:false});
        window.release = async () => {
            delete image.complete;
            image.src=url;
            await image.decode();
        };
    }""")
    ev, wait = p.evaluate, p.wait_for_function
    field = 'shelter' if n == 18 else 'beach'

    def load(fault):
        html = bow_page(source, **FAULTS[fault])
        server.game = html.replace(b'ROOMS.pshore={', b'''
            window.walkArt = () => ({
                picture:camp18.girl, image:camp18.walkSource, original:shore.girl,
                spares:piktuk.spare, deck:!!piktuk.plate, mask:room.mask, grid:room.grid
            });
            ROOMS.pshore={''')

    def hit(selector):
        p.tap(selector) if phone else p.click(selector)

    def read(phrase):
        wait('__gp.msg()')
        assert phrase in ev('__gp.msg()'), ev('__gp.msg()')
        ev('__gp.dismiss()')

    def act(command):
        wait('__gp.idle()')
        ev('s=>__gp.parse(s)', command)

    def state():
        wait('__gp.idle()')
        assert not errors and not ev('__told.left.length'), errors
        return ev("""n=>{
            const s=__gp.S();
            return [s.scene, __gp.hero(), s.score, s.inv, s.f['q_'+n], __told.untold(n)];
        }""", n)

    def view(fault, cold):
        if fault == 'both':
            wait('walkArt().spares.girl?.complete')
            assert ev(f'!__aud.{field}().active && cv.width===320 && !walkArt().picture')
        else:
            wait(f'__aud.{field}().active && cv.width===1344')
            assert ev("""normal=>{
                const {image,original,spares,picture}=walkArt();
                return image===(normal?original:spares.girl) &&
                       picture.width===768 && picture.height===1688;
            }""", fault == 'normal')
        assert ev('walkArt().deck') != cold
        assert ev('Object.keys(walkArt().spares)') == ([] if fault == 'normal' else ['girl'])
        assert ev('walkArt().original.naturalWidth') == {'normal': 768, 'wrong': 1}.get(fault, 0)

    def lift():
        act('use branches' if n == 18 else 'use shells')
        if n == 18:
            read('You drag a spruce branch')
            read('There is no shelter')
        else:
            read('in your pocket')
        assert state()[4] == 1

    try:
        load('missing')
        p.goto(base + ROOM)
        hit('#bnew')
        read('Kirsty MacKay')
        act('teacher')
        hit('[data-a=c_p17]')
        read('drops her anchor')
        act('look trees')
        read('You do not know yet')
        act('look shore')
        read('This is Piktuk')
        act('talk Father' if n == 18 else 'use shore')
        read('His account cannot tell us')
        hit('[data-a=o0]')
        wait('n=>__gp.scene()==="p"+n', arg=n)
        if n == 19:
            read('The beach is covered')
        saved = state()
        view('missing', False)
        assert ev('__gp.xy().slice(0,2)') == ([281,176] if n == 18 else [132,170])
        assert ev('__gp.motion()') != phone
        act('save')
        read('Game saved.')
        # A fresh document at the landing must work without the deck's load().
        for fault in FAULTS:
            load(fault)
            p.reload()
            hit('#bcont')
            wait('n=>__gp.scene()==="p"+n', arg=n)
            view(fault, True)
            assert state() == saved
            if fault == 'late':
                # Switch the lit copy once, without resetting position or walkable ground.
                ev('window.before=walkArt(); release()')
                wait('walkArt().image===before.original')
                assert ev("""() => {
                    const {picture,mask,grid}=walkArt();
                    return picture!==before.picture && mask===before.mask && grid===before.grid;
                }""")
                assert state() == saved
            print(width, n, fault, saved, flush=True)
        lift()
    finally:
        p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
            args=['--mute-audio', '--disable-gpu', '--disk-cache-size=1', '--media-cache-size=1',
                  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        for width in [args.width] if args.width else HEIGHT:
            for n in [18, 19]:
                check(browser, server, args.page or args.assets / ROOM.strip('/') / 'index.html', width, n)
        browser.close()
        server.shutdown()
