"""Play both winters from the first snow, including returns to the same room.

Run with local Chromium, Python Playwright and the repository's assets.
Pass --previous an older HTML file to continue an earlier chapter and save.
Use --drawing on an old release, --missing NAME (or all) to check the
spare pictures, or --fallback to try the drawing without either format.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_pictures import AVIF
from kirsty_hold import HEIGHT, HOST, ROOM


def run(browser, args, source, width):
    phone = width == 390
    painted = not (args.drawing or args.fallback)
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              has_touch=phone, is_mobile=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(90000)
    ctx.set_default_navigation_timeout(180000)
    errors = []

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            path = urlsplit(req.url).path
            if path == ROOM:
                return route.fulfill(body=current, content_type='text/html; charset=utf-8')
            asset = (args.assets/path.lstrip('/')).resolve()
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

    def shot(name):
        if args.capture:
            p.screenshot(path=args.capture / f'{width}-{name}.jpg', quality=94)

    def hit(selector):
        control = p.locator(selector)
        control.tap() if phone else control.click()

    def idle():
        wait('__gp.idle() || !!__gp.msg() || __gp.opts().length')
        assert ev('__gp.idle()'), ev('[__gp.msg(),__gp.opts()]')
        assert not errors and not ev('__told.left'), errors

    def line(words, name=None):
        wait('!!__gp.msg() || __gp.opts().length')
        msg = ev('__gp.msg()')
        assert msg and words in msg, (words, msg, ev('__gp.opts()'))
        p.wait_for_timeout(210)
        if name:
            shot(name)
        hit('#box p') if phone else p.keyboard.press('Enter')
        wait('m=>__gp.msg()!==m', arg=msg)

    def act(verb, x, y, label):
        idle()
        hit(f'#bar [data-v={verb}]')
        b = cv.bounding_box()
        (p.touchscreen.tap if phone else p.mouse.click)(b['x'] + x*b['width']/320,
                                                        b['y'] + y*b['height']/190)
        actual = p.locator('#sceneLabel').text_content()
        assert actual == label, (verb, x, y, label, actual)

    def command(text):
        idle()
        p.fill('#cmdin', text)
        p.keyboard.press('Enter')

    def status():
        idle()
        return ev("""() => {
            const {scene,room,score,f,inv,notes,got}=__gp.S()
            return [scene,room,score,f.q_21,inv,__told.untold(21),notes,got,__gp.S().words,__gp.xy()]
        }""")

    def hint(words):
        idle()
        hit('#hintb')
        line(words)

    def toggle():
        idle()
        hit('#bar [data-v=menu]')
        hit('#box [data-a=motion]')
        hit('#box [data-a=close]')
        idle()

    def cross():
        # With ambient Motion off, a deliberate walk must still work.
        idle()
        hit('#bar [data-v=walk]')
        for key, x, reached in [('ArrowRight', 309, 'x>301'), ('a', 11, 'x<19')]:
            if phone:
                b = cv.bounding_box()
                cdp = ctx.new_cdp_session(p)
                pt = dict(x=b['x']+x*b['width']/320, y=b['y']+181*b['height']/190)
                cdp.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[pt]))
            else:
                p.keyboard.down(key)
            try:
                wait('()=>{ const {x}=__gp.hero(); return '+reached+' }')
            finally:
                if phone:
                    cdp.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                    cdp.detach()
                else:
                    p.keyboard.up(key)
            print(width, 'crossing', key, ev('__gp.xy()'))
            idle()

    def motion():
        # Compare regions in the rendered canvas while the game is idle.
        for i in range(3):
            if i:
                toggle()
            on = ev('__gp.motion()')
            assert on == (phone == (i == 1))
            changes = ev("""async () => {
                const c = document.querySelector('#cv'), k = c.width/320
                const g = c.getContext('2d')
                const regions = [[0,0,320,190],[185,22,40,34],[195,102,8,22],[80,107,9,11]]
                const sample = () => regions.map(([x,y,w,h])=>g.getImageData(x*k,y*k,w*k,h*k).data)
                const base=sample(), changes = regions.map(()=>0)
                // Donald sometimes rests between gestures. Allow that pause.
                for (let i=0; i<4 || (i<10 && __gp.motion() && changes.includes(0)); i++) {
                    await new Promise(r=>setTimeout(r,350))
                    sample().forEach((data,j)=>{
                        let diff=0
                        for(let n=0;n<data.length;n+=4)
                            if(data[n]!==base[j][n] || data[n+1]!==base[j][n+1] ||
                               data[n+2]!==base[j][n+2])diff++
                        changes[j]=Math.max(changes[j],diff)
                    })
                }
                return changes
            }""")
            print(width, 'Motion', on, 'all, smoke, fire, mitten', changes)
            assert all(changes) if on else not any(changes)

    def accept(decline=False):
        if phone:
            hit('#box [data-a=o1]' if decline else '#box [data-a=o0]')
        else:
            if decline:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')

    def save():
        command('save')
        line('Game saved')
        idle()

    def reload():
        p.goto(HOST + ROOM)
        hit('#bcont')
        idle()

    def start(page):
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        command('teacher')
        hit(f'#box [data-a=c_p{page}]')

    def say(command_text, words):
        command(command_text)
        line(words)

    def onward(stay):
        for decline in [True, False]:
            if stay:
                act('use', 181, 114, 'your shelter')
            else:
                act('use', 230, 178, 'the footprints')
            wait('__gp.opts().length || __gp.msg()')
            choice = 'Stay inside and wait for Mother' if stay else 'Follow the strange footprints'
            assert ev('__gp.opts()') == [choice, 'Not yet'], ev('[__gp.opts(),__gp.msg()]')
            assert ev('document.activeElement.dataset.a') == 'o0'
            if not decline:
                shot('stay' if stay else 'follow')
            accept(decline)
            if decline:
                assert status()[:-1] == done[:-1]
        wait('s=>__gp.scene()===s', arg='p23' if stay else 'p22')
        if stay:
            line('a voice outside')
            say('talk mother', 'lifts the blanket')
        else:
            idle()
            # Page 22 starts with Use. A Look there leaves the task locked.
            say('use tracks', 'The prints lead')
            say('look end', 'At the end of the tracks')
        line('It is moose')
        idle()
        assert ev('__gp.scene()') == 'p24'
        assert ev('!__aud.snow?.().active')
        if not args.drawing:
            assert ev('__aud.greeting().active') == painted
        assert cv.evaluate('c=>c.width') == (1344 if ev('__aud.greeting?.().active') else 320)
        say('look toboggan', 'piled with meat')
        say('talk girl', 'kwe')
        say('talk girl', 'Fàilte')
        say('talk mother', 'not always been reciprocated')
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == ['Hide behind Mother', 'Not yet']
        accept()
        line('You hide behind Mother')
        idle()
        assert ev('__gp.scene()') == 'p27'
        say('look girl', 'She laughs')
        line('By the end of winter')
        idle()
        assert ev('__gp.scene()') == 'p28'
        assert ev('!__aud.snow?.().active')
        late = painted and not args.missing
        if late:
            wait('__aud.snowshoe().active')
        if not args.drawing:
            assert ev('__aud.snowshoe().active') == late
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if late else [320,190])
        assert ev('__aud.step().look') == 'hunter28'
        say('look hunter', 'food still runs short')
        say('talk neighbour', 'paper')
        idle()
        print(width, 'stay' if stay else 'follow', 'through 24, 27, 28', ev('__gp.S().score'))

    current = source
    try:
        if args.previous:
            print('Previous SHA-256', sha256(args.previous.read_bytes()).hexdigest())
            current = args.previous.read_bytes()
            start(20)
            line('will not give out')
            say('talk Father', 'So they take the food')
            say('use list', 'Father lets you keep')
            say('talk writer', 'Someone in Halifax')
            save()
            # Restore also updates the automatic Continue slot immediately.
            # Save alone only updates the manual bookmark.
            say('restore', 'Game restored')
            at_store = status()
            current = source
            reload()
            assert status() == at_store, (status(), at_store)
            say('use shelter', 'Truro captain')
            wait('__gp.opts().length')
            accept()
            line('first snow')
            assert status()[4] == ['foodlist']
            # Open the older release again to make a real mid-page bookmark.
            current = args.previous.read_bytes()
            start(21)
            line('first snow')
            say('look shelter', 'shelter leaks')
            partial = status()
            save()
            say('restore', 'Game restored')
            current = source
            reload()
            assert status() == partial, (partial, status())
            say('look tracks', 'grey morning')
            assert status()[5] == []
            print(width, 'earlier saves at 20 and 21 passed')
        start(21)
        line('first snow', 'opening')
        entry = status()
        print(width, 'entry', entry)
        assert entry[:4] == ['p21', 'pwinter', 2, 0] and entry[5] == [1, 2]
        assert entry[-1] == [110, 166, 'pwinter']
        assert ev('!!__aud.snow?.().active') == painted
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if painted else [320,190])
        shot('entry')
        if painted:
            motion()
        mother = (37, 91) if painted else (128, 145)
        donald = (70, 109) if painted else (110, 160)
        targets = {
            'land': (12, 106, 'the ground', 'frozen edge'),
            'forest': (290, 44 if painted else 66, 'the forest', 'deep in snow'),
            'mother21': (*mother, 'Mother', 'rations the meal'),
            'donald21': (*donald, 'Donald', 'Donald.'),
            'me': (110, 115 if painted else 135, 'yourself', 'Kirsty MacKay')
        }
        for x, y, label, words in targets.values():
            act('look', x, y, label)
            line(words)
        if painted:
            # The roof slopes down behind the arm at the opening position.
            for y in [99, 125]:
                act('look', 110, y, 'yourself')
                line('Kirsty MacKay')
        samples = ev('ids=>ids.map(id=>__aud.tapPoint(id))', [*targets, 'shelter', 'tracks'])
        print(width, 'Look samples', samples)
        if painted:
            assert all(t.get('share') for t in samples)
        act('use', 12, 106, 'the ground')
        line('Deep snow')
        assert status() == entry
        if not args.drawing:
            act('look', 230, 178, 'the footprints')
            line('Look at your shelter')
            assert status() == entry
        hint('waist')
        hint('Look at your shelter')
        hint('Pick the eye')
        act('use', 181, 114, 'your shelter')
        line('Look at your shelter')
        act('talk', *donald, 'Donald')
        line('Donald coughs', 'cough')
        act('talk', *mother, 'Mother')
        line('gathering wood', 'mother')
        if painted:
            if not phone:
                toggle()
            cross()
            if not phone:
                toggle()
            assert status()[:-1] == entry[:-1]
        act('look', 181, 114, 'your shelter')
        line('shelter leaks', 'leaks')
        partial = status()
        assert partial[2:4] == [3, 1] and partial[5] == [2]
        hint('walked past')
        hint('Look at the footprints')
        save()
        act('look', 181, 114, 'your shelter')
        line('No houses were waiting')
        act('look', 230, 178, 'the footprints')
        line('grey morning', 'prints')
        done = status()
        assert done[2:4] == [4, 2] and done[5] == []
        if not args.drawing:
            say('restore', 'Game restored')
            assert status() == partial
            reload()
            assert status() == partial
            say('look footprints', 'grey morning')
            assert status() == done
        act('talk', *donald, 'Donald')
        line('bear on stilts')
        say('look tracks', 'An old history')
        done = status()
        save()
        onward(False)
        if not args.drawing:
            say('restore', 'Game restored')
            assert status() == done
            onward(True)
        print(width, 'passed', 'painting' if painted else 'drawing')
    except Exception:
        print(width, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        shot('failure')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--width', choices=list(HEIGHT), type=int)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--drawing', action='store_true')
    layers = ['snow','kin','wrap','girl']
    mode.add_argument('--missing', choices=layers + ['all'])
    mode.add_argument('--fallback', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest())
    missing = [args.missing] if args.missing else []
    if args.fallback or args.missing == 'all':
        missing = layers
    for name in missing:
        obj = 'shore' if name == 'girl' else 'snow21'
        pattern = rf"(const {obj}=\{{.*?this\.{name}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    if args.fallback:
        pattern = rb"(case '(?:snow|kin|wrap|hems)':image\.src=)" + AVIF
        source, count = re.subn(pattern, rb"\1'data:image/avif;base64,MA=='", source)
        assert count == len(layers)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            run(browser, args, source, width)
        browser.close()
