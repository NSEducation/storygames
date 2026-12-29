"""From the teacher list follow both choices at the blankets and talk to Annie.
Use --drawing for 1.8.18 or --fallback to damage the new image.
All progress comes from play, including saves and Continue.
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

from kirsty_hold import HEIGHT, HOST, ROOM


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
            rb"(const belowDeck=\{.*?this\.visitArt\.src='data:image/webp;base64,)[^']+",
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
        wait('!!__gp.msg() || __gp.opts().length>0')
        text = ev('__gp.msg()')
        assert words in text, (words, text)
        print(prefix, key, text)
        p.wait_for_timeout(200)
        if key and (painted or args.fallback):
            # The gale continues the lower reading panel after either visit.
            scene = ev('__gp.scene()')
            picture = cv.bounding_box()
            panel = p.locator('#box').bounding_box()
            top = (panel['y']-picture['y'])*190/picture['height']
            assert scene in (('p15',) if key.endswith('-gale') else ('p13','p14'))
            if key.endswith("-gale") and args.fallback:
                assert not ev('!!document.querySelector("#game.visits")') and 0 < top < 180
            else:
                assert ev('!!document.querySelector("#game.visits")') and top >= 180, (key, picture, panel)
        if key:
            shot(key)
        hit('#box p') if phone else p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=text)

    def point(x, y):
        b = cv.bounding_box()
        return b['x'] + x*b['width']/320, b['y'] + y*b['height']/190

    def act(verb, xy, *words, label=None, key=''):
        idle()
        hit(f'#bar [data-v={verb}]')
        (p.touchscreen.tap if phone else p.mouse.click)(*point(*xy))
        if label:
            actual = p.locator('#sceneLabel').text_content()
            assert actual == label, (verb, xy, label, actual)
        for i, text in enumerate(words):
            line(text, f'{key}-{i}' if key else '')

    def menu(key):
        idle()
        accept('#bar [data-v=menu]')
        accept(f'#box [data-a={key}]')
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
        accept('#bar [data-v=walk]')
        accept('#spdb')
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
        accept('#spdb')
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
        wait('document.querySelector("#sceneLabel").hidden')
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
            verb = text.split()[0]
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
                && auto.f['q_'+live.scene.slice(1)] === live.f['q_'+live.scene.slice(1)]
        }""")
        p.reload()
        accept('#bcont')
        assert state() == s

    def visit(n):
        water = n == 13
        name = 'Mother' if water else 'Donald'
        a = (65,110) if painted else (180,154)
        m = (263,110) if painted else (236,150)
        d = (18,134) if painted else (58,161)
        b = (194,123) if painted else (200,113)
        start = ([164,172] if water else [96,172]) + ['hhold']
        key = str(n)+'-'

        def verify(step, tag):
            s = state()
            assert s[:3] == ['p'+str(n),step,4+step], s
            assert s[-1][2] == 'hhold'
            assert ev('n=>__told.untold(n)',n) == list(range(step,3 if water else 2))+['f']
            assert not ev('__told.left') and not errors, errors
            assert ev('[!!__aud.hold().active,cv.width,cv.height,typeof cv.onclick]') == (
                [True,1344,798,'function'] if painted else [False,320,190,'object'])
            actors = ['annie13','mother12' if water else 'donald8']
            assert sorted(v['id'] for v in ev('__aud.people()')) == actors
            for target in actors + ['me','blankets','wool','barrels','lantern','hatch','bunks','otherbunks']:
                data = ev('id=>__aud.tapPoint(id)', target)
                assert data.get('share', 0), (tag, target, data)
            print(prefix, key+tag, s[:5], s[-1], ev('__gp.hero().dir'))
            shot(key+tag)
            return s

        p.goto(HOST+ROOM)
        accept('#bnew')
        line('Kirsty MacKay')
        command('teacher')
        accept('[data-a=c_p12]')
        line('The weeks go on')
        action('look blankets',(302,85),'the blankets','Then the sickness')
        before = state()
        for decline in (True,False):
            action('talk '+name, (260,120) if water else (48,120),name)
            wait('!!__gp.msg() || __gp.opts().length > 0')
            reply = 'Help Mother nurse the sick' if water else 'Keep Donald away from the sick, and keep him busy'
            assert ev('__gp.opts()') == [reply, 'Not yet']
            answer(int(decline))
            if decline:
                assert state()[:-1] == before[:-1]
        wait('n=>__gp.scene()==="p"+n',arg=n)
        entry = verify(0,'start')
        if painted:
            assert entry[-1] == start
            assert ev('__aud.hold().page') == n
            assert ev('__gp.hero().dir') == ('right' if water else 'left')
        spoken = ['little brother','Eighteen','smallpox'] if water else ['very quiet','smallpox']

        def explore():
            accept('#hintb')
            line('need water' if water else 'needs something')
            idle()
            accept('#hintb')
            line('barrels' if water else 'tell him a story')
            for command_text, xy, label, words in [
                    ('look me', (entry[-1][0],148), 'yourself', 'Kirsty'),
                    ('look Annie', a, 'Annie', 'Annie.'),
                    ('look '+name, m if water else d, name, 'Mother and the other women' if water else 'Donald.'),
                    ('look blankets', (302,85), 'the blankets', 'Blankets hung'),
                    ('look other bunks', (217,87), 'the other bunks', 'Nearly'),
                    ('look bunk', (40,106) if painted else (64,112), 'your bunk', 'Between about'),
                    ('look lantern', (116,48) if painted else (161,36), 'the lantern', 'lantern'),
                    ('look hatch', (160,74), 'the hatch', 'ladder'),
                    ('look wool', (128,139), 'a bag of wool', 'bag of wool'),
                    ('look barrels', b, 'the water barrels', 'taste of the barrels')]:
                action(command_text,xy,label,words)
            if painted:
                act('look',(215,123),'taste of the barrels',label='the water barrels')
                act('look',(241,109) if water else (32,134),
                    'Mother and the other women' if water else 'Donald.',label=name)
            action('use hatch',(160,74),'the hatch','Not now.')
            assert verify(0,'explored')[:-1] == entry[:-1]

        def first(tag):
            if water:
                action('use barrels',b,'the water barrels','carry water',key=key+tag)
            else:
                action('talk Donald',d,'Donald','tell him every story',key=key+tag)
            ready = verify(1,tag+'-done')
            assert ready[3:5] == entry[3:5]
            if painted:
                assert ready[-1] == ([172,160] if water else [52,173])+['hhold']
                assert ev('__gp.hero().dir') == ('right' if water else 'left')
            return ready

        def finish(tag):
            action('talk Annie',a,'Annie',*spoken,key=key+tag)
            line('nearly there',key+tag+'-gale')
            after = state()
            print(prefix, key+tag+'-gale', after[:5], after[-1])
            assert after[:3] == ['p15',0,7] and after[3] == entry[3], after
            assert len(after[4]) == 1 and not ev('__told.left')
            if args.drawing or args.fallback:
                assert ev('[!!__aud.hold().active,cv.width,cv.height,cv.onclick]') == [False,320,190,None]
            else:
                assert ev('[__aud.hold().active,__aud.hold().page,cv.width,cv.height,typeof cv.onclick]') == [
                    True,15,1344,798,'function']
            shot(key+tag+'-15')
            return after

        if not args.quick:
            explore()
            motion(key+'start')
            cross(n)
        action('talk Annie',a,'Annie','Annie holds on to your hand.',key=key+'early')
        early = verify(0,'early-done')
        assert early[:-1] == entry[:-1]
        if painted:
            assert early[-1] == [102,157,'hhold'] and ev('__gp.hero().dir') == 'left'
        if water:
            action('talk Mother',m,'Mother','more water',key=key+'mother')
        if not args.quick:
            saved = save()
            first('trial')
            restore(saved)
            assert verify(0,'restored') == saved
        ready = first('first')
        if not args.quick:
            resume()
            assert verify(1,'continued') == ready
            save()
            accept('#hintb')
            line('needs you' if water else 'very quiet')
            if water:
                action('talk Mother',m,'Mother','more water',key=key+'again')
            else:
                action('talk Donald',d,'Donald','stays close',key=key+'again')
            assert verify(1,'again-done')[:-1] == ready[:-1]
        final = finish('annie')
        if not args.quick:
            restore(ready)
            assert verify(1,'return') == ready
            assert finish('repeat') == final
            storm = save()
            restore(storm)
        assert not errors, errors
        print(prefix, n, 'passed')

    try:
        for n in [args.visit] if args.visit else [13,14]:
            visit(n)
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
    parser.add_argument('--quick', action='store_true',
                        help='Play both actions and both Annie conversations without the longer control and save checks')
    parser.add_argument('--visit', type=int, choices=[13,14])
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
                                args=['--disable-gpu', '--disable-accelerated-2d-canvas', '--host-resolver-rules=MAP * ~NOTFOUND',
                                      '--disk-cache-size=1', '--media-cache-size=1'])
        for w in [args.width] if args.width else HEIGHT:
            for reduced in [args.motion=='reduced'] if args.motion else [True, False]:
                check(br, args, w, reduced)
        br.close()
