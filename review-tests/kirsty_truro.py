"""Run from the site root. Check both walks and saved reading positions, with real inventory."""
import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--page', type=Path, default='milling-table/kirsty-adventure/index.html')
parser.add_argument('--assets', type=Path, default='.', help='site root with fonts/ and audio/')
args = parser.parse_args()
source = args.page.read_text()
story = json.JSONDecoder().raw_decode(source.split('const ORIG=', 1)[1])[0]
game = json.JSONDecoder().raw_decode(source.split('const GAME=', 1)[1])[0]
url = 'https://offline.invalid/milling-table/kirsty-adventure/'


def check(browser, phone):
    errors = []
    ctx = browser.new_context(viewport=dict(width=390, height=844) if phone else dict(width=1366, height=768),
                              is_mobile=phone, has_touch=phone, offline=True, service_workers='block',
                              reduced_motion='reduce' if phone else 'no-preference')

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url == url:
            return route.fulfill(path=args.page, content_type='text/html; charset=utf-8')
        asset = (args.assets / urlsplit(req.url).path.lstrip('/')).resolve()
        if (req.method == 'GET' and req.url.startswith('https://offline.invalid/') and
                asset.parent in (args.assets.resolve()/'fonts', args.assets.resolve()/'audio') and asset.is_file()):
            return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda error: errors.append(str(error)))
    p.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    p.set_default_timeout(90000)
    p.set_default_navigation_timeout(240000)
    ev, wait = p.evaluate, p.wait_for_function

    def click(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def command(text):
        wait('__gp.idle()')
        p.fill('#cmdin', text)
        p.keyboard.press('Enter')

    def chapter(n):
        print("Teacher at", n)
        command('teacher')
        click(f'#box [data-a=c_p{n}]')

    def tap(verb, target, label):
        wait('__gp.idle()')
        if verb == 'item':
            click('#bar [data-v=walk]')
            click('#hot [data-id=snowshoes]')
        else:
            click('#bar [data-v='+verb+']')
        x, y = ev('id=>{const [x,y,w,h]=(__aud.yard().active?__aud.yard():__aud.road()).targets[id];return [x+w*.5,y+h*.5]}', target)
        if target == 'snow':
            x = 281
        b = p.locator('#cv').bounding_box()
        press = p.touchscreen.tap if phone else p.mouse.click
        press(b['x']+x*b['width']/320, b['y']+y*b['height']/190)
        assert p.text_content('#sceneLabel') == label, (target, x, y, p.text_content('#sceneLabel'))

    def line(text, gear=None):
        wait('__gp.msg() || __gp.opts().length')
        actual = ev('__gp.msg()')
        assert actual == text, (actual, text)
        if gear:
            wait('g=>__aud.road().active && __aud.road().pose?.gear===g', arg=gear)
            assert ev("""()=>{
                const c=cv.getBoundingClientRect(), b=box.getBoundingClientRect();
                return b.top>=c.bottom-1 && b.bottom<=innerHeight+1 && box.scrollWidth<=box.clientWidth+1;
            }""")
        p.wait_for_timeout(230)
        if phone:
            click('#box p')
        else:
            p.keyboard.press('Enter')
        wait('s=>__gp.msg()!==s', arg=text)

    def say(action, text):
        command(action)
        line(text)

    def verify(page, gear, remaining):
        print("Checking", page, gear, "unread", remaining)
        wait('g=>__gp.idle() && __aud.road().active && __aud.road().pose?.gear===g', arg=gear)
        state = ev("""()=>[__aud.road().page,__aud.road().pose.gear,__told.untold(__aud.pg()),__told.left]""")
        assert state == [page, gear, remaining, []], state
        assert ev("""()=>['father30','me','sky','snow','woods'].every(id=>__aud.tapPoint(id).pt)""")

    def look(gear, sky=True):
        for target, label, answer in [('woods', 'the woods', 'The woods between Piktuk and Truro.'),
                                      ('snow', 'the snow', 'The snow is deep.'),
                                      ('father30', 'Father', 'Father.')]:
            tap('look', target, label)
            line(answer, gear)
        if sky:
            tap('look', 'sky', 'the sky')
            line('A grey sky.', gear)

    def choices(n, choice):
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [story[str(n)]['c'][choice], 'Not yet']
        click('#box [data-a=o0]')

    def paragraph(page, i=0):
        return story[str(page)]['p'][i]

    def truro_ending():
        say('look potatoes', paragraph(32, 1))
        say('talk mother', paragraph(32, 2))
        say('use path', story['32']['fact'])
        before = ev('[__gp.S().inv,__gp.S().score]')
        choices(32, 2)
        wait('__aud.yard().active && __aud.yard().page===52')
        assert ev('[__aud.people(),__gp.hero().hidden,__aud.still()]') == [[], True, True]
        for text in story['52']['p']:
            line(text)
        line(story['52']['note'])
        click('#box [data-a=last]')
        wait('__gp.idle()')
        assert ev('[__gp.S().inv,__gp.S().score]') == before
        assert ev('[__gp.scene(),__told.untold(32),__told.left]') == ['p32', [], []]

    p.goto(url)
    click('#bnew')
    line(paragraph(1))
    chapter(20)
    line(paragraph(20))
    say('talk father', paragraph(20, 1))
    say('use list', game['search']['20'][1])
    say('talk writer', paragraph(20, 2))
    command('talk father')
    line(story['20']['fact'])
    choices(20, 1)
    line(paragraph(30), 'sink')
    verify(30, 'sink', [1])
    assert ev('[cv.width,cv.height,__gp.motion(),__gp.S().inv]') == [1344, 798, not phone, ['foodlist']]
    assert ev("""async()=>{
        const frame=()=>new Promise(requestAnimationFrame);
        await frame();const a=cv.toDataURL();await new Promise(r=>setTimeout(r,530));await frame();
        return a===cv.toDataURL();
    }""") == phone
    look('sink')
    command('talk father')
    wait('__gp.msg() && __aud.road().pose.father===4')
    line('Father looks at the sky.', 'sink')
    tap('use', 'snow', 'the snow')
    line('You keep walking.', 'sink')
    line(paragraph(30, 1), 'sink')
    line(paragraph(35), 'carry')
    verify(35, 'carry', [1, 2])
    look('carry', False)
    tap('look', 'sky', 'the sky')
    line(paragraph(35, 1), 'carry')
    verify(35, 'carry', [2])
    assert ev('__aud.road().pose.dir') == -1
    say('save', 'Game saved.')
    for _ in range(2):
        say('restore', 'Game restored.')
        verify(35, 'carry', [2])
    tap('talk', 'father30', 'Father')
    line(paragraph(35, 2), 'carry')
    line(paragraph(32))
    wait('__gp.idle()')
    assert ev('[__gp.scene(),__told.left]') == ['p32', []]
    truro_ending()
    print('Passed the turn home', 'phone' if phone else 'Chromebook')

    # A new chapter 4 with snowshoes uses the pair given in the shelter.
    chapter(24)
    line(paragraph(24))
    say('look toboggan', 'The toboggan is piled with meat.')
    say('talk girl', paragraph(24, 1))
    say('talk girl', paragraph(24, 2))
    command('talk girl')
    line(story['24']['hnote'])
    choices(24, 0)
    line(paragraph(25))
    say('use spindle on girl', paragraph(25, 1))
    say('look root', paragraph(25, 2))
    say('talk girl', paragraph(25, 3))
    line(game['search']['25'][1])
    wait('__gp.idle()')
    score = ev('__gp.S().score')
    chapter(30)
    line(paragraph(30), 'pack')
    verify(30, 'pack', [1])
    command('use snow')
    line('You keep walking.', 'pack')
    line(paragraph(30, 1), 'pack')
    verify(33, 'pack', [0, 1, 2])
    assert ev('__gp.S().score') == score+1
    look('pack')
    assert ev('__aud.road().pose.x') >= 143
    say('save', 'Game saved.')
    for n in range(2):
        if n:
            say('restore', 'Game restored.')
            verify(33, 'pack', [0, 1, 2])
            command('use snowshoes on snow')
        else:
            tap('item', 'snow', 'the snow')
        line(paragraph(33), 'fit')
        verify(33, 'step', [1, 2])
        assert ev('__gp.S().score') == score+2
    say('save', 'Game saved.')
    say('restore', 'Game restored.')
    p.reload()
    click('#bcont')
    verify(33, 'step', [1, 2])
    assert ev('__gp.S().inv.filter(t=>t==="snowshoes").length') == 1
    command('look father')
    wait('__gp.msg() && __aud.road().pose.dir===1')
    line('Father.', 'step')
    tap('talk', 'father30', 'Father')
    line(paragraph(33, 1), 'step')
    line(paragraph(33, 2), 'step')
    line(paragraph(34))
    wait('__gp.idle()')
    wait('__aud.yard().active && __aud.yard().page===34')
    assert ev('[__gp.scene(),__told.left,__gp.S().score]') == ['p34', [], score+4]
    assert ev("""()=>['house','woodpile','well','barn','father34','wife34','me']
                     .every(id=>__aud.tapPoint(id).pt)""")
    say('talk father', 'Father is splitting wood.')
    tap('use', 'well', 'the well')
    line('You carry water until your arms feel twice as long.')
    wait('__gp.idle()')
    bag = ev('__gp.S().inv')
    say('save', 'Game saved.')
    say('restore', 'Game restored.')
    p.reload()
    click('#bcont')
    for answer in (None, '3' if phone else 'three days', '  THREE! ' if phone else ' 3  DAYS. '):
        if answer:
            say('restore', 'Game restored.')
        wait('__gp.idle() && __aud.yard().active')
        assert ev('__told.untold(34)') == [1, 'f']
        tap('talk', 'wife34', 'The farmer’s wife')
        line(paragraph(34, 1))
        line(story['34']['fact'])
        click('#box [data-a=hint]')
        assert game['riddles']['r2']['hint'] in p.text_content('#rmsg')
        for wrong in ('', '!', '2', '37', 'days', '4 days', '3.2', '.3', '-3', '+3', 'three weeks'):
            p.fill('#rin', wrong)
            click('#box [data-a=go]')
            assert p.text_content('#rmsg')
            assert ev('[__gp.S().score,!!__gp.S().f.rid_r2,__gp.S().inv]') == [score+6, False, bag]
        if answer:
            p.fill('#rin', answer)
            p.keyboard.press('Enter')
            wait('__gp.msg()')
            assert p.text_content('#box h2') == 'The farmer’s wife'
            line(game['riddles']['r2']['win'])
        else:
            click('#box [data-a=no]')
        line(game['search']['34'][1])
        line(paragraph(32))
        wait('__gp.idle()')
        assert ev('__gp.S().score') == score+8+(3 if answer else 0)
        assert ev('__gp.S().inv') == bag+['potatoes']
        assert ev('!!__gp.S().f.rid_r2') == bool(answer)
    truro_ending()
    ctx.close()
    assert not errors, errors
    print('Passed the snowshoe lesson', 'phone' if phone else 'Chromebook')


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which('chromium'),
                                         args=['--disable-gpu', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND'])
    for mobile in (True, False):
        check(browser, mobile)
    browser.close()
