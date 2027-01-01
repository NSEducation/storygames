"""Check the first meeting at the trees using local Chromium and Playwright.

Pass --drawing with the 1.8.34 game, --previous FILE to bring forward its
bookmarks, or --missing NAME (or all) to try the spare paintings.
Use --fallback to exercise the drawing if neither format works.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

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
        assert not errors and not ev('__told.left.length'), errors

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

    def arrive():
        start(21)
        line('first snow')
        say('look shelter', 'shelter leaks')
        say('look tracks', 'grey morning')
        command('use tracks')
        wait('__gp.opts().length')
        accept()
        wait('__gp.scene()==="p22"')
        idle()

    def state():
        idle()
        return ev("""() => {
            const {scene, room, score, f, inv, notes, got, words} = __gp.S()
            return [scene, room, score, f.q_22, __told.untold(22), inv, notes, got, words, __gp.xy()]
        }""")

    def motion(reveal=False):
        # Test the movement in the actual canvas, leaving the words on screen.
        on = ev('__gp.motion()')
        changes = ev("""async reveal => {
            // Start with the first paint after the text appears.
            await new Promise(requestAnimationFrame)
            const c=document.querySelector('#cv'), g=c.getContext('2d'), k=c.width/320
            const areas=reveal ? [[169,84,24,30],[207,65,30,36]] :
                                 [[0,0,320,190],[35,42,85,49],[276,5,23,33],[242,95,13,30]]
            const sample=()=>areas.map(([x,y,w,h])=>g.getImageData(x*k,y*k,w*k,h*k).data)
            const base=sample(), diff=areas.map(()=>0)
            for(let i=0;i<8;i++){
                await new Promise(r=>setTimeout(r,240))
                sample().forEach((arr,j)=>{
                    let n=0
                    for(let a=0;a<arr.length;a+=4){
                        if(arr[a]!==base[j][a] || arr[a+1]!==base[j][a+1] ||
                           arr[a+2]!==base[j][a+2])n++
                    }
                    diff[j]=Math.max(n,diff[j])
                })
            }
            return diff
        }""", reveal)
        print(width, 'Motion', on, 'visitors' if reveal else 'all, snow, smoke, fire', changes)
        assert all(changes) if on else not any(changes)

    def last_mark():
        # Read the last impression and a patch inside the load. Keep the
        # print intact when both visitors and the toboggan first appear.
        return cv.evaluate('''async c => {
            await new Promise(requestAnimationFrame)
            const g = c.getContext('2d')
            const sample = (...area) => Array.from(g.getImageData(...area).data)
            return c.width === 320
                ? [sample(180,168,9,5), sample(225,171,10,4)]
                : [sample(700,723,36,24), sample(950,705,70,18)]
        }''')

    def reveal(command_text=None, name='reveal'):
        if not args.drawing:
            mark, snow = last_mark()
        if command_text:
            command(command_text)
        else:
            # Check opposite edges of the last impression, close to the eighth.
            x, y = ((161, 176) if phone else (175, 180)) if painted else (193, 172)
            act('look', x, y, 'the end of the tracks')
        wait('__gp.msg()')
        if painted:
            motion(True)
        assert 'At the end of the tracks' in ev('__gp.msg()'), ev('__gp.msg()')
        assert ev('__gp.S().score') == 7
        assert ev('__told.untold(22)') == []
        assert ev('__aud.people().map(h=>h.id)') == ['woman22', 'girl22']
        assert ev('!__aud.tapPoint("end").share')
        if painted:
            for who in ['woman22', 'girl22']:
                assert ev('id=>__aud.tapPoint(id).share', who)
        if not args.drawing:
            after, load = last_mark()
            assert mark == after, 'The last impression was covered'
            assert load != snow, 'The load did not appear beside the visitors'
            if painted:
                assert ev('__gp.xy()') == [134, 163, 'pwoods']
            area = cv.bounding_box()
            box = p.locator('#box').bounding_box()
            print(width, name, 'text size', ev('__gp.fs()'), 'box', box)
            if phone:
                assert area['y']+area['height'] <= box['y']+1
            else:
                assert box['y']+box['height'] <= area['y']+area['height']*65/190
            if phone:
                p.set_viewport_size(dict(width=568, height=320))
                wait("document.querySelector('#cv').getBoundingClientRect().right + 5 <= "
                     "document.querySelector('#box').getBoundingClientRect().left")
                shot(name + '-landscape')
                p.set_viewport_size(dict(width=568, height=481))
                wait("document.querySelector('#cv').getBoundingClientRect().bottom + 5 <= "
                     "document.querySelector('#box').getBoundingClientRect().top")
                shot(name + '-below')
                p.set_viewport_size(dict(width=width, height=HEIGHT[width]))
        line('At the end of the tracks', name)
        line('It is moose', 'welcome' if name == 'reveal' else None)
        idle()
        assert ev('__gp.scene()') == 'p24' and ev('__gp.S().score') == 8
        assert not ev('__aud.woods?.().active') and cv.evaluate('c=>c.width') == (1344 if ev('__aud.greeting?.().active') else 320)
        if not args.drawing:
            # Room 24 still uses the original walk, wrap and load.
            shared = args.fallback or args.missing in ('girl', 'wrap', 'loadSled', 'all')
            assert ev('__aud.greeting().active') == (not shared)

    current = source
    try:
        if args.previous:
            current = args.previous.read_bytes()
            print('Previous SHA-256', sha256(current).hexdigest())
            arrive()
            say('use tracks', 'The prints lead')
            partial = state()
            save()
            say('restore', 'Game restored')
            current = source
            reload()
            if painted:
                wait('__aud.woods().active')
            assert state() == partial, (state(), partial)
            say('look tracks', 'An old history')
            reveal('look end', 'continued')
        arrive()
        if phone and not args.drawing:
            # The route from the store puts the list in slot one. On a
            # touchscreen that used to divert tap three to the bag.
            ev("__gp.give('foodlist')")
            assert p.locator('#hot [data-id=foodlist]').is_visible()
        entry = state()
        print(width, 'entry', entry[:6], entry[-1])
        assert entry[:5] == ['p22', 'pwoods', 5, 0, [0, 1]]
        assert entry[-1] == [40, 170, 'pwoods']
        assert bool(ev('__aud.woods?.().active')) == painted
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if painted else [320,190])
        assert ev('__aud.people()') == []
        shot('entry')
        if painted:
            act('look', 40, 120, 'yourself')
            line('Kirsty MacKay')
            marks = [(15,180), (35,176), (57,182), (78,174), (100,181),
                     (120,171), (141,175), (155,164), (171,175)]
            for x, y in marks:
                act('look', x, y, 'the tracks')
                line('Follow the tracks.')
            # Keep the old drawing's sixth mark within reach above the new centre.
            act('look', 118, 166, 'the tracks')
            line('Follow the tracks.')
        if args.drawing:
            command('look tracks')
            p.wait_for_timeout(450)
            idle()
            print('1.8.34 LOOK TRACKS is silent')
            command('use tracks')
            line('The prints lead', 'tracks')
            idle()
            shot('end')
            say('look at the end of the tracks', 'An old history')
            reveal('look end')
            return
        if painted:
            assert ev('__gp.motion()') != phone
            motion()
            if not phone:
                toggle()
                motion()
            cross()
            toggle()
            assert ev('__gp.motion()')
            if phone:
                motion()
            # An automatic approach also has to work from the left edge.
            assert state()[:-1] == entry[:-1]
            say('look myself', 'Kirsty MacKay')
        x, y = (266, 100) if painted else (232, 134)
        act('look', x, y, 'your neighbour’s shelter')
        line('Your neighbour’s shelter.')
        act('look', 60, 70, 'the trees')
        line('The edge of the trees.')
        act('look', 191, 150, 'the end of the tracks')
        line('lead on, toward')
        for cmd in ['look tracks', 'look footprints']:
            say(cmd, 'Follow the tracks.')
        say('look at the end of the tracks', 'lead on, toward')
        assert state()[:-1] == entry[:-1]
        hint('The prints lead')
        hint('Follow the tracks')
        hint('Pick the hand')
        save()
        say('follow the tracks', 'The prints lead')
        assert state()[2:5] == [6, 1, [1]]
        say('restore', 'Game restored')
        assert state()[:-1] == entry[:-1]
        act('use', 120, 171, 'the tracks')
        line('The prints lead', 'tracks')
        partial = state()
        assert partial[2:5] == [6, 1, [1]]
        assert ev('__aud.people()') == []
        shot('end')
        say('look tracks', 'An old history')
        if painted:
            act('look', 162, 165, 'the tracks')
            line('An old history')
        say('use tracks', 'Look at the end of the tracks.')
        assert state() == partial
        save()
        reveal()
        # An older TOLD set in the same browser must not spoil the reveal.
        say('restore', 'Game restored')
        assert state() == partial, (state(), partial)
        reload()
        assert state() == partial, (state(), partial)
        assert ev('__aud.people()') == []
        hit('#bar [data-v=menu]')
        for _ in range(2):
            hit('#box [data-a=tsize]')
        hit('#box [data-a=close]')
        assert ev('__gp.fs()') == 2
        toggle()
        reveal('look at the end of the tracks', 'largest')
        say('look toboggan', 'piled with meat')
        say('talk girl', 'kwe')
        say('talk girl', 'Fàilte')
        idle()
        print(width, 'passed', 'painting' if painted else 'fallback', ev('__gp.S().score'))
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
    layers = ['wood', 'visitors', 'loadSled', 'wrap', 'girl']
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
        obj = 'shore' if name == 'girl' else 'snow21' if name == 'wrap' else 'woods22'
        pattern = rf"(const {obj}=\{{.*?this\.{name}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    if args.fallback:
        pattern = rb"(image\.src='data:image/avif;base64,)[^']+"
        source, count = re.subn(pattern, rb'\g<1>MA==', source)
        assert count == len(layers)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            run(browser, args, source, width)
        browser.close()
