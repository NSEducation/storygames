"""Check the name route at 24, the two Looks at 26 and the extra visit.

Supply --previous FILE to write the bookmarks in 1.8.38, and --missing
NAME to omit one image (or all for both shared WebPs). Use --fallback
to try the drawing with both formats unavailable. Requests stay local.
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

SHARED = ['wrap', 'girl']
SHORE = ['shore', 'friend', 'kirsty', 'touch']


def run(browser, server, args, source, width):
    origin = f'http://127.0.0.1:{server.server_port}'
    phone = width == 390
    painted = not (args.fallback or args.missing in SHORE)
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
    texts = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', source)[1])['26']['p']
    visit = json.loads(re.search(rb'\nconst GAME=(.*?);\r?\n', source)[1])['secrets']['sK2']

    def paragraph(text, name=None):
        wait('__gp.msg()')
        assert ev('__gp.msg()') == text
        if current == source:
            if painted:
                wait('__aud.bay().active')
            if text == visit['p'][1] and painted:
                wait('__aud.bay().pose?.touch')
            area, box = cv.bounding_box(), p.locator('#box').bounding_box()
            assert area['y']+area['height']<=box['y']+1, (area, box)
        line(text, name)

    def enter():
        command('use ground')
        wait('__gp.opts().length')
        assert 'place' in ev('__gp.opts()[0]'), ev('__gp.opts()')
        accept()
        paragraph(texts[0], 'opening')

    def state(i, secret=False):
        idle()
        data = ev("""() => {
            const {scene,room,f,inv,score,notes,got,words}=__gp.S()
            return [scene,room,f.q_26,__told.untold(26),!!f.sec_sK2,inv,score,
                    notes,got,words,__gp.xy(),f.qa_26,f.qt_26]
        }""")
        assert data[:5] == ['p26','pbeach',i,list(range(i+1,3)),secret], data
        assert not data[5] and (visit['fact'] in data[7]) == secret
        if current == source:
            if painted:
                wait('__aud.bay().active')
            assert ev('__aud.bay().active') == painted
            assert cv.evaluate('c=>c.width') == (1184 if painted else 320)
            for obj in ['girl26','me','back','trees','harbour','bubbles']:
                # In the original fallback the first Look at the harbour
                # covers the bubbles. The typed Use still works at once.
                if not painted and not i and obj=='bubbles':
                    continue
                assert ev('id=>__aud.tapPoint(id).share', obj), (obj,data)
        return data

    def extra(pointer=False):
        if pointer:
            act('use', 75, 98, 'the bubbles')
        else:
            command('use bubbles')
        paragraph(visit['p'][0], 'visit')
        paragraph(visit['p'][1], 'hand')
        paragraph(visit['fact'], 'note')

    def leave(pointer=False):
        if pointer:
            act('use', 17, 160, 'the way back')
        else:
            command('use back')
        line('By the end of winter')
        idle()
        assert ev('__gp.scene()==="p28" && !__aud.bay().active')
        # The hunters still use the original walking pictures.
        winter = not (args.fallback or args.missing in SHARED + ['all'])
        if winter:
            wait('__aud.snowshoe().active')
        assert ev('__aud.snowshoe().active') == winter
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if winter else [320,190])
        assert ev('__aud.step().look') == 'hunter28'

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
        start(24)
        line('It is moose')
        say('look toboggan','piled with meat')
        say('talk girl','kwe’')
        say('talk girl','Fàilte')
        command('use ground')
        line('history of Pictou')
        wait('__gp.opts().length')
        accept(True)
        save()
        greeting = ev('k=>localStorage.getItem(k)', key)
        enter()
        records = []
        for i in range(4):
            expected = state(min(i,2),i==3)
            save()
            records.append((ev('k=>localStorage.getItem(k)', key),expected))
            print(width, 'saved', i, expected[:7])
            if i<2:
                command(('look harbour','look bubbles')[i])
                paragraph(texts[i+1], 'step'+str(i+1))
            elif i==2:
                extra()
        # Restore copies this bookmark into Continue, including in the older release.
        say('restore','Game restored')
        current = source
        reload()
        assert state(2,True) == records[-1][1]
        say('use bubbles','The water is very cold.')
        # Reaching from an older position walks to the water. Only the position can change.
        again = state(2,True)
        again[10] = records[-1][1][10]
        assert again == records[-1][1]
        leave()
        # Restore each exact bookmark, in this tab before saving anything new.
        for i,(saved,expected) in enumerate([(greeting,None)]+records, -1):
            ev('([k,v])=>localStorage.setItem(k,v)', [key,saved])
            say('restore','Game restored')
            if i<0:
                assert ev('__told.untold(24)')==[]
                enter()
                if phone and painted:
                    lower_snow()
                continue
            assert state(min(i,2),i==3)==expected
            if i==0:
                if painted:
                    motion(not phone)
                    toggle()
                    motion(phone)
                hint('what this place is called')
                hint('look at the harbour')
                hint('tap the harbour')
                say('talk girl','She points at the water.')
                say('look trees','deep in snow')
                say('look bubbles','Bubbles come up')
                say('use back','Not yet.')
                extra(painted)
                state(0,True)
                if painted:
                    if not ev('__gp.motion()'):
                        toggle()
                    p.locator('#cmdin').evaluate('e=>e.blur()')
                    p.keyboard.down('ArrowRight')
                    try:
                        wait('__gp.xy()[0]>200')
                    finally:
                        p.keyboard.up('ArrowRight')
                    shot('walk')
                    act('look', 35, 61, 'the harbour')
                else:
                    command('look harbour')
                paragraph(texts[1], 'name')
                state(1,True)
            elif i==1:
                if painted:
                    act('look', 72, 99, 'the bubbles')
                else:
                    command('look bubbles')
                paragraph(texts[2], 'water')
                state(2)
            elif i==2:
                say('talk girl','She laughs at you.')
                extra(painted)
                state(2,True)
            else:
                leave(painted)
            print(width,'resumed',i)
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
    mode.add_argument('--missing', choices=SHORE + SHARED + ['all'])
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
        obj = 'bay26' if name in SHORE else 'shore' if name == 'girl' else 'snow21'
        pattern = rf"(const {obj}=\{{.*?this\.{name}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    if args.fallback:
        pattern = rb"(case '(?:wrap|hems)':image\.src=)" + AVIF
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
