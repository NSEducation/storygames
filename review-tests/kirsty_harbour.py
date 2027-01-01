"""Run from the site root. Check reading progress, taps and both choices at the Piktuk harbour farm."""
import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--page', type=Path, default='milling-table/kirsty-adventure/index.html')
parser.add_argument('--assets', type=Path, default='.', help='site root with fonts/ and audio/')
parser.add_argument('--previous', type=Path, help='Start with a 1.8.48 save')
parser.add_argument('--fallback', action='store_true', help='Simulate two missing sheets and test the original drawings')
args = parser.parse_args()
source = args.page.read_text()
story = json.JSONDecoder().raw_decode(source.split('const ORIG=', 1)[1])[0]
hov = json.JSONDecoder().raw_decode(source.split('const HOV=', 1)[1])[0]
quiz = json.JSONDecoder().raw_decode(source.split('const QUIZ=', 1)[1])[0]
url = 'https://offline.invalid/milling-table/kirsty-adventure/'


def check(browser, phone):
    errors = []
    page = args.previous or args.page
    ctx = browser.new_context(viewport=dict(width=390, height=844) if phone else dict(width=1366, height=768),
                              is_mobile=phone, has_touch=phone, offline=True, service_workers='block',
                              reduced_motion='reduce' if phone else 'no-preference')

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url == url:
            return route.fulfill(path=page, content_type='text/html; charset=utf-8')
        asset = (args.assets / urlsplit(req.url).path.lstrip('/')).resolve()
        if (req.method == 'GET' and req.url.startswith('https://offline.invalid/') and
                asset.parent in (args.assets.resolve()/'fonts', args.assets.resolve()/'audio') and asset.is_file()):
            return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    if args.fallback:
        art = source.split('const harbour50={', 1)[1]
        missing = [art.split("this."+part+"??=load('", 1)[1][:140] for part in ('learner', 'bundle')]
        p.add_init_script("""(()=>{
            const proto=HTMLImageElement.prototype, src=Object.getOwnPropertyDescriptor(proto, 'src');
            const missing=""" + json.dumps(missing) + """;
            Object.defineProperty(proto, 'src', {...src, set(url){
                if(!missing.some(prefix=>url.startsWith(prefix)))src.set.call(this,url);
            }});
        })()""")
    p.on('pageerror', lambda error: errors.append(str(error)))
    p.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    p.set_default_timeout(24000)
    p.set_default_navigation_timeout(240000)
    ev, wait = p.evaluate, p.wait_for_function

    def click(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def command(text):
        wait('__gp.idle()')
        p.fill('#cmdin', text)
        p.keyboard.press('Enter')

    def tap(verb, who, label):
        wait('__gp.idle()')
        click(f'#bar [data-v={verb}]')
        x, y = ev('id=>__aud.tapPoint(id).pt', who)
        b = p.locator('#cv').bounding_box()
        press = p.touchscreen.tap if phone else p.mouse.click
        press(b['x']+x*b['width']/320, b['y']+y*b['height']/190)
        assert p.text_content('#sceneLabel') == label, (verb, label, p.text_content('#sceneLabel'))

    def line(expected, pose=None):
        wait('__gp.msg() || __gp.opts().length')
        actual = ev('__gp.msg()')
        assert actual == expected, (actual, expected)
        if pose and not args.fallback:
            wait('__aud.harbour().active && __aud.harbour().pose && ('+pose+')')
        p.wait_for_timeout(240)
        if phone:
            b = p.locator('#box').bounding_box()
            p.touchscreen.tap(b['x']+b['width']*.55, b['y']+b['height']*.47)
        else:
            p.keyboard.press('Enter')
        wait('s=>__gp.msg()!==s', arg=expected)

    def say(action, text):
        command(action)
        line(text)

    def choose(n, index, accept=True):
        wait('__gp.opts().length || __gp.msg()')
        assert ev('__gp.opts()') == [story[str(n)]['c'][index], 'Not yet'], ev('__gp.msg()')
        click('#box [data-a=o0]' if accept else '#box [data-a=o1]')

    def verify(score, unread):
        wait('__gp.idle()')
        state = ev('[__gp.scene(),__gp.S().score,__gp.S().inv,__told.untold(50),__told.left]')
        assert state == ['p50', score, [], unread, []], state
        assert ev('__aud.harbour().active') != args.fallback
        assert ev("""()=>['house','fields','harbour','bench','husband50','girls50','me']
                 .every(id=>__aud.tapPoint(id).pt)""")

    def walk():
        click('#bar [data-v=walk]')
        p.keyboard.down('ArrowRight')
        wait('__gp.xy()[0]>180')
        if not args.fallback:
            wait('__aud.harbour().pose.step!==null')
        p.keyboard.up('ArrowRight')
        p.keyboard.down('a')
        wait('__gp.xy()[0]<148')
        p.keyboard.up('a')
        wait('__gp.idle()')
        if not args.fallback:
            wait('__aud.harbour().pose.step===null && __aud.harbour().pose.dir===-1')

    def husband():
        tap('talk', 'husband50', 'Your husband')
        line('He offers to help with the spinning. You hide the wool.',
             '__aud.harbour().pose.husband===1 && __aud.harbour().pose.k===1')
        line(farm[1])
        verify(6, [2])

    def winter():
        tap('look', 'harbour', 'the harbour')
        line(farm[2])
        verify(7, [])

    def ending(n):
        for text in story[n]['p'] + [story[n]['note']]:
            line(text, '__aud.harbour().pose.late' if n == '58' else None)
        wait('__gp.opts().length')
        assert ev('[__gp.S().score,__gp.S().f.endpg,__aud.still(),__gp.hero().hidden]') == [12, n, True, True]
        assert ev('__aud.harbour().active') == (n == '58' and not args.fallback)

    def check_quiz(right):
        saved = ev('JSON.stringify(localStorage)')
        click('#box [data-a=quiz]')
        click('#box [data-a=go]')
        questions = {quiz['32f'][1]: ('78', story['32']['fact']), quiz['58n'][1]: ('False', story['58']['note'])}
        for _ in range(2):
            answer, note = questions.pop(p.text_content('.qzq'))
            i = next(i for i, label in enumerate(ev('__gp.opts()')) if (label == answer) == right)
            click(f'#box [data-a=o{i}]')
            assert p.text_content('.qzs') == note
            click('#box [data-a=next]')
        assert p.text_content('#box h2') == f'You got {2 if right else 0} of 2.'
        click('#box [data-a=back]')
        assert saved == ev('JSON.stringify(localStorage)')

    farm, spring = story['50']['p'], story['32']
    child = 'That is you: Kirsty MacKay. You are twelve.'
    adult = 'That is you: Kirsty MacKay.'
    p.goto(url)
    click('#bnew')
    line(story['1']['p'][0])
    command('teacher')
    click('#box [data-a=c_p32]')
    line(spring['p'][0])
    say('look me', child)
    say('look potatoes', spring['p'][1])
    say('talk mother', spring['p'][2])
    command('use harbour')
    line(spring['fact'])
    choose(32, 0)
    line(farm[0])
    say('save', 'Game saved.')
    if args.previous:
        say('talk husband', 'He offers to help with the spinning. You hide the wool.')
        line(farm[1])
        wait("""()=>{
            const data=JSON.parse(JSON.parse(localStorage['mt-kirsty-adv1-auto']));
            return data.S.score===6;
        }""")
        page = args.page
        p.reload()
        click('#bcont')
        verify(6, [2])
        winter()
        say('restore', 'Game restored.')
    verify(5, [1, 2])
    assert ev('__gp.motion()') == (not phone)
    walk()
    say('look myself', adult)
    say('look ship', hov['ships50'][1])
    say('look fields', 'The stumps come out, one by one, year by year.')
    say('look bench', 'The bench by the door, where you sit to spin.')
    say('look roof', hov['logP'][1])
    say('use house', 'Talk to your husband.')
    tap('talk', 'girls50', 'A girl from the harbour')
    line('She wants to learn to spin.', '__aud.harbour().pose.girl===1 && __aud.harbour().pose.k===2')
    husband()
    say('restore', 'Game restored.')
    verify(5, [1, 2])
    husband()
    say('save', 'Game saved.')
    say('use bench', 'Look at the harbour.')
    for _ in range(2):
        winter()
        say('restore', 'Game restored.')
        verify(6, [2])
    p.reload()
    click('#bcont')
    verify(6, [2])
    winter()
    say('talk fiddler', 'He offers to try spinning. You say no.')
    tap('use', 'bench', 'the bench by the door')
    choose(50, 0, False)
    tap('use', 'house', 'the log house')
    choose(50, 1, False)
    command('use house')
    choose(50, 1)
    ending('58')
    check_quiz(False)
    check_quiz(True)
    click('#box [data-a=last]')
    verify(7, [])
    say('look me', adult)
    command('use bench')
    choose(50, 0)
    ending('55')
    click('#box [data-a=c_p50]')
    line(farm[0])
    verify(5, [1, 2])
    husband()
    winter()
    command('teacher')
    click('#box [data-a=c_p32]')
    line(spring['p'][0])
    say('look myself', child)
    command('teacher')
    click('#box [data-a=c_p50]')
    line(farm[0])
    verify(7, [1, 2])
    say('look yourself', adult)
    ctx.close()
    assert not errors, errors
    print('Passed choices, saved progress and quiz', 'phone' if phone else 'Chromebook')


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which('chromium'),
                                         args=['--disable-gpu', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND'])
    for mobile in (True, False):
        check(browser, mobile)
    browser.close()
