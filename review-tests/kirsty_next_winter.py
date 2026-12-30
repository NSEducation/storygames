"""From the site root, check the shore choice at 32 and the playable ending at 54."""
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
    ev, wait = p.evaluate, p.wait_for_function

    def choose(action):
        target = p.locator('#box [data-a=' + action + ']')
        target.tap() if phone else target.click()

    def command(text):
        wait('__gp.idle()')
        ev('s=>__gp.parse(s)', text)

    def line(text):
        wait('s=>__gp.msg()===s', arg=text)
        p.wait_for_timeout(210)
        if phone:
            b = p.locator('#box').bounding_box()
            p.touchscreen.tap(b['x']+b['width']/2, b['y']+b['height']/2)
        else:
            p.keyboard.press('Enter')
        wait('s=>__gp.msg()!==s', arg=text)

    def layout():
        assert ev("""()=>{
            const c=cv.getBoundingClientRect(), b=box.getBoundingClientRect();
            return (c.bottom<=b.top+1 || c.right<=b.left+1) &&
                Math.max(c.bottom,b.bottom)<=innerHeight+1 && Math.max(c.right,b.right)<=innerWidth+1 &&
                box.scrollWidth<=box.clientWidth+1 && cv.width===1344 && cv.height===798
        }""")

    p.goto(url+'#scene=p32')
    line(story['32']['p'][0])
    if phone:
        p.locator('#bar [data-v=menu]').tap()
        for name in ['tsize', 'tsize', 'close']:
            choose(name)
        assert ev('__gp.fs()===2 && !__gp.motion()')
    command('look potatoes')
    line(story['32']['p'][1])
    command('talk mother')
    line(story['32']['p'][2])
    command('use shore')
    line(story['32']['fact'])
    # Fixture for the shared memory, only in this disposable browser context.
    for pages, words in [(['25'], []), ([], ['welalin']), (['25'], ['welalin'])]:
        wait('__gp.msg()')
        assert 'Make a friend' in ev('__gp.msg()')
        ev('__gp.dismiss()')
        ev("s=>localStorage.setItem('mt-adv-shared',JSON.stringify(s))", dict(p=pages, w=words))
        command('use shore')
    wait('__gp.opts().length')
    score = ev('__gp.S().score')
    choose('o0')
    for i, text in enumerate(story['54']['p'] + [story['54']['note']]):
        wait('i=>__gp.msg() && __aud.word54().pose?.stage===i', arg=i)
        layout()
        if i == 0:
            assert ev("""['trees','harbour','bubbles','back','kirsty54','girl26']
                .every(id=>__aud.tapPoint(id).pt)""")
            if not phone:
                wait('__aud.word54().pose.girl===1 && __aud.word54().pose.kirsty===0')
        if i == 1:
            assert 'thank you, said to one person' in p.locator('#box .gl').inner_text()
            p.keyboard.press('End')
            assert ev('box.scrollTop+box.clientHeight>=box.scrollHeight-1')
            p.keyboard.press('Home')
        if phone:
            assert ev('__aud.word54().pose.girl') == (3 if i else 1)
            assert ev("""async()=>{const a=cv.toDataURL();await new Promise(r=>setTimeout(r,400));
                return a===cv.toDataURL()}""")
        line(text)
    wait('__gp.opts().length')
    layout()
    assert ev("__gp.S().f.endpg==='54' && !__told.untold(54).length && !__told.left.length")
    assert ev('__gp.S().score') == score+5
    choose('quiz')
    choose('back')
    layout()
    choose('last')
    wait('__gp.idle()')
    assert ev("__gp.room()==='pspring' && !__aud.word54().active && __aud.spring32().active && cv.width===1344")
    assert ev('__gp.S().score') == score
    ctx.close()
    assert not errors, errors
    print('Passed', 'phone' if phone else 'Chromebook')


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which('chromium'),
                                         args=['--disable-gpu', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND'])
    for mobile in (True, False):
        check(browser, mobile)
    browser.close()
