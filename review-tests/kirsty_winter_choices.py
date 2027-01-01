"""Try both questions at 28 in Kirsty's Adventure. Run with Python and Playwright."""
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
SIZES = [(390, 844), (320, 568), (568, 320), (480, 320), (1366, 768)]


def check(browser, server, width, height, capture):
    phone = width == 390
    origin = f'http://127.0.0.1:{server.server_port}'
    story = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', server.game)[1])
    p = browser.new_page(viewport=dict(width=width, height=height),
                         has_touch=phone, is_mobile=phone, service_workers='block',
                         reduced_motion='reduce' if phone else 'no-preference')
    p.set_default_timeout(60000)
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
    hit = p.tap if phone else p.click
    cv = p.locator('#cv')

    def idle():
        wait('__gp.idle() || __gp.msg() || __gp.opts().length')
        assert ev('__gp.idle()'), ev('[__gp.msg(), __gp.opts()]')
        assert not errors and not ev('__told.left.length'), errors

    def command(text):
        idle()
        p.fill('#cmdin', text)
        press('Enter')

    def read(text):
        wait('__gp.msg() || __gp.opts().length')
        assert ev('__gp.msg()') == text, (text, ev('__gp.msg()'))
        p.wait_for_timeout(230)
        press('Enter')
        wait('s => __gp.msg() !== s', arg=text)

    def act(text, line):
        command(text)
        read(line)

    def view(w, h, label, name):
        p.set_viewport_size(dict(width=w, height=h))
        ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
        assert ev('__gp.opts()') == [label, 'Not yet']
        # Measure before tapping or tabbing can bring a hidden reply into view.
        assert ev("""() => {
            const a=cv.getBoundingClientRect(), b=box.getBoundingClientRect()
            const d=document.documentElement, buttons=[...box.querySelectorAll('button')]
            return Math.max(b.left-a.right,b.top-a.bottom)>=5 &&
                Math.min(a.left,b.left,b.top)>=0 &&
                a.top>=document.querySelector('#status').getBoundingClientRect().bottom &&
                Math.max(a.right,b.right)<=innerWidth && Math.max(a.bottom,b.bottom)<=innerHeight &&
                d.scrollHeight<=innerHeight && d.scrollWidth<=innerWidth &&
                !box.scrollTop && box.scrollWidth<=box.clientWidth && box.scrollHeight<=box.clientHeight &&
                buttons.every(t=>{
                    const s=t.getBoundingClientRect()
                    return s.height>=44 && s.width>=44 && s.top>=b.top && s.bottom<=b.bottom &&
                        document.elementFromPoint(s.x+s.width/2,s.y+s.height/2)===t
                })
        }"""), (w, h, label, cv.bounding_box(), p.locator('#box').bounding_box())
        if capture:
            p.screenshot(path=capture / f'{width}-{name}-{w}.png')

    def offer(n, take, size):
        idle()
        original = cv.bounding_box()
        if take:
            # Approach the person or trail in the painting.
            verb, x, y = ('talk', 237, 68) if n == 0 else ('use', 45, 181)
            hit(f'#bar [data-v={verb}]')
            pointer = p.touchscreen.tap if phone else p.mouse.click
            pointer(original['x']+x*original['width']/320, original['y']+y*original['height']/190)
        else:
            # Hold Enter from the command into the decision. It must not answer it.
            p.fill('#cmdin', 'use trail' if n else 'talk father')
            p.keyboard.down('Enter')
        wait('__gp.opts().length || __gp.msg()')
        if not take:
            p.keyboard.down('Enter')
            p.keyboard.up('Enter')
        assert ev('document.activeElement.dataset.a') == 'o0'
        assert p.text_content('#box h2') == 'What will you do?'
        assert cv.bounding_box() == original
        label = story['28']['c'][n]
        name = ('trail' if n else 'father') + '-' + size
        for w, h in SIZES if phone else [(width, height)]:
            view(w, h, label, name)
        if phone:
            view(width, height, label, name)
        assert cv.bounding_box() == original
        if not take:
            press('Escape')
            press('Tab')
            assert ev('document.activeElement.matches("[data-a=o1]:focus-visible")')
            assert ev('getComputedStyle(document.activeElement).outlineStyle') != 'none'
            press('Space')
            idle()
            assert ev('__gp.scene()') == 'p28'
            assert cv.bounding_box() == original
            assert p.locator('#bar').is_visible()
        elif phone:
            hit('#box [data-a=o0]')
        else:
            press('Enter')

    try:
        p.goto(origin + '/milling-table/kirsty-adventure/')
        hit('#bnew')
        read(story['1']['p'][0])
        command('teacher')
        hit('#box [data-a=c_p28]')
        read(story['28']['p'][0])
        act('look hunter', story['28']['p'][1])
        act('talk neighbour', story['28']['p'][2])
        idle()
        wait('__aud.snowshoe().active && __aud.snowshoe().pose.night===1')
        score = ev('__gp.S().score')
        for n in (0, 1):
            offer(n, False, 'normal')
        set_size(p, hit, 'largest')
        act('save', 'Game saved.')
        for n in (0, 1):
            offer(n, False, 'largest')
            assert ev('__gp.S().score') == score
            offer(n, True, 'largest')
            next_page = '31' if n else '29'
            read(story[next_page]['p'][0])
            idle()
            assert ev('__gp.scene()') == 'p' + next_page
            assert not ev('game.classList.contains("snowshoe28")')
            if n == 0:
                command('talk father')
                for line in story['29']['p'][1:4]:
                    read(line)
                act('look fire', story['29']['p'][4])
            else:
                for line in story['31']['p'][1:3]:
                    act('look map', line)
            read(story[next_page]['hnote'])
            read(story['32']['p'][0])
            idle()
            assert ev('__gp.scene()') == 'p32'
            print(width, next_page, 'to spring', ev('__gp.S().score'), flush=True)
            if n == 0:
                act('restore', 'Game restored.')
                idle()
                assert ev('[__gp.scene(),__gp.S().score,__gp.fs()]') == ['p28', score, 2]
    finally:
        p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--capture', type=Path)
    args = parser.parse_args()
    if args.capture:
        args.capture.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets.resolve()
        server.game = (args.page or server.assets / 'milling-table/kirsty-adventure/index.html').read_bytes()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                      args=['--mute-audio', '--disable-background-networking',
                                            '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        try:
            for width, height in [(390, 844), (1366, 768)]:
                check(chromium, server, width, height, args.capture)
        finally:
            chromium.close()
            server.shutdown()
