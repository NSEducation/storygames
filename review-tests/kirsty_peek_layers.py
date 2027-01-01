"""Inspect the hiding game at a cold Continue, and replace each sheet in motion.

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
SHEETS = ('snow', 'loadSled', 'wrap', 'girl')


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
        return ev('[__gp.scene(),__gp.S().score,__gp.S().f.q_27,__told.untold(27),__gp.S().inv,__gp.xy()]')

    p.add_init_script("""{
        window.held = {}
        window.holdImage = (name,im,url) => {
            Object.defineProperty(im,'complete',{configurable:true,value:false})
            held[name]=()=>{delete im.complete; im.src=url; return im.decode()}
        }
        window.drawing = 0
        window.sled = null
        const draw=CanvasRenderingContext2D.prototype.drawImage
        CanvasRenderingContext2D.prototype.drawImage=function(image,...args){
            if(this.canvas.id==='cv' && window.art?.page && image===window.oldRoom())drawing++
            if(this.canvas.id==='cv' && window.art?.active && image===art.loadArt)sled=image
            return draw.call(this,image,...args)
        }
    }""")
    try:
        server.game = source
        p.goto(origin + ROOM)
        hit('#bnew')
        read('Kirsty MacKay')
        command('teacher')
        hit('#box [data-a=c_p24]')
        read('It is moose')
        for text, words in [('look toboggan','piled with meat'), ('talk girl','kwe'),
                            ('talk girl','Fàilte'), ('talk mother','history of Pictou')]:
            command(text)
            read(words)
        hit('#box [data-a=o0]')
        read('You hide behind Mother')
        wait('art.active && !__gp.carding()')
        assert ev('art.walk===snow')
        assert ev('art.tucked() && art.snow===snow.snow && art.loadArt===woods.loadSled')
        for text, words in [('save','Game saved'), ('restore','Game restored')]:
            command(text)
            read(words)
        wait('__gp.idle() && art.active')
        saved = status()
        assert saved == ['p27',6,0,[1],[],[110,172,'pwinter']], saved
        print(width, 'healthy and saved', saved, flush=True)
        for fault in ('late', 'both', 'all', *SHEETS, 'size'):
            # Break one WebP, offer a valid but wrong-sized GIF, or hold
            # all four originals past the local decode grace period.
            names = SHEETS if fault in ('late','both','all') else ['wrap' if fault == 'size' else fault]
            pattern = rb"this\.(" + '|'.join(names).encode() + rb")\.src=('data:image/webp;[^']+')"
            replace = rb"this.\1.src='data:image/webp;base64,MA=='"
            if fault == 'size':
                replace = rb"this.\1.src='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=='"
            if fault == 'late':
                replace = rb"holdImage('\1',this.\1,\2)"
            server.game, count = re.subn(pattern, replace, source)
            assert count == len(names), (fault, count)
            if fault == 'both':
                pattern = rb"(case '(?:snow|loadSled|wrap|hems)':image\.src=)" + AVIF
                server.game, count = re.subn(pattern, rb"\1'data:image/avif;base64,MA=='", server.game)
                assert count == len(SHEETS)
                p.goto(origin + ROOM)
                hit('#bcont')
                wait('drawing && __gp.idle()')
                assert ev('!art.active && cv.width===320 && cv.height===190')
                assert status() == saved
                command('talk grandmother')
                read('She holds out the meat.')
                wait('__gp.idle()')
                assert status()[2:4] == [0,[1]]
                assert not errors and not ev('__told.left.length'), errors
                command('restore')
                read('Game restored')
                wait('__gp.idle() && art.page && !art.active')
                assert status() == saved
                print(width, 'both formats missing, drawing playable through the reply', flush=True)
                continue
            p.goto(origin + ROOM)
            hit('#bcont')
            print(width, 'starting', fault, flush=True)
            wait('art.active && cv.width===1344 && cv.height===798 && __gp.idle()')
            assert status() == saved and not ev('drawing'), (status(), ev('drawing'))
            wanted = sorted('hems' if name=='girl' else name for name in names)
            # A valid sheet may still be pending when the grace period
            # expires. Check the sheets in use once the originals settle.
            if fault != 'late':
                wait('snow.snow.complete && woods.loadSled.complete && snow.wrap.complete && walkOriginal().complete')
                ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
            cached = ev('Object.keys(art.spare).sort()')
            assert set(wanted) <= set(cached) <= {'snow','loadSled','wrap','hems'}, (wanted,cached)
            if cached != wanted:
                print(width, 'cold cache', cached, 'expected selections', wanted, flush=True)
            assert ev('!greeting.handover && !greeting.girls')
            assert ev('Object.keys(art.spare).every(k=>art.spare[k]===greeting.spare[k])')
            assert ev('art.walk.wrap===art.spare.wrap' if 'wrap' in names else 'art.walk.wrap===snow.wrap')
            assert ev('art.walk.hems===art.spare.hems' if 'girl' in names else '!art.walk.hems')
            assert ev('art.snow===art.spare.snow' if 'snow' in names else 'art.snow===snow.snow')
            assert ev('art.loadArt===art.spare.loadSled' if 'loadSled' in names else 'art.loadArt===woods.loadSled')
            assert ev('art.tucked() && art.loadArt===sled && !!art.prints')
            if fault == 'late':
                ev('window.firstPrints=art.prints;0')
                ev('held.snow()')
                wait('art.snow===snow.snow && art.prints && art.prints!==firstPrints')
                ev('held.loadSled()')
                wait('art.loadArt===woods.loadSled && art.loadArt===sled')
                assert status() == saved and ev('art.tucked()')
                # Changing either part of the stride must preserve the step.
                hit('#bar [data-v=walk]')
                p.keyboard.down('ArrowRight')
                try:
                    wait('snow.strides>1 && art.walk.walkFrames.some(Boolean)')
                    conditions = ['art.walk.wrap===snow.wrap','art.walk===snow']
                    for name, condition in zip(SHEETS[-2:], conditions):
                        ev('window.before={walk:art.walk,step:snow.strides,x:__gp.hero().x};0')
                        ev('n=>held[n]()',name)
                        wait(condition)
                        assert ev('art.walk!==before.walk')
                        assert ev('snow.strides>=before.step && __gp.hero().x>=before.x && !drawing')
                    assert ev('art.ready() && art.walk.walkFrames.some(Boolean)')
                finally:
                    p.keyboard.up('ArrowRight')
                assert status()[:-1] == saved[:-1]
            command('talk grandmother')
            wait('__gp.msg() && art.pose.grandmother===2')
            read('She holds out the meat.')
            wait('__gp.idle()')
            assert status()[-1] == [155,172,'pwinter']
            command('talk girl')
            read('She smiles.')
            wait('__gp.idle()')
            assert status() == saved and ev('art.tucked() && !drawing')
            # Always return the automatic slot to the same hiding place.
            command('restore')
            read('Game restored')
            wait('__gp.idle() && art.active')
            assert status() == saved
            assert not errors and not ev('__told.left.length'), errors
            print(width, 'cold Continue and return', fault, wanted, flush=True)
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
                            b'window.art=peek27;window.woods=woods22;window.greeting=greeting24;'
                            b'window.snow=snow21;window.walkOriginal=()=>shore.girl;'
                            b'window.oldRoom=()=>ROOMS.pwinter.bgc;window.__gp={')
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
