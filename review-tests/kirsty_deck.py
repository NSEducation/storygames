"""Exercise both daytime decks. Run with --fallback to drop only the singer.
Playwright uses the local page and only reads the game's audit hooks.
"""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}


def check(browser, args, width):
    phone = width == 390
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    errors = []

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if path == ROOM:
                if args.fallback:
                    body, count = re.subn(r"this\.singer\.src='data:image/webp;base64,[^']+'",
                                          "this.singer.src='data:image/webp;base64,MA=='",
                                          args.page.read_text())
                    assert count == 1
                    return route.fulfill(body=body, content_type='text/html; charset=utf-8')
                return route.fulfill(path=args.page)
            asset = (args.assets / path.lstrip('/')).resolve()
            if asset.parent in (args.assets / 'fonts', args.assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.set_default_timeout(30000)
    p.set_default_navigation_timeout(95000)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function

    def hit(selector):
        t = p.locator(selector)
        t.tap() if phone else t.click()

    def line(text, visible=False):
        wait('!!__gp.msg()')
        actual = ev('__gp.msg()')
        assert text in actual, (text, actual)
        p.wait_for_timeout(230)
        if visible:
            # Neither face can be covered by the words.
            assert ev("""() => {
                const r = cv.getBoundingClientRect()
                return document.querySelector('#box').getBoundingClientRect().top >
                    r.top + 117*r.height/190
            }"""), actual
        hit('#box p') if phone else p.keyboard.press('Enter')

    def point(x, y):
        r = p.locator('#cv').bounding_box()
        return r['x'] + x*r['width']/320, r['y'] + y*r['height']/190

    def act(verb, x, y, label, words, visible=False):
        wait('__gp.idle()')
        hit('#bar [data-v='+verb+']')
        (p.touchscreen.tap if phone else p.mouse.click)(*point(x, y))
        if label:
            actual = p.locator('#sceneLabel').text_content()
            assert label == actual, (x, y, label, actual)
        if words:
            line(words, visible)

    def walk():
        # Pass in front of the woman and the mast. The long press is released
        # after the girl crosses to the left, short of the ladder.
        wait('__gp.idle()')
        assert ev('__gp.S().verb')=='walk'
        if phone:
            x, y = point(97, 183)
            assert ev('([x,y])=>document.elementFromPoint(x,y)===cv',[x,y])
            session = ctx.new_cdp_session(p)
            session.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[dict(x=x,y=y)]))
        else:
            p.keyboard.down('ArrowDown')
            try:
                wait('__gp.hero().y > 178')
            finally:
                p.keyboard.up('ArrowDown')
            p.keyboard.down('ArrowLeft')
        try:
            if phone:
                wait('__gp.holding() && Math.hypot(__gp.hero().x-97,__gp.hero().y-183)<4.1')
            else:
                wait('__gp.hero().x < 131')
        finally:
            if phone:
                session.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                session.detach()
            else:
                p.keyboard.up('ArrowLeft')
        wait('__gp.idle()')
        assert not ev('__gp.holding()')
        print(width, 'walk', ev('__gp.hero()'), flush=True)

    def toggle():
        wait('__gp.idle()')
        hit('#bar [data-v=menu]')
        hit('#box [data-a=motion]')
        p.keyboard.press('Escape')
        wait('__gp.idle()')

    def motion(n, on):
        assert ev('__gp.motion()') == on
        # Four water windows, two strips of canvas, the singer's face, a still
        # part of the mast, the entire room and the formerly blank waterline.
        delta = ev("""async () => {
            const c=cv.getContext('2d')
            const regions=[[200,349,85,100],[500,349,90,100],[728,349,110,50],
                           [1140,349,88,100],[270,0,235,120],[845,0,280,135],
                           [810,390,87,84],[625,0,50,550],[0,0,1344,798]]
            const sample=()=>regions.map(r=>c.getImageData(...r).data)
            const a=sample(),peak=regions.map(()=>0)
            for(let frame=0;frame<3;frame++){
                await new Promise(r=>setTimeout(r,475))
                sample().forEach((b,i)=>{
                    let count=0
                    for(let j=0;j<b.length;j+=4)
                        if(b[j]!==a[i][j]||b[j+1]!==a[i][j+1]||b[j+2]!==a[i][j+2])count++
                    peak[i]=Math.max(peak[i],count)
                })
            }
            const edge=c.getImageData(0,336,1344,7).data
            return peak.concat(edge.every((v,i)=>i%4!==3||v===255))
        }""")
        print(width, n, 'motion', on, delta, flush=True)
        assert delta[9] and delta[7] == 0
        if on:
            assert min(delta[:7 if n == 7 else 4]) > 10
            if n == 4:
                assert delta[4:6] == [0, 0]
        else:
            assert delta[8] == 0

    def deck(n):
        wait('__gp.idle() && __aud.deck().active')
        assert ev('[__aud.deck().page,cv.width,cv.height]') == [n,1344,798]
        motion(n, not phone)
        toggle()
        motion(n, phone)
        toggle()

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        wait('__gp.idle()')
        p.locator('#cmdin').fill('teacher')
        p.keyboard.press('Enter')
        hit('#box [data-a=c_p4]')
        line('Nearly everyone')
        act('talk', 136, 137, None, 'holds your hand')
        act('use', 225, 106, None, 'Afterward')
        deck(4)
        assert ev('__gp.xy()') == [200,149,'hdeck']
        for x,y,label,words in [
            (61, 94, 'the sea', 'Loch Broom'), (97,119,'the rail','The rail.'),
            (155,83,'the mast','180 and 190'), (60,158,'the hatch','dark hold'),
            (248,151,'the water barrel','water barrel'), (279,171,'a coil of rope','wet rope'),
            (200,121,'yourself','Kirsty MacKay'), (44,68,'the hills','You look back')
        ]:
            act('look', x, y, label, words, True)
        act('use',97,119,'the rail','Hector families',True)
        hit('#box [data-a=o0]')
        line('sails fill', True)
        wait('__gp.idle()')
        if args.fallback:
            assert ev('[__aud.deck().active,cv.width,cv.height]') == [False,320,190]
            assert ev('__gp.xy()') == [120,166,'hdeck']
        else:
            deck(7)
            assert ev('__gp.xy()') == [176,149,'hdeck']
            act('look',221,10,'the mast','180 and 190',True)
            act('look',130,70,None,'leaving Loch Broom',True)
        act('walk',200,135,'A woman beside you',None)
        wait("""() => {
                const r=cv.getBoundingClientRect()
                const label=document.querySelector('#sceneLabel')
                return !label.hidden && label.getBoundingClientRect().bottom < r.top+90*r.height/190
            }""")
        if not args.fallback:
            walk()
        act('talk',200,135,'A woman beside you','do not interrupt',True)
        act('look',200,135,'A woman beside you','singing under her breath',True)
        act('look',45,69,'the hills','Beannachd',True)
        line('hold is dark')
        wait('__gp.idle()')
        assert ev('[__gp.scene(),__aud.deck().active,__told.left]') == ['p8', False, []]
        # A missing singer on deck should not prevent the hold from loading.
        if ev('!!__aud.hold'):
            wait('__aud.hold().active')
            assert ev('[__aud.hold().page,cv.width,cv.height]') == [8, 1344, 798]
            assert ev('typeof cv.onclick === "function"')
        else:
            assert ev('[cv.width,cv.height,cv.onclick]') == [320, 190, None]
        act('look', 160, 74, 'the hatch', 'ladder')
        wait('__gp.idle()')
        assert not ev('__gp.dlg()')
        assert not errors, errors
        print(width,'both decks passed',flush=True)
    except Exception:
        print(width,errors,ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    parser.add_argument('--fallback', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    print('Adventure SHA-256', hashlib.sha256(args.page.read_bytes()).hexdigest())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in ([args.width] if args.width else HEIGHT):
            check(browser, args, width)
        browser.close()
