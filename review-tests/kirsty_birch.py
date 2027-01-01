"""Reach Truro via the spring decision. Check both layers of the ending in Chromium."""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import threading

from playwright.sync_api import sync_playwright

from kirsty_pictures import avif_urls
from kirsty_bow_saves import PlayerFiles

ROOT = Path(__file__).resolve().parents[1]


def check(browser, server, fault):
    origin = f'http://127.0.0.1:{server.server_port}'
    story = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', server.game)[1])
    yard = server.game.split(b'const yard34={', 1)[1].split(b'ROOMS.truroyard=', 1)[0]
    p = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True,
                         service_workers='block', reduced_motion='reduce')
    urls = [u.decode() for u in re.findall(rb"data:image/webp;base64,[^']+", yard)[:2]]
    urls += avif_urls(p, server.game, yard)
    assert len(urls) == 4 and len(set(urls)) == 4
    errors = []
    p.route('**/*', lambda r: r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    # Track the actual source and crop used for the last canvas frame. Match
    # the four complete URLs, including the shared headers of the AVIF files.
    p.add_init_script("""{
        const urls = """ + json.dumps(urls) + """
        const fault = """ + json.dumps(fault) + """
        const names = ['edge','sunday','lane','poses']
        const art = new WeakMap(), held = new Map()
        const proto = HTMLImageElement.prototype
        const src = Object.getOwnPropertyDescriptor(proto,'src')
        const complete = Object.getOwnPropertyDescriptor(proto,'complete')
        window.requests = []
        Object.defineProperty(proto,'src',{...src,set(url){
            const name = names[urls.indexOf(url)]
            if (name) {
                requests.push(name)
                art.set(this,name)
                if (fault==='late' && ['edge','sunday'].includes(name)) {
                    held.set(this,url)
                    return
                }
                if (fault==='drawing' || fault===name || fault==='both' && ['edge','sunday'].includes(name))
                    url='data:image/png;base64,AA=='
            }
            src.set.call(this,url)
        }})
        Object.defineProperty(proto,'complete',{...complete,get(){
            return !held.has(this) && complete.get.call(this)
        }})
        window.release = name => {
            for (const [im,url] of held) if (art.get(im)===name) {
                held.delete(im)
                src.set.call(im,url)
            }
        }
        const g = CanvasRenderingContext2D.prototype, draw = g.drawImage
        window.frame = []
        g.drawImage = function(im,...a){
            const name = art.get(im)
            if (name && this.canvas.id==='cv') {
                if (im.naturalWidth===1000) window.frame=[name]
                else frame.push(name,...a.slice(0,4))
            }
            return draw.call(this,im,...a)
        }
    }""")

    def read(text, action=None):
        if action:
            wait('__gp.idle()')
            p.fill('#cmdin', action)
            p.keyboard.press('Enter')
        wait('__gp.msg()')
        assert ev('__gp.msg()') == text
        ev('__gp.dismiss()')
        wait('s=>__gp.msg()!==s', arg=text)

    try:
        p.goto(origin + '/milling-table/kirsty-adventure/')
        p.tap('#bnew')
        read(story['1']['p'][0])
        wait('__gp.idle()')
        ev('__gp.parse("teacher")')
        p.tap('#box [data-a=c_p32]')
        spring = story['32']
        read(spring['p'][0])
        for text, action in zip(spring['p'][1:] + [spring['fact']], ('look potatoes','talk mother','use path')):
            read(text, action)
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [spring['c'][2], 'Not yet']
        assert ev('requests') == []
        previous = ev('[__gp.S().score,__gp.S().inv]')
        p.tap('#box [data-a=o0]')
        wait('__gp.msg()')
        assert ev('__aud.yard().page') == 52
        lane = 'lane' if fault in ('edge', 'both', 'late', 'drawing') else 'edge'
        poses = 'poses' if fault in ('sunday', 'both', 'late', 'drawing') else 'sunday'
        expected = sorted({'edge','sunday',lane,poses})
        wait('n=>requests.length>=n', arg=len(expected))
        for i, text in enumerate(story['52']['p'] + [story['52']['note'], None]):
            if text is None:
                p.wait_for_selector('#box [data-a=last]')
            else:
                wait('__gp.msg()')
                assert ev('__gp.msg()') == text
            if fault == 'drawing':
                assert ev('[frame,cv.width,cv.height,__aud.yard().active]') == [[],320,190,False]
            else:
                if fault == 'late' and i in (1,2):
                    ev('name=>release(name)', 'edge' if i == 1 else 'sunday')
                    lane = 'edge'
                crop = [poses, i*430, 0, 430, 527] if i < 2 else []
                wait('parts=>JSON.stringify(frame)===JSON.stringify(parts)', arg=[lane]+crop)
                assert ev('[cv.width,cv.height,__aud.yard().pose.gone]') == [1000,594,i>=2]
            assert ev("['house','well','woodpile','barn'].every(id=>__aud.tapPoint(id).pt)"), fault
            if text:
                read(text)
        assert sorted(ev('requests')) == expected
        p.tap('#box [data-a=last]')
        wait('__gp.idle()')
        assert ev('[__gp.scene(),__gp.S().score,__gp.S().inv]') == ['p32',*previous]
        assert not errors, errors
        print('Passed', fault, flush=True)
    finally:
        p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=ROOT)
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets.resolve()
        server.game = (args.page or server.assets / 'milling-table/kirsty-adventure/index.html').read_bytes()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        try:
            for case in ('normal', 'edge', 'sunday', 'both', 'late', 'drawing'):
                check(chromium, server, case)
        finally:
            chromium.close()
            server.shutdown()
