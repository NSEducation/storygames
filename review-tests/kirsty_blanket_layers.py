"""Inspect the blanket door at a cold Continue, and replace each sheet in motion.

Serve a test copy on loopback only. Use --page FILE for a candidate.
"""
import argparse
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import shutil
import threading

from playwright.sync_api import sync_playwright

from kirsty_bow_saves import PlayerFiles
from kirsty_hold import HEIGHT, ROOM
from kirsty_pictures import AVIF

ROOT = Path(__file__).resolve().parents[1]
SHEETS = ('visitors', 'loadSled', 'kin', 'wrap', 'girl')


def inspect(browser, server, source, width):
    phone = width == 390
    origin = f'http://127.0.0.1:{server.server_port}'
    p = browser.new_page(viewport=dict(width=width, height=HEIGHT[width]),
                         has_touch=phone, is_mobile=phone, service_workers='block',
                         reduced_motion='reduce' if phone else 'no-preference')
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
    ev, wait = p.evaluate, p.wait_for_function
    hit = p.tap if phone else p.click

    def read(words):
        wait('__gp.msg() || __gp.carding()')
        if ev('__gp.carding()'):
            p.wait_for_timeout(680)
            p.keyboard.press('Enter')
        wait('__gp.msg()')
        assert words in ev('__gp.msg()'), ev('__gp.msg()')
        ev('__gp.dismiss()')

    def command(text):
        wait('__gp.idle()')
        p.fill('#cmdin', text)
        p.keyboard.press('Enter')

    def status():
        return ev('[__gp.scene(),__gp.S().score,__gp.S().f.q_23,__told.untold(23),__gp.S().inv,__gp.xy()]')

    p.add_init_script("""{
        window.held = {}
        window.holdImage = (name,im,url) => {
            Object.defineProperty(im,'complete',{configurable:true,value:false})
            held[name]=()=>{delete im.complete; im.src=url; return im.decode()}
        }
        window.drawing = 0
        const draw=CanvasRenderingContext2D.prototype.drawImage
        CanvasRenderingContext2D.prototype.drawImage=function(image,...args){
            if(this.canvas.id==='cv' && window.art?.page && image===window.oldRoom())drawing++
            return draw.call(this,image,...args)
        }
    }""")
    try:
        # Create a mid-page Continue using an actual save and restore.
        server.game = source
        p.goto(origin + ROOM)
        hit('#bnew')
        read('Kirsty MacKay')
        command('teacher')
        hit('#box [data-a=c_p21]')
        read('first snow')
        for text, words in [('look shelter','shelter leaks'), ('look tracks','grey morning')]:
            command(text)
            read(words)
        command('use door')
        hit('#box [data-a=o0]')
        read('You stay in')
        wait('art.active && !__gp.carding()')
        assert ev('art.faces===woods.visitors && art.loadArt===woods.loadSled')
        assert ev('art.kin===snow.kin && art.walk===snow')
        assert ev('!Object.keys(art.spare).length && !greeting.handover')
        for text, words in [('save','Game saved'), ('restore','Game restored')]:
            command(text)
            read(words)
        wait('__gp.idle() && art.active')
        saved = status()
        assert saved[:4] == ['p23',5,0,[1]]
        print(width, 'healthy and saved', saved, flush=True)
        command('talk mother')
        wait('__gp.msg() && art.pose===2')
        read('Mother lifts')
        read('It is moose')
        wait('__gp.idle() && greeting.active')
        command('restore')
        read('Game restored')
        wait('__gp.idle() && art.active')
        assert status() == saved
        for fault in ('late', 'both', *SHEETS, 'size'):
            # Break one WebP, offer a valid but wrong-sized GIF, or hold
            # all five originals past the local decode grace period.
            names = SHEETS if fault in ('late','both') else ['kin' if fault == 'size' else fault]
            pattern = rb"this\.(" + '|'.join(names).encode() + rb")\.src=('data:image/webp;[^']+')"
            replace = rb"this.\1.src='data:image/webp;base64,MA=='"
            if fault == 'size':
                replace = rb"this.\1.src='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=='"
            if fault == 'late':
                replace = rb"holdImage('\1',this.\1,\2)"
            server.game, count = re.subn(pattern, replace, source)
            assert count == len(names), (fault, count)
            if fault == 'both':
                pattern = rb"(case '(?:visitors|loadSled|kin|wrap|hems)':image\.src=)" + AVIF
                server.game, count = re.subn(pattern, rb"\1'data:image/avif;base64,MA=='", server.game)
                assert count == len(SHEETS)
                p.goto(origin + ROOM)
                hit('#bcont')
                wait('drawing && __gp.idle()')
                assert ev('!art.active && cv.width===320 && cv.height===190')
                assert status() == saved
                command('talk mother')
                wait('__gp.msg() && __aud.inside().open')
                read('Mother lifts')
                read('It is moose')
                wait('__gp.idle()')
                assert status()[:2] == ['p24',7] and not ev('greeting.active')
                assert not errors and not ev('__told.left.length'), errors
                command('restore')
                read('Game restored')
                wait('__gp.idle() && art.page && !art.active')
                assert status() == saved
                print(width, 'both formats missing, drawing playable through greeting', flush=True)
                continue
            p.goto(origin + ROOM)
            hit('#bcont')
            print(width, 'starting', fault, flush=True)
            wait('art.active && cv.width===1344 && cv.height===798 && __gp.idle()')
            assert status() == saved and not ev('drawing'), (status(), ev('drawing'))
            wanted = sorted('hems' if name=='girl' else name for name in names)
            assert ev('Object.keys(art.spare).sort()') == wanted
            assert ev('!greeting.handover')
            assert ev('art.spare.kin===greeting.spare.kin')
            assert ev('Object.keys(art.spare).every(k=>k==="kin"||art.spare[k]===woods.spare[k])')
            assert ev('art.faces===woods.visitors') == ('visitors' not in names)
            assert ev('art.loadArt===woods.loadSled') == ('loadSled' not in names)
            assert ev('art.kin===snow.kin') == ('kin' not in names)
            assert ev('art.walk.wrap===snow.wrap') == ('wrap' not in names)
            assert ev('!!art.walk.hems') == ('girl' in names)
            if fault == 'late':
                # Swapping sheets must not move the floor, restart a step or
                # rebuild the walking frames for a visitor, sled or Donald.
                hit('#bar [data-v=walk]')
                p.keyboard.down('ArrowRight')
                try:
                    wait('snow.strides>1 && art.walk.walkFrames.some(Boolean)')
                    conditions = ['art.faces===woods.visitors', 'art.loadArt===woods.loadSled',
                                  'art.kin===snow.kin', 'art.walk.wrap===snow.wrap', 'art.walk===snow']
                    for name, condition in zip(SHEETS, conditions):
                        ev('window.before={floor:art.original,walk:art.walk,step:snow.strides,x:__gp.hero().x};0')
                        ev('n=>held[n]()',name)
                        wait(condition)
                        assert ev('art.original===before.floor')
                        assert ev('art.walk!==before.walk') == (name in ('wrap','girl'))
                        assert ev('snow.strides>=before.step && __gp.hero().x>=before.x && !drawing')
                    assert ev('art.ready() && art.walk.walkFrames.some(Boolean)')
                finally:
                    p.keyboard.up('ArrowRight')
                assert status()[:-1] == saved[:-1]
            command('talk mother')
            wait('__gp.msg() && art.pose===2')
            assert ev('__aud.inside().open') and status()[:4] == ['p23',6,1,[]]
            read('Mother lifts')
            read('It is moose')
            wait('__gp.idle() && greeting.active')
            assert status()[:2] == ['p24',7]
            assert not ev('drawing')
            # The automatic save may advance when a walk takes over two
            # seconds. Always restore the same closed-door save before reloading.
            command('restore')
            read('Game restored')
            wait('__gp.idle() && art.active')
            assert status() == saved
            assert not errors and not ev('__told.left.length'), errors
            print(width, 'cold Continue and reveal', fault, wanted, flush=True)
    finally:
        p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    source = source.replace(b'window.__gp={',
                            b'window.art=inside23;window.woods=woods22;window.greeting=greeting24;'
                            b'window.snow=snow21;window.oldRoom=()=>ROOMS.pinside.bgc;window.__gp={')
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets.resolve()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio','--disable-gpu','--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        try:
            for width in [args.width] if args.width else HEIGHT:
                inspect(browser, server, source, width)
        finally:
            browser.close()
            server.shutdown()
