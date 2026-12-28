"""Try all three offers in the hold, starting from a real save on deck.

Use --page FILE to check another release. Play with touch at phone size
and with mouse, typed commands and keyboard at Chromebook size.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}
OFFERS = [
    ('talk piper', 96, 153, 'Share your oatcakes with the piper', 'p9'),
    ('use bunk', 64, 112, 'Keep your oatcakes. You might need them', 'p10'),
    ('use wool', 128, 139, 'Take out Seanmhair’s spindle and start spinning', 'p11'),
]


def evening_annie(page):
    """On the painted evening deck Annie stands to the left of the mast."""
    return (128, 143) if page.evaluate('__aud.deck?.().active') else (220, 150)


def check(browser, assets, source, width):
    phone = width == 390
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(30000)
    ctx.set_default_navigation_timeout(90000)

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            asset = (assets / path.lstrip('/')).resolve()
            if path == ROOM:
                return route.fulfill(body=source, content_type='text/html; charset=utf-8')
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
        hit('#box p') if phone else p.keyboard.press('Enter')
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

    def pending(label):
        opts = ev('__gp.opts()')
        assert opts == [label, 'Not yet'], (label, opts)
        assert ev('document.activeElement.dataset.a') == 'o0'

    def answer(decline):
        if phone:
            hit(f'#box [data-a="o{int(decline)}"]')
        else:
            if decline:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')

    def dismiss_note(words, label, key='Enter'):
        message(words)
        if phone:
            hit('#box p')
        else:
            p.keyboard.down(key)
            try:
                pending(label)
                p.keyboard.down(key)  # browser auto-repeat after focus changes
            finally:
                p.keyboard.up(key)
        p.wait_for_timeout(150)
        pending(label)

    def board():
        hit('#bnew')
        line('Kirsty MacKay')
        act('look', 211, 79, 'old ship')
        act('talk', 150, 140, 'rent')
        act('look', 39, 108, 'grandmother')
        act('use', 276, 87, 'Hector sailed', 'Why did they go?')
        hit('#box [data-a=o0]')
        line('Nearly everyone')
        act('talk', 150, 138, 'holds your hand')
        act('use', 225, 106, 'Afterward')
        act('look', 44, 68, 'You look back')
        menu('save')

    def below(rail):
        if rail:
            act('use rail', 97, 119)
            dismiss_note('communion', 'Stand at the rail and watch the hills until they are gone')
            answer(False)
            line('sails fill')
            act('use rail', 97, 119, 'hold on to the rail')
            act('use hatch', 60, 158, 'Not now.')
            act('look singer', 200, 135, 'singing')
            act('look hills', 45, 69, 'Beannachd')
        else:
            act('use hatch', 60, 158)
            dismiss_note('communion', 'Go below and find a place for your family in the hold')
            answer(False)
        line('hold is dark')
        act('talk Annie', 236, 152, 'Frasers')
        act('look piper', 96, 153, 'young man')

    try:
        p.goto(HOST + ROOM)
        board()
        for i, (command, x, y, label, target) in enumerate(OFFERS):
            if i:
                menu('restore')
            below(i == 0)
            wait('__gp.idle()')
            before = ev('[__gp.scene(), __gp.S().score, __gp.S().inv]')
            assert before[0] == 'p8'
            act(command, x, y)
            dismiss_note('Between about 180 and 190', label, 'Space' if i == 2 else 'Enter')
            answer(True)
            wait('__gp.idle()')
            assert ev('[__gp.scene(), __gp.S().score, __gp.S().inv]') == before
            assert ev('__gp.S().notes.filter(n => n.includes("180 and 190")).length') == 1
            act(command, x, y)
            wait('!!__gp.msg() || __gp.opts().length > 0')
            pending(label)
            answer(False)
            wait('target => __gp.scene() === target', arg=target)
            if target == 'p9':
                line('eats your oatcake')
                act('use rail', 97, 119, 'hold on to the rail')
                act('use hatch', 60, 158, 'Not now.')
                act('talk piper', 176, 142, 'wipes the crumbs')
                act('talk Annie', *evening_annie(p), 'That wasn', 'That evening')
                act('look men', 252, 142, 'For one evening', 'best-known')
                line('weeks go on')
            elif target == 'p10':
                line('tuck your oatcakes')
            else:
                wait('__gp.idle()')
                assert ev('__gp.count("spindle")') == 1
            assert not ev('__told.left') and not errors, errors
            print(width, command, 'declined then chose', target, flush=True)
    except Exception:
        print(width, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        raise
    finally:
        ctx.close()


def run(assets, source, width=None):
    print('Adventure SHA-256', hashlib.sha256(source).hexdigest(), flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for w in [width] if width else HEIGHT:
            check(browser, assets, source, w)
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    run(args.assets.resolve(), page.read_bytes(), args.width)
