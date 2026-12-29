"""Spin in the hold. Try --drawing against 1.8.16. Use --evidence DIR
for screenshots at every step. All progress comes from playing.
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
    ctx.set_default_navigation_timeout(120000)

    html = args.page.read_bytes()
    if args.fallback:
        # Simulate a broken image, keeping game logic and every other asset intact.
        html, count = re.subn(
            rb"(const belowDeck=\{.*?this\.spinArt\.src='data:image/webp;base64,)[^']+",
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

    def check_step(step, key):
        wait('__gp.scene()==="p11"')
        s = state()
        assert s[:2] == ['p11', step] and ev('__gp.count("spindle")') == 1
        assert ev('__told.untold(11)') == list(range(step, 4))
        assert not ev('__told.left') and not errors, errors
        assert ev('[!!__aud.hold().active,cv.width,cv.height,typeof cv.onclick]') == (
            [True, 1344, 798, 'function'] if painted else [False, 320, 190, 'object'])
        names = ['mother8', 'donald8', 'annie8', 'girls11', 'spinner11']
        assert sorted(v['id'] for v in ev('__aud.people()')) == sorted(names)
        for target in names + ['wool', 'barrels', 'lantern', 'hatch', 'bunks', 'otherbunks']:
            data = ev('id=>__aud.tapPoint(id)', target)
            assert data.get('share', 0), (target, data)
        print(prefix, key, s[:5], s[-1], ev('__aud.step()'))
        shot(key)
        return s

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

    def offer(decline):
        action('use wool', (128,139), 'a bag of wool', *(['Between about 180'] if decline else []))
        wait('__gp.opts().length>0')
        assert ev('__gp.opts()') == [OFFERS[2][3], 'Not yet']
        shot('8-choice')
        answer(int(decline))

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
                && auto.f.q_11 === live.f.q_11
        }""")
        p.reload()
        accept('#bcont')
        assert state() == s

    def explore():
        for name, xy, label, words in [
                ('Mother', (30,121) if painted else (28,141), 'Mother', 'Mother.'),
                ('Donald', (53,140) if painted else (58,161), 'Donald', 'Donald.'),
                ('Annie', annie, 'Annie', 'Annie Fraser'),
                ('girls', girls, 'The other girls', 'Two other girls'),
                ('spinner', spinner, 'One of the mothers', 'thirty years'),
                ('lantern', (116,48) if painted else (161,36), 'the lantern', 'lantern'),
                ('hatch', (160,74), 'the hatch', 'ladder'),
                ('bunk', (71,118) if painted else (64,112), 'your bunk', 'Between about'),
                ('other bunks', (230,76) if painted else (285,104), 'the other bunks', 'Nearly'),
                ('barrels', (209,125) if painted else (200,130), 'the water barrels', 'water barrels'),
                ('wool', wool, 'a bag of wool', 'bag of wool')]:
            act('look', xy, words, label=label, key='look-'+name)
        if painted:
            act('look', (277,70), 'Two other girls', label='The other girls')
        action('talk Mother', (30,121) if painted else (28,141), 'Mother',
               'folding the blanket', key='mother')
        action('talk Donald', (53,140) if painted else (58,161), 'Donald',
               'poking', key='donald')
        action('talk Annie', annie, 'Annie', 'grins', key='annie')
        action('talk girls', girls, 'The other girls', 'want to try', key='girls')
        action('talk spinner', spinner, 'One of the mothers', 'watches your hands', key='spinner')
        action('use hatch', (160,74), 'the hatch', 'Not now.')
        action('use wool', wool, 'a bag of wool', 'smells of home')

    wool = (128,139)
    annie, girls, spinner = ((89,124), (247,120), (294,120)) if painted else (
        (236,152), (212,160), (270,149))

    try:
        p.goto(HOST + ROOM)
        accept('#bnew')
        line('Kirsty MacKay')
        command('teacher')
        accept('[data-a=c_p8]')
        line('hold is dark')
        shot('8')
        action('talk Annie', (236,152), 'Annie', 'Frasers')
        action('look piper', (96,153), 'The piper', 'young man')
        offer(True)
        decision = save()
        offer(False)
        start = check_step(0, '11-0')
        cross(11)
        explore()
        assert check_step(0, '11-explored')[:-1] == start[:-1]
        restore(decision)
        offer(False)
        assert check_step(0, '11-again') == start
        initial = save()
        action('use spindle on wool', wool, 'a bag of wool', 'tuft', key='first')
        first = check_step(1, '11-1')
        assert first[2] == start[2]+1
        if painted:
            assert first[-1] == [154,157,'hhold']
            act('look', (154,104), 'Kirsty', label='yourself')
            # A tap label can outlast the Look reply and cover part of the canvas.
            wait('document.querySelector("#sceneLabel").hidden')
        motion('11-1')
        restore(initial)
        assert check_step(0, '11-restored') == start
        action('use spindle on wool', wool, 'a bag of wool', 'tuft', key='first-again')
        assert check_step(1, '11-1-again') == first
        one = save()
        action('talk girls', girls, 'The other girls', 'Annie watches', key='lesson')
        second = check_step(2, '11-2')
        assert second[2] == first[2]+1
        if painted:
            assert second[-1] == [148,170,'hhold']
        restore(one)
        assert check_step(1, '11-1-restored') == first
        action('talk girls', girls, 'The other girls', 'Annie watches', key='lesson-again')
        assert check_step(2, '11-2-again') == second
        resume()
        assert check_step(2, '11-continued') == second
        action('talk spinner', spinner, 'One of the mothers', 'storm', 'wrong about that', key='storm')
        line('weeks go on', '12-entry')
        finish = state()
        assert finish[:2] == ['p12',0] and ev('__told.untold(12)') == [1]
        if args.drawing:
            assert ev('[!!__aud.hold().active,cv.width,cv.height,cv.onclick]') == [False,320,190,None]
        else:
            assert ev('[__aud.hold().active,__aud.hold().page,cv.width,cv.height,typeof cv.onclick]') == [
                True,12,1344,798,'function']
        shot('12')
        assert not errors, errors
        print(prefix, 'passed', finish[:5], finish[-1])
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
