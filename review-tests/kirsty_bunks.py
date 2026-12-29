"""At the ladder and the family bunk in Kirsty's Adventure.

Compare both approaches. Play through Home and down the hatch, or visit
Seanmhair and watch the hills from the rail. Try --drawing against the
1.8.15 game and --fallback to exercise missing WebP images below deck.
Supply --evidence DIR for screenshots. No game state is injected.
"""
import argparse
import hashlib
from io import BytesIO
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM, OFFERS


def check(browser, args, width, reduced):
    phone = width == 390
    painted = not (args.drawing or args.fallback)
    rail = reduced != phone
    prefix = f'{width}-' + ('reduce' if reduced else 'on')
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if reduced else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(45000)
    ctx.set_default_navigation_timeout(120000)

    html = args.page.read_bytes()
    if args.fallback:
        # Simulate a broken image, keeping game logic and every other asset intact.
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
            if asset.parent in (args.assets/'fonts', args.assets/'audio') and asset.is_file():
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
            screen = p.screenshot(path=args.evidence / f'{prefix}-{key}.png')
            box = cv.bounding_box()
            if box:
                x, y = round(box['x']), round(box['y'])
                area = x, y, x + round(box['width']), y + round(box['height'])
                Image.open(BytesIO(screen)).crop(area).save(args.evidence / f'{prefix}-{key}-cv.png')

    def hit(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def line(words, key=''):
        wait('!!__gp.msg()')
        text = ev('__gp.msg()')
        assert words in text, (words, text)
        p.wait_for_timeout(220)
        if key:
            shot(key)
        hit('#box p') if phone else p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=text)

    def point(x, y):
        b = cv.bounding_box()
        return b['x'] + x*b['width']/320, b['y'] + y*b['height']/190

    def act(verb, xy, *words, label=None, key=''):
        idle()
        if verb == 'item':
            hit('#bar [data-v=walk]')
            hit('#hot [data-id=spindle]') if phone else p.keyboard.press('1')
        else:
            hit(f'#bar [data-v={verb}]')
        (p.touchscreen.tap if phone else p.mouse.click)(*point(*xy))
        if label:
            actual = p.locator('#sceneLabel').text_content()
            assert actual == label, (verb, xy, label, actual)
        for i, text in enumerate(words):
            line(text, f'{key}-{i}' if key else '')

    def menu(key):
        idle()
        hit('#bar [data-v=menu]')
        hit(f'#box [data-a={key}]')
        if key == 'motion':
            hit('#box [data-a=close]') if phone else p.keyboard.press('Escape')
        else:
            line('Game saved' if key == 'save' else 'Game restored')
        idle()

    def answer(i=0):
        wait('__gp.opts().length>0')
        if phone:
            hit(f'#box [data-a=o{i}]')
        else:
            assert ev('document.activeElement.dataset.a') == 'o0'
            if i:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')

    def scene(n, step=0):
        wait('n=>__gp.scene()==="p"+n', arg=n)
        idle()
        if n in (8, 10) and painted:
            wait('__aud.hold().active')
            assert ev('[__aud.hold().page,cv.width,cv.height]') == [n, 1344, 798]
            assert ev('typeof cv.onclick === "function"')
            actors = ['mother8', 'donald8', 'annie8'] + (['piper8'] if n == 8 else [])
            assert sorted(p['id'] for p in ev('__aud.people()')) == sorted(actors)
            for target in actors + ['bunks', 'otherbunks', 'lantern', 'barrels', 'wool', 'hatch']:
                data = ev('id=>__aud.tapPoint(id)', target)
                assert data.get('share', 0), (target, data)
        elif n == 11 and painted:
            wait('__aud.hold().active')
            assert ev('[__aud.hold().page,cv.width,cv.height]') == [11, 1344, 798]
            assert ev('typeof cv.onclick === "function"')
            assert sorted(p['id'] for p in ev('__aud.people()')) == [
                'annie8', 'donald8', 'girls11', 'mother8', 'spinner11']
        elif n == 12 and painted:
            wait('__aud.hold().active')
            assert ev('[__aud.hold().page,cv.width,cv.height]') == [12, 1344, 798]
            assert ev('typeof cv.onclick === "function"')
            assert sorted(p['id'] for p in ev('__aud.people()')) == ['donald8', 'mother12']
        elif n in (8, 10, 11, 12):
            assert ev('[!!__aud.hold?.().active,cv.width,cv.height,cv.onclick]') == [
                False, 320, 190, None]
        elif n == 9:
            assert ev('__aud.deck().active && !__aud.hold?.().active')
        if n in (8, 9, 10, 11, 12):
            assert ev('n=>__gp.S().f["q_"+n]', n) == step
        assert not ev('__told.left') and not errors, errors
        print(prefix, n, step, ev('[__gp.xy(),__gp.S().score,__gp.S().inv]'), flush=True)
        shot(f'{n}-{step}')

    def frame():
        return Image.open(BytesIO(cv.screenshot())).convert('RGB')

    def motion(n):
        assert ev('__gp.motion()') != reduced
        a = frame()
        if not reduced:
            changed = []
            lamp = []
            for _ in range(3):
                p.wait_for_timeout(390)
                b = frame()
                d = ImageChops.difference(a, b)
                changed.append(sum(d.convert('L').histogram()[1:]))
                region = (104, 30, 129, 59) if painted else (151, 20, 171, 46)
                patch = d.crop(tuple(round(v*d.width/320) for v in region)).convert('L')
                lamp.append(sum(patch.histogram()[8:]))
            print(prefix, n, 'changed pixels', changed, 'lamp', lamp, flush=True)
            assert max(changed) > 0
            if painted:
                assert max(lamp) > 8
            menu('motion')
            assert not ev('__gp.motion()')
            shot(f'{n}-off')
        a = frame()
        p.wait_for_timeout(480)
        assert not ImageChops.difference(a, frame()).getbbox()
        if not reduced:
            menu('motion')
            assert ev('__gp.motion()')

    def board():
        hit('#bnew')
        line('Kirsty MacKay')
        act('look', (211,79), 'old ship')
        act('talk', (150,140), 'rent')
        act('look', (39,108), 'grandmother')
        act('use', (39,108) if rail else (237,116), 'Hector sailed', 'Why did they go?')
        answer()
        if rail:
            line('middle of the floor')
            scene(2)
            act('use', (42,126), 'fresh peat')
            act('talk', (182,121), 'puts her spindle', 'Idle hands', 'closes your fingers')
            act('talk', (182,121), 'Tapadh leat')
            act('talk', (182,121))
            answer()
            line('remember where')
            scene(5)
            act('talk', (182,121), 'holds your hand')
        else:
            line('The sea chest is not big')
            scene(3)
            act('use', (101,154), 'fold the blanket')
            act('use', (141,163), 'iron pot goes')
            act('use', (184,124), 'take the stone out', 'four times.')
            act('use', (22,58))
        line('Nearly everyone')
        scene(4)
        act('talk', (150,138), 'holds your hand')
        act('use', (225,106), 'Afterward')
        act('look', (44,68), 'You look back')
        idle()
        shot('deck')
        act('use', (97,119) if rail else (60,158), 'communion')
        answer()
        if rail:
            line('sails fill')
            scene(7)
            act('look', (200,135), 'singing')
            act('look', (45,69), 'Beannachd')

    def cross(n):
        idle()
        hit('#bar [data-v=walk]')
        hit('#spdb')
        if phone:
            x, y = point(293, 179)
            assert ev('([x,y])=>document.elementFromPoint(x,y)===cv', [x,y])
            cdp = ctx.new_cdp_session(p)
            cdp.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[dict(x=x,y=y)]))
            try:
                wait('__gp.holding() && __gp.hero().x>281')
            finally:
                cdp.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                cdp.detach()
        else:
            p.keyboard.down('ArrowDown')
            try:
                wait('__gp.hero().y>181')
            finally:
                p.keyboard.up('ArrowDown')
            p.keyboard.down('ArrowRight')
            try:
                wait('__gp.hero().x>281')
            finally:
                p.keyboard.up('ArrowRight')
        idle()
        assert not ev('__gp.holding() || __gp.dlg() || __gp.msg()')
        hit('#spdb')
        shot(f'{n}-walk')

    def explore(n):
        mother = (30, 121) if painted else (28, 141)
        donald = ((59, 140) if n == 8 else (53, 126)) if painted else (
            (58, 161) if n == 8 else (86, 161))
        act('look', mother, 'Mother.', label='Mother')
        act('look', donald, 'Donald.', label='Donald')
        act('look', (236,152), 'Annie', label='Annie')
        act('talk', mother, 'folding the blanket', label='Mother', key=f'{n}-mother')
        if n == 8:
            act('talk', donald, 'loaf', label='Donald', key='8-donald')
        for xy, name, words in [
                ((116,48) if painted else (161,36), 'the lantern', 'lantern'),
                ((160,74), 'the hatch', 'ladder'),
                ((285,104), 'the other bunks', 'Nearly'),
                ((209,125) if painted else (200,130), 'the water barrels', 'water barrels'),
                ((128,139), 'a bag of wool', 'bag of wool')]:
            act('look', xy, words, label=name, key=f'{n}-{name.split()[-1]}')
        act('use', (160,74), 'Not now.', label='the hatch')

    def state():
        return ev("""() => {
            const {scene, f, score, inv, notes} = __gp.S()
            return [scene, f['q_'+scene.slice(1)], score, inv, notes]
        }""")

    def choose(i, decline=False):
        verb, x, y, label, _ = OFFERS[i]
        act(verb.split()[0], (x,y))
        wait('__gp.opts().length>0')
        assert ev('__gp.opts()') == [label, 'Not yet']
        shot(f'offer-{i}')
        answer(int(decline))

    def keep():
        choose(1)
        line('tuck your oatcakes', '10-open')
        scene(10)
        if painted:
            cross(10)
        explore(10)
        bunk = (71,118) if painted else (64,112)
        act('use', bunk, 'fuzzy', 'grey and furry', label='your bunk', key='10-find')
        scene(10, 1)
        motion(10)
        if painted:
            act('look', (94, 113), 'Kirsty', label='yourself')
            act('look', (128, 139), 'bag of wool', label='a bag of wool')
        menu('save')
        saved = state()
        act('look', bunk, 'real passenger', label='your bunk', key='10-mould')
        menu('restore')
        assert state() == saved
        scene(10, 1)
        act('talk', (53,126) if painted else (86,161), 'beard', label='Donald', key='10-joke')

    def spin():
        choose(2)
        scene(11)
        assert ev('__gp.count("spindle")') == 1
        act('item', (128,139), 'tuft')
        scene(11, 1)
        act('talk', (247,120) if painted else (212,160), 'Annie watches')
        scene(11, 2)
        act('talk', (294,120) if painted else (270,149), 'storm', 'wrong about that')

    def dance():
        choose(0)
        line('eats your oatcake')
        scene(9)
        act('talk', (176,142), 'wipes the crumbs')
        scene(9, 1)
        act('talk', (128,143), 'That wasn', 'That evening')
        scene(9, 2)
        act('look', (252,142), 'For one evening', 'best-known')

    try:
        p.goto(HOST + ROOM)
        board()
        line('hold is dark', '8-open')
        scene(8)
        motion(8)
        cross(8)
        explore(8)
        act('talk', (236,152), 'Frasers', label='Annie', key='8-annie')
        act('look', (96,153), 'young man', label='The piper', key='8-piper')
        act('talk', (96,153), 'Between about 180 and 190', label='The piper', key='8-note')
        answer(1)
        scene(8, 2)
        assert ev('__gp.count("spindle")') == int(rail)
        menu('save')
        saved = state()
        for play in (dance, spin, keep):
            if play != dance:
                menu('restore')
                assert state() == saved
                scene(8, 2)
            play()
            line('weeks go on')
            scene(12)
        assert not errors, errors
        print(prefix, 'passed', flush=True)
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
    parser.add_argument('--motion', choices=['on','reduced'])
    parser.add_argument('--evidence', type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--drawing', action='store_true')
    source.add_argument('--fallback', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    if args.evidence:
        args.evidence.mkdir(exist_ok=True, parents=True)
    print('Adventure SHA-256', hashlib.sha256(args.page.read_bytes()).hexdigest(), flush=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                args=['--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                      '--disk-cache-size=1', '--media-cache-size=1'])
        for w in [args.width] if args.width else HEIGHT:
            for reduced in [args.motion=='reduced'] if args.motion else [True, False]:
                check(br, args, w, reduced)
        br.close()
