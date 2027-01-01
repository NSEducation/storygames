"""Run python3 review-tests/milling_fleece.py from the site root with Playwright and Chromium.
Use kirsty_hearth.py --fleece for the separate trip from Seanmhair's fire.
"""
from http.server import ThreadingHTTPServer
import shutil
from threading import Thread

from playwright.sync_api import sync_playwright
from milling_chest import Local


LABELS = ['Fleece', 'Washed', 'Carded', 'Spun', 'Woven', 'Milled']


def check(browser, host, phone):
    w, h = (390, 844) if phone else (1366, 768)
    page = browser.new_page(viewport=dict(width=w, height=h), is_mobile=phone,
                            has_touch=phone, service_workers='block')
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)

    def local(route):
        if route.request.method == 'GET' and route.request.url.startswith(host + '/'):
            return route.continue_()
        errors.append(route.request.url[:120])
        route.abort()

    page.route('**/*', local)
    if phone:
        page.add_init_script("""Object.defineProperty(window, 'localStorage', {
            get() { throw new DOMException('Blocked storage', 'SecurityError'); }
        })""")
    page.goto(host + '/milling-table/#game=fleece', timeout=180000)
    ev, wait, find = page.evaluate, page.wait_for_function, page.locator
    ev('document.fonts.ready')
    assert ev('GAMES.fleece.run === gRoute && GAME_TIME.LIMIT === Infinity && !SND.on')

    def hit(node):
        node.tap() if phone else node.press('Enter')

    def stage(n, question):
        wait('document.querySelectorAll(".wool-step img").length === 6')
        assert find('.wool-step').all_text_contents() == LABELS
        assert find('.wool-step.current').text_content() == LABELS[n-1]
        assert find('.wool-step.later').count() == 6-n
        assert find('.inkprog .on').count() == question
        assert f'{n} of 6 are done' in find('.wool-steps').get_attribute('aria-label')
        assert ev("""[...document.querySelectorAll('.wool-step img')].every(img =>
            img.naturalWidth && img.src.startsWith('data:image/webp;base64,'))""")
        assert ev("""document.body.scrollWidth <= innerWidth &&
            [...document.querySelectorAll('.wool-step,.wool-game button')].every(n =>
                n.scrollWidth <= n.clientWidth+1)""")
        if question:
            assert ev("""() => {
                const s = document.querySelector('.wool-steps'), r = s.getBoundingClientRect();
                return document.activeElement === s && r.bottom <= innerHeight &&
                    r.top >= Math.max(document.querySelector('header.bar').offsetHeight,
                        document.querySelector('#toast').getBoundingClientRect().bottom);
            }""")

    for large in (False, True):
        if large:
            ev('sizeIx = SIZES.length - 1; applySize()')
            page.emulate_media(reduced_motion='reduce')
            wait('motionOff()')
        for j, (n, right) in enumerate([(1, 1), (2, 0), (3, 1), (5, 1)]):
            stage(n, j)
            if large and phone and j in (1, 2):
                width, height = (568, 320) if j == 1 else (w, h)
                page.set_viewport_size(dict(width=width, height=height))
            if large and not phone and n == 2:
                # Just above the six-column breakpoint, the bold label used to touch its frame.
                page.set_viewport_size(dict(width=734, height=844))
                assert find('.wool-step.current').evaluate('''step => {
                    const r = document.createRange();
                    r.selectNodeContents(step.lastChild);
                    return step.clientWidth - r.getBoundingClientRect().width >= 8;
                }''')
                page.set_viewport_size(dict(width=w, height=h))
            opts = find('.gopts button')
            wrong = opts.nth(1-right)
            hit(wrong)
            assert wrong.is_disabled() and not find('.gnext').count()
            assert find('.gmsg[role=status]').text_content().startswith('Not quite.')
            hit(opts.nth(right))
            assert find('.gmsg').text_content().startswith('✅')
            assert find('.gnext').count() == 1
            if not large:
                assert find('.gnext').evaluate('b => b.getBoundingClientRect().bottom <= innerHeight + 1')
            if large:
                assert not ev('document.querySelector(".wool-game").getAnimations({subtree:true}).length')
            # A second activation of a removed Next button must not skip a question.
            old = find('.gnext').element_handle()
            hit(find('.gnext'))
            old.evaluate('b => b.click()')
        stage(6, 4)
        assert 'Highland Village Museum' in find('.gwin').text_content()
        assert ev("""PROG.games.filter(k => k === 'fleece').length === 1 &&
            load(KEY_GAME, {}).games.includes('fleece') && !SND.on""")
        if not large:
            hit(find('.gwin button:has-text("Play again")'))
    hit(find('.gwin button:has-text("More games")'))
    hit(find('.ghcard:has-text("From fleece to cloth ✓")'))
    stage(1, 0)
    hit(find('button:has-text("All games")'))
    for passage in ['2', '55']:
        ev('id => go(id,true)', passage)
        hit(find('.gamelink'))
        stage(1, 0)
        hit(find('button:text-is("← Back")'))
        assert ev('String(current)') == passage

    # Simulate an unsupported image format. All six old drawings still work.
    ev("""() => {
        const proto = HTMLImageElement.prototype, desc = Object.getOwnPropertyDescriptor(proto, 'src');
        Object.defineProperty(proto, 'src', {...desc, set(v) {
            if (!v.startsWith('data:image/webp')) desc.set.call(this, v);
        }});
    }""")
    hit(find('.gamelink'))
    assert find('.wool-step svg').count() == 6
    hit(find('.gopts button').last)
    hit(find('.gnext'))
    assert find('.wool-step.current').text_content() == 'Washed'
    assert find('.wool-step svg').count() == 6
    assert not errors, errors
    page.close()
    print(w, 'Fleece choices, progress, return and fallback passed')


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), Local) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--mute-audio'])
        for mobile in (True, False):
            check(browser, f'http://127.0.0.1:{server.server_port}', mobile)
        browser.close()
        server.shutdown()
