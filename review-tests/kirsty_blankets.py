"""Follow three routes to the blankets and try both replies.
Use --drawing for 1.8.17 and --fallback for a missing painting in 12.
All progress comes from playing, including the saves and Continue.
Use --part to repeat one group of checks.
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
    prefix = f'{width}-' + ('reduce' if reduced else 'on')
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if reduced else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(45000)
    ctx.set_default_navigation_timeout(180000)

    html = args.page.read_bytes()
    if args.fallback:
        # Simulate a broken image, keeping game logic and every other asset intact.
        html, count = re.subn(
            rb"(const belowDeck=\{.*?this\.screenArt\.src='data:image/webp;base64,)[^']+",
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
            p.screenshot(path=args.evidence / f'{prefix}-{key}.png')

    def hit(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def line(words, key=''):
        wait('!!__gp.msg()')
        text = ev('__gp.msg()')
        assert words in text, (words, text)
        print(prefix, key, text)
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

    def frame():
        return Image.open(BytesIO(cv.screenshot())).convert('RGB')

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

    def command(text):
        idle()
        p.locator('#cmdin').fill(text)
        p.keyboard.press('Enter')

    def accept(selector):
        if phone:
            hit(selector)
        else:
            p.locator(selector).press('Enter')

    def state():
        idle()
        return ev("""() => {
            const {scene, f, score, inv, notes, got, words} = __gp.S()
            return [scene, f['q_'+scene.slice(1)], score, inv, notes, got, words, __gp.xy()]
        }""")

    def motion(key):
        on = not reduced
        assert ev('__gp.motion()') == on
        for i in range(3):
            if i:
                menu('motion')
                on = not on
                assert ev('__gp.motion()') == on
            if i == 1:
                shot(f'{key}-switch')
            changes = []
            a = frame()
            for _ in range(3 if on else 1):
                p.wait_for_timeout(420)
                b = frame()
                d = ImageChops.difference(a, b).convert('L')
                changes.append(sum(d.histogram()[1:]))
                a = b
            print(prefix, key, on, changes)
            assert bool(max(changes)) == on

    def action(text, xy, label, *words, key=''):
        if phone:
            verb = 'item' if text == 'use spindle on wool' else text.split()[0]
            act(verb, xy, *words, label=label, key=key)
        else:
            command(text)
            for i, word in enumerate(words):
                line(word, f'{key}-{i}' if key else '')

    def save():
        saved = state()
        menu('save')
        return saved

    def restore(saved):
        menu('restore')
        assert state() == saved

    def resume():
        s = state()
        wait("""() => {
            const auto = JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'))).S
            const live = __gp.S()
            return auto.scene === live.scene && auto.f['st_'+auto.scene]
                && auto.f.q_12 === live.f.q_12
        }""")
        p.reload()
        accept('#bcont')
        assert state() == s

    mother, donald = ((260,120), (48,120)) if painted else ((236,150), (58,161))
    blankets = (302,85)

    def at12(step, key):
        s = state()
        assert s[:2] == ['p12', step] and s[-1][2] == 'hhold', s
        assert ev('__told.untold(12)') == ([1] if not step else [])
        assert not ev('__told.left') and not errors, errors
        assert ev('[!!__aud.hold().active,cv.width,cv.height,typeof cv.onclick]') == (
            [True, 1344, 798, 'function'] if painted else [False, 320, 190, 'object'])
        assert sorted(v['id'] for v in ev('__aud.people()')) == ['donald8', 'mother12']
        if key == 'teacher-start':
            for name in ['mother12','donald8','blankets','wool','barrels','lantern','hatch','bunks','otherbunks']:
                data = ev('id=>__aud.tapPoint(id)', name)
                assert data.get('share', 0), (name, data)
        print(prefix, key, s[:5], s[-1], ev('__gp.hero().dir'))
        shot(key)
        return s

    def entry(route):
        line('The weeks go on', route+'-entry')
        start = at12(0, route+'-start')
        assert start[-1] == [150,172,'hhold']
        if painted:
            assert ev('__gp.hero().dir') == 'right'
        return start

    def read(key):
        before = state()
        action('look blankets', blankets, 'the blankets', 'Then the sickness', key=key+'-words')
        after = at12(1, key)
        assert after[2] == before[2]+1 and after[3:5] == before[3:5]
        if painted:
            assert after[-1] == [168,166,'hhold'] and ev('__gp.hero().dir') == 'right'
        return after

    def offer(n, decline, key):
        before = state()
        if n == 13:
            name, xy, reply, stop = 'Mother', mother, 'Help Mother nurse the sick', (220,170,'right')
        else:
            name, xy, reply, stop = 'Donald', donald, 'Keep Donald away from the sick, and keep him busy', (84,168,'left')
        action('talk '+name, xy, name)
        wait('!!__gp.msg() || __gp.opts().length > 0')
        assert ev('__gp.opts()') == [reply, 'Not yet'], ev('__gp.msg()')
        if painted:
            assert ev('[...__gp.xy().slice(0,2),__gp.hero().dir]') == list(stop)
        shot(key+'-choice')
        answer(int(decline))
        if decline:
            assert at12(1, key+'-wait')[:-1] == before[:-1]
        elif key.startswith('direct'):
            wait('document.querySelector("#box [data-a=ok]")')
            assert 'Your choice is made' in p.locator('#box').inner_text()
            shot(key+'-return')
            accept('#box [data-a=ok]')
            at12(1, key+'-stay')
        else:
            wait('n=>__gp.scene()==="p"+n',arg=n)
            after = state()
            assert after[:3] == [f'p{n}',0,before[2]+1] and after[3:5] == before[3:5]
            assert ev('__told.untold('+str(n)+')') == ([0,1,2,'f'] if n == 13 else [0,1,'f'])
            if args.drawing or args.fallback:
                assert ev('[!!__aud.hold().active,cv.width,cv.height,cv.onclick]') == [False,320,190,None]
            else:
                assert ev('[__aud.hold().active,__aud.hold().page,cv.width,cv.height,typeof cv.onclick]') == [
                    True,n,1344,798,'function']
            print(prefix, key, after[:5], after[-1])
            shot(key+'-exit')

    def explore():
        accept('#hintb')
        line('women have hung')
        for name, xy, label, words in [
                ('mother', mother, 'Mother', 'Mother and the other women'),
                ('donald', donald, 'Donald', 'Donald.'),
                ('lantern', (116,48) if painted else (161,36), 'the lantern', 'lantern'),
                ('hatch', (160,74), 'the hatch', 'ladder'),
                ('bunk', (75,118) if painted else (64,112), 'your bunk', 'Between about'),
                ('other', (217,87), 'the other bunks', 'Nearly'),
                ('left', (195,124), 'the water barrels', 'taste of the barrels'),
                ('right', (215,124), 'the water barrels', 'taste of the barrels'),
                ('wool', (128,139), 'a bag of wool', 'bag of wool')]:
            act('look', xy, words, label=label, key='look-'+name)
        action('use hatch', (160,74), 'the hatch', 'Not now.')
        action('use wool', (128,139), 'a bag of wool', 'smells of home')

    def follow_paths():
        command('teacher')
        accept('[data-a=c_p8]')
        line('hold is dark')
        action('talk Annie', (236,152), 'Annie', 'Frasers')
        action('look piper', (96,153), 'The piper', 'young man')
        at8 = save()
        shot('8')
        for i, (cmd, x, y, label, scene) in enumerate(OFFERS):
            if i:
                restore(at8)
            action(cmd, (x,y), '', 'Between about 180')
            wait('__gp.opts().length>0')
            assert ev('__gp.opts()') == [label, 'Not yet']
            answer()
            if i == 0:
                line('eats your oatcake')
                action('talk piper', (176,142), 'The piper', 'wipes the crumbs')
                action('talk Annie', (128,143), 'Annie', 'That wasn', 'That evening')
                idle()
                shot('9')
                action('look old men', (252,142), 'The old men', 'For one evening', 'best-known')
            elif i == 1:
                line('tuck your oatcakes')
                action('use bunk', (71,118), 'your bunk', 'fuzzy', 'grey and furry')
                idle()
                shot('10')
                action('talk Donald', (53,126), 'Donald', 'beard')
            else:
                wait('__gp.scene()==="p11"')
                action('use spindle on wool', (128,139), 'a bag of wool', 'tuft')
                idle()
                shot('11')
                action('talk girls', (247,120), 'The other girls', 'Annie watches')
                action('talk spinner', (294,120), 'One of the mothers', 'storm', 'wrong about that')
            entry(scene)
            assert ev('__gp.count("spindle")') == int(i == 2)
            read(scene+'-12')
            offer(13, True, scene+'-13')
            offer(14, True, scene+'-14')
            offer(13 if i != 2 else 14, False, scene)

    def teacher():
        command('teacher')
        accept('[data-a=c_p12]')
        start = entry('teacher')
        explore()
        assert at12(0,'explored')[:-1] == start[:-1]
        cross(12)
        initial = save()
        first = read('12')
        accept('#hintb')
        line('Two things')
        act('look', blankets, 'Blankets hung', label='the blankets')
        motion('12')
        restore(initial)
        assert at12(0,'restored') == initial
        assert read('again') == first
        resume()
        assert at12(1,'continued') == first
        for n in (13,14):
            offer(n, True, f'teacher-{n}')
        saved = save()
        offer(13, False, 'teacher-13')
        annie = (65,110) if painted else (180,154)
        action('use barrels', (194,123) if painted else (200,113), 'the water barrels', 'carry water', key='nurse')
        action('talk Annie', annie, 'Annie', 'little brother', 'Eighteen', 'smallpox')
        line('nearly there')
        restore(saved)
        offer(14, False, 'teacher-14')
        action('talk Donald', (18,134) if painted else (58,161), 'Donald', 'tell him', key='stories')
        action('talk Annie', annie, 'Annie', 'very quiet', 'smallpox')
        line('nearly there')
        idle()
        shot('15')

    def direct():
        p.goto(HOST+ROOM+'?scene=p12')
        entry('direct')
        read('direct')
        for n in (13,14):
            offer(n, True, f'direct-{n}')
            offer(n, False, f'direct-{n}')

    try:
        for name, play in [('teacher',teacher), ('paths',follow_paths), ('direct',direct)]:
            if args.part and name != args.part:
                continue
            if name != 'direct':
                # Teacher jumps retain points already earned. Start a fresh game
                # so we can check the first award on each of the three paths.
                p.goto(HOST+ROOM)
                accept('#bnew')
                line('Kirsty MacKay')
            play()
            assert not errors, errors
            print(prefix, name, 'passed')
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
    parser.add_argument('--part', choices=['teacher','paths','direct'])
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
