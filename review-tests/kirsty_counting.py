"""Continue at 20 without first visiting the deck. Use --page FILE for a staged adventure."""
import argparse
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import shutil
import threading

from playwright.sync_api import sync_playwright
from kirsty_pictures import AVIF
from kirsty_bow import HEIGHT, ROOM
from kirsty_bow_saves import PlayerFiles


def damage(source, fault):
    for tag in ('girl', 'people'):
        if fault == 'normal' or fault in ('girl', 'people') and tag != fault:
            continue
        prop = b'this.' + tag.encode()
        start = source.index(b'const shore={' if tag == 'girl' else b'const belowDeck={')
        pattern = re.escape(prop) + rb"\.src=('data:image/webp;base64,[^']+')"
        match = re.compile(pattern).search(source, start)
        url = (b'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=='
               if fault == 'wrong' else b'data:image/webp;base64,AAAA')
        replace = (b'holdStore(' + prop + b',' + match[1] + b')' if fault == 'late'
                   else prop + b".src='" + url + b"'")
        source = source[:match.start()] + replace + source[match.end():]
    if fault in ('noWalk', 'noCount'):
        spare = b"case 'girl':image" if fault == 'noWalk' else b'this.counting'
        source, count = re.subn(re.escape(spare) + rb"\.src=" + AVIF,
                                spare + b".src='data:image/avif;base64,AAAA'", source)
        assert count == 1
    return source.replace(b'ROOMS.pstore={', b'''
        window.pictures = () => ({
            walk:camp18.walkSource, lit:camp18.girl, count:store20.donald,
            girl:shore.girl, cast:belowDeck.people, backup:piktuk.spare.girl,
            counting:store20.counting, deck:piktuk.plate
        });
        ROOMS.pstore={''')


def check(browser, server, source, width):
    phone = width == 390
    p = browser.new_page(viewport=dict(width=width, height=HEIGHT[width]),
                         is_mobile=phone, has_touch=phone, service_workers='block',
                         reduced_motion='reduce' if phone else 'no-preference')
    base = f'http://127.0.0.1:{server.server_port}'
    errors = []
    p.route('**/*', lambda r: r.continue_() if r.request.url.startswith(base + '/') else r.abort())
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    p.add_init_script("""window.holdStore = (im,url) => {
        Object.defineProperty(im,'complete',{configurable:true,value:false});
        im.release = async () => { delete im.complete; im.src=url; await im.decode(); };
    }""")
    ev, wait = p.evaluate, p.wait_for_function
    hit = p.tap if phone else p.click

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
        return ev("""() => {
            const s=__gp.S();
            return [s.scene, __gp.hero(), s.score, s.inv, s.f.q_20, __told.untold(20)];
        }""")

    try:
        server.game = damage(source, 'both')
        p.goto(base + ROOM)
        hit('#bnew')
        read('Kirsty MacKay')
        act('teacher')
        hit('[data-a=c_p20]')
        read('will not give out')
        wait('__aud.store().active')
        act('talk Father')
        read('So they take the food')
        act('use list')
        read('Father lets you keep')
        saved = state()
        assert saved[2:] == [6, ['foodlist'], 2, [2,'f']]
        act('save')
        read('Game saved.')
        # Restore promotes the manual save to the Continue slot.
        act('restore')
        read('Game restored.')
        assert state() == saved
        for fault in ('normal', 'girl', 'people', 'both', 'wrong', 'noWalk', 'noCount', 'late'):
            server.game = damage(source, fault)
            p.reload()
            hit('#bcont')
            wait('__gp.scene()==="p20"')
            if fault in ('noWalk', 'noCount'):
                wait('pictures().backup?.complete && pictures().counting?.complete')
                assert ev('!__aud.store().active && cv.width===320')
            else:
                wait('__aud.store().active && cv.width===1344')
                assert ev("""f=>{
                    const {walk,lit,count,girl,cast,backup,counting,deck}=pictures();
                    return !deck && lit.width===768 && lit.height===1688 &&
                        walk===((f==='normal'||f==='people')?girl:backup) &&
                        count===((f==='normal'||f==='girl')?cast:counting);
                }""", fault)
            assert state() == saved, (fault, saved, state())
            if fault == 'late':
                ev('window.first=pictures(); first.cast.release()')
                wait('pictures().count===first.cast')
                assert ev('pictures().lit===first.lit')
                ev('first.girl.release()')
                wait('pictures().walk===first.girl && pictures().lit!==first.lit')
                assert state() == saved, (fault, saved, state())
            print(width, fault, saved, flush=True)
    finally:
        p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    args = parser.parse_args()
    source = (args.page or args.assets / ROOM.strip('/') / 'index.html').read_bytes()
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
            args=['--mute-audio', '--disable-gpu', '--disk-cache-size=1', '--media-cache-size=1',
                  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        for width in HEIGHT:
            check(browser, server, source, width)
        browser.close()
        server.shutdown()
