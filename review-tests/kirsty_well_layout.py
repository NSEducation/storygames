"""Read the January visit in landscape, then try both ways out of the question."""
import argparse
from http.server import ThreadingHTTPServer
from pathlib import Path
import shutil
import threading

from playwright.sync_api import sync_playwright

from kirsty_bow_saves import PlayerFiles

ROOT = Path(__file__).resolve().parents[1]


def check(browser, args, size, origin):
    p = browser.new_page(viewport=dict(width=568, height=320), is_mobile=True, has_touch=True,
                         reduced_motion='reduce', service_workers='block')
    errors = []

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url.startswith(origin + '/'):
            return route.continue_()
        errors.append(req.url[:120])
        route.abort()

    p.route('**/*', local)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    p.add_init_script(f"localStorage.setItem('mt-kirsty-adv1-fs','{size}')")
    ev, wait, press = p.evaluate, p.wait_for_function, p.keyboard.press

    def panel(label):
        for w, h in ((844, 390), (568, 320)):
            p.set_viewport_size(dict(width=w, height=h))
            ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
            assert ev("""()=>{
                const a=cv.getBoundingClientRect(), b=box.getBoundingClientRect()
                const d=document.documentElement, rail=document.querySelector('#status').getBoundingClientRect()
                return a.width>=innerWidth*.46 && a.left>=0 && b.left-a.right>=5 && b.right<=innerWidth &&
                    rail.top>=0 && Math.min(a.top,b.top)>=rail.bottom && Math.max(a.bottom,b.bottom)<=innerHeight &&
                    d.scrollWidth<=innerWidth && d.scrollHeight<=innerHeight &&
                    box.scrollWidth<=box.clientWidth && !box.scrollTop
            }"""), (size, label, w, p.locator('#cv').bounding_box(), p.locator('#box').bounding_box())
            if label == 'question' and not size:
                # The three choices and the focus ring should fit before any scrolling.
                assert ev("""()=>{
                    const b=box.getBoundingClientRect()
                    return box.scrollHeight<=box.clientHeight && ['go','hint','no'].every(key=>{
                        const t=box.querySelector('[data-a='+key+']'), r=t.getBoundingClientRect()
                        return r.width>=44 && r.height>=44 && r.top>=b.top+2 && r.bottom<=b.bottom-2 &&
                            document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===t
                    })
                }"""), (label, w)
            if args.capture:
                p.screenshot(path=args.capture / f'{label}-{size}-{w}.jpg', quality=92)
            if ev('__gp.msg() && box.scrollHeight>box.clientHeight'):
                press('End')
                assert ev('box.scrollTop+box.clientHeight>=box.scrollHeight-1')
                press('Home')
                assert ev('!box.scrollTop')

    def read(label, text):
        wait('__gp.msg()')
        line = ev('__gp.msg()')
        assert text in line, line
        panel(label)
        p.wait_for_timeout(210)
        press('Enter')
        wait('s=>__gp.msg()!==s', arg=line)

    def command(action):
        wait('__gp.idle()')
        p.fill('#cmdin', action)
        press('Enter')

    p.set_default_timeout(90000)
    p.goto(origin + '/milling-table/kirsty-adventure/')

    def advance(count=1):
        for _ in range(count):
            wait('__gp.msg()')
            line = ev('__gp.msg()')
            ev('__gp.dismiss()')
            wait('t=>__gp.msg()!==t', arg=line)

    p.tap('#bnew')
    advance()
    # Learn to use the snowshoes before taking the road to Truro.
    command('teacher')
    p.tap('#box [data-a=c_p24]')
    advance()
    for action in ('look toboggan', 'talk girl', 'talk girl', 'talk girl'):
        command(action)
        advance()
    p.tap('#box [data-a=o0]')
    advance()
    for action in ('use spindle on girl', 'look root', 'talk girl'):
        command(action)
        advance()
    advance()
    command('teacher')
    p.tap('#box [data-a=c_p30]')
    advance()
    command('use snow')
    advance(2)
    command('use snowshoes on snow')
    advance()
    command('talk father')
    advance(2)
    wait('__aud.yard().active && __aud.yard().page===34')
    assert ev('__gp.fs()') == size
    read('visit', 'Father splits wood')
    command('use well')
    read('water', 'You carry water')
    command('talk wife')
    read('sacks', 'each carry home')
    read('history', 'An old history')
    p.wait_for_selector('#rin')
    panel('question')
    # Large text can push the buttons onto another row. Tab must reach them all.
    press('Shift+Tab')
    assert ev("document.activeElement.id==='rin'")
    for key in ('go', 'hint', 'no'):
        press('Tab')
        assert ev("""key=>{
            const t=document.activeElement, r=t.getBoundingClientRect(), b=box.getBoundingClientRect()
            return t.dataset.a===key && r.width>=44 && r.height>=44 && r.top>=b.top && r.bottom<=b.bottom+1 &&
                document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===t
        }""", key), key
    p.tap('#box [data-a=hint]')
    assert 'One day' in p.inner_text('#rmsg')
    p.fill('#rin', '2')
    press('Enter')
    assert 'Try again' in p.inner_text('#rmsg')
    if size:
        p.fill('#rin', 'three')
        press('Enter')
        read('answer', 'Quick girl')
    else:
        p.tap('#box [data-a=no]')
    read('departure', 'worked like two people')
    assert ev('!!__gp.S().f.rid_r2') == bool(size)
    assert not errors, errors
    p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--page', type=Path)
    parser.add_argument('--capture', type=Path)
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / 'milling-table/kirsty-adventure/index.html'
    if args.capture:
        args.capture.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.assets = args.assets
        server.game = args.page.read_bytes()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                      args=['--mute-audio', '--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        for text_size in (0, 2):
            check(chromium, args, text_size, f'http://127.0.0.1:{server.server_port}')
        chromium.close()
        server.shutdown()
