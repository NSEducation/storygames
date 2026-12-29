"""At the storehouse, closing the history note must leave all three offers pending.

Run in offline Chromium. Use --page FILE to test a staged adventure.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM


def check(browser, assets, source, width):
    phone = width == 390
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(90000)
    ctx.set_default_navigation_timeout(180000)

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
        wait('!!__gp.msg() || __gp.opts().length')
        actual = ev('__gp.msg()')
        assert actual and words in actual, (words, actual, ev('__gp.opts()'))
        # The game protects a new message from taps in the first 180 ms.
        p.wait_for_timeout(220)
        return actual

    def line(words):
        current = message(words)
        hit('#box p') if phone else p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=current)

    def act(command, x, y, *lines):
        wait('__gp.idle()')
        if phone:
            hit('#bar [data-v=' + command.split()[0] + ']')
            b = p.locator('#cv').bounding_box()
            p.touchscreen.tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)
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

    # A single tap in the middle of the paragraph used to land on the
    # newly displayed first choice. A held Enter followed focus there too.
    def dismiss_note(label, key):
        message('Truro captain')
        if phone:
            hit('#box p')
        elif key == 'mouse':
            p.locator('#box p').click()
        else:
            p.keyboard.down(key)
            try:
                pending(label)
                p.keyboard.down(key)
            finally:
                p.keyboard.up(key)
        pending(label)

    def state():
        wait('__gp.idle() || !!__gp.msg()')
        assert ev('__gp.idle()'), ev('__gp.msg()')
        assert not errors and not ev('__told.left'), errors
        return ev("""() => {
            const {scene,score,inv,words,got,f,notes}=__gp.S()
            return [scene,score,inv,words,got,f.q_20,notes,__told.untold(20)]
        }""")

    def choose(decline=False):
        if phone:
            hit(f'#box [data-a=o{int(decline)}]')
        else:
            if decline:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')

    try:
        p.goto(HOST + ROOM + '?scene=p20&node=20')
        line('will not give out')
        assert state()[-1] == [1, 2, 'f']
        # The earlier drawing and the fallback have their own targets.
        painted = ev('!!__aud.store?.().active')
        father = (160, 77) if painted else (176, 142)
        act('talk Father', *father, 'So they take the food')
        act('use list', *((109, 116) if painted else (122, 136)), 'Father lets you keep')
        act('talk writer', *((104, 92) if painted else (138, 146)), 'Someone in Halifax')
        ready = state()
        assert ready[:2] == ['p20', 6] and ready[-3:] == [3, [], ['f']], ready
        menu('save')
        routes = [
            ('use shelter', *((200, 84) if painted else (212, 111)), 'Stay at Piktuk with Mother and Donald for the winter', 'p21', 'Enter'),
            ('talk Father', *father, 'Go with Father on the long walk to Truro, to trade work for potatoes', 'p30', 'Space'),
            ('talk girl', *((273, 87) if painted else (276, 155)), 'Go to work for a family in Truro, as some of the girls are doing', 'p40', 'mouse'),
        ]
        for cmd, x, y, label, destination, key in routes:
            act(cmd, x, y)
            dismiss_note(label, key)
            choose(decline=True)
            read = state()
            assert read[:-2] == ready[:-2] and read[-1] == []
            assert len(read[-2]) == 1 and 'Truro captain' in read[-2][0]
            act(cmd, x, y)
            wait('__gp.opts().length || !!__gp.msg()')
            pending(label)
            # An immediate reply to a repeat offer used to leave a delayed
            # "quiet pause" message over the player's next action.
            choose(decline=True)
            p.wait_for_timeout(180)
            assert state() == read
            act(cmd, x, y)
            wait('__gp.opts().length || !!__gp.msg()')
            pending(label)
            choose()
            wait('id => __gp.story().last?.next === id', arg=destination)
            hit('#box [data-a=ok]')
            assert state() == read
            print(width, cmd, destination, 'decline and accept passed', flush=True)
            # Restore the earlier bookmark in the same document. An unread
            # note must still appear even after it was seen in another visit.
            menu('restore')
            assert state() == ready
        # Restore a read note, then test Continue after a full reload.
        cmd, x, y, label, _, _ = routes[1]
        act(cmd, x, y)
        dismiss_note(label, 'Enter')
        choose(decline=True)
        read = state()
        menu('save')
        menu('restore')
        p.goto(HOST + ROOM)
        hit('#bcont')
        assert state() == read
        act(cmd, x, y)
        wait('__gp.opts().length || !!__gp.msg()')
        pending(label)
        choose(decline=True)
        assert state() == read
        print(width, 'Continue passed', flush=True)
    finally:
        ctx.close()


def run(assets, source, width=None):
    print('Adventure SHA-256', hashlib.sha256(source).hexdigest(), flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND',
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
