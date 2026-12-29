"""Try all three routes through the hold, including both outcomes at the hatch.

Use --earlier only for the drawing in 1.8.13. It reproduces the intercepted
taps, extra replies and unintended choice. No game state is injected.
"""
import argparse
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM, OFFERS


def check(browser, args, width):
    phone = width == 390
    earlier = args.earlier
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if args.reduced else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(35000)
    ctx.set_default_navigation_timeout(95000)
    html = args.page.read_bytes()

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if path == ROOM:
                return route.fulfill(body=html, content_type='text/html; charset=utf-8')
            asset = (args.assets / path.lstrip('/')).resolve()
            if asset.parent in (args.assets/'fonts', args.assets/'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function

    def hit(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def idle():
        wait('__gp.idle()')

    def snap(name):
        if args.evidence:
            p.screenshot(path=args.evidence / f'{width}-{name}.png')

    def state():
        return ev("""() => {
            const {scene, f, score, inv, notes} = __gp.S()
            return [scene, f['q_'+scene.slice(1)], score, inv, notes.length]
        }""")

    def at(n, step=0):
        idle()
        s = state()
        assert s[:2] == [f'p{n}', step], s
        assert not errors and not ev('__told.left'), errors
        if 11 <= n <= 16 and not earlier:
            wait('__aud.hold().active')
            assert ev('[__aud.hold().page,cv.width,cv.height]') == [n, 1344, 798]
            assert ev('typeof cv.onclick === "function"')
        elif 11 <= n <= 16:
            assert ev('[!!__aud.hold?.().active,cv.width,cv.height,cv.onclick]') == [
                False, 320, 190, None]
        print(width, s, flush=True)
        snap(f'{n}-{step}')

    def line(words, name=None, repeat=False):
        wait('!!__gp.msg()')
        text = ev('__gp.msg()')
        assert words in text, (words, text)
        p.wait_for_timeout(230)
        if name:
            snap(name)
        if phone:
            hit('#box p')
        elif repeat:
            p.keyboard.down('Enter')
            try:
                p.keyboard.down('Enter')
            finally:
                p.keyboard.up('Enter')
        else:
            p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=text)

    def command(text):
        idle()
        p.locator('#cmdin').fill(text)
        p.keyboard.press('Enter')

    def act(verb, x, y, label, *lines):
        idle()
        if verb == 'item':
            hit('#bar [data-v=walk]')
            hit('#hot [data-id=spindle]') if phone else p.keyboard.press('1')
        else:
            hit('#bar [data-v='+verb+']')
        b = p.locator('#cv').bounding_box()
        (p.touchscreen.tap if phone else p.mouse.click)(
            b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)
        actual = p.locator('#sceneLabel').text_content()
        assert actual == label, (verb, x, y, label, actual)
        for text in lines:
            line(text)

    def menu(key):
        idle()
        hit('#bar [data-v=menu]')
        hit('#box [data-a='+key+']')
        if key == 'motion':
            p.keyboard.press('Escape')
        else:
            line('Game saved' if key == 'save' else 'Game restored')
        idle()

    def arrival():
        wait('__gp.carding()')
        p.wait_for_timeout(680)
        if ev('__gp.carding()'):
            if phone:
                try:
                    p.locator('#card.show').tap(timeout=1600)
                except PlaywrightTimeoutError:
                    # The title card also closes by itself after 2.9 seconds.
                    if ev('__gp.carding()'):
                        raise
            else:
                p.keyboard.press('Enter')

    def choose(label, decline=False):
        wait('!!__gp.msg() || __gp.opts().length > 0')
        assert ev('__gp.opts()') == [label, 'Not yet'], (label, ev('__gp.dlg()'))
        before = state()
        if phone:
            hit('#box [data-a=o'+str(int(decline))+']')
        else:
            if decline:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')
        if decline:
            p.wait_for_timeout(260)
            assert state() == before
            if earlier and ev('__gp.msg()'):
                line('quiet pause', 'extra-reply')
            idle()
        elif not earlier or before[0] != 'p12':
            arrival()

    def move_on(n):
        wait('n => __gp.scene()==="p"+n', arg=n)
        wait('__gp.msg() || __gp.idle()')
        if earlier and ev('__gp.msg()'):
            line('quiet pause', 'extra-reply-'+str(n))
        at(n)

    def prepare():
        command('teacher')
        hit('#box [data-a=c_p8]')
        arrival()
        line('hold is dark', '8-open')
        at(8)
        act('talk', 236, 152, 'Annie', 'Frasers')
        act('look', 96, 153, 'The piper', 'young man')
        act('talk', 96, 153, 'The piper')
        line('Between about 180 and 190', repeat=True)
        choose(OFFERS[0][3], True)
        at(8, 2)
        menu('save')
        return state()

    def keep():
        act('use', 64, 112, 'your bunk')
        choose(OFFERS[1][3])
        line('tuck your oatcakes', '10-open')
        at(10)
        painted = ev('!!__aud.hold?.().active')
        if earlier:
            act('look', 60, 157, 'Donald', 'Donald.')
        else:
            act('look', *((102, 130) if painted else (60, 157)), 'yourself', 'Kirsty')
            act('look', *((30, 121) if painted else (28, 141)), 'Mother', 'Mother.')
            act('look', 128, 139, 'a bag of wool', 'wool')
        bunk = (71, 118) if painted else (64, 112)
        donald = (53, 126) if painted else (58 if earlier else 86, 161)
        act('use', *bunk, 'your bunk', 'fuzzy', 'grey and furry')
        act('talk', *donald, 'Donald', 'beard')

    def spin():
        act('use', 128, 139, 'a bag of wool')
        choose(OFFERS[2][3])
        move_on(11)
        assert ev('__gp.count("spindle")') == 1
        act('item', 128, 139, 'a bag of wool', 'tuft')
        girls = (212, 160) if earlier else (247, 120)
        spinner = (270, 149) if earlier else (294, 120)
        act('talk', *girls, 'The other girls', 'Annie watches')
        act('talk', *spinner, 'One of the mothers', 'storm', 'wrong about that')

    def dance():
        act('talk', 96, 153, 'The piper')
        choose(OFFERS[0][3])
        line('eats your oatcake')
        at(9)
        act('talk', 176, 142, 'The piper', 'wipes the crumbs')
        act('talk', 128, 143, 'Annie', 'That wasn', 'That evening')
        act('look', 252, 142, 'The old men', 'For one evening', 'best-known')
        nurse(True)
        storm()

    def nurse(help_mother):
        arrival()
        line('weeks go on', '12-open')
        at(12)
        if not earlier:
            act('look', 260, 120, 'Mother', 'Mother and the other women')
            assert state()[1] == 0
        act('look', 270 if earlier else 302, 85, 'the blankets', 'sickness')
        at(12, 1)
        if earlier:
            act('look', 270, 85, 'the other bunks', 'Nearly')
            act('look', 270, 41, 'the blankets', 'Blankets hung')
        else:
            act('look', 302, 85, 'the blankets', 'Blankets hung')
            act('look', 217, 87, 'the other bunks', 'Nearly')
            act('look', 215, 124, 'the water barrels', 'taste of the barrels')
        if help_mother:
            x, y = (236, 150) if earlier else (260, 120)
            who, offer = 'Mother', 'Help Mother nurse the sick'
        else:
            x, y = (58, 161) if earlier else (48, 120)
            who, offer = 'Donald', 'Keep Donald away from the sick, and keep him busy'
        for decline in (True, False):
            act('talk', x, y, who)
            choose(offer, decline)
        move_on(13 if help_mother else 14)
        act('look', 270 if earlier else 302, 41 if earlier else 85, 'the blankets', 'Blankets hung')
        if help_mother:
            if not earlier:
                act('look', 164, 143, 'yourself', 'Kirsty')
            act('use', 200 if earlier else 194, 132 if earlier else 123, 'the water barrels', 'carry water')
            act('talk', 180 if earlier else 65, 154 if earlier else 110, 'Annie', 'little brother', 'Eighteen', 'smallpox')
        else:
            act('talk', 58 if earlier else 18, 161 if earlier else 134, 'Donald', 'tell him')
            act('talk', 180 if earlier else 65, 154 if earlier else 110, 'Annie', 'quiet', 'smallpox')

    def storm():
        arrival()
        line('nearly there', '15-open')
        at(15)
        if not earlier:
            act('look', 30, 116, 'Mother', 'Mother.')
            act('look', 128, 127, 'a bag of wool', 'wool')
        act('look', 161 if earlier else 116, 38 if earlier else 48, 'the lantern', 'swings')
        act('use', 64 if earlier else 41, 112 if earlier else 66, 'your bunk', 'both hands', 'gale')
        at(15, 1)
        if not earlier:
            act('look', 265, 110, 'Annie', 'Annie.')
            act('look', 98, 140, 'yourself', 'Kirsty')
            act('look', 116, 48, 'the lantern', 'swings')
            assert state()[1] == 1
        act('look', 161, 38 if earlier else 80, 'the hatch', 'blows itself out', 'Newfoundland')

    def share(path):
        arrival()
        line('Everyone is on short rations', '16-open')
        at(16)
        hugh, sack = (128, 128) if earlier else (254, 248)
        act('talk', hugh, 148 if earlier else 116, 'Hugh McLeod', 'opens the sack', 'careful')
        at(16, 1)
        act('look', sack, 139 if earlier else 151, 'Hugh’s sack', 'They taste')
        at(16, 2)
        if earlier:
            act('use', sack, 139 if earlier else 151, 'Hugh McLeod', 'speech bubble')
        else:
            act('look', 122, 130, 'a bag of wool', 'wool')
            act('look', 248, 151, 'Hugh’s sack', 'mould')
        if path == 'give':
            act('use', 161, 82, 'the hatch')
            line('real passenger')
            line('Share your food')
            for decline in (True, False):
                act('talk', 58 if earlier else 63, 161 if earlier else 133, 'Donald')
                choose('Give part of your share to Donald', decline)
        else:
            if path == 'eat':
                act('use', 141 if earlier else 248, 131 if earlier else 151, 'Hugh’s sack')
            else:
                act('use', 161, 82, 'the hatch')
            line('real passenger', path+'-note', repeat=True)
            p.wait_for_timeout(350)
            snap(path+'-after-note')
            print(width, path, state(), ev('__gp.opts()'), flush=True)
            if not earlier:
                choose('Eat your share' if path == 'eat' else 'Go up on deck to stand beside the piper', True)
                if path == 'eat':
                    if phone:
                        act('use', 248, 151, 'Hugh’s sack')
                    else:
                        command('use sack')
                    choose('Eat your share')
                else:
                    act('use', 161, 82, 'the hatch')
                    choose('Go up on deck to stand beside the piper')
        if path != 'deck':
            line('fifteenth of September', path+'-17')
            at(17)
        else:
            wait('__gp.S().f.endpg==="56" && __gp.room()==="hbow" && !!__gp.msg()')
            snap('56')
        assert not errors and not ev('__told.left'), errors

    try:
        p.goto(HOST+ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        saved = prepare()
        keep()
        nurse(True)
        storm()
        share('give')
        menu('restore')
        assert state() == saved
        spin()
        nurse(False)
        storm()
        share('eat')
        menu('restore')
        assert state() == saved
        dance()
        share('deck')
        print(width, 'finished', flush=True)
    except Exception:
        snap('failed')
        print(width, errors, ev('[__gp.scene(), __gp.msg(), __gp.opts(), __gp.xy()]'), flush=True)
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--earlier', action='store_true')
    parser.add_argument('--reduced', action='store_true')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                args=['--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                      '--disk-cache-size=1', '--media-cache-size=1'])
        for size in [args.width] if args.width else HEIGHT:
            check(br, args, size)
        br.close()
