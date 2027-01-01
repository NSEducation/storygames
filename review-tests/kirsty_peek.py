"""Test the hiding choice at 24, both parts of the joke and the return to 28.

Use --previous FILE for old bookmarks, --missing all for the four shared
WebPs or --fallback for both formats unavailable. All requests stay local.
"""
import json
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from http.server import ThreadingHTTPServer
import threading

from playwright.sync_api import sync_playwright

from kirsty_bow_saves import PlayerFiles
from kirsty_hold import HEIGHT, ROOM
from kirsty_pictures import AVIF

SHARED = ['snow', 'wrap', 'girl', 'loadSled']
POSES = ['elders', 'reply', 'backstep', 'friend', 'kirsty']


def run(browser, server, args, source, width):
    origin = f'http://127.0.0.1:{server.server_port}'
    phone = width == 390
    painted = not (args.fallback or args.missing in POSES)
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              has_touch=phone, is_mobile=phone,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(180000)
    ctx.set_default_navigation_timeout(180000)
    errors = []

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url.startswith(origin + '/'):
            return route.continue_()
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
        server.game = current
        p.goto(origin + ROOM)
        hit('#bcont')
        idle()

    def start(page):
        server.game = current
        p.goto(origin + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        command('teacher')
        hit(f'#box [data-a=c_p{page}]')

    def say(command_text, words):
        command(command_text)
        line(words)

    key = 'mt-kirsty-adv1-save'
    story = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', source)[1])
    texts = story['27']['p']
    details = json.loads(re.search(rb'\nconst HOV=(.*?);\r?\n', source)[1])

    def paragraph(index, name):
        wait('__gp.msg()')
        assert ev('__gp.msg()') == texts[index]
        if current == source:
            if painted:
                wait('__aud.peek().active')
                # With Motion off, the held poses tell both halves of the joke.
                wait("""i=>{
                    const {kirsty,friend,grandmother}=__aud.peek().pose
                    return kirsty===1+i && friend===1+i && grandmother===1
                }""", arg=index, timeout=15000)
            area, box = cv.bounding_box(), p.locator('#box').bounding_box()
            assert max(box['x']-area['x']-area['width'],
                       box['y']-area['y']-area['height']) >= 5, (area, box)
        line(texts[index], name)

    def hide():
        command('talk mother')
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == ['Hide behind Mother','Not yet']
        accept()
        paragraph(0, 'opening')

    def state():
        idle()
        data = ev("""() => {
            const {scene,room,f,inv,score,notes,got,words}=__gp.S()
            return [scene,room,f.q_27,__told.untold(27),inv,score,
                    notes,got,words,__gp.hero(),f.qa_27,f.qt_27]
        }""")
        assert data[:5] == ['p27','pwinter',0,[1],['spindle']], data
        assert data[6] == [story['24']['hnote']] and data[-2:] == [1,0]
        assert ev('__aud.people().map(h=>h.id)') == ['mother21','woman24','girl24']
        assert ev('__aud.step().look') == 'girl24'
        if current == source:
            if painted:
                wait('__aud.peek().active')
            assert ev('__aud.peek().active') == painted
            assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if painted else [320,190])
            assert not ev('__aud.greeting().active || __aud.snow().active')
        return data

    def leave(score, pointer=False):
        if pointer:
            act('look',225,80,'The girl')
        else:
            command('look girl')
        paragraph(1,'laugh')
        line(story['28']['p'][0],'next')
        idle()
        assert ev('__gp.scene()==="p28" && !__aud.peek().active')
        assert ev('__gp.S().score') == score+2
        assert ev('__gp.S().inv') == ['spindle']
        assert not ev('__aud.tapPoint("toboggan").share')
        # The lesson with the hunter still needs the original snow,
        # walking clothes and elders. The sled stays behind.
        late = not args.fallback and args.missing not in ['all','elders','snow','wrap','girl']
        if late:
            wait('__aud.snowshoe().active')
        assert ev('__aud.snowshoe().active') == late
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if late else [320,190])
        assert cv.evaluate('c=>!!c.onclick')
        assert ev('__aud.step().look') == 'hunter28'

    def walk():
        idle()
        p.locator('#cmdin').evaluate('e=>e.blur()')
        p.keyboard.down('ArrowRight')
        try:
            wait('__gp.xy()[0]>158')
        finally:
            p.keyboard.up('ArrowRight')
        idle()

    def overlap():
        def position(key, condition, name):
            idle()
            p.locator('#cmdin').evaluate('e=>e.blur()')
            p.keyboard.down(key)
            try:
                wait(condition, timeout=15000)
            finally:
                p.keyboard.up(key)
            idle()
            shot(name)
            print(width, name, ev('__gp.xy()'))

        # Look at the person in front where the two outlines coincide.
        position('ArrowUp','__gp.xy()[1]===148','behind-mother')
        act('look',99,55,'Mother')
        line('Mother.')
        act('look',113,60,'yourself')
        line('Kirsty MacKay')
        position('ArrowRight','__gp.xy()[0]>=264','behind-grandmother')
        assert 264 <= ev('__gp.xy()[0]') <= 279
        act('look',268,65,'The woman')
        line('The girl’s grandmother.')
        say('look myself','Kirsty MacKay')
        position('ArrowDown','__gp.xy()[1]>=181','in-front')
        act('look',268,94,'yourself')
        line('Kirsty MacKay')
        say('talk girl','She smiles.')

    def lower_snow():
        # Chrome may redirect touches close to the canvas edge to the bag.
        idle()
        hit('#bar [data-v=walk]')
        b = cv.bounding_box()
        inputs = ctx.new_cdp_session(p)
        try:
            for x, direction in [(295, 1), (33, -1)]:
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

    current = args.previous.read_bytes() if args.previous else source
    try:
        # The teacher shortcut omits earlier chapters. Carry the spindle as
        # Kirsty would on a complete play, and check it stays in her bag.
        start(24)
        line('It is moose')
        idle()
        ev("__gp.give('spindle')")
        say('look toboggan','piled with meat')
        say('talk girl','kwe’')
        say('talk girl','Fàilte')
        command('talk mother')
        line(story['24']['hnote'])
        wait('__gp.opts().length')
        accept(True)
        save()
        greeting = ev('k=>localStorage.getItem(k)', key)
        hide()
        standing = state()
        save()
        behind = ev('k=>localStorage.getItem(k)', key)
        walk()
        moved = state()
        assert moved[9]['x'] != standing[9]['x']
        save()
        away = ev('k=>localStorage.getItem(k)', key)
        print(width, 'saved', standing[9], moved[9], sha256(current).hexdigest())
        # Restore copies the latest bookmark into the Continue slot.
        say('restore', 'Game restored')
        current = source
        reload()
        assert state() == moved
        leave(moved[5])

        # No new saves in this session. Restore reads the local slot.
        for saved in (greeting, away, behind):
            ev('([k,v])=>localStorage.setItem(k,v)', [key,saved])
            say('restore','Game restored')
            if saved == greeting:
                assert ev('__gp.scene()==="p24" && !__aud.peek().active')
                assert ev('__told.untold(24)') == []
                hide()
                assert state() == standing
                if phone and painted:
                    lower_snow()
            elif saved == away:
                assert state() == moved
                say('talk girl','She smiles.')
                if painted:
                    assert state() == standing
            else:
                assert state() == standing

        if painted:
            motion(not phone)
            toggle()
            motion(phone)
            overlap()
            for obj in ['mother21','woman24','girl24','me','toboggan','land','shelter','forest']:
                assert ev('id=>__aud.tapPoint(id).share',obj), obj
            for x,y,label,words in [
               (96,55,'Mother','Mother.'),
               (135,80,'yourself','Kirsty MacKay'),
               (268,53,'The woman','The girl’s grandmother.'),
               (45,140,'the ground','frozen edge'),
               (178,110,'your shelter',details['shelter'][1]),
               (156,35,'the forest','deep in snow'),
               (280,172,'the toboggan',details['toboggan'][1])]:
                act('look',x,y,label)
                line(words)
            act('talk',96,55,'Mother')
            wait('__aud.peek().pose.mother===1', timeout=12000)
            line('Mother laughs.','mother')
            act('talk',268,53,'The woman')
            wait('__aud.peek().pose.grandmother===2', timeout=12000)
            line('She holds out the meat.','grandmother')
            act('talk',225,80,'The girl')
            line('She smiles.','smile')
        else:
            say('talk mother','Mother laughs.')
            say('talk grandmother','She holds out the meat.')
            say('talk girl','She smiles.')
        say('use shelter','Your shelter.')
        say('use ground','Deep snow.')
        hint('Peek out from behind Mother.')
        hint('Look at the girl.')
        hint('Pick the eye')
        assert state()[:9] == standing[:9]
        walk()
        leave(standing[5], painted)
        print(width, 'passed', 'painting' if painted else 'fallback')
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
    mode.add_argument('--missing', choices=POSES + SHARED + ['all'])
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
        obj = 'peek27' if name in POSES else 'shore' if name == 'girl' else 'woods22' if name == 'loadSled' else 'snow21'
        pattern = rf"(const {obj}=\{{.*?this\.{name}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    if args.fallback:
        pattern = rb"(case '(?:snow|loadSled|wrap|hems)':image\.src=)" + AVIF
        source, count = re.subn(pattern, rb"\1'data:image/avif;base64,MA=='", source)
        assert count == len(SHARED)
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        try:
            for width in [args.width] if args.width else HEIGHT:
                run(browser, server, args, source, width)
        finally:
            browser.close()
            server.shutdown()
