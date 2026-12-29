"""Follow the three routes from Kirsty's wool to the blankets.

Use --before for 1.8.21. Restore a player save at each former trouble
spot by changing only its position. Use --fallback to break the hold
painting. All play, choices and saving go through the controls.
"""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, OFFERS, ROOM


def check(browser, args, width, reduced):
    touch = width == 390
    prefix = f'{width}-' + ('reduce' if reduced else 'on')
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=touch, has_touch=touch, offline=True,
                              reduced_motion='reduce' if reduced else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(45000)
    ctx.set_default_navigation_timeout(150000)
    html = args.page.read_bytes()
    if args.fallback:
        html, count = re.subn(
            rb"(const belowDeck=\{.*?this\.roomArt\.src='data:image/webp;base64,)[^']+",
            rb"\g<1>MA==", html, count=1, flags=re.S)
        assert count == 1

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if path == ROOM:
                return route.fulfill(body=html, content_type='text/html; charset=utf-8')
            asset = (args.assets / path.lstrip('/')).resolve()
            if asset.parent in (args.assets / 'fonts', args.assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    cv = p.locator('#cv')

    def idle():
        wait('__gp.idle()')

    def shot(key):
        if args.evidence:
            p.screenshot(path=args.evidence / f'{prefix}-{key}.png')

    def hit(selector):
        target = p.locator(selector)
        if touch:
            b = target.bounding_box()
            if not b or b['y'] < 0 or b['y'] + b['height'] > HEIGHT[width]:
                target.scroll_into_view_if_needed()
                b = target.bounding_box()
            p.touchscreen.tap(b['x']+b['width']/2, b['y']+b['height']/2)
        else:
            target.press('Enter')

    def line(words, protect=False):
        wait('!!__gp.msg() || __gp.opts().length > 0')
        text = ev('__gp.msg()')
        assert words in text, (words, text)
        print(prefix, text[:52])
        p.wait_for_timeout(210)
        if touch:
            hit('#box p')
        elif protect:
            p.keyboard.down('Enter')
            p.keyboard.down('Enter')
            p.keyboard.up('Enter')
        else:
            p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=text)

    def act(command, xy, *lines, label=None):
        idle()
        if not touch and not label:
            p.locator('#cmdin').fill(command)
            p.keyboard.press('Enter')
        else:
            if command == 'use spindle on wool':
                hit('#bar [data-v=walk]')
                hit('#hot [data-id=spindle]')
            else:
                hit(f'#bar [data-v={command.split()[0]}]')
            b = cv.bounding_box()
            if b['y'] < 0 or b['y'] + b['height'] > HEIGHT[width]:
                cv.scroll_into_view_if_needed()
                b = cv.bounding_box()
            x, y = b['x'] + xy[0]*b['width']/320, b['y'] + xy[1]*b['height']/190
            (p.touchscreen.tap if touch else p.mouse.click)(x, y)
            if label:
                actual = p.locator('#sceneLabel').text_content()
                assert actual == label, (command, xy, label, actual)
        for words in lines:
            line(words)

    def menu(key):
        idle()
        hit('#bar [data-v=menu]')
        hit(f'#box [data-a={key}]')
        if key == 'motion':
            hit('#box [data-a=close]')
        else:
            line('Game saved' if key == 'save' else 'Game restored')
        idle()

    def state():
        idle()
        assert not errors and not ev('__told.left'), errors
        return ev("""() => {
            const {scene, f, score, inv, notes, got, words} = __gp.S()
            return [scene, f['q_'+scene.slice(1)], score, inv, notes, got, words]
        }""")

    def old_save(n):
        saved = state()
        x = 124 if n == 8 else 127
        menu('save')
        ev("""x => {
            const key='mt-kirsty-adv1-save'
            const save=JSON.parse(JSON.parse(localStorage.getItem(key)))
            save.hx=x
            save.hy=152
            localStorage.setItem(key,JSON.stringify(JSON.stringify(save)))
        }""", x)
        p.reload()
        hit('#bcont')
        menu('restore')
        assert state() == saved
        pos = ev('__gp.xy()')
        print(prefix, 'restored', n, pos, saved[:3])
        assert pos == [x, 152 if args.before else 147, 'hhold'], pos
        assert ev('__gp.motion()') == (not reduced)
        shot(f'{n}-restored')
        act('talk me', (x, 98), 'yourself', label='yourself')
        act('use me', (x, 102), 'Not now', label='yourself')
        act('look me', (x, 108), 'Kirsty', label='yourself')
        if args.before:
            act('look', wool, 'Kirsty', label='yourself')
        else:
            act('look', wool, 'bag of wool', label='a bag of wool')
        assert state() == saved

    def walk(n):
        idle()
        before = state()
        hit('#bar [data-v=walk]')
        ev('''() => {
            window.track = []
            function sample(){
                const {x,y} = __gp.hero()
                track.push([x,y])
                window.sampling = requestAnimationFrame(sample)
            }
            sample()
        }''')
        if touch:
            b = cv.bounding_box()
            dest = dict(x=b['x'] + 196*b['width']/320, y=b['y'] + 178*b['height']/190)
            cdp = ctx.new_cdp_session(p)
            cdp.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[dest]))
            try:
                wait('__gp.holding() && __gp.hero().x > 165')
            finally:
                cdp.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                cdp.detach()
        else:
            p.keyboard.down('ArrowRight')
            try:
                wait('__gp.hero().x >= 145')
            finally:
                p.keyboard.up('ArrowRight')
            p.keyboard.down('ArrowDown')
            try:
                wait('__gp.hero().y >= 160')
            finally:
                p.keyboard.up('ArrowDown')
        idle()
        largest = ev('''() => {
            cancelAnimationFrame(sampling)
            return Math.max(...track.slice(1).map(([x,y],i)=>Math.hypot(x-track[i][0],y-track[i][1])))
        }''')
        print(prefix, n, 'walk', ev('__gp.xy()'), largest)
        assert 0 < largest < 5 and state() == before
        assert not ev('__gp.holding() || __gp.opts().length')

    def motion():
        wait('document.querySelector("#sceneLabel").hidden')
        for on in [not reduced, reduced]:
            assert ev('__gp.motion()') == on
            a = cv.screenshot()
            p.wait_for_timeout(560)
            assert (a != cv.screenshot()) == on
            menu('motion')

    def choose(i, decline=False, first=False):
        cmd, x, y, label, _ = OFFERS[i]
        before = state()
        act(cmd, (x, y))
        if first:
            line('Between about 180 and 190', protect=True)
            p.wait_for_timeout(180)
        wait('__gp.opts().length || !!__gp.msg()')
        assert ev('__gp.opts()') == [label, 'Not yet'], ev('[__gp.opts(),__gp.msg()]')
        if i == 2:
            shot('8-choice')
        if touch:
            hit(f'#box [data-a=o{int(decline)}]')
        else:
            assert ev('document.activeElement.dataset.a') == 'o0'
            if decline:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')
        if decline:
            assert state()[:4] == before[:4]
            assert ev('__gp.S().notes.filter(n=>n.includes("180 and 190")).length') == 1
        else:
            wait('s=>__gp.scene()===s', arg=OFFERS[i][4])

    wool = (128, 139)
    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        idle()
        p.locator('#cmdin').fill('teacher')
        p.keyboard.press('Enter')
        hit('[data-a=c_p8]')
        line('hold is dark')
        assert state()[:3] == ['p8', 0, 2]
        assert ev('!!__aud.hold().active') != args.fallback
        shot('8-entry')
        act('talk Annie', (236, 152), 'Frasers')
        act('look piper', (96, 153), 'young man')
        assert state()[:3] == ['p8', 2, 4]
        if not args.fallback:
            old_save(8)
            if not args.before and not args.quick:
                motion()
            if args.before:
                walk(8)
        choose(2, True, True)
        decision = state()
        # Save the decision for replays. Visit the bunk last as its
        # old position check uses the same manual save slot.
        routes = [1] if args.before or args.quick else [2, 0, 1]
        if len(routes) > 1:
            menu('save')
        for index, i in enumerate(routes):
            if index:
                menu('restore')
                assert state() == decision
            choose(i, True)
            choose(i)
            if i == 1:
                line('tuck your oatcakes')
                assert state()[:3] == ['p10', 0, 5]
                assert ev('!!__aud.hold().active') != args.fallback
                if not args.fallback:
                    old_save(10)
                    if args.before:
                        return
                    walk(10)
                act('use wool', wool, 'smells of home')
                act('use bunk', (64, 112) if args.fallback else (71, 118), 'fuzzy', 'grey and furry')
                assert state()[:3] == ['p10', 1, 6]
                if not args.fallback:
                    assert ev('__gp.xy()') == [104, 156, 'hhold']
                    assert ev('__gp.hero().dir') == 'left'
                shot('10-find')
                if not args.fallback:
                    act('look', (94, 113), 'Kirsty', label='yourself')
                    act('look', wool, 'bag of wool', label='a bag of wool')
                act('talk Donald', (86, 161) if args.fallback else (53, 126), 'beard')
            elif i == 2:
                assert state()[:3] == ['p11', 0, 5] and ev('__gp.count("spindle")') == 1
                act('use spindle on wool', wool, 'tuft')
                assert state()[:3] == ['p11', 1, 6]
                shot('11-spin')
                act('talk girls', (212, 160) if args.fallback else (247, 120), 'Annie watches')
                act('talk spinner', (270, 149) if args.fallback else (294, 120), 'storm', 'wrong about that')
            else:
                line('eats your oatcake')
                assert state()[:3] == ['p9', 0, 5]
                shot('9-deck')
                act('talk piper', (176, 142), 'wipes the crumbs')
                act('talk Annie', (128, 143), 'That wasn', 'That evening')
                act('look men', (252, 142), 'For one evening', 'best-known')
            line('weeks go on')
            result = state()
            print(prefix, OFFERS[i][4], result[:3])
            assert result[:3] == ['p12', 0, 8 if i == 1 else 9]
            shot(f'12-via-{i}')
    except Exception:
        print(prefix, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        shot('failed')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    parser.add_argument('--motion', choices=['on', 'reduced'])
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--quick', action='store_true', help='Follow only the bunk route')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--before', action='store_true')
    source.add_argument('--fallback', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    if args.evidence:
        args.evidence.mkdir(exist_ok=True, parents=True)
    print('Adventure SHA-256', hashlib.sha256(args.page.read_bytes()).hexdigest(), flush=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                args=['--disable-gpu', '--disable-accelerated-2d-canvas',
                                      '--host-resolver-rules=MAP * ~NOTFOUND',
                                      '--disk-cache-size=1', '--media-cache-size=1'])
        for w in [args.width] if args.width else HEIGHT:
            for reduced in [args.motion == 'reduced'] if args.motion else [True, False]:
                check(br, args, w, reduced)
        br.close()
