"""Play both landings in offline Chromium. Check the actual words after loading a save.

Use --page FILE for a staged adventure. With --previous OLD, save on OLD and
continue in FILE in the same browser. No changes to game state via test hooks.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}


def check(browser, assets, source, previous, width, captures):
    phone = width == 390
    errors = []
    active = previous or source
    # Verify complete displayed paragraphs, independently of the game's read flags.
    story, _ = json.JSONDecoder().raw_decode(source.decode().split('const ORIG=', 1)[1])
    words = story['18']['p']
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(60000)
    ctx.set_default_navigation_timeout(120000)

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if path == ROOM:
                return route.fulfill(body=active, content_type='text/html; charset=utf-8')
            asset = (assets / path.lstrip('/')).resolve()
            if asset.parent in (assets / 'fonts', assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function

    def shot(name):
        if captures:
            p.screenshot(path=captures / f'{width}-{name}.png')

    def idle():
        wait('__gp.idle() || !!__gp.msg() || __gp.opts().length')
        assert ev('__gp.idle()'), ev('[__gp.msg(),__gp.opts()]')
        assert not errors and not ev('__told.left'), errors

    def hit(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def scroll(text):
        # Simulate a narrow, short window with maximum text. A swipe through
        # the passage must leave it open for a separate tap to advance.
        p.set_viewport_size(dict(width=320, height=390))
        box = p.locator('#box')
        remaining = 'b => b.scrollHeight - b.clientHeight - b.scrollTop'
        try:
            assert box.evaluate(remaining) > 0
            if phone:
                client = ctx.new_cdp_session(p)
                def finger(kind, y):
                    points = [dict(x=144, y=y)] if y else []
                    client.send('Input.dispatchTouchEvent', dict(type=kind, touchPoints=points))
                try:
                    finger('touchStart', 325)
                    for y in range(310, 80, -15):
                        finger('touchMove', y)
                    finger('touchEnd', None)
                finally:
                    client.detach()
            else:
                p.keyboard.press('End')
            p.wait_for_timeout(300)
            assert ev('__gp.msg()') == text and box.evaluate(remaining) < 2
            print(width, 'scroll', text[:16], box.evaluate('b => b.scrollTop'))
        finally:
            p.set_viewport_size(dict(width=width, height=HEIGHT[width]))

    def line(expected, capture=None):
        wait('!!__gp.msg() || __gp.opts().length')
        actual = ev('__gp.msg()')
        assert actual and expected in actual, (expected, actual, ev('__gp.opts()'))
        if expected in words:
            assert p.locator('#box p').text_content() == expected
        if capture:
            shot(capture)
        p.wait_for_timeout(220)  # An intentional new press after the message guard.
        if capture in ('continue-news', 'restart-building'):
            scroll(actual)
        if phone:
            hit('#box p')
        elif expected == words[1]:
            # One deliberate press can advance to the next paragraph. Holding
            # it down must not dismiss the quotation as well.
            key = {'continue-news': 'Enter', 'restore-news': 'Space', 'restart-news': 'Escape'}[capture]
            p.keyboard.down(key)
            try:
                wait('text => __gp.msg() === text', arg=words[2])
                p.wait_for_timeout(250)
                p.keyboard.down(key)
                assert ev('__gp.msg()') == words[2]
            finally:
                p.keyboard.up(key)
        else:
            p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=actual)

    def command(text):
        idle()
        p.fill('#cmdin', text)
        p.keyboard.press('Enter')

    def point(x, y):
        b = p.locator('#cv').bounding_box()
        return b['x'] + x*b['width']/320, b['y'] + y*b['height']/190

    def act(text, x, y):
        if phone:
            idle()
            hit('#bar [data-v=' + text.split()[0] + ']')
            p.touchscreen.tap(*point(x, y))
        else:
            command(text)

    def menu(action):
        idle()
        hit('#bar [data-v=menu]')
        hit(f'#box [data-a={action}]')

    def land(beach=False, bookmark=False):
        if bookmark:
            menu('chap')
        else:
            command('teacher')
        p.locator('#box [data-a=c_p17]').wait_for()
        assert not p.locator('#box [data-a=c_p18]').count()
        hit('#box [data-a=c_p17]')
        line('drops her anchor')
        idle()
        shot('17-shore' if beach else '17')
        act('look trees', 66, 52)
        line('You do not know yet')
        act('look shore', 93, 72)
        line('This is Piktuk')
        if beach:
            act('use shore', 100, 76)
        else:
            act('talk Father', 48, 88)
        line('His account cannot tell us')
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [story['17']['c'][int(beach)], 'Not yet']
        assert ev('document.activeElement.dataset.a') == 'o0'
        hit('#box [data-a=o0]') if phone else p.keyboard.press('Enter')
        wait('scene => __gp.scene() === scene', arg='p19' if beach else 'p18')

    def state():
        idle()
        return ev("""() => {
            const {scene,room,f,score,inv,notes,got,words} = __gp.S()
            return {scene,room,step:f.q_18,limit:f.qt_18,score,inv,notes,got,words,
                    hero:__gp.hero(),unread:__told.untold(18)}
        }""")

    def walk():
        if phone:
            hit('#bar [data-v=walk]')
            client = ctx.new_cdp_session(p)
            x, y = point(227, 173)
            client.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[dict(x=x, y=y)]))
            try:
                wait('__gp.xy()[0] > 190')
            finally:
                client.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                client.detach()
        else:
            p.keyboard.down('ArrowRight')
            try:
                wait('__gp.xy()[0] > 190')
            finally:
                p.keyboard.up('ArrowRight')
        idle()

    def branches(restart=False):
        start = state()
        assert (start['scene'], start['step'], start['limit'], start['unread']) == ('p18', 0, -1, [0, 1, 2]), start
        if restart:
            shot('18-restart')
            act('talk Father', 150, 146)
            line('He needs branches.')
        act('use branches', 49, 133)
        line('You drag a spruce branch')
        line(words[0], 'restart-building' if restart else '18-building')
        saved = state()
        assert (saved['step'], saved['limit'], saved['unread']) == (1, 0, [1, 2]), saved
        assert saved['inv'] == start['inv']
        return saved

    def news(label):
        if not phone and label == 'continue':
            idle()
            p.focus('#cmdin')
            p.keyboard.type('talk father')
            assert p.input_value('#cmdin') == 'talk father'
            p.keyboard.down('Enter')
            try:
                wait('text => __gp.msg() === text', arg=words[1])
                p.wait_for_timeout(250)
                p.keyboard.down('Enter')
                assert ev('__gp.msg()') == words[1]
            finally:
                p.keyboard.up('Enter')
        else:
            act('talk Father', 150, 146)
        line(words[1], label + '-news')
        line(words[2], label + '-father')
        line('will not give out')
        result = state()
        assert result['scene'] == 'p20' and not result['unread'], result
        shot(label + '-20')
        print(width, label, 'news, quotation, storehouse', result['score'], result['inv'])
        return result

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        land()
        idle()
        shot('18')
        assert ev('__gp.motion()') == (not phone)
        walk()
        menu('tsize')
        hit('#box [data-a=tsize]')
        hit('#box [data-a=motion]')
        hit('#box [data-a=close]')
        assert ev('__gp.fs()') == 2 and ev('__gp.motion()') == phone
        saved = branches()
        assert saved['score'] == 6 and saved['hero']['x'] > 190, saved
        print(width, 'saved', saved['hero'], saved['unread'], saved['score'])
        menu('save')
        line('Game saved.')
        # Continue uses the automatic snapshot, Restore uses the manual one.
        wait("""() => {
            const key='mt-kirsty-adv1-'
            const read = id => JSON.parse(JSON.parse(localStorage.getItem(key + id)))
            const a = read('auto'), b = read('save')
            return a.S.scene === 'p18' && a.S.f.q_18 === 1 && a.S.score === b.S.score &&
                a.hx === b.hx && a.hy === b.hy && a.hd === b.hd
        }""")
        active = source
        p.reload()
        hit('#bcont')
        resumed = state()
        assert resumed == saved, (saved, resumed)
        assert ev('__gp.fs()') == 2 and ev('__gp.motion()') == phone
        end = news('continue')
        assert end['score'] == 8 and end['inv'] == saved['inv']
        menu('restore')
        line('Game restored.')
        restored = state()
        assert restored == saved, (saved, restored)
        restored_end = news('restore')
        assert restored_end == end, (end, restored_end)
        # A fresh teacher visit must restart the task without paying twice.
        land()
        again = branches(restart=True)
        assert again['score'] == end['score'] and again['inv'] == end['inv']
        restarted = news('restart')
        assert restarted == end, (end, restarted)
        land(beach=True, bookmark=True)
        line('The beach is covered')
        idle()
        shot('19')
        painted_beach = ev('!!__aud.beach?.().active')
        act('use shells', 82, 127)
        line('in your pocket')
        act('look posts', *((171, 106) if painted_beach else (171, 144)))
        line('People live here now.')
        act('look trees', *((285, 45) if painted_beach else (248, 72)))
        line('Mother calls you back')
        line('will not give out')
        other = state()
        assert other['scene'] == 'p20' and 'shell' in other['inv'], other
        shot('beach-20')
        print(width, 'shore, shell, storehouse', other['score'], other['inv'])
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets / ROOM.strip('/') / 'index.html').read_bytes()
    previous = args.previous.read_bytes() if args.previous else None
    print('Adventure SHA-256', hashlib.sha256(source).hexdigest())
    if previous:
        print('Saving on SHA-256', hashlib.sha256(previous).hexdigest())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            check(browser, args.assets.resolve(), source, previous, width, args.capture)
        browser.close()
