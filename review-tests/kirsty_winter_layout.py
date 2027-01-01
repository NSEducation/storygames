"""Rotate a phone during the hiding game, snowshoe lesson and question by the fire."""
import argparse
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HOST, ROOM
from kirsty_spruce import check_panel, set_size
from kirsty_winter_titles import TITLES


def play(browser, args):
    story = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', args.page.read_bytes())[1])
    ctx = browser.new_context(viewport=dict(width=390, height=844), offline=True,
                              has_touch=True, is_mobile=True, reduced_motion='reduce',
                              service_workers='block')
    errors = []

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            path = urlsplit(req.url).path
            if path == ROOM:
                return route.fulfill(path=args.page, content_type='text/html; charset=utf-8')
            asset = (args.assets / path.lstrip('/')).resolve()
            if asset.parent in (args.assets / 'fonts', args.assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    ctx.set_default_navigation_timeout(180000)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    cv = p.locator('#cv')
    press = p.keyboard.press

    def view(w, h):
        p.set_viewport_size(dict(width=w, height=h))
        ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')

    def shot(key):
        if args.capture:
            p.screenshot(path=args.capture / f'{p.viewport_size["width"]}-{key}.jpg', quality=92)

    def hit(selector):
        p.locator(selector).tap()

    def idle():
        wait('__gp.idle() || __gp.msg() || __gp.opts().length')
        assert ev('__gp.idle() && !__told.left.length') and not errors, errors

    def command(text):
        idle()
        p.fill('#cmdin', text)
        press('Enter')

    def check(key, title=None):
        # Playwright can scroll an offscreen button into view when tapping.
        # Check layout before any such tap, including the score after each action.
        assert ev("""title => {
            const d=document.documentElement
            const fits=t=>{
                const a=t.getBoundingClientRect()
                return a.width && a.height && a.left>=0 && a.top>=0 &&
                    a.right<=innerWidth+1 && a.bottom<=innerHeight+1
            }
            if (title) {
                const card=document.querySelector('#card.show')
                if (!card || card.scrollHeight>card.clientHeight || card.scrollWidth>card.clientWidth)
                    return false
                const text=[...card.querySelectorAll('h1,p')].map(t=>t.textContent)
                if (JSON.stringify(text)!==JSON.stringify(title)) return false
            }
            const targets=title ? '#card' : (__gp.idle() ? '#hot,#bar button,#cmd' : '#box')
            const score=document.querySelector('#score')
            return d.scrollWidth<=innerWidth+1 && d.scrollHeight<=innerHeight+1 &&
                !scrollY && score.textContent==='Score '+__gp.S().score &&
                [...document.querySelectorAll('#status,#status button:not([hidden]),#score,#cv,'+targets)]
                .every(t=>getComputedStyle(t).display==='none' || fits(t))
        }""", title), key
        shot(key)
        if not title and ev('__gp.msg() || __gp.opts().length'):
            check_panel(p, None)

    def line(text, key=None):
        wait('__gp.msg() || __gp.opts().length')
        assert text in ev('__gp.msg()'), (text, ev('__gp.msg()'))
        p.wait_for_timeout(210)
        if key:
            check(key)
        press('Enter')
        wait('t=>!__gp.msg()?.includes(t)', arg=text)

    def arrive(n, width):
        wait('__gp.carding()')
        p.wait_for_timeout(460)
        # Let the card expire on its own. A key sent after a slow screenshot
        # could dismiss the opening paragraph instead.
        check(f'{n}-title', TITLES[n][0])
        wait('__gp.msg()')
        for w, h in [(320, 568), (568, 320), (844, 390)]:
            view(w, h)
            check(f'{n}-opening')
            if n == 28 and w == 568:
                assert ev('box.scrollHeight <= box.clientHeight'), 'Last line of the lesson'
        view(width, 320 if width == 568 else 390)
        line(story[str(n)]['p'][0])
        idle()
        check(f'{n}-play')

    def act(verb, x, y, label):
        idle()
        hit(f'#bar [data-v={verb}]')
        b = cv.bounding_box()
        p.touchscreen.tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)
        assert ev('sceneLabel.textContent') == label, label

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        set_size(p, hit, args.size)
        command('teacher')
        hit('#box [data-a=c_p24]')
        line(story['24']['p'][0])
        for text, words in [('look toboggan', 'piled with meat'), ('talk girl', story['24']['p'][1]),
                            ('talk girl', story['24']['p'][2]), ('talk mother', story['24']['hnote'])]:
            command(text)
            line(words)
        view(568, 320)
        hit('#box [data-a=o0]')
        arrive(27, 568)
        act('look', 225, 80, 'The girl')
        line(story['27']['p'][1], '27-laugh')
        arrive(28, 844)
        act('look', 41, 61, 'A Mi’kmaw hunter')
        line(story['28']['p'][1], '28-food')
        act('talk', 284, 70, 'A neighbour')
        line(story['28']['p'][2], '28-night')
        act('talk', 237, 68, 'Father')
        wait('__gp.opts().length')
        check('28-choice')
        view(568, 320)
        check('28-choice')
        hit('#box [data-a=o0]')
        arrive(29, 568)
        act('talk', 190, 72, 'Father')
        for i in (1, 2, 3):
            line(story['29']['p'][i], f'29-paper-{i}')
        act('look', 109, 133, 'the fire')
        line(story['29']['p'][4], '29-memory')
        line(story['29']['hnote'], '29-note')
        line(story['32']['p'][0])
        idle()
        assert ev('[__gp.scene(),__gp.S().score]') == ['p32', 14]
        print('Winter landscape passed', args.size)
    except Exception:
        print(errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts()]'))
        shot('failure')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--size', choices=('normal', 'large', 'largest'), default='largest')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    if args.capture:
        args.capture.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-background-networking',
                                           '--disable-accelerated-2d-canvas', '--host-resolver-rules=MAP * ~NOTFOUND'])
        play(browser, args)
        browser.close()
