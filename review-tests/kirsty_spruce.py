"""Check the playable shelter painting in an offline copy of Kirsty's Adventure.

Use --page FILE to test a candidate, --capture DIR to keep pictures or --missing
to exercise one unavailable image. For both return routes use kirsty_shelter.py.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}
# Select the visible object or worker, including the student's existing taps.
POINTS = {
    'harbour': (54, 58, 'the harbour', 'Hector, at anchor'),
    'forest': (160, 34, 'the forest', 'The thick forest.'),
    'shelters': (286, 86, 'the shelters', 'No houses were waiting'),
    'boughs': (49, 133, 'the spruce branches', 'Spruce branches, for'),
    'poles': (181, 109, 'the poles', 'Poles the men have cut.'),
    'father18': (150, 146, 'Father', 'Father.'),
    'mother18': (225, 92, 'Mother', 'Mother.'),
    'man18': (90, 96, 'One of the men', 'One of the men, cutting'),
    'donald18': (23, 130, 'Donald', 'Donald.'),
}
# Compare moving details with the first frame in the actual canvas.
CHANGES = """async ms => {
 const cv=document.querySelector('#cv'), c=cv.getContext('2d')
 const regions=[
   [39,68,40,19], [8,111,30,39], [75,75,32,39], [125,80,31,49],
   [211,64,34,44], [0,0,320,190]
 ].map(([x,y,w,h])=>[x*cv.width/320,y*cv.height/190,w*cv.width/320,h*cv.height/190])
 const read=box=>c.getImageData(...box).data
 const before=regions.map(read), changed=regions.map(()=>0), start=performance.now(),clock=__gp.amb()
 do {
   await new Promise(r=>setTimeout(r,130))
   regions.forEach((box,j)=>{
     const a=before[j], b=read(box)
     let n=0
     for(let i=0;i<b.length;i+=4)
       if(a[i]!=b[i]||a[i+1]!=b[i+1]||a[i+2]!=b[i+2])n++
     changed[j]=Math.max(changed[j],n)
   })
 } while(performance.now()-start<ms||(__gp.motion()&&__gp.amb()-clock<4.6&&performance.now()-start<24000))
 return changed
}"""


SIZES = ('normal', 'large', 'largest')


def set_size(page, hit, size):
    if size != 'normal':
        page.wait_for_function('__gp.idle()')
        hit('#bar [data-v=menu]')
        for _ in range(SIZES.index(size)):
            hit('#box [data-a=tsize]')
        hit('#box [data-a=close]')
    assert page.evaluate('__gp.fs()') == SIZES.index(size)


def check_panel(page, picture, rotate=False):
    # Wait for the status bar to wrap after a resize. Even the emergency
    # drawing must be entirely visible above or beside the reading panel.
    home = page.viewport_size
    views = [home]
    if rotate and home['width'] == 390:
        views += [dict(width=320, height=568), dict(width=568, height=320), home]
    box, cv = page.locator('#box'), page.locator('#cv')
    for size in views:
        if size != page.viewport_size:
            page.set_viewport_size(size)
        page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
        image, panel = cv.bounding_box(), box.bounding_box()
        assert image and panel, (image, panel)
        if size == home and picture:
            assert image == picture, (image, picture)
        for rect in (image, panel):
            assert rect['x'] >= 0 and rect['x'] + rect['width'] <= size['width']
            assert rect['y'] >= 0 and rect['y'] + rect['height'] <= size['height']
        assert (panel['y'] >= image['y'] + image['height'] or
                panel['x'] >= image['x'] + image['width']), (image, panel)
        assert box.evaluate('b=>b.scrollWidth<=b.clientWidth && b.scrollTop===0')
        if not page.evaluate('__gp.msg()'):
            # Show both the offer and the option to decline, before any scrolling.
            assert box.evaluate('b=>b.scrollHeight<=b.clientHeight'), size
        elif box.evaluate('b=>b.scrollHeight>b.clientHeight'):
            text = box.inner_text()
            page.keyboard.press('End')
            assert box.evaluate('b=>b.scrollTop+b.clientHeight>=b.scrollHeight-1')
            assert box.inner_text() == text and cv.bounding_box() == image
            page.keyboard.press('Home')
            assert box.evaluate('b=>b.scrollTop===0')


def check(browser, args, source, width):
    phone = width == 390
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              offline=True, service_workers='block', has_touch=phone,
                              is_mobile=phone, reduced_motion='reduce' if phone else 'no-preference')
    assets = args.assets.resolve()

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if path == ROOM:
                return route.fulfill(body=source, content_type='text/html; charset=utf-8')
            asset = (assets / path.lstrip('/')).resolve()
            if asset.parent in (assets / 'fonts', assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.set_default_timeout(30000)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    cv = p.locator('#cv')
    picture = None

    def shot(key):
        if args.capture:
            p.screenshot(path=args.capture / f'{width}-{key}.jpg', quality=95)

    def hit(selector):
        loc = p.locator(selector)
        loc.tap() if phone else loc.click()

    def idle():
        wait('__gp.idle() || !!__gp.msg() || __gp.opts().length')
        assert ev('__gp.idle()'), ev('[__gp.msg(),__gp.opts()]')
        assert not errors and not ev('__told.left'), errors

    def command(cmd):
        idle()
        p.fill('#cmdin', cmd)
        p.keyboard.press('Enter')

    def line(words, key=None):
        wait('!!__gp.msg() || __gp.opts().length')
        msg = ev('__gp.msg()')
        assert msg and (words in msg or words == "Take the other end" and msg == "Donald holds a branch."), (words, msg, ev('__gp.opts()'))
        if ev('__gp.scene()') in ('p18', 'p20'):
            check_panel(p, picture, rotate=key == 'news')
        if key:
            shot(key)
        p.wait_for_timeout(220)
        if phone:
            hit('#box p')
        else:
            p.keyboard.press('Enter')
        wait('t=>__gp.msg()!==t', arg=msg)

    def point(x, y):
        b = cv.bounding_box()
        return b['x']+x*b['width']/320, b['y']+y*b['height']/190

    def act(v, name, overlap=False):
        idle()
        hit('#bar [data-v=' + v + ']')
        x, y, label, _ = POINTS[name]
        xy = point(98, 159) if overlap else point(x, y)
        if phone:
            p.touchscreen.tap(*xy)
        else:
            p.mouse.move(*xy)
            assert p.is_visible('#sceneLabel')
            p.mouse.click(*xy)
        assert p.text_content('#sceneLabel') == label, (name, p.text_content('#sceneLabel'))

    def walk():
        idle()
        hit('#bar [data-v=walk]')
        x, y = point(308, 182)
        if phone:
            client = ctx.new_cdp_session(p)
            try:
                client.send('Input.dispatchTouchEvent',
                            dict(type='touchStart', touchPoints=[dict(x=x, y=y)]))
                wait('__gp.xy()[0]>297')
                client.send('Input.dispatchTouchEvent', dict(type='touchCancel', touchPoints=[]))
            finally:
                client.detach()
        else:
            p.mouse.move(x, y)
            p.mouse.down()
            wait('__gp.xy()[0]>297')
            p.mouse.up()
        idle()
        stop = ev('__gp.hero()')
        p.wait_for_timeout(220)
        assert not ev('__gp.holding()') and ev('__gp.hero()') == stop, stop
        hit('#spdb')
        assert ev('__gp.speed()') == 2
        p.keyboard.down('ArrowLeft')
        p.keyboard.down('ArrowUp')
        wait('__gp.xy()[0]<265 && __gp.xy()[1]<157')
        p.keyboard.up('ArrowUp')
        p.keyboard.up('ArrowLeft')
        idle()
        shot('near')
        p.keyboard.down('ArrowDown')
        wait('__gp.xy()[1]>=184')
        p.keyboard.up('ArrowDown')
        p.keyboard.down('ArrowLeft')
        wait('__gp.xy()[0]<=100')
        p.keyboard.up('ArrowLeft')
        idle()
        assert 85 <= ev('__gp.xy()[0]') <= 100
        shot('cross')
        hit('#spdb')
        assert ev('__gp.speed()') == 1

    def motion():
        idle()
        hit('#bar [data-v=menu]')
        hit('#box [data-a=motion]')
        hit('#box [data-a=close]')
        idle()

    try:
        p.goto(HOST+ROOM, timeout=120000)
        hit('#bnew')
        line('Kirsty MacKay')
        set_size(p, hit, args.size)
        command('teacher')
        hit('#box [data-a=c_p17]')
        line('drops her anchor')
        command('look trees')
        line('You do not know yet')
        command('look shore')
        line('This is Piktuk')
        command('talk father')
        line('His account cannot tell us')
        hit('#box [data-a=o0]')
        wait('__gp.scene()==="p18" && __gp.idle()')
        idle()
        picture = cv.bounding_box()
        assert ev('__gp.motion()') == (not phone)
        # Kirsty's complete second walk can serve the shelter, but the
        # other layers are unique to the scene. The store still needs her original.
        painted_shelter = args.missing in (None, 'girl')
        if not painted_shelter:
            assert not ev('__aud.shelter().active') and cv.evaluate('c=>c.width') == 320
            assert ev('__gp.xy().slice(0,2)') == [180, 170]
            shot(args.missing)
            act('look', 'boughs')
            line(POINTS['boughs'][3])
        else:
            wait('__aud.shelter().active')
            assert cv.evaluate('c=>c.width') >= 960
            shot('open')
            taps = ev('ids=>Object.fromEntries(ids.map(id=>[id,__aud.tapPoint(id)]))',
                      [*POINTS, 'me'])
            print(width, 'tap share', taps)
            assert all(info.get('share', 0) >= 60 for info in taps.values())
            if not phone:
                motion()
            assert not ev('__gp.motion()') and not any(ev(CHANGES, 1200))
            motion()
            changed = ev(CHANGES, 4800)
            print(width, 'largest changes', changed)
            assert all(changed), changed
            shot('idle')
            if phone:
                motion()
                assert not any(ev(CHANGES, 1150))
                motion()
            for key, (_, _, _, words) in POINTS.items():
                act('look', key)
                line(words)
            for key, words in [('donald18', 'Take the other end'), ('mother18', 'weaving branches'),
                               ('man18', 'too busy'), ('father18', 'He needs branches')]:
                act('talk', key)
                line(words, key)
            command('look drag')
            line('Spruce branches, for')
            assert ev('__gp.S().f.q_18') == 0
            walk()
            saved = ev('__gp.hero()')
            command('save')
            line('Game saved.')
        assert ev('__gp.S().score') == 5
        command('drag the spruce branches' if phone else 'drag branches')
        if painted_shelter:
            for phase in ('grip', 'lift'):
                wait('s=>__aud.shelter().phase===s', arg=phase)
                shot(phase)
        line('You drag a spruce branch', 'drag')
        line('There is no shelter', 'building')
        idle()
        assert ev('[__gp.S().f.q_18,__gp.S().score,__told.untold(18)]') == [1, 6, [1, 2]]
        print(width, 'after drag', ev('__gp.hero()'))
        shot('after')
        if painted_shelter:
            # Return to the opposite edge. Skip the long walk with one
            # deliberate press and check the held key cannot skip the text.
            command('restore')
            line('Game restored.')
            idle()
            assert ev('__gp.hero()') == saved and ev('__gp.S().f.q_18') == 0
            # At this position the branch is between the player's shoes
            # and her head. The hand should still reach the wood.
            act('use', 'boughs', overlap=True)
            wait('__aud.shelter().phase==="approach"')
            p.keyboard.down('Escape')
            try:
                wait('!!__gp.msg()')
                p.wait_for_timeout(260)
                p.keyboard.down('Escape')
                assert ev('__gp.msg()').startswith('You drag')
            finally:
                p.keyboard.up('Escape')
            line('You drag a spruce branch')
            line('There is no shelter')
            idle()
            assert ev('__gp.S().score') == 6
        act('talk', 'father18')
        line('Then the bad news', 'news')
        line('We cannot clear', 'winter')
        line('will not give out')
        idle()
        shot('list')
        assert ev('__gp.scene()==="p20" && __gp.S().score===8 && !__aud.shelter().active')
        # Only Kirsty's walk sheet is shared with the store. Removing the
        # shelter or branch alone must still lead to the painted store.
        painted = args.missing not in ('girl', 'all')
        assert ev('__aud.store().active') == painted
        assert cv.evaluate('c=>[c.width,c.height]') == ([1344, 798] if painted else [320, 190])
        assert cv.bounding_box() == picture
        # No transparent gap behind the barrels after the transition.
        assert cv.evaluate('''c=>c.getContext("2d").getImageData(
            16*c.width/320, 100*c.height/190, 1, 1).data[3]''') == 255
        print(width, 'pass', args.missing or 'painting')
    finally:
        ctx.close()
        if errors:
            print('browser errors', errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--size', choices=SIZES, default='normal', help='Reading size in the game menu')
    parser.add_argument('--page', type=Path)
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    parser.add_argument('--missing', choices=['clearing', 'branch', 'work', 'girl', 'all'])
    args = parser.parse_args()
    if args.capture:
        args.capture.mkdir(exist_ok=True, parents=True)
    source = (args.page or args.assets / ROOM.strip('/') / 'index.html').read_bytes()
    print('Adventure SHA-256', sha256(source).hexdigest())
    if args.missing:
        for tag in ['clearing', 'branch', 'work', 'girl'] if args.missing == 'all' else [args.missing]:
            pos = 0 if tag == 'girl' else source.index(b'const camp18={')
            match = re.compile(rb"this\." + tag.encode() + rb"\.src='data:image/webp;base64,[^']+'").search(source, pos)
            assert match, tag
            source = source[:match.start()] + b'this.' + tag.encode() + b".src=''" + source[match.end():]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            check(browser, args, source, width)
        browser.close()
