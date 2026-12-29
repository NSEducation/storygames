"""Follow both choices at the blankets, the storm from TEACHER and the
standalone storm chapter. Use --drawing with 1.8.19 or --fallback to
break just the gale image. Only player actions change game progress.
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
            rb"(const belowDeck=\{.*?this\.galeArt\.src='data:image/webp;base64,)[^']+",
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
        if key and ev('__gp.scene()') == 'p15':
            picture = cv.bounding_box()
            panel = p.locator('#box').bounding_box()
            top = (panel['y']-picture['y'])*190/picture['height']
            assert ev('!!document.querySelector("#game.visits")') == painted
            assert top >= 180 if painted else 0 < top < 180, (key, picture, panel)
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

    def start(route):
        if route == 'direct':
            p.goto(HOST+ROOM+'?scene=p15')
            return
        p.goto(HOST+ROOM)
        accept('#bnew')
        line('Kirsty MacKay')
        command('teacher')
        if route == 'teacher':
            assert p.locator('[data-a=c_p15]').text_content().startswith('2. The storm')
            accept('[data-a=c_p15]')
            return
        water = route == '13'
        accept('[data-a=c_p12]')
        line('The weeks go on')
        action('look blankets',(302,85),'the blankets','Then the sickness')
        action('talk Mother' if water else 'talk Donald', (260,120) if water else (48,120),
               'Mother' if water else 'Donald')
        wait('__gp.opts().length > 0')
        choice = 'Help Mother nurse the sick' if water else 'Keep Donald away from the sick, and keep him busy'
        assert ev('__gp.opts()') == [choice,'Not yet']
        answer()
        wait('n=>__gp.scene()==="p"+n',arg=route)
        assert state()[:3] == ['p'+route,0,4]
        if water:
            action('use barrels',(194,123),'the water barrels','carry water',key='13-water')
            action('talk Annie',(65,110),'Annie','little brother','Eighteen','smallpox',key='13-hand')
        else:
            action('talk Donald',(18,134),'Donald','tell him every story',key='14-tell')
            action('talk Annie',(65,110),'Annie','very quiet','smallpox',key='14-hand')

    def play(route):
        key = route+'-'
        start(route)
        line('nearly there',key+'open')
        entry = state()
        print(prefix,key+'entry',entry)
        via = route in ('13','14')
        assert entry[:3] == ['p15',0,7 if via else (2 if route == 'teacher' else 1)], entry
        assert not entry[3] and len(entry[4]) == int(via)
        assert entry[-1] == ([100,171] if painted else [150,172])+['hhold']
        if painted:
            assert ev('__gp.hero().dir') == 'left'
        mother,donald,annie = ((30,116),(54,124),(265,110)) if painted else ((28,141),(58,161),(180,146))
        lamp,hatch,bunk = ((116,48),(164,56),(41,66)) if painted else ((161,38),(161,80),(64,112))

        def verify(step, tag):
            s = state()
            print(prefix,key+tag,s[:3],s[-1],len(s[4]),ev('__gp.hero().dir'))
            assert s[:3] == ['p15',step,entry[2]+step], s
            assert s[3:5] == entry[3:5] and s[-1][2] == 'hhold'
            assert ev('__told.untold(15)') == ([2,'f'] if step else [1,2,'f'])
            assert not ev('__told.left') and not errors, errors
            assert ev('[!!__aud.hold().active,cv.width,cv.height,typeof cv.onclick]') == (
                [True,1344,798,'function'] if painted else [False,320,190,'object'])
            actors = ['annie13','donald8','mother8']
            assert sorted(v['id'] for v in ev('__aud.people()')) == actors
            for target in actors + ['me','wool','barrels','lantern','hatch','bunks','otherbunks']:
                data = ev('id=>__aud.tapPoint(id)', target)
                assert data.get('share', 0), (tag, target, data)
            assert not ev('__gp.opts().length')
            shot(key+tag)
            return s

        def flashes(step):
            for words in (['wind is dropping','Look up at the hatch'] if step else
                          ['can slide','Hold on to your bunk']):
                idle()
                accept('#hintb')
                line(words)

        def hold(tag):
            action('use bunk',bunk,'your bunk','both hands','For days a gale',key=key+tag)
            result = verify(1,tag+'-done')
            if painted:
                assert result[-1] == [98,157,'hhold'] and ev('__gp.hero().dir') == 'left'
            return result

        def friend(step,tag):
            action('talk Annie',annie,'Annie','Annie holds on to your hand.',key=key+tag)
            s = verify(step,tag+'-done')
            if painted:
                assert s[-1] == [228,159,'hhold'] and ev('__gp.hero().dir') == 'right'

        def finish(tag):
            action('look hatch',hatch,'the hatch','blows itself out','storm off Newfoundland',key=key+tag)
            if route == 'direct':
                btn = p.locator('#box [data-a=ok]')
                btn.wait_for()
                assert btn.text_content() == 'Stay in the scene'
                shot(key+'stay')
                accept('#box [data-a=ok]')
                s = state()
                print(prefix,key+'stayed',s[:5])
                assert s[:3] == ['p15',2,entry[2]+2] and not ev('__told.untold(15)')
                assert len(s[4]) == 1 and s[3] == entry[3]
                shot(key+'stayed')
                return
            line('Everyone is on short rations',key+tag+'-rations')
            s = state()
            print(prefix,key+tag+'-16',s[:5])
            assert s[:3] == ['p16',0,entry[2]+3] and s[3] == entry[3], s
            assert s[4][:-1] == entry[4] and 'storm off Newfoundland' in s[4][-1]
            assert ev('__told.untold(16)') == [1,2,'f']
            if args.drawing:
                assert ev('[!!__aud.hold().active,cv.width,cv.height,cv.onclick]') == [False,320,190,None]
            else:
                assert ev('[__aud.hold().active,__aud.hold().page,cv.width,cv.height,typeof cv.onclick]') == [
                    True,16,1344,798,'function']
            assert not ev('__told.left') and not errors, errors
            shot(key+tag+'-16')
            return s

        assert verify(0,'start') == entry
        full = not args.quick and via
        if full:
            flashes(0)
            for text, xy, label, words in [
                ('look me',(entry[-1][0],141),'yourself','Kirsty'),
                ('look Mother',mother,'Mother','Mother.'),
                ('look Donald',donald,'Donald','Donald.'),
                ('look Annie',annie,'Annie','Annie.'),
                ('look bunk',bunk,'your bunk','Between about'),
                ('look other bunks',(217,87),'the other bunks','Nearly'),
                ('look barrels',(194,123),'the water barrels','water barrels'),
                ('look wool',(128,139),'a bag of wool','bag of wool'),
                ('use wool',(128,139),'a bag of wool','smells of home'),
                ('use hatch',hatch,'the hatch','shut against the storm')]:
                action(text,xy,label,words)
            assert verify(0,'explored')[:-1] == entry[:-1]
        action('look hatch',hatch,'the hatch','shut against the storm',key=key+'shut')
        action('look lantern',lamp,'the lantern','swings, and swings back')
        action('talk Mother',mother,'Mother','one hand, and to Donald with the other',key=key+'mother')
        action('talk Donald',donald,'Donald','Donald stays close to you.')
        friend(0,'early')
        if full:
            saved = save()
            hold('trial')
            restore(saved)
            assert verify(0,'restored') == saved
        held = hold('grip')
        if full:
            motion(key+'grip')
            resume()
            assert verify(1,'continued') == held
            save()
            flashes(1)
        action('look lamp',lamp,'the lantern','swings, and swings back',key=key+'swing')
        assert verify(1,'lamp')[:-1] == held[:-1]
        friend(1,'friend')
        final = finish('hatch')
        if full:
            restore(held)
            assert verify(1,'return') == held
            assert finish('repeat') == final
            restore(save())
        assert not errors and not ev('__told.left'), errors
        print(prefix, route, 'passed')

    try:
        for route in [args.visit] if args.visit else ['13','14','teacher','direct']:
            play(route)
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
                        help='Skip the extra controls, motion and save checks')
    parser.add_argument('--visit', choices=['13','14','teacher','direct'])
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
