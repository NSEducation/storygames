"""Offline Playwright check. Run from the site root. --previous accepts an older adventure HTML."""
import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

url = 'https://offline.invalid/milling-table/kirsty-adventure/'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--page', type=Path, default='milling-table/kirsty-adventure/index.html')
parser.add_argument('--previous', type=Path)
parser.add_argument('--assets', type=Path, default='.', help='site root with fonts/ and audio/')
parser.add_argument('--width', type=int, choices=[390, 1366], nargs='+', default=[390, 1366])
parser.add_argument('--capture', type=Path, metavar='DIR')
args = parser.parse_args()
if args.capture:
    args.capture.mkdir(parents=True, exist_ok=True)
document = args.page.read_text()
story = json.JSONDecoder().raw_decode(document.split('const ORIG=', 1)[1])[0]
# Identify only the map background so we can test a late or failed decode.
prefix = document.split('const map31={', 1)[1].split("this.bank.src='", 1)[1][:90]
snow = story['31']
hints = ['The grandmother picks up a stick.', 'She is not finished yet.']
places = ['Look at what she draws in the snow.', 'Look at the map again.']


def check(browser, width, source):
    phone, errors, current = width == 390, [], source
    old = source != args.page
    print(width, 'saves from', source, flush=True)
    ctx = browser.new_context(viewport=dict(width=width, height=844 if phone else 768),
                              reduced_motion='reduce' if old else 'no-preference',
                              is_mobile=phone, has_touch=phone, offline=True, service_workers='block')

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url == url:
            return route.fulfill(path=current, content_type='text/html; charset=utf-8')
        file = (args.assets / urlsplit(req.url).path.lstrip('/')).resolve()
        if (req.method == 'GET' and req.url.startswith('https://offline.invalid/') and
                file.parent in [args.assets.resolve()/f for f in ('fonts', 'audio')] and file.is_file()):
            return route.fulfill(path=file)
        errors.append(req.url[:100])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.set_default_timeout(180000)
    # Install a fixture only after leaving the old document. Its idle timer can still autosave.
    p.add_init_script("""if (sessionStorage.fixture) {
        localStorage.clear()
        Object.assign(localStorage, JSON.parse(sessionStorage.fixture))
        delete sessionStorage.fixture
    }""")
    p.add_init_script("""if (sessionStorage.delayBank) {
        delete sessionStorage.delayBank
        const d = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src')
        Object.defineProperty(HTMLImageElement.prototype, 'src', {...d, set(url) {
            if (url.startsWith(""" + json.dumps(prefix) + """)) {
                window.releaseBank = () => d.set.call(this, url)
            } else d.set.call(this, url)
        }})
    }""")
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:200]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function

    def hit(selector):
        button = p.locator(selector)
        button.tap() if phone else button.click()

    def idle():
        wait('__gp.idle() || __gp.msg() || __gp.opts().length')
        assert ev('__gp.idle()'), ev('[__gp.msg(),__gp.opts()]')

    def cmd(text):
        idle()
        ev('s=>__gp.parse(s)', text)

    def marks(k, tag=None):
        if current != args.page:
            if args.capture and tag:
                p.screenshot(path=args.capture/f'{width}-old-{tag}.png')
            return
        wait('__aud.map31().active')
        wait("""k=>{
           const d=__aud.map31().pose
           return d.stage===k && (!k || (k===1?d.elder===4:d.elder===5))
        }""", arg=k)
        # Detect the shaded edges of all three rivers, the opening
        # and the four sides of the square against the snow.
        ink, clear = ev("""()=>{
          const c=document.querySelector('#cv'), b=c.getBoundingClientRect(),
                t=document.querySelector('#box').getBoundingClientRect(), g=c.getContext('2d')
          const red=(x,y)=>{
            const pixels=g.getImageData(Math.round(c.width*x/320)-4,Math.round(c.height*y/190)-4,9,9).data
            return Math.min(...pixels.filter((_,i)=>!(i%4)))
          }
          return [[red(111,146),red(137,175),red(198,172),red(179,130),
                   red(121,126.5),red(125,128),red(122,131),red(119,129)],
                  !t.width || t.top>=b.bottom-1]
        }""")
        if args.capture and tag:
            p.screenshot(path=args.capture/f'{width}-new-{tag}.png')
        assert clear, ('panel covers map', tag)
        assert all((r < 105) == bool(k) for r in ink[:4]), (tag, k, ink)
        assert all((r < 105) == (k == 2) for r in ink[4:]), (tag, k, ink)

    def line(expected, k=None, tag=None):
        wait('__gp.msg() || __gp.opts().length')
        text = ev('__gp.msg()')
        assert text and expected in text, (expected, text, ev('__gp.opts()'))
        if k is not None:
            marks(k, tag)
        ev('__gp.dismiss()')

    def visit(repeat=False):
        cmd('teacher')
        hit('[data-a=c_p28]')
        line(story['28']['p'][0])
        for command, text in zip(('look hunter', 'talk neighbour'), story['28']['p'][1:]):
            cmd(command)
            line(text)
        if repeat:
            idle()
            assert ev('[__gp.S().score,__told.untold(28),__aud.step()]') == [8, [], None]
        cmd('use trail')
        hit('[data-a=o0]')
        wait('__gp.msg()')
        assert ev('__gp.scene()') == 'p31'

    def act(verb, x, y):
        idle()
        hit('#bar [data-v='+verb+']')
        b = p.locator('#cv').bounding_box()
        click = p.touchscreen.tap if phone else p.mouse.click
        click(b['x']+b['width']*x/320, b['y']+b['height']*y/190)

    def targets(k):
        for verb, replies in [('look', ['Kirsty MacKay', 'The girl.', 'The Mi’kmaw grandmother.']),
                              ('talk', ['nothing to say to yourself', 'She laughs at you.', 'She picks up a stick.'])]:
            for (x, y), text in zip([(45, 108), (115, 48), (193, 55)], replies):
                act(verb, x, y)
                line(text)
                assert ev('__aud.step()?.k') == k
        for x, y, reply in [(279, 90, 'toboggans for winter travel'), (285, 12, 'deep in snow'),
                            (30, 25, 'The harbour.'), (8, 165, 'way back')]:
            act('look', x, y)
            line(reply)
        act('use', 8, 165)
        line('Not yet.')
        assert ev('__aud.step()?.k') == k

    def verify(k):
        idle()
        assert ev('[__gp.scene(),__gp.S().score,__aud.step()?.k,__told.untold(31)]') == [
            'p31', 5+k, k, [1, 2, 'f'][k:]]
        marks(k)

    def finish(k, tap=False):
        for step in range(k, 2):
            if tap:
                act('look', 70 if current != args.page else 155, 150)
            else:
                cmd(('look snow', 'look rivers')[step])
            line(snow['p'][step+1], step+1, ('rivers', 'square')[step] if tap else None)
        line(snow['hnote'], 2, 'note' if tap else None)
        line(story['32']['p'][0])
        idle()
        assert ev('[__gp.scene(),__gp.S().score,__told.left,__quiz.pool().filter(i=>i.n==="31").length]') == [
            'p32', 8, [], 1]

    p.goto(url)
    hit('#bnew')
    line(story['1']['p'][0])
    visit()
    line(snow['p'][0])
    idle()
    assert ev('__gp.motion()') != old
    saves = []
    for k in (0, 1):
        marks(k, ('blank', 'rivers-idle')[k])
        if not old:
            targets(k)
            # Try both speeds against the upper edge of the snow.
            # The original walk mask is shared with the other visits.
            for speed in (1, 2):
                assert ev('__gp.speed()') == speed
                idle()
                p.keyboard.down('w')
                wait('__gp.hero().y < 151')
                p.keyboard.up('w')
                assert ev('__gp.hero().y >= 140')
                p.keyboard.down('d')
                wait('__gp.hero().x > 105')
                p.keyboard.up('d')
                cmd('talk grandmother')
                line('She picks up a stick.')
                assert ev('__gp.xy().slice(0,2)') == [45, 161]
                hit('#spdb')
        cmd('hint')
        line(hints[k])
        cmd('save')
        line('Game saved.')
        wait("""k=>{
          const slot=id=>JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-'+id))),
                a=slot('auto'), b=slot('save')
          return a.S.scene==='p31' && a.S.f.q_31===k && a.S.f.qh_31===1 && a.S.f.st_p31 &&
                 a.hx===b.hx && a.hy===b.hy && a.hd===b.hd
        }""", arg=k)
        saves.append(ctx.storage_state())
        if not k:
            act('look', 70 if old else 155, 150)
            line(snow['p'][1], 1, 'rivers')
            idle()
    finish(1, tap=True)
    if not old:
        visit(repeat=True)
        p.reload()
        hit('#bcont')
        line(snow['p'][0])
        idle()
        marks(0)
        finish(0)
    current = args.page
    for k, saved in enumerate(saves):
        # Reload the stored browser data without changing either game's snapshots.
        slots = {s['name']: s['value'] for s in saved['origins'][0]['localStorage']}
        for how in ('Continue', 'Restore', 'Restore from spring'):
            print(width, k, how, flush=True)
            if how != 'Restore from spring':
                ev('s=>sessionStorage.fixture=JSON.stringify(s)', slots)
                if how == 'Continue':
                    ev('sessionStorage.delayBank=1')
                p.reload()
                hit('#bcont' if how == 'Continue' else '#bnew')
                if how == 'Restore':
                    line(story['1']['p'][0])
            if how != 'Continue':
                cmd('restore')
                line('Game restored.')
            if how == 'Continue':
                idle()
                assert ev('[cv.width,cv.height,__aud.map31().active]') == [320, 190, False]
                assert ev('__told.untold(31)') == [1, 2, 'f'][k:]
                ev('releaseBank()')
            verify(k)
            slot = 'auto' if how == 'Continue' else 'save'
            data = json.loads(json.loads(slots['mt-kirsty-adv1-'+slot]))
            assert ev('__gp.hero()') == dict(x=data['hx'], y=data['hy'], dir=data['hd'], hidden=False)
            state = ev('__gp.S()')
            for key in ('inv', 'hot', 'cnt', 'got', 'notes', 'words', 'score', 'f'):
                assert state[key] == data['S'][key], key
            cmd('hint')
            line(places[k])
            if how == 'Restore from spring':
                cmd('motion off')
                line('Motion is off')
                assert not ev('__gp.motion()')
            if k and how == 'Restore from spring':
                # Check the skippable approach from the middle of the map.
                ev('__gp.put(161,170)')
            finish(k)
    if not old:
        # Keep the original 320 by 190 drawing playable if one sheet never arrives.
        ev('s=>{sessionStorage.fixture=JSON.stringify(s);sessionStorage.delayBank=1}',
           {s['name']: s['value'] for s in saves[0]['origins'][0]['localStorage']})
        p.reload()
        hit('#bcont')
        for k in (1, 2):
            act('look', 70, 150)
            line(snow['p'][k])
            assert not ev('__aud.map31().active')
        line(snow['hnote'])
        line(story['32']['p'][0])
    ctx.close()
    assert not errors, errors


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
        args=['--mute-audio', '--disable-gpu', '--disable-accelerated-2d-canvas', '--host-resolver-rules=MAP * ~NOTFOUND'])
    for w in args.width:
        for source in ([args.previous] if args.previous else []) + [args.page]:
            check(browser, w, source)
    browser.close()
print('Kirsty snow map OK')
