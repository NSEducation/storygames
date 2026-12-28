"""Play both questions at Seanmhair’s fire from a new game in Chromium.

Run python3 review-tests/kirsty_hearth.py with Playwright and Pillow.
The test uses an isolated offline context with local files. --evidence DIR
saves optional screenshots. Run a separate --fleece check to load and play
the embedded activity with the unmodified book served over loopback.
To compare the earlier artwork on its original targets, use --before
--page PATH with a copy of the previous adventure.
"""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BOOK = '/milling-table/'
ROOM = BOOK + 'kirsty-adventure/'
HOST = 'https://offline.invalid'
HEIGHT = {390: 844, 1366: 768}
QUESTIONS = ['Ask her to come with you, one last time',
             'Ask her what you should say to people over there', 'Not yet']


def check(browser, args, width, reduced=False):
    phone = width == 390
    baseline = args.before
    prefix = f"{'before' if baseline else 'after'}-{width}" + ('-reduced' if reduced else '')
    host = HOST
    if args.fleece:
        # Stream the unmodified, illustrated book directly to Chromium.
        # Passing this large document over the automation pipe can stall.
        book = args.assets / 'milling-table/index.html'

        class Book(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path != BOOK:
                    return self.send_error(404)
                with book.open('rb') as stream:
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/html; charset=utf-8')
                    self.send_header('Content-Length', str(book.stat().st_size))
                    self.end_headers()
                    shutil.copyfileobj(stream, self.wfile)

        server = ThreadingHTTPServer(('127.0.0.1', 0), Book)
        host = f'http://127.0.0.1:{server.server_port}'
        Thread(target=server.serve_forever, daemon=True).start()

    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=not args.fleece, service_workers='block',
                              reduced_motion='reduce' if reduced else 'no-preference')
    ctx.set_default_timeout(10000)
    ctx.set_default_navigation_timeout(45000)
    errors = []

    def local(route):
        req = route.request
        url = urlsplit(req.url)
        path = args.assets / url.path.lstrip('/')
        if req.method != 'GET' or not req.url.startswith(host + '/'):
            errors.append('Unexpected request outside the local test')
            return route.abort()
        if url.path == ROOM:
            path = args.page
        elif args.fleece and url.path == BOOK:
            print(prefix, 'Loading full local book', book.stat().st_size, 'bytes')
            return route.continue_()
        elif not (url.path == '/audio/bsb-1046.ogg' or
                  (path.suffix in ('.woff2', '.js') and
                   path.resolve().parent in (args.assets / 'audio', args.assets / 'fonts'))):
            path = None
        if not path:
            errors.append('Unexpected request ' + url.path[:80])
            route.abort()
            return
        route.fulfill(path=path)

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda err: errors.append(str(err)[:180]))
    p.on('console', lambda msg: errors.append(msg.text[:180]) if msg.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function

    def shot(name):
        if args.evidence and (not reduced or name in ('continued', 'fallback')):
            p.screenshot(path=args.evidence / f'{prefix}-{name}.jpg', quality=78)

    def press(loc):
        loc.tap() if phone else loc.click()

    def hit(selector):
        press(p.locator(selector))

    def answer(key):
        hit(f'#box [data-a="{key}"]')

    def point(verb, x, y):
        hit(f'#bar [data-v="{verb}"]')
        b = p.locator('#cv').bounding_box()
        (p.touchscreen.tap if phone else p.mouse.click)(
            b['x']+x*b['width']/320, b['y']+y*b['height']/190)

    def msg(phrase, name=None):
        wait('!!__gp.msg()')
        actual = ev('__gp.msg()')
        print(prefix, name or '-', actual[:70])
        assert phrase in actual, (phrase, actual)
        p.wait_for_timeout(230)
        if name == 'gift' and not baseline:
            listen()
        if name == 'pokes' and not baseline:
            assert 'FAHL' in p.locator('#box').inner_text()
        assert not p.locator('#box canvas[data-p]').count()
        if name:
            shot(name)
        # Enter on a focused Read button toggles narration.
        if phone or ev("['rab','snd'].includes(document.activeElement.id)"):
            hit('#box')
        else:
            p.keyboard.press('Enter')
        p.wait_for_timeout(60)

    def idle():
        wait('__gp.idle()')

    def enter(n, words):
        wait(f'__gp.scene()==="p{n}" && (__gp.carding() || !!__gp.msg())')
        p.wait_for_timeout(680)
        if baseline and ev('__gp.msg()') == 'There’s a quiet pause.':
            shot('late'+str(n))
            hit('#box')
            p.wait_for_timeout(200)
        if p.locator('#card.show').count():
            shot('card'+str(n))
            hit('#card')
        msg(words, 'open'+str(n))
        idle()
        shot('p'+str(n))
        if n != 1:
            dim = [320, 190] if n == 4 or baseline else [1629, 965]
            assert ev('[cv.width,cv.height]') == dim
            assert ev('__gp.room()') == ('clachan' if n == 4 else 'smhouse')
        assert not ev('__told.left')

    def menu(action):
        hit('#bar [data-v=menu]')
        answer(action)

    def talk():
        point('talk', *woman)

    def command(words):
        field = p.locator('#cmdin')
        field.fill(words)
        field.press('Enter')

    def ask():
        if baseline and phone:
            command('Talk to Seanmhair')
        else:
            talk()
        wait('!!__gp.dlg()')
        assert ev('__gp.opts()') == QUESTIONS

    def at_fire():
        p.goto(host + ROOM)
        ev('document.fonts.ready')
        hit('#bnew')
        enter(1, 'Kirsty MacKay')
        for v, x, y, words in [('look', 211, 79, 'old ship'), ('talk', 150, 140, 'rent'),
                               ('look', 39, 108, 'grandmother'), ('use', 39, 108, 'Hector sailed')]:
            point(v, x, y)
            msg(words)
            if v != 'use':
                idle()
        msg('Why did they go?')
        wait('!!__gp.dlg()')
        assert ev('__gp.opts()') == ['Go and find Seanmhair at the house', 'Not yet']
        answer('o0')
        enter(2, 'middle of the floor')

    def inspect():
        for x, y, label, reply in [
                (42, 126, 'the creel of peats', 'peat fire'), (152, 149, 'the fire', 'peat fire'),
                (79, 18, 'the thatch', 'smoky old thatch'), (137, 74, 'the stone walls', 'no chimney'),
                (263, 103, 'the cow', 'same roof'), (78, 96, 'the box bed', 'against the wall'),
                (225, 135, 'a bowl of wool', 'ready to spin'), (20, 98, 'the door', 'door.'),
                (182, 121, 'Seanmhair', 'by the fire'), (100, 149, 'yourself', 'Kirsty MacKay')]:
            point('look', x, y)
            actual = p.locator('#sceneLabel').text_content()
            assert actual == label, (x, y, actual, label)
            msg(reply)
            idle()
        assert len(ev('__told.spots()')) == 10
        point('talk', 263, 103)
        msg('cow')
        idle()
        point('use', 20, 98)
        msg('Not yet.')
        idle()
        for hint in ['getting low', 'by the door', 'Pick the hand']:
            hit('#hintb')
            msg(hint)
            idle()
        assert ev('[__gp.S().score,__aud.step().touch]') == [5, 'peats']

    def motion(on):
        from io import BytesIO
        from PIL import Image, ImageChops

        assert ev('__gp.motion()') == on
        cv = p.locator('#cv')
        assert cv.evaluate('c=>[c.width,c.height]') == [1629, 965]
        b = cv.bounding_box()

        def frame():
            return Image.open(BytesIO(p.screenshot())).convert('RGB')

        first = frame()
        p.wait_for_timeout(720)
        delta = ImageChops.difference(first, frame())
        if not on:
            assert not delta.crop((round(b['x']), round(b['y']), round(b['x']+b['width']),
                                   round(b['y']+b['height']))).getbbox()
            return
        for name, x, y, r, d in [('fire', 144, 141, 160, 156), ('smoke', 141, 55, 187, 112)]:
            crop = delta.crop((int(b['x']+x*b['width']/320), int(b['y']+y*b['height']/190),
                               int(b['x']+r*b['width']/320), int(b['y']+d*b['height']/190)))
            count = sum(crop.convert('L').histogram()[5:])
            print(prefix, name, count, 'visible changes')
            assert count > 3, name

    def listen():
        initial = ev('__gp.msg()')
        for control in ['#snd', '#rab']:
            for state in ('true', 'false'):
                hit(control)
                assert p.locator(control).get_attribute('aria-pressed') == state
                assert ev('__gp.msg()') == initial
        assert not ev('__gp.ra()') and not ev('__gp.rec()[1]')

    def held(key):
        p.locator('#cmdin').fill('Talk to Seanmhair')
        p.keyboard.down(key)
        try:
            if key == 'Space':
                p.keyboard.press('Enter')
            wait('!!__gp.dlg()')
            assert ev('document.activeElement.dataset.a') == 'o0'
            for _ in range(3):
                p.keyboard.down(key)
                p.wait_for_timeout(70)
        finally:
            p.keyboard.up(key)
        p.wait_for_timeout(150)
        assert ev('__gp.opts()') == QUESTIONS
        print(prefix, key, 'left the choice open')

    def long_touch():
        hit('#bar [data-v=talk]')
        b = p.locator('#cv').bounding_box()
        cdp = ctx.new_cdp_session(p)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{
            'x': b['x']+woman[0]*b['width']/320, 'y': b['y']+woman[1]*b['height']/190}]})
        wait('!!__gp.dlg()')
        p.wait_for_timeout(650)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        cdp.detach()
        p.wait_for_timeout(180)
        assert ev('__gp.opts()') == QUESTIONS

    def fleece():
        hit('#gameb')
        assert ev('__gp.opts()') == ['From fleece to cloth', 'Not now']
        answer('g_fleece')
        f = p.frame_locator('#gframe iframe')
        assert ev('__gp.frame()') == '../#game=fleece&embed=1'
        wrong = f.locator('.gopts button').filter(has_text='Start spinning')
        wrong.wait_for(timeout=90000)
        press(wrong)
        assert wrong.is_disabled()
        for name in ('Wash it', 'Card it', 'Spin them', 'Mill it'):
            press(f.locator('.gopts button').filter(has_text=name))
            if name == 'Spin them':
                shot('spinning')
            press(f.locator('.gnext'))
        f.get_by_text('In Gaelic homes in Scotland', exact=False).first.wait_for()
        shot('cloth')
        hit('#gfback')
        idle()
        assert ev('[__gp.frame(),__gp.scene(),__gp.S().score,__aud.step().touch]') == [None, 'p2', 5, 'peats']

    def resume():
        wait("""() => {
            const stored=JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'));
            return stored && JSON.parse(stored).S.f.q_2 === 1;
        }""")
        p.reload()
        hit('#bcont')
        idle()
        assert ev('[__gp.scene(),__gp.S().score,__aud.step().k]') == ['p2', 6, 1]
        wait('document.querySelector("#cv").width===1629')
        motion(False)
        shot('continued')
        # A decoder failure must leave an interactive room on the original grid.
        p.add_init_script("""const prop=Object.getOwnPropertyDescriptor(HTMLImageElement.prototype,'src');
            Object.defineProperty(HTMLImageElement.prototype,'src',{...prop,set(url){
              if(url.startsWith('data:image/webp;')){
                this.addEventListener('error',()=>window.failed=true);
                url='data:image/webp;base64,AA==';
              }
              prop.set.call(this,url);
            }});""")
        p.reload()
        wait('window.failed')
        hit('#bcont')
        idle()
        wait("""() => getComputedStyle(cv).visibility === 'visible'
                 && cv.getContext('2d').getImageData(24,100,1,1).data[3] === 255""")
        assert ev('[__gp.scene(),cv.width,cv.height]') == ['p2', 320, 190]
        shot('fallback')
        point('look', 176, 136)
        msg('by the fire')
        idle()

    woman = (176, 136) if baseline else (182, 121)
    try:
        at_fire()
        if args.fleece:
            fleece()
            return
        if not baseline:
            motion(not reduced)
            if not reduced:
                menu('motion')
                answer('close')
                idle()
                motion(False)
                menu('motion')
                answer('close')
                idle()
                inspect()
            p.keyboard.down('ArrowLeft')
            try:
                wait('__gp.hero().x < 88')
            finally:
                p.keyboard.up('ArrowLeft')
            idle()
        talk()
        msg('getting low', 'early')
        idle()
        point('use', 42, 126)
        msg('fresh peat', 'peat')
        idle()
        if reduced:
            resume()
            return
        if not baseline:
            point('use', 42, 126)
            msg('closer look')
            idle()
            assert ev('[__gp.S().score,__gp.count("spindle")]') == [6, 0]
        talk()
        msg('puts her spindle', 'gift')
        msg('Idle hands', 'ship')
        msg('closes your fingers', 'keepsake')
        idle()
        talk()
        msg('Tapadh leat', 'thanks')
        idle()
        assert ev('__gp.count("spindle")') == 1
        if not baseline:
            command('Look at spindle')
            msg('worn smooth')
            idle()
            hit('#hot [data-id=spindle]')
            assert ev('__gp.S().item') == 'spindle'
            command('Use spindle on wool')
            msg('somewhere else')
            idle()
        menu('save')
        msg('Game saved')
        idle()
        if baseline:
            ask()
        elif phone:
            long_touch()
        else:
            held('Enter')
        shot('questions')
        answer('o2')
        p.wait_for_timeout(250)
        if ev('__gp.msg()'):
            assert baseline
            msg('quiet pause', 'pause')
        idle()
        ask()
        answer('o0')
        enter(5, 'remember where')
        talk()
        msg('holds your hand', 'hand')
        enter(4, 'last service')
        menu('restore')
        msg('Game restored')
        idle()
        if not phone and not baseline:
            held('Space')
        else:
            ask()
        answer('o1')
        enter(6, 'thinks about it')
        if not baseline:
            point('look', 152, 150)
            msg('peat fire')
            idle()
            assert ev('__aud.step().k') == 0
        talk()
        msg('fàilte', 'pokes')
        idle()
        point('look', 152, 150)
        msg('second part', 'fire')
        p.locator('#rin').wait_for()
        shot('riddle')
        if not baseline:
            p.locator('#rin').fill('hello')
            answer('go')
            assert 'Not quite' in p.locator('#rmsg').inner_text()
            answer('hint')
            assert 'welcome' in p.locator('#rmsg').inner_text()
        p.locator('#rin').fill('fàilte')
        answer('go')
        msg('Seanmhair nods', 'win')
        enter(4, 'last service')
        assert ev('[__gp.S().f.rid_r1,__gp.count("spindle")]') == [1, 1]
    except Exception:
        print(prefix, ev('window.__gp && [__gp.scene(),__gp.xy(),__gp.opts(),__gp.msg(),__aud.step()]'))
        shot('failure')
        raise
    finally:
        ctx.close()
        if args.fleece:
            server.shutdown()
            server.server_close()
        assert not errors, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path, default=ROOT / ROOM.strip('/') / 'index.html')
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--before', action='store_true')
    parser.add_argument('--fleece', action='store_true')
    parser.add_argument('--motion', choices=['both', 'on', 'reduced'], default='both')
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--width', type=int, choices=HEIGHT)
    args = parser.parse_args()
    if args.motion == 'reduced' and (args.fleece or args.before):
        parser.error('--motion reduced runs the new room checks only')
    args.assets = args.assets.resolve()
    if args.evidence:
        args.evidence.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(args.page.read_bytes()).hexdigest()
    print('Adventure SHA-256', digest)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-dev-shm-usage', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        for width in ([args.width] if args.width else HEIGHT):
            if args.motion != 'reduced':
                check(browser, args, width)
            if not args.before and not args.fleece and args.motion != 'on':
                check(browser, args, width, reduced=True)
            print('Passed', width)
        browser.close()
    assert digest == hashlib.sha256(args.page.read_bytes()).hexdigest(), 'Adventure changed during test'


if __name__ == '__main__':
    main()
