"""Run with Python, Playwright and Chromium. All requests stay offline.

With --previous OLD_HTML, save in the earlier game, then reload the new one.
Use --evidence DIR for screenshots. No changes to game code or stored data
outside the temporary browser context.
"""
import argparse
import hashlib
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}


ORIGINAL = dict(blanket=(200, 154), pot=(122, 154), stone=(178, 137), mother=(212, 138), door=(296, 112))
PAINTED = dict(blanket=(101, 154), pot=(141, 163), stone=(184, 124), mother=(254, 117), door=(22, 58))


def check(browser, args, width, reduced=False):
    phone = width == 390
    name = str(width) + ('-reduced' if reduced else '-normal')
    previous = getattr(args, 'previous', None)
    if previous:
        name += '-legacy'
    fallback = getattr(args, 'fallback', False)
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
                if fallback:
                    body, count = re.subn("this.small.src='data:image/webp;base64,[^']+'",
                                          "this.small.src='data:image/webp;base64,MA=='", source.read_text())
                    assert count == 1
                    return route.fulfill(body=body, content_type='text/html; charset=utf-8')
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
        b = target.bounding_box()
        if b and 0 < b['y'] + b['height']/2 < HEIGHT[width]:
            tap = p.touchscreen.tap if phone else p.mouse.click
            tap(b['x'] + b['width']/2, b['y'] + b['height']/2)
        else:
            target.tap() if phone else target.click()

    def point(verb, x, y):
        hit(f'#bar [data-v={verb}]')
        b = p.locator('#cv').bounding_box()
        tap = p.touchscreen.tap if phone else p.mouse.click
        tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)

    def pos(item):
        return (PAINTED if source == args.page and not fallback else ORIGINAL)[item]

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
            with NamedTemporaryFile(dir=args.evidence, delete=False) as out:
                out.write(p.screenshot(type='jpeg', quality=76))
            Path(out.name).replace(args.evidence / f'{name}-{tag}.jpg')

    def state(step, tag):
        wait('__gp.idle()')
        wait('!document.querySelector("#sceneLabel:not([hidden])")')
        flags = ev('[__gp.S().score,__gp.S().f.q_3,!!__gp.S().f.k3blank,!!__gp.S().f.k3pot]')
        assert flags == [5+step, step, step >= 1, step >= 2], flags
        spots = ev('__told.spots()')
        assert ('the blanket' in spots) == (step == 0)
        assert ('the iron pot' in spots) == (step < 2)
        assert 'Donald’s stone' in spots
        if source == args.page:
            wait('__aud.home().active && cv.width === 1627 && cv.height === 967')
            # Strips on the floor and inside the chest. Avoid the player and the stone.
            pixels = ev("""() => {
                const ctx = cv.getContext('2d')
                function mean(x,y,w,h) {
                    const d = ctx.getImageData(x*cv.width/320,y*cv.height/190,w,h).data
                    let sum = 0
                    for (let i=0; i<d.length; i+=4) sum += d[i]+d[i+1]+d[i+2]
                    return Math.round(sum*4/(d.length*3))
                }
                return [mean(85,153,24,36), mean(148,167,13,12),
                        mean(170,120,26,28), mean(151,119,32,13)]
            }""")
            assert (pixels[0] > 81) == (step >= 1), pixels
            assert (pixels[1] > 45) == (step >= 2), pixels
            assert (pixels[2] > 60) == (step >= 1), pixels
            assert (pixels[3] > 70) == (step == 1), pixels
            if not step:
                assert ev('__gp.xy()') == [34, 180, 'home73']
        else:
            assert ev('[cv.width,cv.height]') == [320, 190]
            pixels = None
        print(name, tag, flags, pixels, ev('__told.untold(3)'))
        shot(tag)
        if step and source == args.page:
            assert ev('__told.untold(3)') == ([1] if step < 3 else [])
        return pixels

    def finish(capture=False):
        act('use', *pos('pot'), 'iron pot goes')
        if capture:
            state(2, 'both')
        act('use', *pos('stone'), 'take the stone out', 'This happens four times.')
        act('talk', *pos('mother'), 'sits back')

    def resume():
        wait("""() => {
            const s = JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'))).S
            return s.scene === 'p3' && s.f.q_3 === 3
        }""")
        p.reload()
        hit('#bcont')
        state(3, 'continue')
        act('talk', *pos('mother'), 'sits back')

    def motion(enabled):
        # Compare actual pixels, including the whole room when motion is off.
        stats = ev("""async enabled => {
            const ctx = cv.getContext('2d')
            const pixels = () => ctx.getImageData(0,0,cv.width,cv.height).data
            const first = pixels()
            await new Promise(r => setTimeout(r, 480))
            const second = pixels()
            function changes(x,y,w,h){
                let count=0
                for(let j=Math.floor(y*cv.height/190); j<(y+h)*cv.height/190; ++j)
                    for(let i=Math.floor(x*cv.width/320); i<(x+w)*cv.width/320; ++i){
                        const k=4*(j*cv.width+i)
                        if(first[k]!==second[k] || first[k+1]!==second[k+1] ||
                           first[k+2]!==second[k+2]) count++
                    }
                return count
            }
            return enabled ? [changes(89,94,17,22),changes(113,35,16,19),changes(71,35,31,54)]
                           : [changes(0,0,320,190)]
        }""", enabled)
        print(name, 'changed pixels', stats)
        assert (min(stats) > 10 if enabled else stats == [0]), stats

    def command(text):
        field = p.locator('#cmdin')
        field.fill(text)
        field.press('Enter')

    def teacher():
        command('TEACHER')
        hit('#box [data-a=c_p3]')
        line('The sea chest is not big')
        wait('__gp.idle() && __aud.home().active')
        assert ev('[__gp.S().f.q_3,__told.untold(3),__aud.step().touch]') == [0, [1], 'blanket']
        assert {'the blanket', 'the iron pot', 'Donald’s stone'} <= set(ev('__told.spots()'))
        assert 'tin' not in ev('__gp.S().inv')
        hit('#bar [data-v=inv]')
        assert 'Your bag' in p.locator('#box').inner_text()
        hit('#box [data-a=x]')
        print(name, 'teacher and Bag passed')

    def details():
        p.goto(HOST + ROOM + '?scene=p3')
        line('The sea chest is not big')
        wait('__gp.idle()')
        if fallback:
            assert ev('[cv.width,cv.height,__aud.home().active]') == [320, 190, False]
            shot('fallback')
            act('use', *ORIGINAL['blanket'], 'fold the blanket')
            finish()
            point('use', *ORIGINAL['door'])
        else:
            wait('__aud.home().active && cv.width === 1627 && cv.height === 967')
            size = p.locator('#cv').bounding_box()
            assert abs(size['width']/size['height'] - 320/190) < .01
            assert ev('__gp.motion()') == (not reduced)
            motion(not reduced)
            # The third column is an original Look response, not a tooltip.
            targets = [
                ('the sea chest', (158, 100), 'everything your family owns', 'chest'),
                ('Donald’s stone', PAINTED['stone'], 'stone Donald likes', 'stone'),
                ('the blanket', PAINTED['blanket'], 'going with you', 'blanket'),
                ('the iron pot', PAINTED['pot'], 'The iron pot.', 'pot'),
                ('Father’s bonnet', (58, 55), 'knitted wool cap', 'bonnet'),
                ('the brogues by the door', (59, 112), 'bròg (BRAWG)', 'brogues'),
                ('the fire', (96, 111), 'peat fire', 'fire'),
                ('the lamp', (122, 45), 'small lamp', 'lamp'),
                ('the box bed', (179, 62), 'box bed', 'bed'),
                ('the door', PAINTED['door'], 'church at Clachan', 'door'),
                ('Mother', PAINTED['mother'], 'Mother is packing.', 'mother'),
                ('Donald', (215, 110), 'little brother Donald', 'Donald'),
                ('yourself', (34, 135), 'You are twelve.', 'myself')]
            assert ev('__told.spots()') == [t[0] for t in targets]
            assert ev('Object.keys(__aud.home().targets).every(id=>__aud.tapPoint(id).share>0)')
            if phone:
                hit('#bar [data-v=look]')
            for label, (x,y), text, noun in targets:
                px, py = size['x'] + x*size['width']/320, size['y'] + y*size['height']/190
                if phone:
                    p.touchscreen.tap(px,py)
                else:
                    p.mouse.move(px,py)
                    assert p.locator('#sceneLabel').inner_text() == label
                    command('look at ' + noun)
                line(text)
                wait('__gp.idle()')
            act('talk', *PAINTED['mother'], 'you can choose')
            point('talk', 215, 110)
            wait('__aud.home().pose.donald === 1')
            shot('donald')
            line('It fits')
            wait('__gp.idle()')
            act('use', *PAINTED['pot'], 'Try the eye')
            act('use', *PAINTED['stone'], 'Try the eye')
            assert ev('[__aud.step().touch,__gp.S().score]') == ['blanket', 1]
            for hint in ('something soft', 'The blanket.', 'Pick the hand'):
                hit('#hintb')
                line(hint)
            hit('#spdb')
            hit('#bar [data-v=walk]')
            if phone:
                session = ctx.new_cdp_session(p)
                session.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[
                    dict(x=size['x']+size['width']*.91, y=size['y']+size['height']*181/190)]))
            else:
                p.keyboard.down('ArrowRight')
            wait('__gp.xy()[0] > 240')
            if phone:
                session.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
            else:
                p.keyboard.up('ArrowRight')
            wait('__gp.idle()')
            print(name, 'walked across room', ev('__gp.xy()'))
            shot('walk')
            for item, hint, words in [('blanket', None, 'fold the blanket'),
                                      ('pot', 'Something heavy', 'iron pot goes'),
                                      ('stone', 'not packed by Mother', 'take the stone out')]:
                if hint:
                    hit('#hintb')
                    line(hint)
                if phone:
                    point('use', *PAINTED[item])
                else:
                    command('use ' + item)
                if not reduced:
                    wait('id => __aud.home().action === id && __aud.home().progress > 0', arg=item)
                if item == 'stone':
                    wait('!!__gp.msg() && __aud.home().pose.donald === 1')
                    shot('offer')
                    # Count changes on the painted frames, starting before dismissal.
                    ev("""() => {
                        window.poses=[]
                        function frame(){
                            if(__gp.msg()?.includes('four times.')){
                                const pose=__aud.home().pose
                                const pair=pose.kmother*10+pose.donald
                                if(poses.at(-1)!==pair) poses.push(pair)
                            }
                            if(__gp.msg()) requestAnimationFrame(frame)
                        }
                        requestAnimationFrame(frame)
                    }""")
                line(words)
            wait('__gp.msg()?.includes("four times.")')
            if reduced:
                wait('__aud.home().pose.donald===2')
                motion(False)
            else:
                p.wait_for_timeout(5700)
            poses = ev('poses')
            print(name, 'Mother and Donald', poses)
            if not reduced:
                assert poses.count(10) == 4 and poses.count(22) == 4, poses
            assert poses[-1] == 22
            shot('return')
            line('four times.')
            wait('__gp.idle()')
            assert ev('[__gp.S().score,__told.untold(3),__aud.home().pose.kmother]') == [4, [], 2]
            act('look', *PAINTED['stone'], 'stone Donald likes')
            act('talk', *PAINTED['mother'], 'sits back')
            act('talk', 215, 110, 'It fits')
            point('use', *PAINTED['door'])
        wait('!!__gp.dlg()')
        assert ev('__gp.story().last.next') == 'p4'
        assert not errors, errors
        print(name, 'direct scene passed', 'fallback' if fallback else 'painting')

    try:
        if getattr(args, 'details', False) or fallback:
            return details()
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
        state(0, 'entry')
        assert ev('__gp.motion()') == (not reduced)
        for enabled in [reduced, not reduced]:
            menu('motion')
            assert ev('__gp.motion()') == enabled
            now = ev('__gp.amb()')
            p.wait_for_timeout(450)
            assert (ev('__gp.amb()') > now) == enabled
            hit('#box [data-a=close]')
            if not previous:
                wait('__gp.idle()')
                motion(enabled)
        act('use', *pos('door'), 'Not yet.')
        act('use', *pos('blanket'), 'fold the blanket')
        state(1, 'blanket')
        menu('save')
        line('Game saved.')
        wait('__gp.idle()')
        finish(True)
        state(3, 'complete')
        act('look', *pos('stone'), 'stone')
        if previous:
            source = args.page
            resume()
        menu('restore')
        line('Game restored.')
        state(1, 'restore')
        act('talk', *pos('mother'), 'you can choose')
        finish()
        resume()
        assert ev('__gp.motion()') == (not reduced)
        point('use', *pos('door'))
        line('Nearly everyone')
        wait('__gp.idle()')
        assert ev('[__gp.scene(),__gp.S().score,__gp.S().inv,__told.left]') == ['p4', 9, [], []]
        assert ev('[cv.width,cv.height,__aud.home().active]') == [320, 190, False]
        shot('clachan')
        if reduced and not previous:
            teacher()
            act('use', *PAINTED['blanket'], 'fold the blanket')
            finish()
            teacher()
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
    routes = parser.add_mutually_exclusive_group()
    routes.add_argument('--previous', type=Path)
    routes.add_argument('--details', action='store_true', help='Test the direct p3 link and every target')
    routes.add_argument('--fallback', action='store_true', help='Break a WebP in memory on the direct p3 link')
    parser.add_argument('--motion', choices=['normal','reduced'])
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    if args.evidence:
        args.evidence.mkdir(parents=True, exist_ok=True)
    print('Adventure SHA-256', hashlib.sha256(args.page.read_bytes()).hexdigest())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-dev-shm-usage', '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in ([args.width] if args.width else HEIGHT):
            for reduced in ([args.motion == 'reduced'] if args.motion else (False, True)):
                check(browser, args, width, reduced)
        browser.close()
