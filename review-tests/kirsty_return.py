"""Return to Kirsty's deck and hold through the actual menus.

Use --previous FILE to begin with a real save and teacher bookmarks from
an older release. No game state is injected. Use kirsty_hold.py to check
the full journey from Clachan and all three answers.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HOST, ROOM, HEIGHT, OFFERS, evening_annie


def check(browser, assets, source, width, previous):
    html = previous or source
    phone = width == 390
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(45000)
    ctx.set_default_navigation_timeout(90000)

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            asset = (assets / path.lstrip('/')).resolve()
            if path == ROOM:
                return route.fulfill(body=html, content_type='text/html; charset=utf-8')
            if asset.parent in (assets / 'fonts', assets / 'audio') and asset.is_file():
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

    def message(words):
        wait('!!__gp.msg()')
        actual = ev('__gp.msg()')
        assert words in actual, (words, actual)
        # The game protects a new message from taps in the first 180 ms.
        p.wait_for_timeout(220)
        return actual

    def line(words):
        current = message(words)
        if phone and html is source and words in ('A woman beside you', 'wipes the crumbs', 'That evening'):
            # A tap on the overlay should not also open Menu underneath.
            b = p.locator('#bar [data-v=menu]').bounding_box()
            point = [b['x'] + b['width']/2, b['y'] + b['height']/2]
            assert ev('([x,y])=>document.elementFromPoint(x,y).id', point) == 'ov'
            p.touchscreen.tap(*point)
            assert not ev('__gp.opts()')
        elif phone:
            hit('#box p')
        else:
            p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=current)

    def act(command, x, y, *lines):
        wait('__gp.idle()')
        if phone or ' ' not in command:
            hit('#bar [data-v=' + command.split()[0] + ']')
            b = p.locator('#cv').bounding_box()
            tap = p.touchscreen.tap if phone else p.mouse.click
            tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)
        else:
            p.locator('#cmdin').fill(command)
            p.keyboard.press('Enter')
        for words in lines:
            line(words)

    def menu(name):
        wait('__gp.idle()')
        hit('#bar [data-v=menu]')
        hit(f'#box [data-a="{name}"]')
        line('Game saved.' if name == 'save' else 'Game restored.')

    def answer(decline):
        if phone:
            hit(f'#box [data-a="o{int(decline)}"]')
        else:
            if decline:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')

    def jump(n, teacher=False):
        wait('__gp.idle()')
        if teacher:
            p.locator('#cmdin').fill('teacher')
            p.keyboard.press('Enter')
        else:
            hit('#bar [data-v=menu]')
            hit('#box [data-a=chap]')
        hit(f'#box [data-a=c_p{n}]')
        line('sails fill' if n == 7 else 'hold is dark')

    def progress():
        wait('__gp.idle()')
        return ev('''() => {
            const {scene, room, f, inv, score, notes, words, got} = __gp.S()
            return [scene, room, f['q_'+scene.slice(1)], inv, score, notes, words, got]
        }''')

    def check_page(n, stage, remaining):
        current = progress()
        assert current[0] == 'p'+str(n) and current[2] == stage, current
        actual = ev(f'__told.untold({n})')
        assert actual == remaining, (n, stage, actual, remaining)
        assert len(current[5]) == len(set(current[5]))
        assert not errors and not ev('__told.left'), errors
        print(width, current[0], 'step', stage, 'left', actual, 'score', current[4], flush=True)

    def resume():
        nonlocal html
        before = progress()
        wait("""() => {
            const s = JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'))).S
            const key = 'q_'+s.scene.slice(1)
            return s.scene === __gp.scene() && s.f['st_'+s.scene]
                && s.f[key] === __gp.S().f[key] && s.notes.length === __gp.S().notes.length
        }""")
        html = source
        p.reload()
        hit('#bcont')
        assert progress() == before

    def offer(i, note, decline):
        command, x, y, label, _ = OFFERS[i]
        act(command, x, y)
        if note:
            line('Between about 180 and 190')
        wait('!!__gp.msg() || __gp.opts().length > 0')
        assert ev('__gp.opts()') == [label, 'Not yet']
        answer(decline)

    def enter_hold():
        act('look singer', 200, 135, 'A woman beside you')
        act('look hills', 45, 69, 'Beannachd')
        line('hold is dark')

    def prepare():
        act('talk Annie', 236, 152, 'Frasers')
        act('look piper', 96, 153, 'young man')

    def dance():
        act('talk Annie', *evening_annie(p), 'That wasn', 'That evening')
        act('look men', 252, 142, 'For one evening', 'best-known')
        line('weeks go on')

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        jump(7, teacher=True)
        if previous:
            enter_hold()
            prepare()
            offer(1, True, True)
            saved = progress()
            menu('save')
            # The earlier release copied completed tasks into both bookmarks.
            jump(8, teacher=True)
            jump(7, teacher=True)
            resume()
            menu('restore')
            assert progress() == saved
            check_page(8, 2, [])
            offer(0, False, True)
            jump(8)
            check_page(8, 0, [1, 2, 'f'])
            jump(7)
        check_page(7, 0, [1, 2])
        menu('save')
        enter_hold()
        menu('restore')
        check_page(7, 0, [1, 2])
        act('look singer', 200, 135, 'A woman beside you')
        resume()
        check_page(7, 1, [2])
        act('look hills', 45, 69, 'Beannachd')
        line('hold is dark')
        menu('save')
        prepare()
        offer(1, True, True)
        menu('restore')
        check_page(8, 0, [1, 2, 'f'])
        act('talk Annie', 236, 152, 'Frasers')
        resume()
        check_page(8, 1, [2, 'f'])
        act('look piper', 96, 153, 'young man')
        check_page(8, 2, ['f'])
        offer(2, True, True)
        resume()
        check_page(8, 2, [])
        offer(0, False, False)
        line('eats your oatcake')
        act('talk piper', 176, 142, 'wipes the crumbs')
        check_page(9, 1, [1, 2, 'f'])
        saved = progress()
        menu('save')
        dance()
        menu('restore')
        assert progress() == saved
        check_page(9, 1, [1, 2, 'f'])
        act('talk Annie', *evening_annie(p), 'That wasn', 'That evening')
        resume()
        check_page(9, 2, [2, 'f'])
        act('look men', 252, 142, 'For one evening', 'best-known')
        line('weeks go on')
        # An old entry in Notes should not silence this visit's passenger note.
        before = progress()
        jump(8, teacher=True)
        prepare()
        menu('save')
        offer(2, True, True)
        menu('restore')
        check_page(8, 2, ['f'])
        offer(1, True, True)
        assert progress()[3:] == before[3:]
        jump(8)
        check_page(8, 0, [1, 2, 'f'])
        jump(7, teacher=True)
        enter_hold()
        jump(7)
        check_page(7, 0, [1, 2])
        enter_hold()
        check_page(8, 0, [1, 2, 'f'])
        assert progress()[3:] == before[3:]
        print(width, 'replays passed', flush=True)
    except Exception:
        print(width, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        raise
    finally:
        ctx.close()


def run(assets, source, width=None, previous=None):
    print('Adventure SHA-256', hashlib.sha256(source).hexdigest(), flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for w in [width] if width else HEIGHT:
            check(browser, assets, source, w, previous)
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    run(args.assets.resolve(), page.read_bytes(), args.width, args.previous.read_bytes() if args.previous else None)
