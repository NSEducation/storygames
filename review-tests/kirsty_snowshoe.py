"""Check page 28, both endings, manual saves, timed Continue and fresh TEACHER visits.

Pass --previous FILE to make a mid-visit save with an earlier release.
Use --missing NAME for a failed image or --late to delay an image in
each of 28, 29 and 31. All assets are local. Chromium runs muted.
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

LESSON = ['hunter','stride','hearth','elders','kin','wrap','snow','girl']


def run(browser, args, source, width):
    phone = width == 390
    painted = args.missing not in LESSON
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
    texts = story['28']['p']
    details = json.loads(re.search(rb'\nconst HOV=(.*?);\r?\n', source)[1])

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

    def panel_clear():
        area, box = cv.bounding_box(), p.locator('#box').bounding_box()
        assert area['y']+area['height'] <= box['y']+1, (area, box)

    def paragraph(i, name=None):
        wait('__gp.msg()')
        if current == source:
            panel_clear()
            if args.late and name == 'opening':
                view(False, False)
            if args.late and not ev('__aud.snowshoe().active'):
                view(False, False)
                shot('pending')
                ev('finishSheet()')
            if painted:
                wait('__aud.snowshoe().active')
                panel_clear()
                if i == 2:
                    wait('__aud.snowshoe().pose.night===1')
                    assert ev('__aud.snowshoe().pose.father') == 1
                    assert ev('__aud.snowshoe().pose.neighbour') == 1
        line(texts[i], name)
        idle()

    def check(k, score):
        idle()
        state = ev("""() => {
            const {scene,room,f,inv,score,notes,got,words}=__gp.S()
            return [scene,room,f.q_28,__told.untold(28),score,f.qa_28,f.qt_28,
                    inv,notes,got,words,__gp.hero(),f.qh_28]
        }""")
        assert state[:7] == ['p28','pwinter',k,list(range(k+1,3)),score,int(k<2),[0,1,99][k]], state
        assert ev('__aud.people().map(h=>h.id)') == [
            'donald21','hunter28','learner28','neighbour28','father28']
        step = ev('__aud.step()')
        if k == 0:
            assert step['look'] == 'hunter28'
        elif k == 1:
            assert step['talk'] == 'neighbour28'
        else:
            assert step is None
        if current == source:
            if args.late and not ev('__aud.snowshoe().active'):
                ev('finishSheet()')
            if painted:
                wait('__aud.snowshoe().active')
            assert ev('__aud.snowshoe().active') == painted
            assert not ev('__aud.snow().active || __aud.greeting().active || __aud.peek().active')
            assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if painted else [320,190])
        return state

    def timed(k):
        # Continue reads the automatic slot. Wait for the actual idle timer.
        p.wait_for_timeout(3450)
        wait("""k=>{
          const data=JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto')))
          return data.S.scene==='p28' && data.S.f.st_p28 && data.S.f.q_28===k
        }""", arg=k, timeout=30000)

    def view(night, shore):
        assert ev('[__aud.snowshoe().active,__aud.inside().active,__aud.map31().active]') == [
            False, night, shore]
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344,798] if night or shore else [320,190])

    def marks(shore, k):
        # Both drawings start with clear snow. The first look adds the
        # waterways and only the second adds the shelter.
        if k:
            if shore:
                wait('k=>__aud.map31().pose.stage===k && __aud.map31().pose.elder===k+3', arg=k)
                panel_clear()
            else:
                # The older drawing puts the words over the sky on wide
                # screens. Check that the map itself remains clear.
                area, box = cv.bounding_box(), p.locator('#box').bounding_box()
                assert (box['y']+box['height'] <= area['y'] + area['height']*124/190 or
                        box['y'] >= area['y'] + area['height']*176/190), (area, box)
        view(False, shore)
        red = cv.evaluate("""async (c, painted)=>{
            await new Promise(requestAnimationFrame)
            const g=c.getContext('2d')
            const shade=(x,y)=>{
                const pixels=g.getImageData(Math.round(x*c.width/320)-4,Math.round(y*c.height/190)-4,9,9)
                return Math.min(...pixels.data.filter((_,i)=>i%4===0))
            }
            return painted ? [shade(111,146),shade(137,175),shade(198,172),shade(179,130),
                              shade(121,126.5),shade(125,128),shade(122,131),shade(119,129)]
                           : [shade(70,150),shade(84,132),shade(128,170),shade(170,132),shade(161,165)]
        }""", shore)
        assert all((r < 105) == (k >= 1) for r in red[:4]), (shore, k, red)
        assert all((r < 105) == (k == 2) for r in red[4:]), (shore, k, red)

    def next_page(father):
        if painted:
            if father:
                act('talk',237,68,'Father')
            else:
                act('use',45,181,'the trail along the shore')
        else:
            command('talk father' if father else 'use trail')
        wait('__gp.opts().length || __gp.msg()')
        assert ev('__gp.opts()') == [story['28']['c'][0 if father else 1], 'Not yet']
        accept()
        n = '29' if father else '31'
        # Kirsty's dress is shared by all three views. Her wrap is also
        # needed on the shore, while the lesson's other sheets stay behind.
        night = father and args.missing not in ('girl', 'father')
        shore = not father and args.missing not in ('girl', 'wrap', 'bank')
        wait('__gp.msg()')
        if args.late:
            view(False, False)
            shot('pending'+n)
            ev('finishNight()' if father else 'finishBank()')
        if night:
            wait('__aud.inside().active && __aud.inside().night')
        if shore:
            wait('__aud.map31().active && __aud.map31().pose.stage===0')
        view(night, shore)
        if night or shore:
            panel_clear()
        line(story[n]['p'][0], 'page'+n)
        idle()
        assert ev('__gp.scene()') == 'p'+n
        view(night, shore)
        if night:
            assert ev('__aud.inside().night && __aud.inside().seated')
        assert ev('n=>__told.untold(n)',n) == ([1,2,3,4,'f'] if father else [1,2,'f'])
        if father:
            assert ev('__aud.step().talk') == 'father29'
            return
        marks(shore, 0)
        say('talk grandmother', 'She picks up a stick.')
        for k in (1, 2):
            assert ev('[__gp.S().score,__aud.step().look]') == [4+k, 'map']
            act('look', 155 if shore else 70, 150, 'the map in the snow')
            wait('__gp.msg()')
            marks(shore, k)
            line(story[n]['p'][k], ('rivers','square')[k-1])
        line(story[n]['hnote'], 'treaties')
        line(story['32']['p'][0], 'spring')
        idle()
        assert ev('[__gp.scene(),__gp.S().score,__told.untold(31),__aud.map31().active]') == [
            'p32', 8, [], False]

    current = args.previous.read_bytes() if args.previous else source
    try:
        start(28)
        paragraph(0,'opening')
        check(0,2)
        say('talk neighbour','He is talking about the paper again.')
        check(0,2)
        hint('Who is teaching them?')
        say('look hunter',texts[1])
        before = check(1,3)
        save()
        timed(1)
        print(width,'saved',before[:7],sha256(current).hexdigest())
        current = source
        reload()
        assert check(1,3) == before
        say('look hunter','One of the Mi’kmaw hunters')
        hint('neighbour is talking')
        command('talk neighbour')
        paragraph(2,'dusk')
        after = check(2,4)
        timed(2)
        reload()
        assert check(2,4) == after
        if painted:
            wait('__aud.snowshoe().pose.night===1')
        # Restore uses the earlier, explicit Save, even after a later autosave.
        say('restore','Game restored')
        assert check(1,3) == before
        say('talk neighbour',texts[2])
        assert check(2,4) == after
        save()
        next_page(True)
        say('restore','Game restored')
        assert check(2,4) == after
        say('talk neighbour','He is talking about the paper again.')
        command('teacher')
        hit('#box [data-a=c_p28]')
        paragraph(0,'again')
        check(0,4)
        if painted:
            for obj in ['me','hunter28','learner28','donald21','neighbour28','father28',
                        'shelter','forest','trail','land']:
                assert ev('id=>__aud.tapPoint(id).share', obj), obj
            for x,y,label,text in [
                (174,95,'yourself','Kirsty MacKay'),
                (116,72,'One of the men','learning to walk'),
                (205,112,'Donald','Donald.'),
                (284,70,'A neighbour','A neighbour.'),
                (237,59,'Father','Father says nothing.'),
                (180,68,'your shelter',details['shelter'][1]),
                (166,26,'the forest','deep in snow'),
                (295,175,'the ground','frozen edge'),
                (36,181,'the trail along the shore','families come this way')]:
                act('look',x,y,label)
                line(text)
            motion(not phone)
            toggle()
            motion(phone)
            if phone:
                lower_snow()
            else:
                p.locator('#cmdin').evaluate('e=>e.blur()')
                p.keyboard.down('ArrowRight')
                try:
                    wait('__gp.xy()[0]>=232')
                finally:
                    p.keyboard.up('ArrowRight')
                act('talk',237,80,'Father')
                line('Look at the Mi’kmaw hunter.')
            act('talk',205,112,'Donald')
            line('Donald holds on to Mother’s skirt.','skirt')
            act('talk',115,79,'One of the men')
            line('He is concentrating')
            act('talk',42,72,'A Mi’kmaw hunter')
            line('He is watching')
            act('look',41,61,'A Mi’kmaw hunter')
        else:
            command('look hunter')
        paragraph(1,'food')
        check(1,4)
        if painted:
            act('talk',284,70,'A neighbour')
        else:
            command('talk neighbour')
        paragraph(2,'night')
        check(2,4)
        next_page(False)
        print(width,'passed',args.missing or ('late' if args.late else 'painting'))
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
    mode.add_argument('--missing', choices=LESSON + ['father','bank'])
    mode.add_argument('--late', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets/ROOM.strip('/')/'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest())
    if args.missing:
        obj = {'elders':'peek27','girl':'shore','kin':'snow21','wrap':'snow21','snow':'snow21',
               'father':'firelight29','bank':'map31'}.get(args.missing, 'snowshoe28')
        pattern = rf"(const {obj}=\{{.*?this\.{args.missing}\.src='data:image/webp;base64,)[^']+"
        source, count = re.subn(pattern.encode(), rb'\g<1>MA==', source, count=1, flags=re.S)
        assert count == 1
    if args.late:
        for obj, image, release in [('snowshoe28','stride','finishSheet'),
                                    ('firelight29','father','finishNight'), ('map31','bank','finishBank')]:
            marker = f'const {obj}={{'.encode()
            before, after = source.split(marker)
            setter = f'this.{image}.src='.encode()
            source = before + marker + after.replace(setter, f'window.{release}=()=>'.encode() + setter, 1)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            run(browser, args, source, width)
        browser.close()
