"""Play the shore in offline Chromium. Use --previous OLD to save in a previous
release and --page FILE to load those saves in a candidate. All progress comes
from game controls. For the painted visit use --painting or --missing sand
or --missing child. Check the printed paragraphs as well as the saved state.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}


def check(browser, assets, source, previous, width, args):
    phone = width == 390
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(60000)
    ctx.set_default_navigation_timeout(120000)
    active = source
    errors = []
    story, _ = json.JSONDecoder().raw_decode(source.decode().split('const ORIG=', 1)[1])
    words = story['19']['p']

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            path = urlsplit(req.url).path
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

    def hit(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def idle():
        wait('__gp.idle() || !!__gp.msg() || __gp.opts().length')
        assert ev('__gp.idle()'), ev('[__gp.msg(),__gp.opts()]')
        assert not errors and not ev('__told.left'), errors

    def command(text):
        idle()
        p.fill('#cmdin', text)
        p.keyboard.press('Enter')

    def line(expected):
        wait('!!__gp.msg() || __gp.opts().length || __gp.idle()')
        actual = ev('__gp.msg()')
        assert actual and expected in actual, (expected, actual, ev('__gp.opts()'))
        if expected in words:
            assert p.locator('#box p').text_content() == expected
        p.wait_for_timeout(220)
        hit('#box p') if phone else p.keyboard.press('Enter')
        wait('s => __gp.msg() !== s', arg=actual)

    def state():
        idle()
        return ev("""() => {
            const {scene,room,f,score,inv,notes,got,words} = __gp.S()
            return {scene,room,step:f.q_19,limit:f.qt_19,score,inv,notes,got,words,
                    hero:__gp.hero(),unread:__told.untold(19)}
        }""")

    def store(name):
        line(story['20']['p'][0])
        end = state()
        assert end['scene'] == 'p20' and end['room'] == 'pstore', end
        # Opaque pixels can still contain a beach. Compare the actual colours
        # behind the sacks and barrels across approaches, after the transition.
        # The writer's blink at (140,123) and Father's idle poses reach into
        # this strip. Pause them through the menu for the comparison only.
        moving = ev('__gp.motion()')
        if moving:
            hit('#bar [data-v=menu]')
            hit('#box [data-a=motion]')
            assert not ev('__gp.motion()')
        ev('() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done())))')
        strip = p.locator('#cv').evaluate("""c => {
            const k = c.width/320, y = Math.floor(84*k)
            const a = c.getContext('2d').getImageData(0,y,Math.ceil(190*k),Math.ceil(124*k)-y).data
            let pixels = ''
            for (let i=0; i<a.length; i+=16384)
                pixels += String.fromCharCode(...a.subarray(i, i+16384))
            return btoa(pixels)
        }""")
        if moving:
            hit('#box [data-a=motion]')
            hit('#box [data-a=close]')
            assert ev('__gp.motion()')
        print(width, name, end['score'], end['inv'], sha256(strip.encode()).hexdigest()[:12])
        return end, strip

    def land(beach):
        command('teacher')
        hit('#box [data-a=c_p17]')
        line('drops her anchor')
        command('look trees')
        line('You do not know yet')
        command('look shore')
        line('This is Piktuk')
        command('use shore' if beach else 'talk father')
        line('His account cannot tell us')
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [story['17']['c'][int(beach)], 'Not yet']
        hit('#box [data-a=o0]')
        if beach:
            line(words[0])
        else:
            command('use branches')
            line('You drag a spruce branch')
            line(story['18']['p'][0])
            command('talk father')
            line(story['18']['p'][1])
            line(story['18']['p'][2])

    def step(k):
        command(('take shell', 'look posts', 'look trees')[k])
        line(('in your pocket', words[1], words[2])[k])

    def picture():
        idle()
        cv = p.locator('#cv')
        painted = not args.missing
        if painted:
            wait('__aud.beach().active')
            assert cv.evaluate('c => c.width') >= 960
        else:
            assert not ev('__aud.beach().active') and cv.evaluate('c => c.width') == 320
            assert ev('__gp.xy().slice(0, 2)') == [60, 166]

        def shot(key):
            if args.capture:
                p.screenshot(path=args.capture / f'{width}-{key}.jpg', quality=94)

        def tap(verb, x, y, label, phrase):
            idle()
            hit(f'#bar [data-v={verb}]')
            r = cv.bounding_box()
            point = (r['x'] + x*r['width']/320, r['y'] + y*r['height']/190)
            if phone:
                p.touchscreen.tap(*point)
            else:
                p.mouse.move(*point)
                assert p.is_visible('#sceneLabel')
                p.mouse.click(*point)
            assert p.text_content('#sceneLabel') == label, (x, y, p.text_content('#sceneLabel'))
            if phrase:
                line(phrase)

        def coverage():
            # Under Use, shells at her feet still take the hand. Check
            # ordinary identification with Look before and after the lift.
            hit('#bar [data-v=look]')
            ids = ['shells', 'posts', 'rings', 'trees', 'harbour', 'back', 'me']
            shares = ev('ids => ids.map(id => __aud.tapPoint(id).share)', ids)
            assert shares == [100] * len(ids), dict(zip(ids, shares))

        def motion():
            hit('#bar [data-v=menu]')
            hit('#box [data-a=motion]')
            hit('#box [data-a=close]')
            idle()

        shot(args.missing or 'shore')
        if painted:
            coverage()
            # Compare the ship reflection, moving edge, timber and entire frame.
            changes = """async () => {
                const c = cv.getContext('2d'), k = cv.width/320
                const areas = [[25,84,58,20],[4,119,20,8],[169,86,3,14],[0,0,320,190]]
                const read = a => c.getImageData(...a.map(n => n*k)).data
                const before = areas.map(read)
                await new Promise(r => setTimeout(r, 1050))
                return areas.map((a,i) => {
                    const now = read(a)
                    let n = 0
                    for (let j = 0; j < now.length; j += 4) {
                        if (now[j] !== before[i][j]) n++
                    }
                    return n
                })
            }"""
            assert ev('__gp.motion()') == (not phone)
            if not phone:
                motion()
            assert not any(ev(changes))
            motion()
            delta = ev(changes)
            print(width, 'reflection, wash, post, frame', delta)
            assert delta[0] and delta[1] and not delta[2]
            if phone:
                motion()
            for x, y in [(171, 106), (210, 69), (244, 96)]:
                tap('look', x, y, 'the posts', 'Posts stuck')
            for x in (202, 274):
                tap('look', x, 132, 'the black rings', 'Black rings of old fires.')
            tap('look', 285, 45, 'the trees', 'People live here now')
            tap('look', 62, 60, 'the harbour', 'The harbour.')
            tap('use', 9, 167, 'the way back', 'Not yet.')
            tap('look', 132, 124, 'yourself', 'Kirsty')
            tap('look', 94, 149, 'the clam shells', 'Archaeologists')
        else:
            tap('look', 171, 150, 'the posts', 'Posts stuck')
        tap('look', 82, 127, 'the clam shells', 'Archaeologists')
        tap('use', 82, 127, 'the clam shells', None)
        wait('!!__gp.msg()')
        if painted:
            assert ev('__aud.beach().phase') == 'lift'
            b = cv.bounding_box()
            assert p.locator('#box').bounding_box()['y'] > b['y'] + b['height']*151/190
            shot('lift')
        line('in your pocket')
        idle()
        if painted:
            coverage()
            assert ev('__gp.xy().slice(0, 2)') == [72, 151]
            shot('raised')
            # The player can still walk with motion off. Use both edges and
            # the lowest row. Come back to the upright from the other side.
            hit('#bar [data-v=walk]')
            hit('#spdb')
            for key, stop in [('ArrowDown', 'y >= 184'), ('ArrowLeft', 'x < 37'),
                              ('ArrowRight', 'x > 293'), ('ArrowUp', 'y < 149')]:
                p.keyboard.down(key)
                try:
                    wait('() => {const {x,y}=__gp.hero(); return ' + stop + '}')
                finally:
                    p.keyboard.up(key)
                idle()
                shot(key)
            hit('#spdb')
            saved = state()
            command('save')
            line('Game saved.')
            command('restore')
            line('Game restored.')
            assert state() == saved
        command('take shell')
        line('There are thousands')
        bag()
        tap('look', 171, 106 if painted else 144, 'the posts', words[1])
        tap('look', 285 if painted else 248, 45 if painted else 72, 'the trees', words[2])
        normal, _ = store('shore')
        assert normal['score'] == 11 and normal['inv'] == ['shell'] and not normal['unread']
        assert not ev('__aud.beach().active') and cv.evaluate('c => c.width') == 320

    def walk():
        idle()
        hit('#bar [data-v=walk]')
        # Chrome can redirect a press near the lower edge to the inventory.
        b = p.locator('#cv').bounding_box()
        client = ctx.new_cdp_session(p) if phone else None
        try:
            for x, direction in [(295, 1), (33, -1)]:
                start = ev('__gp.xy()[0]')
                px, py = b['x'] + x*b['width']/320, b['y'] + 184*b['height']/190
                if phone:
                    client.send('Input.dispatchTouchEvent',
                                dict(type='touchStart', touchPoints=[dict(x=px, y=py)]))
                else:
                    p.mouse.move(px, py)
                    p.mouse.down()
                try:
                    assert ev('__gp.holding()'), (width, x, start)
                    wait('([x,d]) => (__gp.xy()[0]-x)*d > 8', arg=[start, direction])
                finally:
                    if phone:
                        client.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                    else:
                        p.mouse.up()
                idle()
                assert not ev('__gp.holding()')
                print(width, 'walk from', start, 'to', ev('__gp.xy()[0]'))
        finally:
            if client:
                client.detach()

    def bag():
        idle()
        hit('#bar [data-v=inv]')
        hit('#box [data-id=shell]')
        assert ev('__gp.S().item === "shell" && __gp.S().verb === "item"')
        hit('#bar [data-v=look]')
        hit('#hot [data-id=shell]')
        line('From a beach')
        hit('#bar [data-v=walk]')

    def finish(start, label):
        for k in range(start, 3):
            step(k)
        end, strip = store(label)
        assert end['score'] == 11 and end['inv'] == ['shell'] and not end['unread'], end
        assert strip == ground, label
        return end

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        land(True)
        if args.painting or args.missing:
            picture()
            return
        walk()
        step(0)
        bag()
        step(1)
        step(2)
        normal, ground = store('normal')
        assert normal['score'] == 11 and normal['inv'] == ['shell'] and not normal['unread']
        command('teacher')
        hit('#box [data-a=c_p20]')
        assert store('teacher')[1] == ground
        land(False)
        assert store('shelter')[1] == ground
        p.goto(HOST + ROOM + '?scene=p20')
        assert store('direct')[1] == ground

        for k in range(3):
            if previous or k == 0:
                active = previous or source
                p.goto(HOST + ROOM)
                hit('#bnew')
                line('Kirsty MacKay')
                land(True)
                for i in range(k):
                    step(i)
            else:
                command('restore')
                line('Game restored.')
                step(k - 1)
            saved = state()
            assert (saved['scene'], saved['step'], saved['limit']) == ('p19', k, int(k == 2))
            assert saved['score'] == (5, 8, 9)[k] and saved['inv'] == (['shell'] if k else [])
            assert saved['unread'] == ([2] if k == 2 else [1, 2]), saved
            command('save')
            line('Game saved.')
            wait("""k => {
                const read = id => JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-' + id)))
                const a = read('auto'), b = read('save')
                return a.S.scene === 'p19' && a.S.f.q_19 === k && a.S.score === b.S.score &&
                    a.hx === b.hx && a.hy === b.hy && a.hd === b.hd
            }""", arg=k)
            active = source
            p.reload()
            hit('#bcont')
            resumed = state()
            assert saved == resumed, (saved, resumed)
            end = finish(k, f'continue {k}')
            command('restore')
            line('Game restored.')
            restored = state()
            assert saved == restored, (saved, restored)
            assert finish(k, f'restore {k}') == end
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--painting', action='store_true', help='Check the interactive painting only')
    group.add_argument('--missing', choices=['sand', 'child'], help='Check the earlier drawing only')
    parser.add_argument('--capture', type=Path)
    args = parser.parse_args()
    if args.capture:
        args.capture.mkdir(parents=True, exist_ok=True)
    source = (args.page or args.assets / ROOM.strip('/') / 'index.html').read_bytes()
    previous = args.previous.read_bytes() if args.previous else None
    print('Adventure SHA-256', sha256(source).hexdigest())
    if args.missing:
        page, plate = source.split(b'const beach19=', 1)
        pattern = rb"this\." + args.missing.encode() + rb"\.src='data:image/webp;base64,[^']*';"
        plate, count = re.subn(pattern, b'', plate, count=1)
        assert count
        source = page + b'const beach19=' + plate
        print('Missing', args.missing)
    if previous:
        print('Saving on SHA-256', sha256(previous).hexdigest())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--mute-audio',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            check(browser, args.assets.resolve(), source, previous, width, args)
        browser.close()
