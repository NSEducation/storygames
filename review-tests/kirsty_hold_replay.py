"""Check what is left to read after returning to Kirsty's hold.

Pass --previous FILE to make a save and chapter bookmarks with an earlier
release before loading the new page. All progress comes from playing.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM, OFFERS


def check(browser, args, width):
    phone = width == 390
    html = args.previous or args.page
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              reduced_motion='reduce' if args.reduced else 'no-preference',
                              service_workers='block')
    ctx.set_default_timeout(35000)
    ctx.set_default_navigation_timeout(95000)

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

    def progress():
        idle()
        return ev("""() => {
            const {scene, f, score, inv, notes, got, words} = __gp.S()
            return [scene, f['q_'+scene.slice(1)], score, inv, notes, got, words, __gp.xy()]
        }""")

    def at(n, step, pending):
        s = progress()
        assert s[:2] == [f'p{n}', step], s
        left = ev('__told.untold('+str(n)+')')
        assert left == pending, (s[:3], left, pending)
        assert not errors and not ev('__told.left'), errors
        assert len(set(s[4])) == len(s[4])
        print(width, s[:3], 'pending', left, 'notes', len(s[4]), flush=True)

    def line(words, name=None):
        wait('!!__gp.msg() || __gp.opts().length > 0')
        text = ev('__gp.msg()')
        assert text and words in text, (words, text)
        p.wait_for_timeout(215)
        if name:
            snap(name)
        if phone and html is args.page:
            hit('#box p')
        else:
            p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=text)

    def command(text):
        idle()
        p.locator('#cmdin').fill(text)
        p.keyboard.press('Enter')

    def act(command_text, x, y, *lines):
        idle()
        if phone and html is args.page:
            if command_text == 'spindle':
                hit('#bar [data-v=walk]')
                hit('#hot [data-id=spindle]')
            else:
                hit('#bar [data-v='+command_text.split()[0]+']')
            b = p.locator('#cv').bounding_box()
            p.touchscreen.tap(b['x'] + x*b['width']/320, b['y'] + y*b['height']/190)
        else:
            command('use spindle on wool' if command_text == 'spindle' else command_text)
        for text in lines:
            line(text)

    def answer(label, decline=False):
        wait('!!__gp.msg() || __gp.opts().length > 0')
        assert ev('__gp.opts()') == [label, 'Not yet'], ev('__gp.msg()')
        if phone:
            hit('#box [data-a=o'+str(int(decline))+']')
        else:
            if decline:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')

    def menu(name):
        idle()
        hit('#bar [data-v=menu]')
        hit('#box [data-a='+name+']')

    def save():
        s = progress()
        menu('save')
        line('Game saved')
        return s

    def restore(s):
        menu('restore')
        line('Game restored')
        assert progress() == s

    def resume():
        nonlocal html
        before = progress()
        wait("""() => {
            const s = JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'))).S
            const live = __gp.S()
            return s.scene === live.scene && s.f['st_'+s.scene]
                && s.f['q_'+s.scene.slice(1)] === live.f['q_'+s.scene.slice(1)]
                && s.notes.length === live.notes.length && s.f.k16note === live.f.k16note
        }""")
        html = args.page
        p.reload()
        hit('#bcont')
        assert progress() == before

    def jump(n, teacher=False):
        if teacher:
            command('teacher')
        else:
            menu('chap')
        hit(f'#box [data-a=c_p{n}]')
        line({8: 'hold is dark', 12: 'weeks go on', 15: 'nearly there', 16: 'short rations'}[n])

    def blankets():
        act('look blankets', 302, 85, 'Then the sickness')

    def bunk():
        xy = (41, 66) if html is args.page else (64, 112)
        act('use bunk', *xy, 'both hands', 'gale')

    def hugh():
        act('talk Hugh', 181, 148, 'opens the sack', 'careful man')

    def sack(note):
        act('use sack', 208, 139)
        if note:
            line('real passenger', '16-note')
        answer('Eat your share', True)

    def begin(i):
        jump(8, True)
        act('talk Annie', 236, 152, 'Frasers')
        act('look piper', 96, 153, 'young man')
        command_text, x, y, label, _ = OFFERS[i]
        act(command_text, x, y, 'Between about 180 and 190')
        answer(label)

    def care(n):
        # No opening words on either route. The first action unlocks paragraph zero.
        at(12, 1, [])
        if n == 13:
            act('talk Mother', 260, 120)
            answer('Help Mother nurse the sick')
            first = ('use barrels', 194, 123, 'carry water')
            last = ('little brother', 'Eighteen', 'smallpox')
        else:
            act('talk Donald', 48, 120)
            answer('Keep Donald away from the sick, and keep him busy')
            first = ('talk Donald', 18, 134, 'tell him')
            last = ('very quiet', 'smallpox')
        wait('n => __gp.scene()==="p"+n', arg=n)
        tail = [1, 2, 'f'] if n == 13 else [1, 'f']
        at(n, 0, [0]+tail)
        saved = save()
        act(*first)
        restore(saved)
        at(n, 0, [0]+tail)
        act(*first)
        resume()
        at(n, 1, tail)
        act('talk Annie', 65, 110, *last)
        line('nearly there')

    try:
        p.goto(HOST+ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        if args.previous:
            # Earlier TEACHER visits could copy completed tasks into bookmarks.
            jump(12, True)
            blankets()
            jump(12, True)
            jump(15, True)
            bunk()
            jump(15, True)
            jump(16, True)
            hugh()
            act('look sack', 208, 139, 'taste terrible')
            sack(True)
            old = save()
            jump(16, True)
            resume()
            restore(old)
            at(16, 2, [])
            sack(False)
            for n, left in [(12, [1]), (15, [1, 2, 'f']), (16, [1, 2, 'f'])]:
                jump(n)
                at(n, 0, left)

        begin(1)
        line('tuck your oatcakes')
        at(10, 0, [1, 2])
        painted = ev('!!__aud.hold?.().active')
        bunk10 = (71, 118) if painted else (64, 112)
        saved = save()
        act('use bunk', *bunk10, 'fuzzy', 'grey and furry')
        restore(saved)
        at(10, 0, [1, 2])
        act('use bunk', *bunk10, 'fuzzy', 'grey and furry')
        resume()
        at(10, 1, [2])
        donald10 = (53, 126) if painted else (86, 161)
        act('talk Donald', *donald10, 'beard')
        line('weeks go on')
        saved = save()
        blankets()
        restore(saved)
        at(12, 0, [1])
        snap('12-restored')
        blankets()
        resume()
        care(13)

        saved = save()
        bunk()
        restore(saved)
        at(15, 0, [1, 2, 'f'])
        snap('15-restored')
        bunk()
        resume()
        at(15, 1, [2, 'f'])
        act('look hatch', 161, 80, 'blows itself out', 'Newfoundland')
        line('short rations')
        saved = save()
        hugh()
        restore(saved)
        at(16, 0, [1, 2, 'f'])
        snap('16-restored')
        hugh()
        resume()
        at(16, 1, [2, 'f'])
        act('look sack', 208, 139, 'taste terrible')
        saved = save()
        sack(True)
        restore(saved)
        at(16, 2, ['f'])
        sack(True)
        resume()
        at(16, 2, [])
        sack(False)
        act('talk Donald', 58, 161)
        answer('Give part of your share to Donald')
        line('fifteenth of September')

        begin(2)
        wait('__gp.scene()==="p11"')
        at(11, 0, [0, 1, 2, 3])
        saved = save()
        act('spindle', 128, 139, 'tuft')
        restore(saved)
        at(11, 0, [0, 1, 2, 3])
        act('spindle', 128, 139, 'tuft')
        at(11, 1, [1, 2, 3])
        girls = (247, 120) if ev('__aud.hold?.().active') else (212, 160)
        act('talk girls', *girls, 'Annie watches')
        resume()
        at(11, 2, [2, 3])
        spinner = (294, 120) if ev('__aud.hold?.().active') else (270, 149)
        act('talk spinner', *spinner, 'storm', 'wrong about that')
        line('weeks go on')
        blankets()
        care(14)

        for n, first, left in [(12, blankets, [1]), (15, bunk, [1, 2, 'f']), (16, hugh, [1, 2, 'f'])]:
            jump(n, True)
            at(n, 0, left)
            first()
            jump(n)
            at(n, 0, left)
            first()
        # An earlier entry in Notes must not hide Hugh's note on this visit.
        act('look sack', 208, 139, 'taste terrible')
        resume()
        at(16, 2, ['f'])
        sack(True)
        resume()
        at(16, 2, [])
        sack(False)
        at(16, 2, [])
        print(width, 'hold returns passed', flush=True)
    except Exception:
        print(width, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        snap('failed')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    parser.add_argument('--reduced', action='store_true')
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = (args.page or args.assets / ROOM.strip('/') / 'index.html').read_bytes()
    if args.previous:
        args.previous = args.previous.read_bytes()
    if args.evidence:
        args.evidence.mkdir(exist_ok=True, parents=True)
    print('Adventure SHA-256', hashlib.sha256(args.page).hexdigest(), flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for w in [args.width] if args.width else HEIGHT:
            check(browser, args, w)
        browser.close()
