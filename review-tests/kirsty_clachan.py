"""Play Clachan with the ordinary menus, touches, mouse and keyboard in offline Chromium.

Use --page FILE for a candidate. With --previous FILE, begin with a save
from that release. The game hooks are read only. No state is injected.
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
NOTE = 'Hector families attended a last communion'
EXIT = {'hatch': (60, 158, 'Go below'), 'rail': (97, 119, 'Stand at the rail')}


def check(browser, args, width):
    phone = width == 390
    source = args.previous or args.page
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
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
    tap = p.touchscreen.tap if phone else p.mouse.click

    def centre(selector):
        b = p.locator(selector).bounding_box()
        assert b, selector
        return b['x'] + b['width']/2, b['y'] + b['height']/2

    def hit(selector):
        tap(*centre(selector))

    def answer(key):
        hit(f'#box [data-a="{key}"]')

    def message(words):
        wait('!!__gp.msg()')
        actual = ev('__gp.msg()')
        assert words in actual, (words, actual)
        p.wait_for_timeout(220)

    def line(words):
        message(words)
        hit('#box p') if phone else p.keyboard.press('Enter')

    def act(verb, x, y, *lines):
        wait('__gp.idle()')
        hit(f'#bar [data-v="{verb}"]')
        b = p.locator('#cv').bounding_box()
        tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)
        for words in lines:
            line(words)

    def menu(key):
        wait('__gp.idle()')
        hit('#bar [data-v=menu]')
        answer(key)
        if key in ('save', 'restore'):
            line('Game saved.' if key == 'save' else 'Game restored.')
            wait('__gp.idle()')

    def resume():
        # Wait for the real autosave before closing the tab's document.
        wait("""() => {
            const s = JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'))).S
            return s.scene === __gp.scene() && s.f['st_'+s.scene]
                && s.f.q_4 === __gp.S().f.q_4 && s.notes.length === __gp.S().notes.length
        }""")
        p.reload()
        hit('#bcont')
        wait('__gp.idle()')

    def verify(step, tag, read=False):
        wait('__gp.idle()')
        remaining = [[1, 2, 'f'], [1, 2, 'f'], [2, 'f'], [] if read else ['f']][step]
        actual = ev("""[__gp.scene(),__gp.room(),__gp.S().f.q_4,__gp.S().score,
            __gp.S().inv,__gp.S().notes.filter(t=>t.includes('last communion')).length,
            __told.untold(4),__told.left]""")
        print(width, tag, actual, flush=True)
        expected = ['p4', 'clachan' if step < 2 else 'hdeck', step, start+step, [],
                    int(read), remaining, []]
        assert actual == expected, (actual, expected)

    def sail():
        act('talk', 150, 138, 'holds your hand for a moment')
        verify(1, 'woman')
        act('use', 225, 106, 'Afterward, the boats')
        verify(2, 'boats')

    def look():
        act('look', 44, 68, 'You look back at the hills')
        verify(3, 'hills')

    def check_choice(exit_name):
        p.wait_for_timeout(150)
        opts = ev('__gp.opts()')
        assert ev('__gp.scene()') == 'p4' and len(opts) == 2, (exit_name, opts)
        assert opts[0].startswith(EXIT[exit_name][2]) and opts[1] == 'Not yet', opts

    def note(exit_name, gesture):
        # A note is replaced by a focused button under the same press.
        act('use', *EXIT[exit_name][:2])
        message(NOTE)
        print(width, 'last note', gesture, flush=True)
        if gesture == 'tap':
            hit('#box p')
        elif gesture == 'hold':
            x, y = centre('#box p')
            cdp = ctx.new_cdp_session(p)
            cdp.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[dict(x=x,y=y)]))
            try:
                check_choice(exit_name)
            finally:
                cdp.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                cdp.detach()
        else:
            p.keyboard.down(gesture)
            try:
                check_choice(exit_name)
                assert ev('document.activeElement.dataset.a') == 'o0'
                for _ in range(3):
                    p.keyboard.down(gesture)
                    p.wait_for_timeout(50)
            finally:
                p.keyboard.up(gesture)
        check_choice(exit_name)

    def below():
        answer('o0')
        line('hold is dark')
        wait('__gp.idle()')
        assert ev('[__gp.scene(), __gp.S().score, __told.left]') == ['p8', start+4, []]

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        act('look', 211, 79, 'old ship')
        act('talk', 150, 140, 'rent')
        act('look', 39, 108, 'grandmother')
        act('use', *( (276, 87) if phone else (237, 116) ), 'Hector sailed', 'Why did they go?')
        wait('!!__gp.dlg()')
        assert ev('__gp.opts()[0]').startswith('Walk down' if phone else 'Help Mother')
        answer('o0')
        if not phone:
            line('The sea chest is not big')
            act('use', 101, 154, 'fold the blanket')
            act('use', 141, 163, 'iron pot goes')
            act('use', 184, 124, 'take the stone out', 'four times.')
            act('use', 22, 58)
        line('Nearly everyone')
        start = 5 if phone else 9
        verify(0, 'arrival')
        menu('save')
        if args.previous:
            source = args.page
            resume()
            verify(0, 'previous Continue')
            menu('restore')
            verify(0, 'previous Restore')

        sail()
        look()
        note('hatch', 'tap' if phone else 'Enter')
        below()
        menu('restore')
        verify(0, 'same tab from 8')
        sail()
        resume()
        verify(2, 'Continue on deck')
        look()
        note('rail', 'hold' if phone else 'Space')
        answer('o1')
        verify(3, 'declined', read=True)
        resume()
        verify(3, 'Continue after declining', read=True)
        act('use', *EXIT['hatch'][:2])
        check_choice('hatch')
        below()
        resume()
        menu('restore')
        verify(0, 'fresh Restore from 8')
        sail()
        look()
        note('hatch', 'tap')
        below()
        menu('chap')
        answer('c_p4')
        line('Nearly everyone')
        verify(0, 'Chapters from 8')
        sail()
        look()
        note('rail', 'tap')
        answer('o0')
        line('sails fill')
        wait('__gp.idle()')
        assert ev('[__gp.scene(),__gp.S().score,__told.left]') == ['p7', start+4, []]
        assert not errors, errors
        print(width, 'Clachan passed')
    except Exception:
        print(width, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__told.untold(4)]'))
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    print('Adventure SHA-256', hashlib.sha256(args.page.read_bytes()).hexdigest())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in ([args.width] if args.width else HEIGHT):
            check(browser, args, width)
        browser.close()
