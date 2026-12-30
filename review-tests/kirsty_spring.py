"""From the site root, check the spring clearing, reading order, choices and saved places."""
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
story = json.JSONDecoder().raw_decode(args.page.read_text().split('const ORIG=', 1)[1])[0]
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
    p.set_default_navigation_timeout(180000)
    ev, wait = p.evaluate, p.wait_for_function

    page = story['32']
    opening, patch, question = page['p']
    fact = page['fact']

    def click(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def command(text):
        wait('__gp.idle()')
        p.fill('#cmdin', text)
        p.keyboard.press('Enter')

    def tap(verb, x, y):
        wait('__gp.idle()')
        click('#bar [data-v='+verb+']')
        b = p.locator('#cv').bounding_box()
        press = p.touchscreen.tap if phone else p.mouse.click
        press(b['x']+x*b['width']/320, b['y']+y*b['height']/190)

    def line(text):
        wait('__gp.msg() || __gp.opts().length || __gp.idle()')
        actual = ev('__gp.msg()')
        assert actual == text, (actual, text)
        p.wait_for_timeout(210)
        assert ev("""()=>{
            const c=cv.getBoundingClientRect(), b=box.getBoundingClientRect();
            return b.top>=c.bottom-1 && b.bottom<=innerHeight+1 && box.scrollWidth<=box.clientWidth+1;
        }""")
        if phone:
            click('#box p')
        else:
            p.keyboard.press('Enter')
        wait('s=>__gp.msg()!==s', arg=text)

    def verify(score, remaining):
        wait('__gp.idle()')
        assert ev('[__gp.scene(),__gp.S().score,__told.untold(32),__told.left]') == ['p32', score, remaining, []]
        assert ev("""()=>['potatoes','stumps','birds','brook','shore','river','path','harbour',
                          'mother32','father32','donald32','me'].every(id=>__aud.tapPoint(id).pt)""")

    def decline(i):
        wait('__gp.opts().length || __gp.msg()')
        assert ev('__gp.opts()') == [page['c'][i], 'Not yet']
        click('#box [data-a=o1]')
        verify(3, [])

    # The shortcut starts an ordinary visit with neither winter requirement.
    p.goto(url+'#scene=p32')
    wait('__gp.msg() && __aud.spring32().active')
    assert ev('[cv.width,cv.height,__gp.motion()]') == [1344, 798, not phone]
    assert ev("""async()=>{
        const a=cv.toDataURL(); await new Promise(r=>setTimeout(r,580)); return a===cv.toDataURL()
    }""") == phone
    line(opening)
    verify(1, [1, 2, 'f'])
    command('save')
    line('Game saved.')
    tap('look', 102, 132)
    line(patch)
    verify(2, [2, 'f'])
    tap('talk', 192, 125)
    line(question)
    verify(3, ['f'])
    tap('use', 37, 55)
    line(fact)
    decline(0)
    for x, y, i in [(18, 115, 1), (263, 43, 1), (303, 103, 2)]:
        tap('use', x, y)
        decline(i)
    command('use shore')
    wait('__gp.msg()')
    assert 'Make a friend' in ev('__gp.msg()')
    ev('__gp.dismiss()')

    # Restoring the early save must discard this tab’s later reading.
    # Its automatic bookmark should behave identically after a reload.
    for restart in (False, True):
        command('restore')
        line('Game restored.')
        if restart:
            ev("history.replaceState(null,'',location.pathname)")
            p.reload()
            click('#bcont')
            wait('__aud.spring32().active')
        verify(1, [1, 2, 'f'])
        command('look potatoes')
        line(patch)
        command('talk mother')
        line(question)
        command('use path')
        line(fact)
        decline(2)
        assert ev('s=>__gp.S().notes.filter(t=>t===s).length', fact) == 1

    # A manual save remembers the note. The chapter always starts again.
    command('save')
    line('Game saved.')
    command('restore')
    line('Game restored.')
    command('use harbour')
    decline(0)
    click('#bar [data-v=menu]')
    click('#box [data-a=chap]')
    click('#box [data-a=c_p32]')
    line(opening)
    verify(1, [1, 2, 'f'])
    ctx.close()
    assert not errors, errors
    print('Passed', 'phone' if phone else 'Chromebook')


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which('chromium'),
                                         args=['--disable-gpu', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND'])
    for mobile in (True, False):
        check(browser, mobile)
    browser.close()
