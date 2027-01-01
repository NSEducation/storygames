"""Play the three ways to the snowshoe lesson. Check its title and the
titles for hiding and asking Father. Run with Playwright 1.45 or later.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM


# The first card has no subtitle, even after a card that had one.
TITLES = {
    27: (['Your shelter at Piktuk'], 'peek27', 'peek', 'girl24'),
    28: (['Piktuk', 'late winter 1774'], 'snowshoe28', 'snowshoe', 'hunter28'),
    29: (['Your shelter', 'a winter night'], 'night29', 'inside', 'father29'),
}


def check(browser, args, source, width):
    phone = width == 390
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              has_touch=phone, is_mobile=phone, offline=True,
                              reduced_motion='reduce' if phone else 'no-preference',
                              service_workers='block')
    errors = []

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            path = urlsplit(req.url).path
            if path == ROOM:
                return route.fulfill(body=source, content_type='text/html; charset=utf-8')
            asset = (args.assets / path.lstrip('/')).resolve()
            if asset.parent in (args.assets / 'fonts', args.assets / 'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    ctx.set_default_navigation_timeout(180000)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    press = p.keyboard.press
    story = json.loads(re.search(rb'\nconst ORIG=(.*?);\r?\n', source)[1])
    game = json.loads(re.search(rb'\nconst GAME=(.*?);\r?\n', source)[1])

    def hit(selector):
        button = p.locator(selector)
        button.tap() if phone else button.click()

    def idle():
        wait('__gp.idle() || __gp.msg() || __gp.opts().length')
        assert ev('__gp.idle()'), ev('[__gp.msg(), __gp.opts()]')
        assert not errors and not ev('__told.left.length'), errors

    def command(text):
        idle()
        p.fill('#cmdin', text)
        press('Enter')

    def reading(text):
        wait('__gp.msg() || __gp.opts().length')
        assert ev('__gp.msg()') == text, (text, ev('__gp.msg()'))

    def line(text, capture=None):
        reading(text)
        p.wait_for_timeout(210)  # Reading input is guarded for 180 ms.
        if args.capture and capture:
            p.screenshot(path=args.capture / f'{width}-{capture}.png')
        press('Enter')
        wait('t => __gp.msg() !== t', arg=text)

    def say(action, text):
        command(action)
        line(text)

    def choice(action, n, index):
        command(action)
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [story[str(n)]['c'][index], 'Not yet']
        assert ev('document.activeElement.dataset.a') == 'o0'

    def picture(n):
        _, css, art, target = TITLES[n]
        assert ev('name => game.classList.contains(name)', css)
        wait('name => __aud[name]().active', arg=art)
        assert ev('[cv.width,cv.height]') == [1344, 798]
        assert ev('id => __aud.tapPoint(id).share > 0', target)

    def title(previous, n, advance, score):
        label = f'{previous}-{n}'
        # Pause just before accepting the choice, closing the last line
        # or submitting USE BACK. Give the zero-delay timer one tick.
        p.clock.pause_at(ev('Date.now() / 1000') + 2)
        press('Space' if n == 29 else 'Enter')
        p.clock.run_for(1)
        text, css, _, _ = TITLES[n]
        assert ev('[__gp.scene(), __gp.carding(), __gp.msg()]') == [f'p{n}', True, None]
        card = p.locator('#card.show')
        assert card.locator('h1').all_text_contents() == text[:1]
        assert card.locator('p').all_text_contents() == text[1:]
        assert card.get_attribute('aria-live') == 'polite'
        tick = p.clock.fast_forward
        tick(378)  # Check both sides of the 380 ms room change.
        assert not ev('name => game.classList.contains(name)', css)
        tick(1)
        assert ev('name => game.classList.contains(name)', css)
        tick(219)  # At 599 ms neither input may finish the card.
        # Browser CSS transitions continue while game time is paused.
        wait('getComputedStyle(card).opacity === "1"', polling=30)
        assert card.evaluate('c => c.scrollWidth <= c.clientWidth && c.scrollHeight <= c.clientHeight')
        if args.capture:
            p.screenshot(path=args.capture / f'{width}-{label}.png')
        point = card.bounding_box()
        pointer = p.touchscreen.tap if phone else p.mouse.click
        x, y = point['x'] + point['width'] / 2, point['y'] + point['height'] / 2
        pointer(x, y)
        press('Enter')
        assert ev('__gp.carding() && !__gp.msg()')
        if advance == 'auto':
            tick(2300)  # Still visible at 2899 ms.
            assert ev('__gp.carding() && !__gp.msg()')
            tick(1)
        else:
            tick(1)
            if advance == 'tap':
                p.touchscreen.tap(x, y)
            elif advance == 'click':
                p.mouse.down()
            else:
                press(advance)
        assert ev('!__gp.carding() && !document.querySelector("#card.show")')
        tick(319)
        assert not ev('__gp.msg() || __gp.idle()')
        tick(1)
        first = story[str(n)]['p'][0]
        assert ev('__gp.msg()') == first
        press('Enter')
        if advance == 'click':
            tick(200)  # Release over the new room after its input guard.
            p.mouse.up()
        assert ev('__gp.msg()') == first
        p.clock.resume()
        wait('getComputedStyle(card).opacity === "0"')
        picture(n)
        line(first, f'{label}-opening')
        idle()
        step = ev('__aud.step()')
        assert (step.get('talk') or step.get('look')) == TITLES[n][3]
        assert ev('__gp.S().score') == score
        print(width, label, advance, score, ev('__gp.S().inv'), flush=True)

    def progress():
        idle()
        return ev("""() => {
            const {scene, score, inv, got, notes, words, f} = __gp.S()
            return {scene, score, inv, got, notes, words, bubbles: !!f.sec_sK2, xy: __gp.xy()}
        }""")

    try:
        p.clock.install()
        p.goto(HOST + ROOM)
        hit('#bnew')
        line(story['1']['p'][0])
        assert ev('__gp.motion()') == (not phone)
        command('teacher')
        hit('#box [data-a=c_p24]')
        line(story['24']['p'][0])
        say('look toboggan', 'The toboggan is piled with meat.')
        say('talk girl', story['24']['p'][1])
        say('talk girl', story['24']['p'][2])
        command('talk mother')
        line(story['24']['hnote'])
        hit('#box [data-a=o1]')
        say('save', 'Game saved.')
        greeting = progress()

        choice('talk mother', 24, 2)
        title(24, 27, 'tap' if phone else 'auto', 6)
        command('look girl')
        reading(story['27']['p'][1])
        title(27, 28, 'Space', 8)
        say('look hunter', story['28']['p'][1])
        say('talk neighbour', story['28']['p'][2])
        choice('talk father', 28, 0)
        title(28, 29, 'auto' if phone else 'click', 11)
        command('talk father')
        for text in story['29']['p'][1:4]:
            line(text)

        say('restore', 'Game restored.')
        assert progress() == greeting
        choice('talk girl', 24, 0)
        hit('#box [data-a=o0]')
        lesson = story['25']['p']
        line(lesson[0])
        say('use spindle on girl', lesson[1])
        say('look root', lesson[2])
        say('talk girl', lesson[3])
        line(game['search']['25'][1])
        command('talk girl')
        reading(lesson[4])
        title(25, 28, 'tap' if phone else 'click', 13)
        shoes = progress()
        assert shoes['inv'] == ['spindle', 'snowshoes']
        say('look hunter', story['28']['p'][1])
        hit('#bar [data-v=menu]')
        hit('#box [data-a=chap]')
        hit('#box [data-a=c_p28]')
        line(story['28']['p'][0])
        assert progress() == shoes
        picture(28)

        say('restore', 'Game restored.')
        assert progress() == greeting
        choice('use ground', 24, 1)
        hit('#box [data-a=o0]')
        shore = story['26']['p']
        line(shore[0])
        say('look harbour', shore[1])
        say('look bubbles', shore[2])
        visit = game['secrets']['sK2']
        command('use bubbles')
        for text in visit['p'] + [visit['fact']]:
            line(text)
        idle()
        p.fill('#cmdin', 'use back')
        title(26, 28, 'Enter' if phone else 'auto', 12)
        bubbles = progress()
        assert bubbles['bubbles'] and visit['fact'] in bubbles['notes'] and not bubbles['inv']
        # Continue should resume play. Choosing Chapters replays the first line.
        say('save', 'Game saved.')
        say('restore', 'Game restored.')
        p.reload()
        hit('#bcont')
        assert progress() == bubbles
        picture(28)
        say('look hunter', story['28']['p'][1])
        say('talk neighbour', story['28']['p'][2])
        choice('use trail', 28, 1)
        hit('#box [data-a=o0]')
        line(story['31']['p'][0])
        idle()
        wait('__aud.map31().active')
        assert ev('__gp.scene() === "p31" && !__aud.snowshoe().active')
        print(width, 'passed')
    except Exception:
        print(width, errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),game.className]'))
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    if args.capture:
        args.capture.mkdir(parents=True, exist_ok=True)
    source = (args.page or args.assets / ROOM.strip('/') / 'index.html').read_bytes()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas',
                                           '--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1', '--media-cache-size=1'])
        for width in [args.width] if args.width else HEIGHT:
            check(browser, args, source, width)
        browser.close()
