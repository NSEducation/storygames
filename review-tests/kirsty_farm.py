"""Run from the site root. Check reading progress, taps and both choices at the Truro farmhouse."""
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

    def tap(verb, x, y, label):
        wait('__gp.idle()')
        click(f'#bar [data-v={verb}]')
        b = p.locator('#cv').bounding_box()
        press = p.touchscreen.tap if phone else p.mouse.click
        press(b['x']+x*b['width']/320, b['y']+y*b['height']/190)
        assert p.text_content('#sceneLabel') == label, (verb, label, p.text_content('#sceneLabel'))

    def line(expected, pose=None):
        wait('__gp.msg() || __gp.opts().length')
        actual = ev('__gp.msg()')
        assert actual == expected, (actual, expected)
        if pose:
            wait('__aud.farm().active && __aud.farm().pose && ('+pose+')')
            assert ev("""()=>{
                const c=cv.getBoundingClientRect(), b=box.getBoundingClientRect();
                return b.top>=c.bottom-1 && b.bottom<=innerHeight+1 && box.scrollWidth<=box.clientWidth+1;
            }""")
        p.wait_for_timeout(240)
        if phone:
            click('#box p')
        else:
            p.keyboard.press('Enter')
        wait('s=>__gp.msg()!==s', arg=expected)

    def say(action, text):
        command(action)
        line(text)

    def choose(page, index, accept=True):
        wait('__gp.opts().length || __gp.msg()')
        assert ev('__gp.opts()') == [story[str(page)]['c'][index], 'Not yet'], ev('__gp.msg()')
        click('#box [data-a=o0]' if accept else '#box [data-a=o1]')

    def verify(score, unread):
        wait('__gp.idle() && __aud.farm().active')
        state = ev('[__gp.scene(),__gp.S().score,__gp.S().inv,__told.untold(40),__told.left]')
        assert state == ['p40', score, ['foodlist'], unread, []], state

    def night():
        tap('look', 130, 45, 'the window')
        line(page[3], '__aud.farm().pose.night && __aud.farm().pose.k===1')
        verify(11, [])

    page = story['40']['p']
    meal = story['20']
    p.goto(url)
    click('#bnew')
    line(story['1']['p'][0])
    command('teacher')
    click('#box [data-a=c_p20]')
    line(meal['p'][0])
    say('talk father', meal['p'][1])
    say('use list', game['search']['20'][1])
    say('talk writer', meal['p'][2])
    say('talk girls', meal['fact'])
    choose(20, 2)
    line(page[0], '__aud.farm().page===40')
    verify(8, [1, 2, 3])
    assert ev('__gp.motion()') == (not phone)
    assert ev("""()=>['hearth','window','table','door','mistress40','kids40','kids40b','me']
                 .every(id=>__aud.tapPoint(id).pt) && !__aud.tapPoint('wheel').pt""")
    say('look window', 'The window.')
    say('talk little girl', 'She giggles.')
    say('use door', 'Talk to the woman of the house.')
    tap('talk', 170, 45, 'The woman of the house')
    line(page[1], '__aud.farm().pose.k===1')
    verify(9, [2, 3])
    say('talk woman', 'Look at the children.')
    tap('look', 226, 76, 'The children of the house')
    line(page[2], '__aud.farm().pose.girl===1 && __aud.farm().pose.boy===1')
    verify(10, [3])
    say('use door', 'Look at the window.')
    say('save', 'Game saved.')
    for _ in range(2):
        night()
        say('restore', 'Game restored.')
        verify(10, [3])
    p.reload()
    click('#bcont')
    verify(10, [3])
    night()
    tap('use', 295, 78, 'the door')
    choose(40, 1, False)
    command('talk woman')
    choose(40, 0)
    for text in story['53']['p'] + [story['53']['note']]:
        line(text, '__aud.farm().pose.late')
    wait('__gp.opts().length')
    assert ev('[__gp.S().score,__gp.S().f.endpg,__aud.still(),__gp.hero().hidden]') == [16, '53', True, True]
    assert ev("__told.spots().includes('the spinning wheel') && __aud.people().length===0")
    click('#box [data-a=last]')
    verify(11, [])
    say('look window', 'The window.')
    command('use door')
    choose(40, 1)
    line(story['32']['p'][0])
    wait('__gp.idle()')
    assert ev('[__gp.scene(),__gp.S().score,__gp.S().inv,__told.left]') == ['p32', 12, ['foodlist'], []]
    ctx.close()
    assert not errors, errors
    print('Passed both choices and saved progress', 'phone' if phone else 'Chromebook')


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which('chromium'),
                                         args=['--disable-gpu', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND'])
    for mobile in (True, False):
        check(browser, mobile)
    browser.close()
