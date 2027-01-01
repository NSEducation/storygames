"""Turn a phone while reading the map at 31 and choosing at 32 in Kirsty's Adventure.

Run with Playwright and Chromium. Use --delay to hold both paintings until
the first long reading in each room has been scrolled.
"""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import threading

from playwright.sync_api import sync_playwright

from kirsty_bow_saves import PlayerFiles
from kirsty_spruce import set_size

ROOT = Path(__file__).resolve().parents[1]
VIEWS = [(390, 844), (1366, 768), (320, 568), (320, 400), (480, 320), (844, 390), (568, 320)]


def play(browser, server, args):
    origin = f'http://127.0.0.1:{server.server_port}'
    story = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', server.game)[1])
    winter, snow, spring = (story[str(i)] for i in (28, 31, 32))
    p = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True,
                         service_workers='block', reduced_motion='reduce')
    p.set_default_timeout(90000)
    errors = []

    def local(route):
        if route.request.url.startswith(origin + '/'):
            return route.continue_()
        errors.append(route.request.url[:120])
        route.abort()

    p.route('**/*', local)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    ev, wait, press = p.evaluate, p.wait_for_function, p.keyboard.press
    cv, box = p.locator('#cv'), p.locator('#box')
    if args.delay:
        # Hold exactly one image per room in this temporary browser.
        prefixes = [server.game.split(key, 1)[1].split(b'data:image/webp;base64,', 1)[1][:80].decode()
                    for key in (b'const map31={', b'const spring32={')]
        p.add_init_script("""{
            const prefixes = """ + json.dumps(prefixes) + """
            const src = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src')
            window.releaseImage = []
            Object.defineProperty(HTMLImageElement.prototype, 'src', {...src, set(url) {
                const i = prefixes.findIndex(prefix => url.startsWith('data:image/webp;base64,' + prefix))
                if (i < 0) src.set.call(this, url)
                else releaseImage[i] = () => src.set.call(this, url)
            }})
        }""")

    def idle():
        wait('__gp.idle() || __gp.msg() || __gp.opts().length')
        assert ev('__gp.idle() && !__told.left.length'), ev('[__gp.msg(), __gp.opts()]')
        assert not errors, errors

    def command(text):
        idle()
        p.fill('#cmdin', text)
        press('Enter')

    def act(verb, x, y):
        idle()
        p.tap(f'#bar [data-v={verb}]')
        b = cv.bounding_box()
        p.touchscreen.tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)

    def rotate(label, choice=False):
        original = box.inner_text()
        for w, h in VIEWS:
            p.set_viewport_size(dict(width=w, height=h))
            ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
            size = (label, w, h)
            image, panel = cv.bounding_box(), box.bounding_box()
            assert box.inner_text() == original, size
            assert ev("""() => {
                const a=cv.getBoundingClientRect(), b=box.getBoundingClientRect()
                const d=document.documentElement, rail=document.querySelector('#status').getBoundingClientRect()
                return Math.max(b.left-a.right,b.top-a.bottom)>=5 &&
                    Math.min(a.left,b.left,rail.top)>=0 && Math.min(a.top,b.top)>=rail.bottom &&
                    Math.max(a.right,b.right)<=innerWidth && Math.max(a.bottom,b.bottom)<=innerHeight &&
                    d.scrollHeight<=innerHeight && d.scrollWidth<=innerWidth &&
                    !box.scrollTop && box.scrollWidth<=box.clientWidth
            }"""), (size, image, panel)
            if args.capture:
                p.screenshot(path=args.capture / f'{label}-{w}-{h}.png')
            if choice:
                # An extra-short embed or the longer, unlocked answer can require
                # scrolling. Tab must reach the second answer without moving the room.
                if h != 400 and label != 'shore':
                    assert ev('box.scrollHeight<=box.clientHeight'), size
                press('Tab')
                assert ev("""() => {
                    const t=document.activeElement, r=t.getBoundingClientRect(), b=box.getBoundingClientRect()
                    return t.dataset.a==='o1' && r.height>=44 && r.top>=b.top && r.bottom<=b.bottom+1 &&
                        document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===t
                }"""), size
                press('Shift+Tab')
                assert ev("document.activeElement.dataset.a==='o0'"), size
                box.evaluate('b=>b.scrollTop=0')
            elif ev('box.scrollHeight>box.clientHeight'):
                press('End')
                assert ev('box.scrollTop+box.clientHeight>=box.scrollHeight-1'), size
                press('Home')
                assert ev('!box.scrollTop'), size
            assert cv.bounding_box() == image and box.inner_text() == original, size
        print(args.size, label, flush=True)

    def read(text, label=None):
        wait('__gp.msg() || __gp.opts().length')
        assert ev('__gp.msg()') == text, (text, ev('__gp.msg()'))
        if args.delay and label in ('map', 'spring'):
            assert ev('[cv.width,cv.height]') == [320, 190]
        if label in ('rivers', 'potatoes'):
            i = int(label == 'potatoes')
            if args.delay:
                assert ev('[cv.width,cv.height]') == [320, 190]
                rotate(label + '-drawing')
                press('End')
                scroll = ev('box.scrollTop')
                image = cv.bounding_box()
                ev('i=>releaseImage[i]()', i)
            wait('__aud.spring32().active' if i else '__aud.map31().active')
            assert ev('[cv.width,cv.height]') == [1344, 798]
            assert ev('__gp.msg()') == text
            if args.delay:
                assert ev('box.scrollTop') == scroll and cv.bounding_box() == image
                press('Home')
        if label:
            rotate(label)
        p.wait_for_timeout(210)
        press('Enter')
        wait('s=>__gp.msg()!==s', arg=text)

    try:
        p.goto(origin + '/milling-table/kirsty-adventure/')
        p.tap('#bnew')
        read(story['1']['p'][0])
        set_size(p, p.tap, args.size)
        command('teacher')
        p.tap('#box [data-a=c_p28]')
        read(winter['p'][0])
        for action, text in zip(('look hunter', 'talk neighbour'), winter['p'][1:]):
            command(action)
            read(text)
        command('use trail')
        p.tap('#box [data-a=o0]')
        read(snow['p'][0], 'map')
        for i, label in enumerate(('rivers', 'square'), 1):
            act('look', 70 if args.delay and i == 1 else 155, 150)
            read(snow['p'][i], label)
        read(snow['hnote'], 'treaties')
        read(spring['p'][0], 'spring')
        if args.delay:
            command('look potatoes')
        else:
            act('look', 102, 132)
        read(spring['p'][1], 'potatoes')
        act('talk', 192, 125)
        read(spring['p'][2], 'mother')
        # Supply the same two shared discoveries as the next-winter test.
        ev("""localStorage.setItem('mt-adv-shared', JSON.stringify({p:['25'], w:['welalin']}))""")
        for i, where in enumerate(('harbour', 'river', 'path', 'shore')):
            command('use ' + where)
            if i == 0:
                read(spring['fact'], 'return')
            wait('__gp.opts().length || __gp.msg()')
            answers = ev('__gp.opts()')
            if i < 3:
                assert answers == [spring['c'][i], 'Not yet'], answers
            else:
                assert answers[0].startswith('Wait for the Mi’kmaw girl') and answers[1:] == ['Not yet']
            rotate(where, choice=True)
            press('Tab')
            press('Space')
            idle()
            assert ev('[__gp.scene(),__gp.S().score]') == ['p32', 10]
        assert ev('!__told.untold(32).length')
    finally:
        p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--size', choices=('normal', 'large', 'largest'), default='largest')
    parser.add_argument('--delay', action='store_true')
    args = parser.parse_args()
    if args.capture:
        args.capture.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets.resolve()
        server.game = (args.page or server.assets / 'milling-table/kirsty-adventure/index.html').read_bytes()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        try:
            play(chromium, server, args)
        finally:
            chromium.close()
            server.shutdown()
