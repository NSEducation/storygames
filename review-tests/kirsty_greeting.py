"""Check the handover, the two greetings and five points to save in 24.

Use --previous FILE for bookmarks made in 1.8.36, --drawing to record that
version, or --missing NAME (or all) for damaged originals.
Use --fallback to break both encodings of the exchange. No external requests.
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

    key = 'mt-kirsty-adv1-save'
    actions = [('look toboggan', 'piled with meat'),
               ('talk girl', 'kwe’'), ('talk girl', 'Fàilte')]
    choices = ['Show the girl Seanmhair’s spindle',
               'Try to ask her what this place is called', 'Hide behind Mother']
    unread = [[1, 2, 'f'], [1, 2, 'f'], [2, 'f'], ['f'], []]

    def state():
        idle()
        return ev("""() => {
            const {scene,room,score,f,inv,notes,got,words}=__gp.S()
            return [scene,room,score,f.q_24,__told.untold(24),inv,notes,got,words,__gp.xy()]
        }""")

    def check(i):
        data = state()
        assert data[:5] == ['p24', 'pwinter', 2+min(i,3), min(i,3), unread[i]], data
        assert data[5] == ['spindle']
        assert len(data[6]) == int(i==4), data[6]
        return data

    def caption():
        if not args.drawing:
            area = cv.bounding_box()
            box = p.locator('#box').bounding_box()
            assert area['y']+area['height'] <= box['y']+1, (area,box)

    def offer(text, index, decline=True, first=False):
        command(text)
        if first:
            line('history of Pictou', 'history')
        wait('__gp.msg() || __gp.opts().length')
        assert ev('__gp.opts()') == [choices[index], 'Not yet'], ev('[__gp.msg(),__gp.opts()]')
        if not args.drawing and current == source:
            caption()
            assert p.locator('#box').evaluate('b=>b.scrollHeight<=b.clientHeight+1')
        assert ev('document.activeElement.dataset.a') == 'o0'
        accept(decline)

    def save_points():
        # TEACHER is a shortcut. Supply only the spindle from the earlier chapter.
        start(24)
        wait('__gp.msg()')
        if not args.drawing and not args.previous:
            caption()
        line('It is moose', 'offer')
        idle()
        ev("__gp.give('spindle')")
        records = []
        for i in range(5):
            data = check(i)
            save()
            records.append((ev('k=>localStorage.getItem(k)', key), data))
            print(width, 'saved', i, data[:6], data[-1])
            if i < 3:
                command(actions[i][0])
                line(actions[i][1], ('load','hello','reply')[i])
            elif i == 3:
                offer('talk girl', 0, first=True)
        # Restore writes the saved position to the automatic Continue slot.
        say('restore', 'Game restored')
        return records

    def advance(i):
        if i < 3:
            say(*actions[i])
        else:
            offer('talk mother', 2, first=i==3)
        check(min(i+1,4))

    def stationary():
        # No animation should run during an idle pause with motion off.
        idle()
        assert not ev('__gp.motion()')
        same = cv.evaluate("""async c => {
            const ctx=c.getContext('2d')
            const read=()=>ctx.getImageData(0,0,c.width,c.height).data
            await new Promise(requestAnimationFrame)
            const first=read()
            await new Promise(r=>setTimeout(r,850))
            const read2=read()
            return first.every((x,i)=>x===read2[i])
        }""")
        assert same

    current = args.previous.read_bytes() if args.previous else source
    try:
        records = save_points()
        if args.drawing:
            reload()
            print(width, 'older Continue, unread', ev('__told.untold(24)'))
            return
        if args.previous:
            print('Earlier saves', sha256(current).hexdigest())
        current = source
        reload()
        if painted:
            wait('__aud.greeting().active')
        assert check(4) == records[4][1]
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if painted else [320,190])
        assert bool(ev('__aud.greeting().active')) == painted
        assert ev('__aud.people().map(h=>h.id)') == ['mother21','donald21','woman24','girl24']
        print(width, 'Continue after Not yet', check(4)[:6])
        shot('continued')
        offer('use spindle on girl', 0)
        offer('use land', 1)
        say('talk woman', 'She nods to you.')
        check(4)
        # Pick a real save from before and after each action. No new game
        # has been saved in this tab, so Restore reads the local slot.
        for i, (saved, expected) in enumerate(records):
            ev('([k,v])=>localStorage.setItem(k,v)', [key,saved])
            say('restore', 'Game restored')
            assert check(i) == expected
            if i == 0:
                if ev('__gp.motion()'):
                    toggle()
                stationary()
                hint('holds something out')
                hint('Look at the toboggan')
                hint('Pick the eye')
                say('talk girl','She smiles.')
                say('use spindle on girl', 'Look at the toboggan')
                say('talk mother','Look at the toboggan')
                say('use land','Look at the toboggan')
                check(0)
            advance(i)
            print(width, 'restore', i, 'advanced', state()[:5])
        # Revisit the chapter independently of the saved game. Neither its
        # history note nor steps already scored should suppress any words.
        command('teacher')
        hit('#box [data-a=c_p24]')
        wait('__gp.msg()')
        if not args.drawing and current == source:
            caption()
        line('It is moose', 'teacher')
        idle()
        assert ev('__gp.S().f.q_24===0 && __gp.S().score===5')
        for i,(text,words) in enumerate(actions):
            before = state()
            assert before[4] == unread[i]
            save()
            if painted:
                x,y,label = [(282,166,'the toboggan'),(231,79,'The girl'),(234,97,'The girl')][i]
                act(text.split()[0], x, y, label)
            else:
                command(text)
            line(words, ('sled','first','second')[i])
            assert state()[4] == unread[i+1]
            say('restore','Game restored')
            assert state() == before
            say(text,words)
            assert state()[2:5] == [5,i+1,unread[i+1]]
        save()
        offer('talk girl', 0, first=True)
        say('restore','Game restored')
        assert state()[4] == ['f']
        offer('use land', 1, first=True)
        assert len(state()[6]) == 1
        save()
        offer('talk mother', 2, decline=False)
        line('You hide behind Mother','hide')
        idle()
        assert ev('__gp.scene()==="p27" && !__aud.greeting().active')
        # The hiding game reuses the setting, gait and sled but has its own people.
        hiding = args.missing not in ('snow','wrap','girl','loadSled','all')
        if hiding:
            wait('__aud.peek().active')
        assert ev('__aud.peek().active') == hiding
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if hiding else [320,190])
        say('restore', 'Game restored')
        assert state()[4] == []
        offer('talk girl', 0)
        offer('talk mother', 2, decline=False)
        line('You hide behind Mother')
        say('look girl','You laugh')
        line('By the end of winter')
        idle()
        assert ev('__gp.scene()==="p28" && !__aud.greeting().active && !__aud.peek().active')
        late = args.missing not in ('snow','wrap','girl','kin','all')
        if late:
            wait('__aud.snowshoe().active')
        assert ev('__aud.snowshoe().active') == late
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if late else [320,190])
        assert ev('__aud.step().look') == 'hunter28'
        assert not ev('__aud.tapPoint("toboggan").share')
        if late and painted:
            # A quick Restore must switch targets before the next animation frame.
            assert ev("""() => {
                __gp.parse('restore')
                return __gp.scene()==='p24' && !__aud.snowshoe().active && __aud.greeting().active
            }""")
            line('Game restored')
            offer('talk girl', 0)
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
    layers = ['handover','girls','snow','wrap','kin','loadSled','girl']
    mode.add_argument('--missing', choices=layers + ['all'])
    mode.add_argument('--fallback', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest())
    missing = ['handover'] if args.fallback else [args.missing] if args.missing else []
    for name in layers if args.missing == 'all' else missing:
        obj = 'shore' if name == 'girl' else 'snow21' if name in ['wrap','kin','snow'] else 'woods22' if name == 'loadSled' else 'greeting24'
        pattern = rf"(const {obj}=\{{.*?this\.{name}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    if args.fallback:
        pattern = rb"(case 'handover':image\.src=)" + AVIF
        source, count = re.subn(pattern, rb"\1'data:image/avif;base64,MA=='", source)
        assert count == 1
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            run(browser, args, source, width)
        browser.close()
