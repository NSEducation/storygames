"""Check 25 from 24, the spindle and root, two visits and the return to 28.

Use --previous FILE for actual bookmarks in 1.8.37, --drawing to check
that release and --missing NAME (or all) to omit a shared original.
Use --fallback to lose both formats of all three shared pictures.
"""
import json
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM
from kirsty_pictures import AVIF

SHARED = ['wrap', 'kin', 'girl']
LESSON = ['friend', 'kirsty', 'door', 'room', 'wool']


def run(browser, args, source, width):
    phone = width == 390
    painted = not (args.drawing or args.fallback or args.missing in LESSON)
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              has_touch=phone, is_mobile=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(180000)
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
        # The game ignores an advance for 180 ms from the start of each line.
        p.wait_for_timeout(210)
        if name:
            shot(name)
        hit('#box p') if phone else p.keyboard.press('Enter')
        wait('m=>__gp.msg()!==m', arg=msg)

    def act(verb, x, y, label):
        idle()
        if verb=='item':
            hit('#bar [data-v=use]')
            hit('#hot [data-id=spindle]')
        else:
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

    key = 'mt-kirsty-adv1-save'
    actions = ['use spindle on girl', 'look root', 'talk girl', 'talk girl']
    texts = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', source)[1])['25']['p']

    def check(step):
        idle()
        if painted and current == source:
            wait('i=>__aud.inside().active && __aud.inside().stage===i', arg=step)
        data = ev("""() => {
            const {scene,room,f,inv,score,notes,got,words}=__gp.S()
            return [scene,room,f.q_25,__told.untold(25),inv,score,notes,got,words]
        }""")
        assert data[:4] == ['p25','pinside',step,list(range(step+1,5))], data
        assert data[4] == (['spindle','snowshoes'] if step==3 else ['spindle'])
        assert bool(ev('__aud.tapPoint("root").share')) == (step>0)
        for obj in ['girl25','me','mother23','donald23','door','walls','chest','fire']:
            assert ev('id=>__aud.tapPoint(id).share', obj), obj
        return data

    def paragraph(i, label=None):
        wait('__gp.msg()')
        assert ev('__gp.msg()') == texts[i]
        if not args.drawing and current == source:
            if painted:
                wait('i=>__aud.inside().active && __aud.inside().stage===i', arg=i)
            area, box = cv.bounding_box(), p.locator('#box').bounding_box()
            assert area['y']+area['height']<=box['y']+1, (area,box)
        line(texts[i],label)

    def take_step(i, pointer=False):
        if pointer:
            which = 'root' if i==1 else 'girl25'
            x,y,w,h = ev('id=>__aud.inside().targets[id]',which)
            act(['item','look','talk','talk'][i],x+w/2,y+h/2,
                'the spruce root' if i==1 else 'The girl')
        else:
            command(actions[i])
        paragraph(i+1, 'pointer'+str(i) if pointer else None)
        if i==2:
            line('She ties them to your back herself.')
        if i==3:
            line('By the end of winter')
            idle()
            assert ev('__gp.scene()==="p28" && !__aud.inside().active')
            # The hunters still need the three original pictures.
            late = not (args.drawing or args.fallback or args.missing in SHARED + ['all'])
            if late:
                wait('__aud.snowshoe().active')
            if not args.drawing:
                assert ev('__aud.snowshoe().active') == late
            assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if late else [320,190])
            assert ev('__aud.step().look') == 'hunter28'
        else:
            check(i+1)

    def stationary():
        idle()
        assert not ev('__gp.motion()')
        assert cv.evaluate("""async c=>{
            const ctx=c.getContext('2d')
            const read=()=>ctx.getImageData(0,0,c.width,c.height).data
            // Require two real renders around the hold even on a slow machine.
            await new Promise(requestAnimationFrame)
            await new Promise(requestAnimationFrame)
            const first=read()
            await new Promise(r=>setTimeout(r,850))
            await new Promise(requestAnimationFrame)
            const next=read()
            return first.every((x,i)=>x===next[i])
        }""")

    def enter():
        command('talk girl')
        wait('__gp.opts().length')
        assert 'spindle' in ev('__gp.opts()[0]')
        accept()
        paragraph(0,'opening')

    current = args.previous.read_bytes() if args.previous else source
    try:
        start(24)
        line('It is moose')
        say('look toboggan','piled with meat')
        say('talk girl','kwe’')
        say('talk girl','Fàilte')
        command('talk girl')
        line('history of Pictou')
        wait('__gp.opts().length')
        accept(True)
        save()
        greeting = ev('k=>localStorage.getItem(k)', key)
        enter()
        records = []
        for i in range(4):
            saved = check(i)
            save()
            records.append((ev('k=>localStorage.getItem(k)', key), saved))
            print(width, 'saved', saved[:6])
            shot('step'+str(i))
            if i<3:
                take_step(i)
        say('restore','Game restored')
        if args.drawing:
            take_step(3)
            return
        current = source
        reload()
        if painted:
            wait('__aud.inside().active')
        assert ev('__aud.inside().active') == painted
        assert cv.evaluate('c=>c.width') == (1344 if painted else 320)
        assert check(3)==records[3][1]
        take_step(3)
        # Reload the last save from 24, then each save from 25.
        for i,(saved,expected) in enumerate([(greeting,None)]+records, -1):
            ev('([k,v])=>localStorage.setItem(k,v)', [key,saved])
            say('restore','Game restored')
            if i<0:
                assert ev('__told.untold(24)')==[]
                enter()
                assert check(0)==records[0][1]
                continue
            assert check(i)==expected
            if i==0:
                if ev('__gp.motion()'):
                    toggle()
                stationary()
                hint('watches how')
                hint('Give her a turn')
                hint('Tap your spindle')
                say('talk girl','holds out her hand')
                say('look root','don’t see')
                say('talk mother','looks at you both')
                say('talk donald','watching the door')
                assert check(0)==expected
                toggle()
                # Leave her seat, then take the next action from the walk.
                if painted:
                    p.keyboard.press('Escape')
                    p.locator('#cmdin').evaluate('e=>e.blur()')
                    p.keyboard.down('ArrowLeft')
                    try:
                        wait('__gp.xy()[0]<45')
                    finally:
                        p.keyboard.up('ArrowLeft')
                    idle()
                    assert not ev('__aud.inside().seated')
                    shot('walking')
            elif i==1:
                say('talk girl','holds out her hand')
                assert check(i)==expected
            take_step(i)
            print(width, 'resumed',i)
        # Restore one fresh save on either side of each task. Try touch
        # or the mouse with Motion off and confirm the same story progress.
        ev('([k,v])=>localStorage.setItem(k,v)', [key,greeting])
        say('restore','Game restored')
        if ev('__gp.motion()'):
            toggle()
        enter()
        for i in range(4):
            assert check(i)==records[i][1]
            if painted:
                stationary()
            save()
            take_step(i,painted)
            say('restore','Game restored')
            assert check(i)==records[i][1]
            take_step(i)
        assert not errors and not ev('__told.left.length'), errors
        print(width, 'passed')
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
    mode.add_argument('--missing', choices=LESSON + SHARED + ['all'])
    mode.add_argument('--fallback', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest())
    omitted = [args.missing] if args.missing else []
    if args.fallback or args.missing == 'all':
        omitted = SHARED
    for name in omitted:
        if name in SHARED:
            obj = 'shore' if name == 'girl' else 'snow21'
        else:
            obj = 'inside23' if name in ('room', 'wool') else 'spindle25'
        pattern = rf"(const {obj}=\{{.*?this\.{name}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    if args.fallback:
        pattern = rb"(case '(?:kin|wrap|hems)':image\.src=)" + AVIF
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
