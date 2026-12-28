"""Play Clachan with the ordinary menus, touches, mouse and keyboard in offline Chromium.

Use --page FILE for a candidate. With --previous FILE, begin with a save
from that release. Use --details for the direct room, motion, and fallback.
Use --evidence DIR to save JPEGs during those checks. The game hooks are read only. No state is injected.
"""
import argparse
import hashlib
import re
from tempfile import NamedTemporaryFile
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HOST = 'https://offline.invalid'
ROOM = '/milling-table/kirsty-adventure/'
HEIGHT = {390: 844, 1366: 768}
NOTE = 'Hector families attended a last communion'
EXIT = {'hatch': (60, 158, 'Go below'), 'rail': (97, 119, 'Stand at the rail')}


def check(browser, args, width, mode=None):
    phone = width == 390
    reduced = phone if mode is None else mode == "reduced"
    source = args.previous or args.page
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if reduced else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(25000)
    ctx.set_default_navigation_timeout(90000)

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            asset = (args.assets / path.lstrip('/')).resolve()
            if path == ROOM:
                if mode == 'fallback':
                    # Only the new cast sheet fails. The scenery and walk cycle remain readable.
                    body, count = re.subn(r"this\.people\.src='data:image/webp;base64,[^']+'",
                                          "this.people.src='data:image/webp;base64,MA=='", source.read_text())
                    assert count == 1
                    return route.fulfill(body=body, content_type='text/html; charset=utf-8')
                return route.fulfill(path=source)
            if asset.parent in (args.assets / 'fonts', args.assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    tap = p.touchscreen.tap if phone else p.mouse.click

    def centre(selector):
        b = p.locator(selector).bounding_box()
        assert b, selector
        return b['x'] + b['width']/2, b['y'] + b['height']/2

    def hit(selector):
        tap(*centre(selector))

    def answer(key):
        hit(f'#box [data-a="{key}"]')

    def message(words):
        wait('!!__gp.msg()')
        actual = ev('__gp.msg()')
        assert words in actual, (words, actual)
        p.wait_for_timeout(220)

    def line(words):
        message(words)
        hit('#box p') if phone else p.keyboard.press('Enter')

    def act(verb, x, y, *lines):
        wait('__gp.idle()')
        hit(f'#bar [data-v="{verb}"]')
        b = p.locator('#cv').bounding_box()
        tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)
        for words in lines:
            line(words)

    def menu(key):
        wait('__gp.idle()')
        hit('#bar [data-v=menu]')
        answer(key)
        if key in ('save', 'restore'):
            line('Game saved.' if key == 'save' else 'Game restored.')
            wait('__gp.idle()')

    def resume():
        # Wait for the real autosave before closing the tab's document.
        wait("""() => {
            const s = JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'))).S
            return s.scene === __gp.scene() && s.f['st_'+s.scene]
                && s.f.q_4 === __gp.S().f.q_4 && s.notes.length === __gp.S().notes.length
        }""")
        p.reload()
        hit('#bcont')
        wait('__gp.idle()')

    def verify(step, tag, read=False):
        wait('__gp.idle()')
        remaining = [[1, 2, 'f'], [1, 2, 'f'], [2, 'f'], [] if read else ['f']][step]
        actual = ev("""[__gp.scene(),__gp.room(),__gp.S().f.q_4,__gp.S().score,
            __gp.S().inv,__gp.S().notes.filter(t=>t.includes('last communion')).length,
            __told.untold(4),__told.left]""")
        print(width, tag, actual, flush=True)
        expected = ['p4', 'clachan' if step < 2 else 'hdeck', step, start+step, [],
                    int(read), remaining, []]
        assert actual == expected, (actual, expected)

    def sail():
        act('talk', 150, 138, 'holds your hand for a moment')
        verify(1, 'woman')
        act('use', 225, 106, 'Afterward, the boats')
        verify(2, 'boats')

    def look():
        act('look', 44, 68, 'You look back at the hills')
        verify(3, 'hills')

    def check_choice(exit_name):
        p.wait_for_timeout(150)
        opts = ev('__gp.opts()')
        assert ev('__gp.scene()') == 'p4' and len(opts) == 2, (exit_name, opts)
        assert opts[0].startswith(EXIT[exit_name][2]) and opts[1] == 'Not yet', opts

    def note(exit_name, gesture):
        # A note is replaced by a focused button under the same press.
        act('use', *EXIT[exit_name][:2])
        message(NOTE)
        print(width, 'last note', gesture, flush=True)
        if gesture == 'tap':
            hit('#box p')
        elif gesture == 'hold':
            x, y = centre('#box p')
            cdp = ctx.new_cdp_session(p)
            cdp.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[dict(x=x,y=y)]))
            try:
                check_choice(exit_name)
            finally:
                cdp.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                cdp.detach()
        else:
            p.keyboard.down(gesture)
            try:
                check_choice(exit_name)
                assert ev('document.activeElement.dataset.a') == 'o0'
                for _ in range(3):
                    p.keyboard.down(gesture)
                    p.wait_for_timeout(50)
            finally:
                p.keyboard.up(gesture)
        check_choice(exit_name)

    def below():
        answer('o0')
        line('hold is dark')
        wait('__gp.idle()')
        assert ev('[__gp.scene(), __gp.S().score, __told.left]') == ['p8', start+4, []]

    def shot(tag):
        if not args.evidence:
            return
        with NamedTemporaryFile(dir=args.evidence, delete=False) as out:
            out.write(p.screenshot(type='jpeg', quality=69))
        Path(out.name).replace(args.evidence / f'{width}-{mode}-{tag}.jpg')

    def motion(enabled):
        assert ev('__gp.motion()') == enabled
        # The moving light to either side, the ship's reflection, then the whole scene.
        delta = ev("""async () => {
            const c = cv.getContext('2d')
            function pixels() {
                return [[158,74,61,19],[226,81,44,15],[284,74,33,19],[0,0,320,190]]
                    .map(([x,y,w,h]) => c.getImageData(x*cv.width/320,y*cv.height/190,
                        w*cv.width/320,h*cv.height/190).data)
            }
            const a = pixels()
            await new Promise(resolve => setTimeout(resolve, 550))
            return pixels().map((d,i) => {
                let n = 0
                for(let j=0;j<d.length;j+=4)
                    if(d[j]!==a[i][j] || d[j+1]!==a[i][j+1] || d[j+2]!==a[i][j+2]) n++
                return n
            })
        }""")
        print(width, mode, 'motion', enabled, delta, flush=True)
        assert (min(delta) > 10 if enabled else max(delta) == 0), delta

    def walk():
        hit('#bar [data-v=walk]')
        if phone:
            b = p.locator('#cv').bounding_box()
            session = ctx.new_cdp_session(p)
            session.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[
                dict(x=b['x']+.91*b['width'], y=b['y']+.95*b['height'])]))
        else:
            p.keyboard.down('ArrowRight')
        try:
            wait('__gp.hero().x > 264')
        finally:
            if phone:
                session.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
                session.detach()
            else:
                p.keyboard.up('ArrowRight')
        wait('__gp.idle()')
        print(width, 'walked beyond Father', ev('__gp.xy()'), flush=True)

    def gesture(who, x, y, box, reply):
        # Compare the actual pixels at the joined hands or nodding head with the released pose.
        sample = """([x,y,w,h]) => Array.from(cv.getContext('2d').getImageData(
            x*cv.width/320,y*cv.height/190,w*cv.width/320,h*cv.height/190).data)"""
        act('talk', x, y)
        # Take the sample on a browser frame, including on slower machines.
        state, middle = wait("""box => {
            const {action, progress} = __aud.clachan()
            if (progress < .34) return false
            const sample = """ + sample + """
            return [[action, progress, !!__gp.msg()], sample(box)]
        }""", arg=box).json_value()
        assert state[0] == who and state[1] < .7 and state[2] == reduced, state
        if who == 'gw4':
            assert ev('__gp.xy()') == [119, 153, 'clachan']
            shot('clasp')
        message(reply)
        assert ev('__aud.clachan().progress') == (.5 if reduced else 1)
        hit('#box p') if phone else p.keyboard.press('Enter')
        wait('__gp.idle() && !__aud.clachan().action')
        p.wait_for_timeout(90)
        rest = ev(sample, box)
        changes = sum(abs(a-b) > 15 for a,b in zip(middle, rest))
        print(width, mode, who, state, 'changed channels', changes, flush=True)
        assert changes > 65, changes
        if who == 'gw4' and not reduced:
            shot('release')

    def details():
        p.goto(HOST + ROOM + '?scene=p4')
        line('Nearly everyone')
        wait('__gp.idle()')
        if mode == 'fallback':
            assert ev('[__aud.clachan().active,cv.width,cv.height]') == [False,320,190]
            shot('entry')
            act('talk', 150, 138, 'holds your hand')
            act('use', 225, 106, 'Afterward')
        else:
            wait('__aud.clachan().active && cv.width===1626 && cv.height===967')
            assert ev('__gp.xy()') == [120, 170, 'clachan']
            motion(not reduced)
            menu('motion')
            p.keyboard.press('Escape')
            wait('__gp.idle()')
            motion(reduced)
            menu('motion')
            p.keyboard.press('Escape')
            wait('__gp.idle()')
            assert ev('__gp.motion()') == (not reduced)
            if not reduced:
                shot('entry')
                for x,y,label,words in [
                    (46,35,'the old church',NOTE), (110,110,'the old church',NOTE),
                    (83,86,'the old church',NOTE), (135,87,'the old church',NOTE),
                    (19,104,'behind the church','grass behind'),
                    (247,42,'the Hector','190 people'), (280,66,'the Hector','190 people'),
                    (187,60,'the hills','Seanmhair'), (189,85,'the loch','Loch Broom'),
                    (247,89,'the loch','Loch Broom'), (221,104,'the boats','waiting to row'),
                    (268,107,'the boats','waiting to row'), (120,150,'yourself','Kirsty MacKay'),
                    (99,127,'The minister','church door'), (136,134,'An old woman','staying'),
                    (180,145,'A neighbour','best clothes'), (228,144,'Mother','best clothes'),
                    (214,153,'Donald','Donald.'), (252,142,'Father','Father.')
                ]:
                    act('look', x, y)
                    actual = p.locator('#sceneLabel').text_content()
                    assert actual == label, (x, y, actual, label)
                    line(words)
                print(width, '19 look targets passed', flush=True)
                for x,y in ((221,104),(268,107)):
                    act('use', x, y, 'Not yet.')
                stones = [(12,97),(23,99),(163,100),(173,103)]
                if phone:
                    stones.reverse()
                for i,(x,y) in enumerate(stones):
                    lines = ('Old stones',) if i else ('While the families','Some of these','Clachan Church')
                    act('use', x, y, *lines)
                    assert p.locator('#sceneLabel').text_content() == 'behind the church'
                wait('__gp.idle()')
                assert ev('[__gp.S().f.sec_sK1,__gp.S().score]') == [1,4]
                walk()
                gesture('minister', 99,127, [94,108,13,12], 'He nods')
                gesture('gm2', 180,145, [174,124,13,12], 'He nods')
                act('talk', 228,144, 'Mother holds')
                act('talk', 214,153, 'Donald holds')
                act('talk', 252,142, 'Father is looking')
            gesture('gw4', 136,134, [124,131,8,6], 'holds your hand')
            assert ev('[__gp.S().f.q_4,__gp.S().score]') == [1, 2 if reduced else 5]
            act('talk', 150,138)
            if not reduced:
                wait('__aud.clachan().progress > .1')
                if phone:
                    tap(*centre('#cv'))
                else:
                    p.keyboard.press('Escape')
            line('takes your hand')
            act('use', 221 if reduced else 268, 104 if reduced else 107, 'Afterward')
        wait('__gp.idle() && __gp.room()==="hdeck" && !__aud.clachan().active')
        wait('__aud.deck().active && cv.width===1344 && cv.height===798')
        assert ev('__aud.deck().page') == 4
        act('look', 44,68, 'You look back')
        exit_name = 'rail' if reduced else 'hatch'
        note(exit_name, 'tap')
        answer('o0')
        wait('!!__gp.story().last')
        assert ev('__gp.story().last.next') == ('p7' if reduced else 'p8')
        assert not ev('__told.left') and not errors, errors
        print(width, mode, 'direct room passed', flush=True)

    try:
        if mode:
            return details()
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        act('look', 211, 79, 'old ship')
        act('talk', 150, 140, 'rent')
        act('look', 39, 108, 'grandmother')
        act('use', *( (276, 87) if phone else (237, 116) ), 'Hector sailed', 'Why did they go?')
        wait('!!__gp.dlg()')
        assert ev('__gp.opts()[0]').startswith('Walk down' if phone else 'Help Mother')
        answer('o0')
        if not phone:
            line('The sea chest is not big')
            act('use', 101, 154, 'fold the blanket')
            act('use', 141, 163, 'iron pot goes')
            act('use', 184, 124, 'take the stone out', 'four times.')
            act('use', 22, 58)
        line('Nearly everyone')
        start = 5 if phone else 9
        verify(0, 'arrival')
        menu('save')
        if args.previous:
            source = args.page
            resume()
            verify(0, 'previous Continue')
            menu('restore')
            verify(0, 'previous Restore')

        sail()
        look()
        note('hatch', 'tap' if phone else 'Enter')
        below()
        menu('restore')
        verify(0, 'same tab from 8')
        sail()
        resume()
        verify(2, 'Continue on deck')
        look()
        note('rail', 'hold' if phone else 'Space')
        answer('o1')
        verify(3, 'declined', read=True)
        resume()
        verify(3, 'Continue after declining', read=True)
        act('use', *EXIT['hatch'][:2])
        check_choice('hatch')
        below()
        resume()
        menu('restore')
        verify(0, 'fresh Restore from 8')
        sail()
        look()
        note('hatch', 'tap')
        below()
        menu('chap')
        answer('c_p4')
        line('Nearly everyone')
        verify(0, 'Chapters from 8')
        sail()
        look()
        note('rail', 'tap')
        answer('o0')
        line('sails fill')
        wait('__gp.idle()')
        assert ev('[__gp.scene(),__gp.S().score,__told.left]') == ['p7', start+4, []]
        assert not errors, errors
        print(width, 'Clachan passed')
    except Exception:
        print(width, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__told.untold(4)]'))
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--previous', type=Path)
    group.add_argument('--details', action='store_true')
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    if args.evidence:
        args.evidence.mkdir(parents=True, exist_ok=True)
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    print('Adventure SHA-256', hashlib.sha256(args.page.read_bytes()).hexdigest())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in ([args.width] if args.width else HEIGHT):
            for mode in (('normal', 'reduced', 'fallback') if args.details else (None,)):
                check(browser, args, width, mode)
        browser.close()
