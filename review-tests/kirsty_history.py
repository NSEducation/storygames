"""Exercise the two routes to History notes, the menu and an ending quiz.

Run with Python Playwright and Chromium. --page can be a saved release HTML
file. --baseline records the old overlap instead of requiring clear controls.
The browser uses only local files, a disposable profile and real game inputs.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}

# Check the actual hit targets as well as the full intersection, including
# margins and button edges. Test again after resizing with the panel open.
GEOMETRY = """() => {
    const rect = el => el.getBoundingClientRect()
    const box = document.querySelector('#box'), r = rect(box)
    const buttons = [...document.querySelectorAll('#snd,#rab,#sgSuggest')]
        .filter(b => !b.hidden && b.offsetWidth)
    const problems = []
    for (const b of buttons) {
        const q = rect(b)
        if (q.left < r.right && q.right > r.left && q.top < r.bottom && q.bottom > r.top)
            problems.push(b.id + ' overlaps')
        const top = document.elementFromPoint(q.x+q.width/2, q.y+q.height/2)
        if (!b.contains(top)) problems.push(b.id + ' unreachable')
    }
    return {problems, controls:buttons.map(b=>b.id), y:Math.round(r.top),
            height:box.clientHeight, content:box.scrollHeight, scroll:box.scrollTop}
}"""


def play(browser, args, source, width):
    phone = width == 390
    home = dict(width=width, height=HEIGHT[width])
    ctx = browser.new_context(viewport=home, has_touch=phone, is_mobile=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    errors = []
    assets = args.assets.resolve()

    def offline(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if path == ROOM:
                return route.fulfill(body=source, content_type='text/html; charset=utf-8')
            asset = (assets / path.lstrip('/')).resolve()
            if asset.parent in (assets / 'fonts', assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', offline)
    p = ctx.new_page()
    p.set_default_timeout(60000)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    box = p.locator('#box')

    def shot(name):
        if args.capture:
            p.screenshot(path=args.capture / f'{width}-{name}.png')

    def check(name):
        p.locator('#ov.show').wait_for()
        ev('() => new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))')
        result = ev(GEOMETRY)
        print(width, name, result, flush=True)
        shot(name)
        assert {'snd', 'sgSuggest'} <= set(result['controls'])
        assert args.baseline or not result['problems'], (name, result)
        assert not errors, errors
        return result

    def hit(selector):
        target = p.locator(selector)
        if phone:
            target.tap()
        else:
            target.press('Enter')

    def choose(key):
        hit(f'#box [data-a="{key}"]')

    def idle():
        wait('__gp.idle() || !!__gp.msg() || __gp.opts().length')
        assert ev('__gp.idle()'), ev('[__gp.msg(),__gp.opts()]')
        assert not errors, errors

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

    def walk():
        idle()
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

    def scroll(name):
        # Swipe through the note or use native keyboard scrolling. Never
        # change scrollTop through a test hook or press the answer to scroll.
        initial = check(name)
        assert initial['content'] > initial['height']
        words = box.inner_text()
        if phone:
            client = ctx.new_cdp_session(p)
            try:
                for _ in range(6):
                    r = box.bounding_box()
                    def finger(kind, y):
                        points = [dict(x=132, y=y)] if y else []
                        client.send('Input.dispatchTouchEvent', dict(type=kind, touchPoints=points))
                    finger('touchStart', r['y']+r['height']-30)
                    for y in range(int(r['y']+r['height']-45), int(r['y']+15), -15):
                        finger('touchMove', y)
                    finger('touchEnd', None)
                    p.wait_for_timeout(310)
                    if box.evaluate('b=>b.scrollHeight-b.scrollTop-b.clientHeight<2'):
                        break
            finally:
                client.detach()
        else:
            p.keyboard.press('End')
            p.wait_for_timeout(380)
        assert box.inner_text() == words
        final = check(name + '-end')
        assert final['content']-final['height']-final['scroll'] < 2, final
        if not phone:
            p.keyboard.press('Home')
            p.wait_for_timeout(380)
            assert box.evaluate('b=>b.scrollTop') == 0

    def line(phrase='', name='', small=0):
        wait('!!__gp.msg() || __gp.opts().length')
        msg = ev('__gp.msg()')
        assert msg and phrase in msg, (phrase, msg, ev('__gp.opts()'))
        if name:
            check(name)
        if small:
            p.set_viewport_size(dict(width=small, height=390))
            scroll(name + '-' + str(small))
            p.set_viewport_size(home)
            check(name + '-back')
        p.wait_for_timeout(220)
        if phone and args.baseline and name == 'last-note':
            # Avoid the ending menu under the paragraph in older builds.
            p.touchscreen.tap(6, 150)
        elif not phone and not args.baseline and name == 'last-note':
            p.keyboard.down('Enter')
            try:
                wait('__gp.opts().length')
                p.wait_for_timeout(350)
                p.keyboard.down('Enter')
                assert ev('document.activeElement.dataset.a') == 'quiz'
            finally:
                p.keyboard.up('Enter')
        elif phone:
            hit('#box p')
        else:
            p.keyboard.press('Enter')
        wait('msg=>__gp.msg()!==msg', arg=msg)

    def menu():
        idle()
        hit('#bar [data-v=menu]')

    def controls():
        words = box.inner_text()
        for expected in ['true', 'false']:
            hit('#snd')
            assert p.locator('#snd').get_attribute('aria-pressed') == expected
        hit('#sgSuggest')
        wait('document.querySelector("#sgFeedback").open')
        hit('#sgCancel')
        wait('!document.querySelector("#sgFeedback").open')
        assert ev('document.activeElement.id') == 'sgSuggest'
        assert box.inner_text() == words

    def size(clicks):
        menu()
        for _ in range(clicks):
            choose('tsize')
        choose('close')

    def history(route):
        idle()
        assert ev('__gp.scene()') == 'p20'
        shot(route + '-20')
        state = '[__gp.scene(),__gp.xy(),__gp.S().score,__gp.S().notes,__gp.S().inv]'
        before = ev(state)
        print(width, route, 'scene, position, score, inventory', *before[:3], before[4])
        assert ('shell' in before[4]) == (route == 'beach')
        controls()
        command('history')
        assert ev('document.activeElement.dataset.a') == 'ok'
        assert p.locator('#box h2').inner_text() == 'History notes'
        items = p.locator('#box li').all_text_contents()
        assert items == before[3] and len(items) == 1 and 'Pictou Harbour on' in items[0]
        check(route + '-history')
        if not args.baseline:
            controls()
        choose('ok')
        idle()
        assert ev(state) == before
        menu()
        check(route + '-menu')
        choose('tsize')
        choose('tsize')
        check(route + '-largest')
        choose('close')
        command('notes')
        note = check(route + '-notes')
        assert args.baseline or note['scroll'] == 0
        w = 320 if route == 'shelter' else 375
        p.set_viewport_size(dict(width=w, height=390))
        scroll(route + '-notes-' + str(w))
        if phone:
            choose('ok')
        else:
            p.keyboard.press('Escape')
        p.set_viewport_size(home)
        idle()
        assert ev(state) == before
        size(1)
        assert ev('__gp.fs()') == 0

    def land(beach):
        route = 'beach' if beach else 'shelter'
        if beach:
            menu()
            choose('chap')
        else:
            command('teacher')
        check(route + '-chapters')
        choose('c_p17')
        line('drops her anchor')
        idle()
        shot(route + '-17')
        act('look trees', 66, 52)
        line('You do not know yet')
        act('look shore', 93, 72)
        line('This is Piktuk')
        if beach:
            act('use shore', 100, 76)
        else:
            act('talk Father', 48, 88)
        line('His account cannot tell us', route + '-note')
        wait('__gp.opts().length')
        assert ev('document.activeElement.dataset.a') == 'o0'
        check(route + '-choice')
        choose('o0')
        if beach:
            line('The beach is covered', '19-reading')
            idle()
            shot('19')
            painted_beach = ev('!!__aud.beach?.().active')
            act('use shells', 82, 127)
            line('in your pocket')
            act('look posts', *((171, 106) if painted_beach else (171, 144)))
            line('People live here now.')
            act('look trees', *((285, 45) if painted_beach else (248, 72)))
            line('Mother calls you back')
        else:
            wait('__gp.scene()==="p18"')
            idle()
            shot('18')
            walk()
            menu()
            check('18-menu')
            choose('motion')
            assert ev('__gp.motion()') == phone
            choose('tsize')
            choose('tsize')
            choose('close')
            assert ev('__gp.fs()') == 2
            act('use branches', 49, 133)
            line('You drag a spruce branch')
            line('There is no shelter', '18-building', 320)
            act('talk Father', 150, 146)
            line('Then the bad news', '18-news', 375)
            line('before winter', '18-father')
        line('will not give out', route + '-20-reading')
        if not beach:
            menu()
            choose('motion')
            assert ev('__gp.motion()') == (not phone)
            choose('tsize')
            choose('close')
        history(route)

    try:
        p.goto(HOST + ROOM, timeout=120000)
        p.evaluate('document.fonts.ready')
        shot('cover')
        hit('#bnew')
        line('Kirsty MacKay', 'opening')
        assert ev('__gp.motion()') == (not phone)
        land(False)
        land(True)
        # The earlier drawing and the fallback have their own targets.
        painted = ev('!!__aud.store?.().active')
        father = (160, 77) if painted else (176, 142)
        act('talk Father', *father)
        line('So they take the food')
        act('use list', *((109, 116) if painted else (122, 136)))
        line('Father lets you keep')
        act('talk writer', *((104, 92) if painted else (138, 146)))
        line('Someone in Halifax')
        act('use shelter', *((200, 84) if painted else (212, 111)))
        line('Truro captain', 'captain')
        wait('__gp.opts().length')
        assert ev('document.activeElement.dataset.a') == 'o0'
        check('winter-choice')
        choose('o1')
        command('history notes')
        assert len(p.locator('#box li').all_text_contents()) == 2
        check('two-notes')
        choose('ok')

        # Use the teacher's chapter list to take a real ending, so that
        # quiz feedback contains the notes read on this path.
        command('teacher')
        choose('c_p50')
        line('The stumps come out')
        act('talk husband', 110, 143)
        line('You hide the wool')
        line('You grow up')
        act('look harbour', 44, 76)
        line('Every winter')
        # On the previous phone layout the bench sits under the first
        # answer. A single tap can take it too. Use the command there.
        if phone and args.baseline:
            command('use bench')
        else:
            if phone:
                for w in (375, 320):
                    p.set_viewport_size(dict(width=w, height=390))
                    act('use bench', 240, 119)
                    wait('__gp.opts().length || __gp.carding()')
                    assert ev('__gp.opts()[1]') == 'Not yet'
                    check('bench-' + str(w))
                    choose('o1')
                p.set_viewport_size(home)
            act('use bench', 240, 119)
        choose('o0')
        for _ in range(8):
            wait('!!__gp.msg() || __gp.opts().length')
            if ev('__gp.opts().length'):
                break
            line(name="last-note" if "Gaelic families passed" in ev("__gp.msg()") else "")
        assert ev("document.activeElement.dataset.a") == "quiz"
        check('ending')
        choose('quiz')
        choose('go')
        check('quiz')
        choose('o0')
        check('answer')
        assert p.locator('#box .qzs').text_content() in ev('__gp.S().notes')
        choose('next')
        check('second-question')
        assert not errors, errors
        print(width, 'passed, no console or page errors, no outside requests')
    except Exception:
        print('At', ev('[__gp.scene(),__gp.msg(),__gp.opts()]') if ev('!!window.__gp') else '', errors)
        shot('failure')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    parser.add_argument('--baseline', action='store_true')
    args = parser.parse_args()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets / ROOM.strip('/') / 'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest(), flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--mute-audio',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            play(browser, args, source, width)
        browser.close()
