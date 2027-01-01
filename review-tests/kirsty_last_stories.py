"""Run from the site root. Check the two still endings via the bench at the harbour and the brook."""
import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--page', type=Path, default='milling-table/kirsty-adventure/index.html')
parser.add_argument('--assets', type=Path, default='.', help='site root with fonts/ and audio/')
parser.add_argument('--previous', type=Path, help='Start with a 1.8.49 save')
parser.add_argument('--fallback', action='store_true', help='Simulate two missing paintings and test the original drawings')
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
        art = source.split('const epilogue={', 1)[1]
        prefix = 'data:image/webp;base64,'
        missing = [prefix+data[:116] for data in art.split(prefix)[1:3]]
        assert len(missing) == 2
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

    def line(expected):
        wait('__gp.msg() || __gp.opts().length')
        actual = ev('__gp.msg()')
        assert actual == expected, (actual, expected)
        if ev('__gp.room()') == 'kend':
            box = p.locator('#box').bounding_box()
            cv = p.locator('#cv').bounding_box()
            assert box['y'] >= cv['y']+cv['height']-1 or box['x'] >= cv['x']+cv['width']-1, (box, cv)
            if not phone and ev('__gp.fs()') == 0:
                assert ev('b=>b.scrollHeight<=b.clientHeight+1', p.query_selector('#box'))
            if not phone and ev('b=>b.scrollHeight>b.clientHeight', p.query_selector('#box')):
                p.keyboard.press('End')
                assert ev('document.querySelector("#box").scrollTop') > 0
                p.keyboard.press('Home')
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

    def quiz_path(n, right):
        saved = ev('JSON.stringify(localStorage)')
        click('#box [data-a=quiz]')
        click('#box [data-a=go]')
        questions = {quiz[key][1]: (quiz[key][2], story[key[:-1]][field])
                     for key, field in [('32f', 'fact'), (n+'n', 'note')]}
        for _ in range(2):
            answer, note = questions.pop(p.text_content('.qzq'))
            i = next(i for i, label in enumerate(ev('__gp.opts()')) if (label == answer) == right)
            click(f'#box [data-a=o{i}]')
            assert p.text_content('.qzs') == note
            click('#box [data-a=next]')
        assert p.text_content('#box h2') == f'You got {2 if right else 0} of 2.'
        click('#box [data-a=back]')
        assert saved == ev('JSON.stringify(localStorage)')

    def environment(n):
        # Measure a phone-size copy. Changes are limited to the hearth,
        # reflected light, smoke, water and sky, away from the people.
        regions = ([[125, 42, 185, 95], [129, 126, 169, 181]] if n == '55' else
                   [[146, 18, 186, 55], [230, 61, 320, 96], [187, 21, 320, 46]])
        deltas = ev("""async regions=>{
            const src=document.querySelector('#cv'), canvas=document.createElement('canvas');
            canvas.width=390;canvas.height=232;
            const ctx=canvas.getContext('2d',{willReadFrequently:true});
            const read=()=>{
                ctx.clearRect(0,0,390,232);
                ctx.drawImage(src,0,0,390,232);
                return ctx.getImageData(0,0,390,232).data;
            };
            const start=read(), peak=Array(regions.length+1).fill(0);
            for(let i=0;i<10;i++){
                await new Promise(resolve=>setTimeout(resolve,140));
                const end=read();
                for(let j=0;j<end.length;j+=4){
                    const d=Math.max(...[0,1,2].map(c=>Math.abs(start[j+c]-end[j+c])));
                    if(!d)continue;
                    const x=j/4%390*320/390,y=Math.floor(j/4/390)*190/232;
                    const k=1+regions.findIndex(([l,t,r,b])=>x>=l&&y>=t&&x<=r&&y<=b);
                    peak[k]=Math.max(d,peak[k]);
                }
            }
            return peak;
        }""", regions)
        if phone or args.fallback:
            assert max(deltas) == 0, deltas
        else:
            assert deltas[0] == 0 and min(deltas[1:]) >= 12, deltas

    def ending(n, score):
        wait('__gp.msg()')
        state = ev('[__gp.scene(),__gp.room(),__gp.S().f.endpg,__aud.still(),__gp.hero().hidden,__gp.here()]')
        assert state == ['p50' if n == '55' else 'p32', 'kend', n, True, True, []], state
        assert ev('__told.spots()') == ['the farm']
        assert ev('__aud.tapPoint("look").share') == 100
        assert ev('document.querySelector("#gameb").hidden')
        wait('document.querySelector("#cv").width===320' if args.fallback else
             'document.querySelector("#cv").width>320')
        assert ev('__gp.motion()') == (not phone)
        if args.fallback and n == "51":
            assert ev("""()=>{
                const c=document.querySelector("#cv");
                const data=c.getContext("2d").getImageData(0,0,320,190).data;
                return data.every((v,i)=>i%4!==3||v===255);
            }""")
        environment(n)
        if phone and not args.fallback:
            cdp = ctx.new_cdp_session(p)
            native = 1600 if n == '55' else 1376
            for width, density, pixels in [(390, 1, 780), (390, 2, 780), (390, 3, native),
                                           (430, 1, 860), (390, 1, 780)]:
                cdp.send('Emulation.setDeviceMetricsOverride', dict(width=width, height=844,
                                                                  deviceScaleFactor=density, mobile=True))
                wait('w=>document.querySelector("#cv").width===w', arg=pixels)
                assert ev('document.querySelector("#cv").height') == round(pixels*190/320)
            cdp.detach()
        # A still ending blocks normal commands. Check the retained description
        # through the existing parser hook, then resume the original sequence.
        ev('__gp.parse("look wheel")' if n == '55' else '__gp.parse("look oats")')
        lines = story[n]['p']
        line(lines[0])
        line(hov['wheel' if n == '55' else 'stumpsP'][1])
        for text in lines[1:] + [story[n]['note']]:
            line(text)
        wait('__gp.opts().length')
        assert ev('[__gp.S().score,__gp.S().inv,__told.left]') == [score, [], []]
        assert p.text_content('#box h2') == story[n]['end']
        quiz_path(n, False)
        quiz_path(n, True)

    def back(n, score):
        click('#box [data-a=last]')
        wait('__gp.idle()')
        assert ev('[__gp.scene(),__gp.S().score,__aud.still(),__gp.hero().hidden]') == ['p'+n, score, False, False]
        assert ev('__aud.harbour().active' if n == '50' else '__aud.spring32().active')

    farm, spring = story['50']['p'], story['32']
    p.goto(url)
    click('#bnew')
    line(story['1']['p'][0])
    command('teacher')
    click('#box [data-a=c_p32]')
    line(spring['p'][0])
    say('look stumps', hov['stumpsP'][1])
    say('look potatoes', spring['p'][1])
    say('talk mother', spring['p'][2])
    command('use brook')
    line(spring['fact'])
    choose(32, 1, False)
    say('save', 'Game saved.')
    tap('use', 'harbour', 'the harbour')
    choose(32, 0)
    line(farm[0])
    say('talk husband', 'He offers to help with the spinning. You hide the wool.')
    line(farm[1])
    say('look harbour', farm[2])
    if args.previous:
        wait("""()=>{
            const data=JSON.parse(JSON.parse(localStorage['mt-kirsty-adv1-auto']));
            return data.S.score===7;
        }""")
        page = args.page
        p.reload()
        click('#bcont')
    tap('use', 'bench', 'the bench by the door')
    choose(50, 0, False)
    command('use bench')
    choose(50, 0)
    ending('55', 12)
    back('50', 7)
    say('look wheel', 'The bench by the door, where you sit to spin.')
    say('restore', 'Game restored.')
    assert ev('__gp.scene()') == 'p32'
    tap('use', 'river', 'the way up the river')
    choose(32, 1, False)
    tap('use', 'brook', 'the brook')
    choose(32, 1)
    ending('51', 9)
    back('32', 4)
    say('look brook', 'The brooks roar.')
    if not phone:
        wait('__gp.idle()')
        click('#bar [data-v=menu]')
        click('[data-a=tsize]')
        click('[data-a=tsize]')
        click('[data-a=close]')
        assert ev('__gp.fs()') == 2
    command('use brook')
    choose(32, 1)
    if not phone:
        p.set_viewport_size(dict(width=568, height=320))
    for text in story['51']['p'] + [story['51']['note']]:
        line(text)
    if not phone:
        wait('__gp.opts().length')
        assert ev('document.querySelector("#box").scrollHeight>document.querySelector("#box").clientHeight')
        p.keyboard.press('Tab')
        assert ev('document.activeElement.dataset.a') == 'last'
        p.keyboard.press('Enter')
        wait('__gp.idle()')
        assert ev('__gp.scene()') == 'p32'
        p.set_viewport_size(dict(width=1366, height=768))
        command('teacher')
    click('#box [data-a=c_p32]')
    line(spring['p'][0])
    command('teacher')
    click('#box [data-a=c_p50]')
    line(farm[0])
    command('teacher')
    click('#box [data-a=c_p2]')
    wait('__gp.msg() && !document.querySelector("#gameb").hidden')
    assert ev('__gp.here()') == ['fleece']
    ctx.close()
    assert not errors, errors
    print('Passed both endings, saves, choices and quizzes', 'phone' if phone else 'Chromebook')


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which('chromium'),
                                         args=['--disable-gpu', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND'])
    for mobile in (True, False):
        check(browser, mobile)
    browser.close()
