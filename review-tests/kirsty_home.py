"""Run with Python, Playwright and Chromium. All requests stay offline.

With --previous OLD_HTML, save in the earlier game, then reload the new one.
Use --evidence DIR for screenshots. No changes to game code or stored data
outside the temporary browser context.
"""
import argparse
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}


def check(browser, args, width, reduced=False):
    phone = width == 390
    name = str(width) + ('-reduced' if reduced else '-normal')
    previous = getattr(args, 'previous', None)
    if previous:
        name += '-legacy'
    source = previous or args.page
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              service_workers='block', reduced_motion='reduce' if reduced else 'no-preference')
    ctx.set_default_timeout(25000)
    ctx.set_default_navigation_timeout(90000)

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            asset = (args.assets / path.lstrip('/')).resolve()
            if path == ROOM:
                return route.fulfill(path=source)
            if asset.parent in (args.assets / 'fonts', args.assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function

    def hit(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def point(verb, x, y):
        hit(f'#bar [data-v={verb}]')
        b = p.locator('#cv').bounding_box()
        tap = p.touchscreen.tap if phone else p.mouse.click
        tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)

    def line(words):
        wait('!!__gp.msg()')
        actual = ev('__gp.msg()')
        assert words in actual, (words, actual)
        print(name, words)
        p.wait_for_timeout(220)
        hit('#box') if phone else p.keyboard.press('Enter')

    def act(verb, x, y, *lines):
        point(verb, x, y)
        for words in lines:
            line(words)
        wait('__gp.idle()')

    def menu(action):
        hit('#bar [data-v=menu]')
        hit(f'#box [data-a={action}]')

    def shot(tag):
        if args.evidence:
            p.screenshot(path=args.evidence / f'{name}-{tag}.jpg', quality=76)

    def state(step, tag):
        wait('__gp.idle()')
        wait('!document.querySelector("#sceneLabel:not([hidden])")')
        flags = ev('[__gp.S().score,__gp.S().f.q_3,!!__gp.S().f.k3blank,!!__gp.S().f.k3pot]')
        assert flags == [5+step, step, step >= 1, step >= 2], flags
        spots = ev('__told.spots()')
        assert ('the blanket' in spots) == (step == 0)
        assert ('the iron pot' in spots) == (step < 2)
        assert 'Donald’s stone' in spots
        # Sample visible cloth and iron away from Mother and the edge of the glow.
        pixels = ev("""() => {
            const ctx = cv.getContext('2d')
            return [ctx.getImageData(197,151,1,1).data[2],ctx.getImageData(124,154,1,1).data[0]]
        }""")
        print(name, tag, flags, pixels, ev('__told.untold(3)'))
        shot(tag)
        if step and source == args.page:
            assert pixels[0] < start[0]-15, pixels
            assert (pixels[1] > start[1]+8) == (step >= 2), pixels
            assert ev('__told.untold(3)') == ([1] if step < 3 else [])
        return pixels

    def finish(capture=False):
        act('use', 122, 154, 'iron pot goes')
        if capture:
            state(2, 'both')
        act('use', 178, 137, 'take the stone out', 'This happens four times.')
        act('talk', 212, 138, 'sits back')

    def resume():
        wait("""() => {
            const s = JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'))).S
            return s.scene === 'p3' && s.f.q_3 === 3
        }""")
        p.reload()
        hit('#bcont')
        state(3, 'continue')
        act('talk', 212, 138, 'sits back')

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        wait('__gp.idle()')
        act('look', 211, 79, 'old ship')
        act('talk', 150, 140, 'rent')
        act('look', 39, 108, 'grandmother')
        if phone != reduced:
            point('use', 237, 116)
        else:
            point('talk', 196, 137)
        line('Hector sailed')
        line('Why did they go?')
        wait('!!__gp.dlg()')
        assert ev('__gp.opts()') == ['Help Mother pack the sea chest', 'Not yet']
        hit('#box [data-a=o0]')
        line('The sea chest is not big')
        start = state(0, 'entry')
        assert ev('__gp.motion()') == (not reduced)
        for enabled in [reduced, not reduced]:
            menu('motion')
            assert ev('__gp.motion()') == enabled
            now = ev('__gp.amb()')
            p.wait_for_timeout(450)
            assert (ev('__gp.amb()') > now) == enabled
            hit('#box [data-a=close]')
        act('use', 296, 112, 'Not yet.')
        act('use', 200, 154, 'fold the blanket')
        state(1, 'blanket')
        menu('save')
        line('Game saved.')
        wait('__gp.idle()')
        finish(True)
        state(3, 'complete')
        act('look', 178, 137, 'stone')
        if previous:
            source = args.page
            resume()
        menu('restore')
        line('Game restored.')
        state(1, 'restore')
        act('talk', 212, 138, 'you can choose')
        finish()
        resume()
        assert ev('__gp.motion()') == (not reduced)
        point('use', 296, 112)
        line('Nearly everyone')
        wait('__gp.idle()')
        assert ev('[__gp.scene(),__gp.S().score,__gp.S().inv,__told.left]') == ['p4', 9, [], []]
        shot('clachan')
        assert not errors, errors
        print(name, 'passed')
    except Exception:
        print(name, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts()]'))
        shot('failure')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    if args.evidence:
        args.evidence.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-dev-shm-usage', '--host-resolver-rules=MAP * ~NOTFOUND'])
        for width in HEIGHT:
            for reduced in (False, True):
                check(browser, args, width, reduced)
        browser.close()
