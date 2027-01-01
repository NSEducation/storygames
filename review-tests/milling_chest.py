"""Run python3 review-tests/milling_chest.py from the site root with Playwright and Chromium."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import shutil

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class Local(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        if path == '/milling-table/':
            return str(ROOT / 'milling-table/index.html')
        return super().translate_path(path)

    def log_message(self, *args):
        pass


def check(browser, origin, phone):
    width, height = (390, 844) if phone else (1366, 768)
    p = browser.new_page(viewport=dict(width=width, height=height), is_mobile=phone,
                         has_touch=phone, service_workers='block')
    p.set_default_timeout(60000)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)

    def local(r):
        if r.request.url.startswith(origin + '/') and r.request.method == 'GET':
            return r.continue_()
        errors.append(r.request.url[:160])
        r.abort()

    p.route('**/*', local)
    if phone:
        p.add_init_script("""Object.defineProperty(window,'localStorage',{
            get() { throw new DOMException('Blocked in an embed','SecurityError'); }
        })""")
    p.goto(origin + '/milling-table/#game=chest', timeout=120000)
    p.wait_for_selector('.packcv')
    ev, wait, hit = p.evaluate, p.wait_for_function, p.tap if phone else p.click
    ev('document.fonts.ready')
    ev("""window.pack = () => document.querySelector('.gbox')._pack""")
    wait("document.querySelectorAll('.gitem .pack-icon.painted').length === 9")
    assert ev('pack().W') == (520 if phone else 720)
    assert ev('pack().H === 320 && GAME_TIME.LIMIT === Infinity && !SND.on')
    assert ev("document.querySelector('.packcv').getBoundingClientRect().width * pack().bins[0].cs / pack().W") >= 44
    items = ev('PACK_SETS.chest.items')
    assert [i[2] for i in items] == [2, 1, 2, 2, 1, 1, 3, 2, 1]
    # Every valid selection must fit the drawn horizontal runs and stay in the target.
    assert ev("""() => {
        const {solve, bins:[b]} = pack(), items = PACK_SETS.chest.items;
        for (let mask = 0; mask < 512; ++mask) {
            const ids = items.map((_, i) => i).filter(i => mask & (1 << i));
            const total = ids.reduce((n, i) => n + items[i][2], 0);
            if (total > 8) continue;
            const slots = solve(ids), occupied = new Set();
            if (!slots) return false;
            for (const i of ids) {
                const cells = slots[i].cells, [[left, row]] = cells;
                if (cells.length !== items[i][2]) return false;
                for (const [j, [x, y]] of cells.entries()) {
                    if (x !== left+j || y !== row || x >= b.cols || y >= b.rows) return false;
                    occupied.add(y*b.cols+x);
                }
            }
            if (occupied.size !== total) return false;
        }
        return true;
    }""")

    def choice(i):
        return f'.gitem[data-i="{i}"]'

    def menu(button):
        if not p.is_visible(button):
            hit('#menuBtn')
        hit(button)
        wait("!document.querySelector('header.bar').classList.contains('open')")

    hit('.gbox .gamebtn')
    assert p.text_content('.gmsg') == 'Choose at least one thing to bring.'
    for i, (symbol, label, size, note) in enumerate(items):
        hit(choice(i))
        assert p.text_content('.gmsg') == f'{symbol} Packed: {label}. {note}'
        assert p.get_attribute(choice(i), 'aria-pressed') == 'true'
        assert p.get_attribute('.packcv', 'aria-label') == f'Space in the sea chest: {size} of 8. Packed: {label}.'
        assert ev('pack().chosen') == [i]
        hit(choice(i))
        assert p.text_content('.gmsg') == f'{symbol} Taken out: {label}.'
        assert p.get_attribute(choice(i), 'aria-pressed') == 'false'

    # Sample actual canvas pixels before and after both kinds of live motion changes.
    def drop(should_move):
        frames = ev("""async () => {
            const cv = document.querySelector('.packcv'), c = cv.getContext('2d');
            pack().add(0);
            const frames = new Set();
            for (let i = 0; i < 19; i++) {
                const data = c.getImageData(0, 0, cv.width / 2, cv.height / 2).data;
                let h = 0;
                for (let j = 0; j < data.length; j += 32) h = (31*h + data[j]) | 0;
                frames.add(h);
                await new Promise(requestAnimationFrame);
            }
            pack().remove(0);
            return frames.size;
        }""")
        assert (frames > 1) == should_move, (width, frames)
        return frames

    samples = [drop(True)]
    menu('#motionBtn')
    samples.append(drop(False))
    menu('#motionBtn')
    p.emulate_media(reduced_motion='reduce')
    wait('motionBtn.disabled')
    samples.append(drop(False))
    p.emulate_media(reduced_motion='no-preference')
    wait('!motionOff()')
    samples.append(drop(True))
    print(width, 'drop frames for normal, off, reduced, restored', samples)
    p.focus(choice(1))
    for key in ['Space', 'Enter']:
        p.keyboard.press(key)
        assert ev("document.activeElement.dataset.i === '1'")
    assert not ev('pack().chosen')

    def centre(selector):
        r = p.locator(selector).bounding_box()
        return r['x'] + r['width']/2, r['y'] + r['height']/2

    def cell(x, y):
        return ev("""([x,y]) => {
            const {W,H,bins:[b]} = pack(), r = document.querySelector('.packcv').getBoundingClientRect();
            return [r.left+(b.x+(x+.5)*b.cs)*r.width/W, r.top+(b.y+(y+.5)*b.cs)*r.height/H];
        }""", [x, y])

    touch = p.context.new_cdp_session(p) if phone else None

    def drag(a, b):
        assert all(0 < x < width and 0 < y < height for x, y in [a, b]), (a, b)
        if phone:
            for event, (x, y) in [('touchStart', a), ('touchMove', b)]:
                touch.send('Input.dispatchTouchEvent', dict(type=event, touchPoints=[dict(x=x, y=y)]))
        else:
            p.mouse.move(*a)
            p.mouse.down()
            p.mouse.move(*b, steps=5)
        p.wait_for_selector('body > .gitem .pack-icon.painted')
        if phone:
            touch.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
        else:
            p.mouse.up()
        assert not p.locator('body > .gitem').count()

    p.locator(choice(0)).evaluate("n => n.scrollIntoView({block:'end'})")
    drag(centre(choice(0)), cell(0, 0))
    assert ev('pack().chosen') == [0]
    p.wait_for_timeout(350)
    drag(cell(1, 0), (10, height - 20))
    assert not ev('pack().chosen')
    for i in [0, 1, 2, 4, 5, 8]:
        hit(choice(i))
    assert ev('pack().used()') == 8
    hit(choice(6))
    assert 'that won’t fit' in p.text_content('.gmsg')
    assert ev('pack().chosen') == [0, 1, 2, 4, 5, 8]
    # Check all eight cell centres against the solver, including second spaces.
    saved = ev('pack().place')
    for i, parcel in saved.items():
        for x, y in parcel['cells']:
            (p.touchscreen.tap if phone else p.mouse.click)(*cell(x, y))
            assert int(i) not in ev('pack().chosen')
            ev('i => pack().add(i)', int(i))

    hit('.gbox .gamebtn')
    assert ev("PROG.games.includes('chest') && load(KEY_GAME, {}).games.includes('chest')")
    assert p.locator('.gbox li.readable').count() == 6
    assert p.locator('.gbox .gitems .gitem').count() == 3
    assert p.locator('.gwin p').all_text_contents() == ev('PACK_SETS.chest.real')
    hit('button:has-text("Pack again")')
    assert not ev('pack().chosen')
    hit(choice(8))
    hit('.gbox .gamebtn')
    hit('button:has-text("Play again")')
    assert ev("pack().used() === 0 && PROG.games.filter(k => k === 'chest').length === 1")
    if phone:
        # A shorter window can leave the content and header widths unchanged.
        pinned = "getComputedStyle(document.querySelector('.pack-view')).top"
        wait(pinned + " !== 'auto'")
        p.set_viewport_size(dict(width=390, height=320))
        wait(pinned + " === 'auto'")
        hit('.gbox .gamebtn')
        assert p.text_content('.gmsg') == 'Choose at least one thing to bring.'
        p.set_viewport_size(dict(width=width, height=height))
        wait(pinned + " !== 'auto'")
    # From the book, return to the same passage. Withhold all ten images in this
    # tab for a round and make sure the symbol and the control still work.
    ev("go('3', true)")
    hit('.gamelink')
    hit('button:text-is("← Back")')
    assert ev("String(current) === '3'")
    ev('''() => {
        const proto = HTMLImageElement.prototype;
        const desc = Object.getOwnPropertyDescriptor(proto, 'src');
        Object.defineProperty(proto, 'src', {...desc, set(v) {
            if (!v.startsWith('data:image/webp')) desc.set.call(this,v);
        }});
    }''')
    hit('.gamelink')
    assert not p.locator('.pack-icon.painted').count()
    hit(choice(8))
    assert ev('pack().chosen') == [8]
    assert p.locator('.gmsg .pack-icon').text_content() == items[8][0]
    hit(choice(8))
    if phone:
        for w, h in [(320, 568), (568, 320), (390, 844)]:
            p.set_viewport_size(dict(width=w, height=h))
            ev('sizeIx = SIZES.length-1; applySize()')
            assert ev("""document.body.scrollWidth <= innerWidth &&
                [...document.querySelectorAll('.gbox button')].every(n => n.scrollWidth <= n.clientWidth+1)""")
            hit(choice(8))
    assert not errors, errors
    p.close()


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), Local) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--mute-audio'])
        for mobile in (True, False):
            check(browser, f'http://127.0.0.1:{server.server_port}', mobile)
        browser.close()
        server.shutdown()
