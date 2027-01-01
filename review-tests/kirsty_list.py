"""Test the playable storehouse using local files and ordinary game inputs.

Use --missing desk (or another part) to test the fallback. Use --drawing on
a release before the painting. The routes into the store, history and all three
answers also have checks in kirsty_shell.py, kirsty_history.py and kirsty_winter.py.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM
from kirsty_spruce import SIZES, check_panel, set_size


def run(browser, args, source, width):
    phone = width == 390
    painted = not args.drawing and args.missing in (None, 'girl', 'people')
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
                return route.fulfill(body=source, content_type='text/html; charset=utf-8')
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
    picture = None

    def shot(name):
        if args.capture:
            p.screenshot(path=args.capture / f'{width}-{name}.png')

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
        if not args.drawing and ev('__gp.scene()') == 'p20':
            check_panel(p, picture, rotate=name == 'captain')
        if name:
            shot(name)
        if name == 'copy' and painted:
            assert ev('__aud.store().phase') == 'lift'
            assert ev('__gp.xy()') == [146, 158, 'pstore']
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
            return [scene,room,score,f.q_20,inv,__told.untold(20),notes,got,__gp.xy()]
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
                const regions = [[0,0,320,190],[82,95,37,20],[158,9,85,58],[19,89,34,50]]
                const sample = () => regions.map(([x,y,w,h])=>g.getImageData(x*k,y*k,w*k,h*k).data)
                const base=sample(), changes = regions.map(()=>0)
                // Donald sometimes rests between gestures. Allow that pause.
                for (let i=0; i<4 || (i<24 && __gp.motion() && changes.includes(0)); i++) {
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
            print(width, 'Motion', on, 'all, quill, air, counting', changes)
            assert all(changes) if on else not any(changes)

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        set_size(p, hit, args.size)
        command('teacher')
        hit('#box [data-a=c_p20]')
        line('will not give out', 'opening')
        entry = status()
        picture = cv.bounding_box()
        print(width, 'entry', entry)
        assert entry[:6] == ['p20', 'pstore', 2, 0, [], [1, 2, 'f']]
        assert entry[-1] == [200, 170, 'pstore']
        assert ev('!!__aud.store?.().active') == painted
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if painted else [320,190])
        shot('entry')
        if painted:
            motion()
            targets = {
                'list': (109, 116, 'the list', 'A list of every single thing'),
                'store': (83, 40, 'the storehouse', 'company’s storehouse'),
                'path': (303, 109, 'the path into the woods', 'Truro is a long walk'),
                'sacks': (43, 120, 'the sacks and barrels', 'Food from'),
                'shelters': (200, 84, 'your shelter', 'No houses were waiting'),
                'father20': (160, 77, 'Father', 'Father.'),
                'mother20': (65, 89, 'Mother', 'Mother.'),
                'donald20': (29, 113, 'Donald', 'Donald.'),
                'writer20': (104, 92, 'An old man with the list', 'writing it all down'),
                'girls20': (273, 87, 'Some of the girls', 'Some of the girls'),
                'me': (200, 123, 'yourself', 'Kirsty MacKay')
            }
            for x, y, label, words in targets.values():
                act('look', x, y, label)
                line(words)
            samples = ev('ids=>ids.map(id=>__aud.tapPoint(id))', list(targets))
            print(width, 'Look samples', samples)
            assert all(t.get('share') for t in samples)
            assert status() == entry
            if not phone:
                toggle()
            assert not ev('__gp.motion()')
            cross()
            if not phone:
                toggle()
            assert status()[:-1] == entry[:-1]
            act('talk', 65, 89, 'Mother')
            line('looks at Donald', 'mother')
            act('talk', 29, 113, 'Donald')
            line('counting the barrels', 'donald')
        hint('Father has news')
        hint('Talk to Father')
        act('talk', *((160, 77) if painted else (176, 142)), 'Father')
        line('So they take the food', 'father')
        assert status()[2:6] == [3, 1, [], [2, 'f']]
        hint('Every single thing')
        hint('Take a copy')
        act('use', *((109, 116) if painted else (122, 136)), 'the list')
        line('Father lets you keep', 'copy')
        kept = status()
        assert kept[2:6] == [6, 2, ['foodlist'], [2, 'f']], kept
        shot('kept')
        if painted:
            act('look', 109, 116, 'the list')
            line('A list of every single thing')
        hit('#bar [data-v=look]')
        hit('#hot [data-id=foodlist]')
        line('A copy of the list')
        command('save')
        line('Game saved')
        hint('old man')
        act('talk', *((104, 92) if painted else (138, 146)), 'An old man with the list')
        line('Someone in Halifax', 'writer')
        assert status()[2:6] == [7, 3, ['foodlist'], ['f']]
        command('restore')
        line('Game restored')
        assert status() == kept
        command('talk writer')
        line('Someone in Halifax')
        command('talk girls')
        line('Truro captain', 'captain')
        wait('__gp.opts().length')
        assert ev('__gp.opts()[1]') == 'Not yet'
        if not args.drawing:
            check_panel(p, picture, rotate=True)
            assert ev('document.activeElement.dataset.a') == 'o0'
            p.keyboard.press('Tab')
            assert ev('document.activeElement.dataset.a') == 'o1'
            assert cv.bounding_box() == picture
        hit('#box [data-a=o1]')
        read = status()
        assert read[2:6] == [7, 3, ['foodlist'], []] and len(read[6]) == 1
        command('use list')
        line('Every single thing is written down')
        assert status()[:-1] == read[:-1]
        print(width, 'storehouse passed', 'drawing' if not painted else 'painting')
    except Exception:
        print(width, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        shot('failure')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', choices=SIZES, default='normal', help='Reading size in the game menu')
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--width', choices=list(HEIGHT), type=int)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--drawing', action='store_true')
    mode.add_argument('--missing', choices=['yard','desk','folk','copy','girl','people'])
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest())
    if args.missing:
        obj = {'girl':'shore','people':'belowDeck'}.get(args.missing,'store20')
        pattern = rf"(const {obj}=\{{.*?this\.{args.missing}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            run(browser, args, source, width)
        browser.close()
