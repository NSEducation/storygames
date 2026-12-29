"""Check Hugh’s open sack after both ways through the storm, the TEACHER
jump and ?scene=p16. Use --drawing for 1.8.20 or --fallback to break only
the new image. Player actions drive all progress.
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
    ctx.set_default_timeout(90000)
    ctx.set_default_navigation_timeout(180000)

    html = args.page.read_bytes()
    if args.fallback:
        # Simulate a broken image, keeping game logic and every other asset intact.
        html, count = re.subn(
            rb"(const belowDeck=\{.*?this\.shareArt\.src='data:image/webp;base64,)[^']+",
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
            if args.quick and key.endswith(('-mother-0','-annie-0','-pat-0','-nod-0','-locked','-declined','-read')):
                return
            p.screenshot(path=args.evidence / f'{prefix}-{key}.png')

    def hit(selector):
        target = p.locator(selector)
        if phone:
            b = target.bounding_box()
            p.touchscreen.tap(b['x']+b['width']/2, b['y']+b['height']/2)
        else:
            target.click()

    def line(words, key=''):
        wait('!!__gp.msg() || __gp.opts().length>0')
        text = ev('__gp.msg()')
        assert words in text, (words, text)
        print(prefix, key, text)
        p.wait_for_timeout(200)
        if key and ev('__gp.scene()') == 'p16':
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
            p.locator(selector).tap()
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
            p.goto(HOST+ROOM+'?scene=p16')
            return
        p.goto(HOST+ROOM)
        accept('#bnew')
        line('Kirsty MacKay')
        command('teacher')
        if route == 'teacher':
            assert p.locator('[data-a=c_p16]').text_content().startswith('2. Hugh McLeod’s sack')
            accept('[data-a=c_p16]')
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

        if route in ('13','14'):
            line('nearly there',route+'-storm')
            action('use bunk',(41,66),'your bunk','both hands','For days a gale',key=route+'-grip')
            action('look hatch',(164,56),'the hatch','blows itself out','storm off Newfoundland',key=route+'-wind')

    def play(route):
        key = route+'-'
        start(route)
        line('Everyone is on short rations',key+'open')
        entry = state()
        print(prefix,key+'entry',entry)
        assert entry[:3] == ['p16',0,{'teacher':2,'direct':1}.get(route,10)], entry
        assert entry[-1] == ([95,173] if painted else [150,172])+['hhold']
        if painted:
            assert ev('__gp.hero().dir') == 'right'
        mother,donald,annie = ((30,116),(63,133),(294,120)) if painted else ((28,141),(58,161),(236,148))
        lamp,hatch,bunk = ((116,48),(164,56),(41,66)) if painted else ((161,38),(161,80),(64,112))
        hugh,sack = ((254,116),(248,151)) if painted else ((181,148),(208,139))
        wool,barrel = ((122,132),(186,121)) if painted else ((128,139),(194,118))
        full = not args.quick

        def verify(step, tag, noted=False):
            s = state()
            print(prefix,key+tag,s[:3],s[-1],len(s[4]),ev('__gp.hero().dir'))
            assert s[:3] == ['p16',step,entry[2]+step], s
            assert s[3] == entry[3] and s[-1][2] == 'hhold'
            assert ev('__told.untold(16)') == ([] if noted else [1,2,'f'][step:])
            if noted:
                assert s[4][:-1] == entry[4] and 'real passenger' in s[4][-1]
            else:
                assert s[4] == entry[4]
            assert not ev('__told.left') and not errors, errors
            assert ev('[!!__aud.hold().active,cv.width,cv.height,typeof cv.onclick]') == (
                [True,1344,798,'function'] if painted else [False,320,190,'object'])
            actors = ['annie8','donald8','hugh16','mother8']
            assert sorted(v['id'] for v in ev('__aud.people()')) == actors
            targets = actors + ['me','sack','wool','barrels','lantern','hatch','bunks','otherbunks']
            taps = ev('ids=>ids.map(id=>__aud.tapPoint(id))', targets)
            assert all(t.get('share') for t in taps), dict(zip(targets,taps))
            assert not ev('__gp.opts().length')
            shot(key+tag)
            return s

        def flashes(step):
            for words in (['share is waiting','Look in Hugh’s sack'] if step else
                          ['A careful man','Talk to Hugh McLeod']):
                idle()
                accept('#hintb')
                line(words)

        def open_sack():
            action('talk Hugh',hugh,'Hugh McLeod','opens the sack','Not Hugh McLeod',key=key+'offer')
            result = verify(1,'offered')
            if painted:
                assert result[-1] == [209,167,'hhold'] and ev('__gp.hero().dir') == 'right'
            return result

        def request(give, decline):
            if give:
                action('talk Donald',donald,'Donald')
            else:
                action('use sack',sack,'Hugh’s sack')
            wait('__gp.opts().length || !!__gp.msg()')
            expected = 'Give part of your share to Donald' if give else 'Eat your share'
            assert ev('__gp.opts()') == [expected,'Not yet'], ev('[__gp.msg(),__gp.opts()]')
            if painted:
                assert ev('__gp.xy()') == ([95,172] if give else [209,167])+['hhold']
            shot(key+('give' if give else 'eat')+('-decline' if decline else ''))
            answer(int(decline))
            if decline:
                verify(2,'declined',True)

        verify(0,'start')
        if full:
            flashes(0)
            for text, xy, label, words in [
                ('look me',(entry[-1][0],141),'yourself','Kirsty'),
                ('look Mother',mother,'Mother','Mother.'),
                ('look Donald',donald,'Donald','Donald.'),
                ('look Annie',annie,'Annie','Annie Fraser.'),
                ('look bunk',bunk,'your bunk','Between about'),
                ('use bunk',bunk,'your bunk','Your family'),
                ('look other bunks',(217,87),'the other bunks','Nearly'),
                ('look barrels',barrel,'the water barrels','water barrels'),
                ('look wool',wool,'a bag of wool','bag of wool'),
                ('use wool',wool,'a bag of wool','smells of home'),
                ('look lantern',lamp,'the lantern','A lantern.'),
                ('look hatch',hatch,'the hatch','little daylight'),
                ('look Hugh',hugh,'Hugh McLeod','careful man'),
                ('look sack',sack,'Hugh’s sack','mould'),
                ('use sack',sack,'Hugh’s sack','Talk to Hugh'),
                ('talk Donald',donald,'Donald','Talk to Hugh'),
                ('use hatch',hatch,'the hatch','Talk to Hugh')]:
                action(text,xy,label,words)
            assert verify(0,'explored')[:-1] == entry[:-1]
        action('talk Mother',mother,'Mother','folding the blanket',key=key+'mother')
        action('talk Annie',annie,'Annie','watching Hugh’s sack',key=key+'annie')
        opened = open_sack()
        if full:
            save()
            motion(key+'offered')
            if route != 'direct':
                resume()
                assert verify(1,'continued') == opened
            flashes(1)
            action('use sack',sack,'Hugh’s sack','Look in Hugh')
            if painted:
                act('look',barrel,'water barrels',label='the water barrels')
                act('look',(209,131),'Kirsty',label='yourself')
        action('talk Hugh',hugh,'Hugh McLeod','Hugh pats his sack.',key=key+'pat')
        action('look sack',(229,136) if painted and full else sack,'Hugh’s sack',
               'They taste terrible',key=key+'taste')
        verify(2,'read')
        if full:
            restore(opened)
            assert verify(1,'return') == opened
            action('look sack',sack,'Hugh’s sack','They taste terrible',key=key+'again')
            action('look sack',sack,'Hugh’s sack','mould')
        action('use hatch',hatch,'the hatch','real passenger','Share your food',key=key+'hatch')
        locked = verify(2,'locked',True)
        if painted:
            assert locked[-1] == [149,160,'hhold']
        action('talk Hugh',hugh,'Hugh McLeod','Hugh McLeod nods',key=key+'nod')
        give = route in ('13','teacher')
        request(not give, True)
        if full:
            request(give, True)
        request(give, False)
        if route == 'direct':
            btn = p.locator('#box [data-a=ok]')
            btn.wait_for()
            assert btn.text_content() == 'Stay in the scene'
            shot(key+'stay')
            accept('#box [data-a=ok]')
            verify(2,'stayed',True)
        else:
            line('fifteenth of September',key+'arrival')
            end = state()
            assert end[:3] == ['p17',0,entry[2]+3] and end[3:5] == locked[3:5], end
            shot(key+'17')
            if full:
                accept('#bar [data-v=menu]')
                accept('#box [data-a=chap]')
                accept('#box [data-a=c_p16]')
                line('Everyone is on short rations',key+'reopen')
                s = state()
                assert s[:2] == ['p16',0] and ev('__told.untold(16)') == [1,2,'f']
                shot(key+'restarted')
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
