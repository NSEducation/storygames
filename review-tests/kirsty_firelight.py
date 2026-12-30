"""Check both returns to 29, the separate map and the note before spring.

Use --previous FILE to make the two bookmarks in 1.8.41. A single sheet
can be damaged with --missing NAME or held until after the choice with
--late NAME. Only local assets are used and Chromium stays muted.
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


def run(browser, args, source, width):
    phone = width == 390
    painted = not args.missing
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
        hit(f"#bar [data-v={verb}]")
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

    story = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', source)[1])
    def walk_across():
        # Chrome may redirect touches close to the canvas edge to the bag.
        idle()
        hit('#bar [data-v=walk]')
        b = cv.bounding_box()
        inputs = ctx.new_cdp_session(p)
        try:
            for x, direction in [(33, -1), (285, 1)]:
                start = ev('__gp.xy()[0]')
                point = dict(x=b['x'] + x*b['width']/320, y=b['y'] + 184*b['height']/190)
                inputs.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[point]))
                try:
                    assert ev('__gp.holding()'), (x, start)
                    wait('([x,d])=>(__gp.xy()[0]-x)*d>10', arg=[start, direction], timeout=15000)
                finally:
                    inputs.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                assert not ev('__gp.holding()')
        finally:
            inputs.detach()
        idle()

    def motion(expected):
        idle()
        assert ev('__gp.motion()') == expected
        changed = cv.evaluate("""async c=>{
            const ctx=c.getContext('2d')
            const read=()=>ctx.getImageData(0,0,c.width,c.height).data
            await new Promise(requestAnimationFrame)
            await new Promise(requestAnimationFrame)
            const first=read()
            await new Promise(r=>setTimeout(r,780))
            await new Promise(requestAnimationFrame)
            const next=read()
            return first.some((x,i)=>x!==next[i])
        }""")
        assert changed == expected

    paper = story['29']['p']

    def snow(which):
        line(story['28']['p'][0])
        say('look hunter', story['28']['p'][1])
        say('talk neighbour', story['28']['p'][2])
        command(['talk father','use trail'][which])
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [story['28']['c'][which], 'Not yet']
        accept()
        wait('__gp.msg() && !__gp.carding()')

    def checkpoint(k):
        idle()
        state = ev("""()=>{
          const {scene,room,f,score,inv,got,notes,words}=__gp.S()
          return [scene,room,f.q_29,f.qa_29,f.qt_29,__told.untold(29),
                  score,inv,got,notes,words,f.qh_29]
        }""")
        assert state[:6] == ['p29','pinside',k,1,3 if k else 0,
                             [4,'f'] if k else [1,2,3,4,'f']], state
        assert ev('__aud.people().map(s=>s.id)') == ['donald23','father29']
        assert ev('__aud.step().look || __aud.step().talk') == ('fire' if k else 'father29')
        if current == source:
            if args.late and not ev('__aud.inside().active'):
                ev('finishSheet()')
            if painted:
                wait('__aud.inside().active')
            assert ev('__aud.inside().active') == painted
            assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if painted else [320,190])
            assert not ev('__aud.snowshoe().active || __aud.inside().open || __gp.S().f.k29note')
        return state

    def timed(k):
        # A manual Save goes to a different slot. Check what Continue will read.
        p.wait_for_timeout(3450)
        wait("""k=>{
          const data=JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto')))
          return data.S.scene==='p29' && data.S.f.st_p29 && data.S.f.q_29===k
        }""", arg=k, timeout=45000)

    def talk(visual=False):
        for i in [1,2,3]:
            wait('__gp.msg()')
            if visual:
                wait('i=>__aud.inside().stage===i',arg=i)
                adult, child = ev('[__aud.inside().adult,__aud.inside().child]')
                if i < 3:
                    assert (adult, child) == ((0,1) if i == 1 else (1,0))
                else:
                    shot('question')
                    wait('__aud.inside().adult===2')
                    if ev('__gp.motion()'):
                        wait('__aud.inside().child===0')
                    else:
                        assert child == 1
            line(paper[i], f'words{i}')
        idle()

    def memory(score):
        wait('__gp.msg()')
        assert ev('__told.untold(29)') == ['f']
        if painted:
            wait('__aud.inside().child===2')
        line(paper[4], 'memory')
        wait('__gp.msg()')
        assert ev('__gp.scene()') == 'p29'
        assert ev('__told.untold(29)') == [] and ev('__gp.S().f.k29note') == 1
        assert ev('n=>__gp.S().notes.filter(t=>t===n).length', story['29']['hnote']) == 1
        line(story['29']['hnote'],'note')
        line(story['32']['p'][0],'spring')
        idle()
        assert ev('[__gp.scene(),__gp.S().score,!!cv.onclick]') == ['p32',score,False]

    current = args.previous.read_bytes() if args.previous else source
    try:
        start(28)
        snow(0)
        line(paper[0], 'first')
        early = checkpoint(0)
        assert early[6] == 5
        save()
        timed(0)
        print(width,'early',sha256(current).hexdigest(),early[:7])
        # Make the second checkpoint after Donald and the long pause,
        # still in the previous game when supplied.
        say('talk donald','Donald is asleep.')
        command('talk father')
        talk()
        late = checkpoint(1)
        assert late[6] == 6
        timed(1)
        current = source
        reload()
        assert checkpoint(1) == late
        shot('continued')
        command('look fire')
        memory(8)
        say('restore','Game restored')
        assert checkpoint(0) == early
        timed(0)
        reload()
        assert checkpoint(0) == early
        if painted:
            for key in ('me','father29','donald23','fire','walls','chest','door'):
                assert ev('k=>__aud.tapPoint(k).share',key), key
            for x,y,label,text in [
                (265,96,'yourself','Kirsty MacKay'),
                (190,72,'Father','Father.'),
                (47,151,'Donald','Donald.'),
                (109,134,'the fire','fire smokes'),
                (114,71,'the fire','fire smokes'),
                (257,46,'the blanket door','blanket'),
                (47,110,'the sea chest','sea chest from home'),
                (44,35,'the walls','rough camps')]:
                act('look',x,y,label)
                line(text)
            motion(not phone)
            toggle()
            motion(phone)
            if phone:
                walk_across()
            else:
                p.locator('#cmdin').evaluate('e=>e.blur()')
                p.keyboard.down('ArrowLeft')
                try:
                    wait('__gp.xy()[0]<142')
                finally:
                    p.keyboard.up('ArrowLeft')
            act('talk',47,151,'Donald')
            line('Donald is asleep.','sleeping')
        hint('question that will not wait')
        hint('Talk to Father')
        hint('Pick the speech bubble')
        if painted:
            act('talk',190,72,'Father')
        else:
            command('talk father')
        talk(painted)
        assert checkpoint(1)==late
        save()
        hint('Lie awake')
        hint('Look at the fire')
        hint('Pick the eye')
        if painted:
            act('look',109,133,'the fire')
        else:
            command('look fire')
        memory(8)
        # The history note in the notebook must not suppress this visit.
        command('teacher')
        hit('#box [data-a=c_p28]')
        snow(0)
        line(paper[0], 'repeat')
        assert checkpoint(0)[6] == 8
        command('talk father')
        talk(painted)
        assert checkpoint(1)[6] == 8
        command('look fire')
        memory(8)
        command('teacher')
        hit('#box [data-a=c_p28]')
        snow(1)
        line(story['31']['p'][0],'shore')
        say('look map', story['31']['p'][1])
        say('look map', story['31']['p'][2])
        line(story['31']['hnote'],'treaties')
        line(story['32']['p'][0])
        idle()
        assert ev('__gp.S().score') == 11
        say('restore','Game restored')
        assert checkpoint(1)==late
        command('look fire')
        memory(8)
        print(width,'passed',args.missing or args.late or 'painting')
    except Exception:
        print(width,errors,ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        shot('failure')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    sheets = dict(room='inside23', wool='inside23', girl='shore',
                  father='firelight29', children='firelight29')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--width', choices=list(HEIGHT), type=int)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--missing', choices=sheets)
    mode.add_argument('--late', choices=sheets)
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest())
    key = args.missing or args.late
    if key:
        head, tail = source.split(f'const {sheets[key]}={{'.encode())
        prefix = f'this.{key}.src='.encode()
        before, data = tail.split(prefix,1)
        assert data.startswith(b"'data:image/webp;base64,")
        if args.late:
            prefix = b'window.finishSheet=()=>'+prefix
        else:
            data = b"'data:image/webp;base64,MA=="+data[data.index(b"'",1):]
        source = head+f'const {sheets[key]}={{'.encode()+before+prefix+data
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            run(browser, args, source, width)
        browser.close()
