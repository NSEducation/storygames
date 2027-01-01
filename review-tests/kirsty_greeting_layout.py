"""Read the greeting at 24, then choose Truro at 32 and read ending 52.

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

from kirsty_pictures import avif_urls
from kirsty_bow_saves import PlayerFiles
from kirsty_spruce import set_size

ROOT = Path(__file__).resolve().parents[1]
VIEWS = [(390, 844), (1366, 768), (320, 568), (320, 400), (568, 481), (844, 390), (568, 320)]


def play(browser, server, args):
    origin = f'http://127.0.0.1:{server.server_port}'
    story = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', server.game)[1])
    greeting, spring, truro = (story[str(i)] for i in (24, 32, 52))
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
        # Hold both encodings of the offer and the lane. Match whole
        # image URLs, since the two AVIF files share a long header.
        greeting_art = server.game.split(b'const greeting24={', 1)[1]
        yard_art = server.game.split(b'const yard34={', 1)[1].split(b'ROOMS.truroyard=', 1)[0]
        groups = [[re.search(rb"this.handover.src='([^']+)'", greeting_art)[1].decode()],
                  [re.search(rb"this.edge\?\?=load\('([^']+)'", yard_art)[1].decode()]]
        groups[0] += avif_urls(p, server.game, greeting_art, rb"case 'handover':image\.src=")
        groups[1] += avif_urls(p, server.game, yard_art, rb"if\(name==='edge'\)image\.src=")
        assert all(len(set(group)) == len(group) == 2 for group in groups)
        p.add_init_script("""{
            const groups = """ + json.dumps(groups) + """
            const src = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src')
            const waiting = [[], []]
            window.releaseImage = i => {
                groups[i] = []
                for (const resume of waiting[i]) resume()
            }
            Object.defineProperty(HTMLImageElement.prototype, 'src', {...src, set(url) {
                const i = groups.findIndex(group => group.includes(url))
                if (i < 0) src.set.call(this, url)
                else waiting[i].push(() => src.set.call(this, url))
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

    def rotate(label, buttons=False):
        original = box.inner_text()
        for w, h in VIEWS:
            p.set_viewport_size(dict(width=w, height=h))
            ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
            size = (label, w, h)
            image = cv.bounding_box()
            # The final menu comes after Kirsty has left the lane. On a tall
            # screen it can cover some of the empty ground, as before.
            assert ev("""menu => {
                const a=cv.getBoundingClientRect(), b=box.getBoundingClientRect()
                const d=document.documentElement, rail=document.querySelector('#status').getBoundingClientRect()
                return (menu || Math.max(b.left-a.right,b.top-a.bottom)>=5) &&
                    Math.min(a.left,b.left,rail.top)>=0 && Math.min(a.top,b.top)>=rail.bottom &&
                    Math.max(a.right,b.right)<=innerWidth && Math.max(a.bottom,b.bottom)<=innerHeight &&
                    d.scrollHeight<=innerHeight && d.scrollWidth<=innerWidth &&
                    !box.scrollTop && box.scrollWidth<=box.clientWidth
            }""", label == 'end' and h > 480), (size, image, box.bounding_box())
            if args.capture:
                p.screenshot(path=args.capture / f'{label}-{w}-{h}.jpg', quality=92)
            if buttons:
                if label != "end":
                    assert ev('box.scrollHeight<=box.clientHeight'), size
                press('Tab')
                assert ev("""name => {
                    const t=document.activeElement, r=t.getBoundingClientRect(), b=box.getBoundingClientRect()
                    return t.dataset.a===name && r.height>=44 && r.top>=b.top && r.bottom<=b.bottom+1 &&
                        document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===t
                }""", 'last' if label == 'end' else 'o1'), size
                press('Shift+Tab')
                assert ev("document.activeElement.dataset.a") == ('quiz' if label == 'end' else 'o0'), size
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
        if label in ('offer', 'birch'):
            i = int(label == 'birch')
            if args.delay:
                wait('cv.width===320 && cv.height===190')
                rotate(label + '-drawing')
                press('End')
                scroll = ev('box.scrollTop')
                image = cv.bounding_box()
                ev('i=>releaseImage(i)', i)
            wait('__aud.yard().active' if i else '__aud.greeting().active')
            assert ev('[cv.width,cv.height]') == ([1000, 594] if i else [1344, 798])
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
        p.tap('#box [data-a=c_p24]')
        read(greeting['p'][0], 'offer')
        command('look toboggan')
        read('The toboggan is piled with meat.', 'sled')
        for i, label in enumerate(('greeting', 'reply'), 1):
            command('talk girl')
            read(greeting['p'][i], label)
        for i, action in enumerate(('talk girl', 'use land', 'talk mother')):
            command(action)
            if i == 0:
                read(greeting['hnote'], 'history')
            wait('__gp.opts().length || __gp.msg()')
            assert ev('__gp.opts()') == [greeting['c'][i], 'Not yet']
            rotate(('spindle', 'place', 'hide')[i], buttons=True)
            press('Tab')
            press('Space')
            idle()
            assert ev('__gp.scene()==="p24" && !__told.untold(24).length')

        # The path is in spring. There is no playable chapter called p52.
        command('teacher')
        p.tap('#box [data-a=c_p32]')
        read(spring['p'][0])
        for cmd, text in zip(('look potatoes', 'talk mother', 'use path'), spring['p'][1:] + [spring['fact']]):
            command(cmd)
            read(text)
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [spring['c'][2], 'Not yet']
        previous = ev('[__gp.S().score,__gp.S().inv]')
        p.tap('#box [data-a=o0]')
        wait('__gp.msg()')
        assert ev('[__gp.scene(),__gp.S().room,__gp.S().f.fin,__gp.S().f.endpg]') == ['p32', 'truroyard', 1, '52']
        for text, label in zip(truro['p'], ('birch', 'sunday', 'return')):
            read(text, label)
        read(truro['note'], 'next')
        p.wait_for_selector('#box [data-a=last]')
        rotate('end', buttons=True)
        p.tap('#box [data-a=last]')
        idle()
        assert ev('__gp.scene()==="p32" && !__gp.S().f.fin && !__aud.yard().active')
        assert ev('[__gp.S().score,__gp.S().inv]') == previous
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
