"""Check the two paragraphs at the blanket door and later visits to the room.

Use --drawing for 1.8.35, --previous FILE for an older save or --missing NAME
to omit an original. Use --missing all to try all five shared substitutes,
or --fallback to check the drawing when neither format can load.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM
from kirsty_pictures import AVIF

SHARED = ['visitors', 'loadSled', 'wrap', 'kin', 'girl']
ROOM_ART = ['room', 'wool', 'part', 'mother']


def run(browser, args, source, width):
    phone = width == 390
    painted = not (args.drawing or args.fallback or args.missing in ROOM_ART)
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
        command('use door')
        wait('__gp.opts().length')
        accept()
        wait('__gp.scene()==="p23"')
        line('You stay in', 'hear')
        idle()
        shot('entry')

    def state():
        idle()
        return ev("""() => {
            const {scene,room,score,f,inv,notes,got,words}=__gp.S()
            return [scene,room,score,f.q_23,__told.untold(23),inv,notes,got,words,__gp.xy()]
        }""")

    def pixels(area):
        # A sample of the canvas itself, before controls or text are overlaid.
        return cv.evaluate("""(c, [x,y,w,h]) => {
            const k=c.width/320, a=c.getContext('2d').getImageData(x*k,y*k,w*k,h*k).data
            let n=0
            for (const byte of a) n=(Math.imul(31,n)+byte)>>>0
            return n
        }""", area)

    def changes():
        on = ev('__gp.motion()')
        areas = [[99,115,16,24], [100,49,36,52], [31,108,14,17]]
        result = ev("""async areas => {
            const c=document.querySelector('#cv'),g=c.getContext('2d'),k=c.width/320
            const read=([x,y,w,h])=>g.getImageData(x*k,y*k,w*k,h*k).data
            const a=areas.map(read),changed=areas.map(()=>false)
            for(let i=0;i<5;i++) {
                await new Promise(resolve=>setTimeout(resolve,230))
                areas.forEach((r,j)=>{
                    if(read(r).some((v,i)=>v!==a[j][i])) changed[j]=true
                })
            }
            return changed
        }""", areas)
        print(width, 'Motion', on, 'fire, smoke and Donald', result)
        assert result == [on]*3

    def cross():
        hit('#bar [data-v=walk]')
        if not phone:
            p.keyboard.down("ArrowDown")
            try:
                wait("__gp.hero().y>180")
            finally:
                p.keyboard.up("ArrowDown")
            idle()
        for key, target, test in [('ArrowRight', 295, 'x>288'), ('a', 27, 'x<31')]:
            if phone:
                b = cv.bounding_box()
                cdp = ctx.new_cdp_session(p)
                pt = dict(x=b['x']+target*b['width']/320, y=b['y']+181*b['height']/190)
                cdp.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[pt]))
            else:
                p.keyboard.down(key)
            try:
                wait('()=>{const {x}=__gp.hero();return '+test+'}')
            finally:
                if phone:
                    cdp.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                    cdp.detach()
                else:
                    p.keyboard.up(key)
            idle()
        # Aiming directly at the flames has to stop at the near rim.
        ev('__gp.tap(108,150)')
        idle()
        x,y,_=ev('__gp.xy()')
        print(width,'nearest step to the hearth',x,y)
        assert 99 <= x <= 120 and y >= 173

    def check_door(name):
        wait('__gp.msg()')
        assert 'Mother lifts' in ev('__gp.msg()')
        assert ev('__gp.S().score') == 6 and ev('__told.untold(23)') == []
        p.wait_for_timeout(300)
        if not args.drawing:
            assert ev('__aud.inside().open')
            screen = cv.bounding_box()
            text = p.locator('#box').bounding_box()
            assert text['y'] >= screen['y'] + screen['height']*(1 if phone else .79)-1
            assert pixels(door) != closed
        line('Mother lifts', name)
        line('It is moose', 'first')
        idle()
        assert state()[:5] == ['p24', 'pwinter', 7, 1, []]
        assert cv.evaluate('c=>c.width') == (1344 if ev('__aud.greeting?.().active') else 320)

    current = args.previous.read_bytes() if args.previous else source
    try:
        arrive()
        if args.previous:
            print('Earlier game', sha256(current).hexdigest())
            partial = state()
            save()
            say('restore', 'Game restored')
            current = source
            reload()
            assert state() == partial
        if painted:
            wait('__aud.inside().active')
        entry = state()
        print(width, 'entry', entry[:6], entry[-1])
        assert entry[:5] == ['p23', 'pinside', 5, 0, [1]]
        assert ev('__aud.people().map(h=>h.id)') == ['mother23','donald23']
        assert bool(ev('__aud.inside?.().active')) == painted
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if painted else [320,190])
        door = [256,65,29,45] if painted else [241,75,45,65]
        closed = pixels(door)
        if painted:
            assert ev('__gp.motion()') != phone
            changes()
            toggle()
            changes()
            if phone:
                toggle()
            cross()
            if not phone:
                toggle()
            assert not ev('__aud.inside().open') and pixels(door) == closed
            act('talk', 22, 101, 'Donald')
            line('watching the door')
            for x,y,target,reply in [
                (61, 92, 'yourself', 'Kirsty MacKay'),
                (176, 40, 'Mother', 'Mother.'),
                (40, 100, 'the sea chest', 'sea chest from home'),
                (120, 66, 'the fire', 'fire smokes'),
                (112, 152, 'the fire', 'fire smokes'),
                (242, 85, 'the blanket door', 'blanket'),
                (49, 40, 'the walls', 'rough camps'),
                (22, 98, 'Donald', 'Donald.')]:
                act('look',x,y,target)
                line(reply)
        hint('Someone is outside')
        hint('Talk to Mother')
        hint('Pick the speech bubble')
        say('look smoke','fire smokes')
        say('look door','blanket')
        say('look walls','rough camps')
        say('look chest','sea chest')
        say('talk donald','watching the door')
        if not args.drawing:
            partial = state()
            save()
            if painted:
                act('talk', 175, 42, 'Mother')
            else:
                command('talk mother')
            check_door('reveal')
            # TOLD still contains the second paragraph until the save is restored.
            say('restore', 'Game restored')
            assert state() == partial
            assert pixels(door) == closed
            if not args.previous:
                reload()
                if painted:
                    wait('__aud.inside().active')
                assert state() == partial
            assert pixels(door) == closed
            hit('#bar [data-v=menu]')
            for _ in range(2):
                hit('#box [data-a=tsize]')
            hit('#box [data-a=close]')
            assert ev('__gp.fs()') == 2
            if ev('__gp.motion()'):
                toggle()
        command('talk to mother')
        check_door('reveal' if args.drawing else 'largest')
        say('look toboggan','piled with meat')
        say('talk girl','kwe')
        say('talk girl','Fàilte')
        command('talk girl')
        line('history of Pictou')
        wait('__gp.opts().length')
        assert 'spindle' in ev('__gp.opts()[0]')
        accept()
        line('set it turning','spindle')
        idle()
        shot('inside25')
        assert ev('__aud.people().map(h=>h.id)') == ['mother23','donald23','girl25']
        assert not ev('__aud.tapPoint("root").share')
        lesson = ev('__aud.inside().lesson && __aud.inside().active')
        if not args.drawing:
            # The lesson can also use the spare family and walking sheets.
            assert bool(lesson) == (not args.fallback and args.missing not in ('room','wool'))
        cord = ev('__aud.inside().targets.root') if lesson else [208,147,35,6]
        assert cv.evaluate('c=>c.width') == (1344 if lesson else 320)
        absent = pixels(cord)
        save()
        say('look root','don’t see')
        command('use spindle on girl')
        line('Her first thread','thread')
        idle()
        shot('root')
        if not args.drawing:
            assert ev('__aud.tapPoint("root").share') and pixels(cord) != absent
            say('restore', 'Game restored')
            assert not ev('__aud.tapPoint("root").share') and pixels(cord) == absent
            say('use spindle on girl', 'Her first thread')
            assert pixels(cord) != absent
        say('look root','thin cords')
        say('talk girl','small snowshoes')
        line('ties them')
        say('talk girl','She tells you her name')
        line('By the end','hunting')
        say('look hunter','food')
        say('talk neighbour','our land')
        command('talk father')
        wait('__gp.opts().length')
        accept()
        wait('__gp.scene()==="p29" && !__gp.carding() && __gp.room()==="pinside" && __gp.msg()')
        if 'quiet pause' in ev('__gp.msg()'): line('quiet pause')
        line('company’s','night')
        idle()
        shot('inside29')
        # A missing visitor or a torn lifting pose at 23 does not affect
        # the closed shelter at 29. The room, blanket and walk are shared.
        night = not args.drawing and not set(args.omitted) & {'room','wool','girl'}
        if night:
            wait('__aud.inside().night && __aud.inside().active')
            assert ev('__aud.inside().seated')
        assert bool(ev('__aud.inside().active')) == night
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if night else [320,190])
        assert ev('__aud.people().map(h=>h.id)') == ['donald23','father29']
        assert not ev('__aud.tapPoint("root").share')
        say('talk donald','Donald is asleep.')
        say('talk father','Who gave')
        line('King')
        line('very late')
        say('look fire','Seanmhair')
        line('Crown')
        wait('__gp.scene()==="p32"')
        assert not errors and not ev('__told.left.length'), errors
        print(width,'passed')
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
    mode.add_argument('--missing', choices=ROOM_ART + SHARED + ['all'])
    mode.add_argument('--fallback', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest())
    args.omitted = [args.missing] if args.missing else []
    if args.fallback or args.missing == 'all':
        args.omitted = SHARED
    for name in args.omitted:
        if name in ROOM_ART:
            obj = 'inside23'
        elif name in ('loadSled', 'visitors'):
            obj = 'woods22'
        else:
            obj = 'shore' if name == 'girl' else 'snow21'
        pattern = rf"(const {obj}=\{{.*?this\.{name}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    if args.fallback:
        pattern = rb"(case '(?:visitors|loadSled|kin|wrap|hems)':image\.src=)" + AVIF
        source, count = re.subn(pattern, rb"\1'data:image/avif;base64,MA=='", source)
        assert count == len(SHARED)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            run(browser, args, source, width)
        browser.close()
