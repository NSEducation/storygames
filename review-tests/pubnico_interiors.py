"""Check Émile’s room links and the actual camera sent to WebGL, offline.

Run normally for input and state checks. Use --pictures DIR to render the
same links and collect the images for separate visual review.
"""
import argparse
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

from emile_walks import GAME, PREVIEW, ORIGIN, PROBE, ROOT

CAMERA = """
(() => {
  const proto = WebGLRenderingContext.prototype, names = new WeakMap();
  const locate = proto.getUniformLocation, send = proto.uniform3fv;
  proto.getUniformLocation = function(program, name){
    const location = locate.call(this, program, name);
    if(location)names.set(location, name);
    return location;
  };
  proto.uniform3fv = function(location, values){
    if(names.get(location)==='eye')this.canvas.camera = [...values];
    return send.call(this,location,values);
  };
})();
"""


def check(browser, width, pictures):
    phone = width == 390
    mode = 'school' if phone else 'high'
    context = browser.new_context(viewport=dict(width=width, height=844 if phone else 768),
                                  is_mobile=phone, has_touch=phone, reduced_motion='reduce',
                                  service_workers='block')
    errors = []

    def serve(route):
        req = route.request
        path = (ROOT / unquote(urlsplit(req.url).path.lstrip('/'))).resolve()
        if path.is_dir():
            path /= 'index.html'
        if req.url.startswith(ORIGIN) and req.method == 'GET' and path.is_relative_to(ROOT) and path.is_file():
            route.fulfill(path=path)
        else:
            errors.append(req.url[:120])
            route.abort()

    context.route('**/*', serve)
    context.add_init_script(PROBE.replace('FAST', 'false' if pictures else 'true') + CAMERA)
    page = context.new_page()
    page.set_default_timeout(90000)
    page.on('pageerror', lambda e: errors.append(str(e)[:240]))
    page.on('console', lambda m: errors.append(m.text[:220]) if m.type == 'error' or 'INVALID_' in m.text else None)
    find = page.locator
    stage = find('.pq-stage.pq-roaming')

    def camera():
        return find('.pq-world').evaluate('c=>c.camera')

    try:
        for view, room, label in [('stove', 'kitchen', 'Stove'), ('table', 'kitchen', 'Table'),
                                  ('shed-net', 'store', 'Fishing net'), ('rope', 'store', 'Barrel and rope')]:
            for slug in ([GAME, PREVIEW] if room == 'store' else [GAME]):
                anchor = '#quest=703' if slug == GAME else '#' + GAME + '/701'
                page.goto(f'{ORIGIN}{slug}/?graphics={mode}&view={view}{anchor}')
                find('.fq-widen').wait_for()
                assert stage.get_attribute('data-place') == room
                assert label in find('.fq-heading').text_content()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                stage.evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})")
                if pictures:
                    page.screenshot(path=pictures / f'{slug}-{view}-{width}.jpg', quality=95)
                original = camera()
                assert original and len(original) == 3
                stage.press('q')
                assert camera() != original
                stage.press('r')
                assert camera() == original
                box = find('.pq-world').bounding_box()
                x, y = box['x'] + box['width'] * .5, box['y'] + box['height'] * .5
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(x + .24 * box['width'], y, steps=3)
                page.mouse.up()
                assert camera() != original and find('.fq-widen').is_visible()
                assert stage.get_attribute('data-place') == room
                if phone:
                    find('.fq-widen').tap()
                else:
                    stage.press('Escape')
                assert not find('.fq-widen').is_visible()
                if slug == PREVIEW:
                    assert find('.pq-beacon:visible').count() == 3
                else:
                    assert not stage.locator('.pq-beacon,.pq-marker,.fq-way,.fq-exit,.fq-bubble,.fq-pennant').count()
                    assert find('.fq-passage').inner_text() == 'Back to yard'
                if slug == GAME:
                    assert find('.fq-progress').text_content() == '0/3'
                    assert page.evaluate('current===null && trail.length===0')
                assert not errors, errors
                print(width, slug, view, 'camera and return OK', flush=True)

        # The hall has a separate shared link. Both rooms must leave the
        # student in the walk, even when no story has been started.
        page.goto(f'{ORIGIN}{GAME}/?graphics={mode}#quest=704')
        stage.wait_for()

        def press(selector):
            control = find(selector)
            if phone:
                control.tap()
            else:
                control.press('Enter')

        def point(x, y):
            stage.evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})")
            box = find('.pq-world').bounding_box()
            before = page.evaluate('scrollY')
            (page.touchscreen.tap if phone else page.mouse.click)(
                box['x'] + x * box['width'], box['y'] + y * box['height'])
            assert abs(page.evaluate('scrollY') - before) <= 1

        def capture(view):
            assert stage.is_visible() and not errors, errors
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
            assert not stage.locator('.pq-beacon,.pq-marker,.fq-way,.fq-exit,.fq-bubble,.fq-pennant,.fq-route').count()
            assert not find('.fq-pins,.fq-book,.fq-journal').count()
            assert 'field book' not in find('.pq-card').inner_text().lower()
            if pictures:
                stage.screenshot(path=pictures / f'parish-{view}-{width}.png')

        def icons():
            for action in ('walk', 'look', 'use', 'talk'):
                icon = find(f'.fq-main-actions [data-v={action}] .fq-icon:visible')
                if action == 'talk' and stage.get_attribute('data-place') == 'kitchen':
                    assert not icon.count()
                else:
                    assert icon.count() == 1 and icon.evaluate('i=>i.naturalWidth>0'), action

        def talk(x, y, name, first, follow):
            press('.fq-talk-menu')
            point(x, y)
            find('.fq-chat[open]').wait_for()
            assert find('.fq-chat[open] h3').inner_text() == name
            assert not find('.fq-chat-label,.fq-asked').count()
            assert find('.fq-questions button:visible').count() == 2
            for button, answer in [('button:first-child', first), ('button[data-follow]', follow)]:
                press('.fq-questions ' + button)
                assert answer in find('.fq-said').inner_text()
                assert not find('.fq-questions').is_visible() and not find('.fq-bye').is_visible()
                press('.fq-continue')
                assert not find('.fq-said').is_visible() and find('.fq-bye').is_visible()
            press('.fq-bye')
            press('.fq-verb-walk')

        press('.hall-continue')
        capture('meeting')
        icons()
        # The eye can study any clue without completing its action.
        for index, (label, x) in enumerate([('tin box', .295), ('poster', .5), ('bench', .71)]):
            press('.fq-verb-look')
            if phone or index == 0:
                point(x, .53)
            else:
                stage.press(str(index + 1))
            find('.fq-widen').wait_for()
            assert label in find('.fq-heading').inner_text().lower() and not find('.fq-handle').is_visible()
            assert find('.fq-progress').text_content() == '0/3'
            capture(f'clue-{index}')
            press('.fq-widen')

        press('.fq-verb-use')
        point(.295, .53)
        find('.fq-widen').wait_for()
        assert find('.fq-line').is_visible() and 'last coins' in find('.fq-line').inner_text()
        assert find('.fq-verb-use').get_attribute('aria-pressed') == 'true'
        assert find('.fq-progress').text_content() == '1/3'
        press('.fq-widen')
        talk(.405, .52, 'Alice Comeau', 'door to door', 'last coins')

        for link, room in [('.fq-passage', 'lobby'), ('.fq-road', 'kitchen')]:
            press('.fq-explore-menu')
            press(link)
            find(f'.pq-stage[data-place="{room}"]').wait_for()
            capture(room)
            icons()
            for index in range(2):
                press('.fq-verb-look')
                if phone:
                    press('.fq-explore-menu')
                    press(f'.pq-targets button:nth-child({index + 1})')
                else:
                    stage.press(str(index + 1))
                find('.fq-widen').wait_for()
                original = camera()
                assert original
                stage.press('q')
                assert camera() != original
                capture(f'{room}-{index}')
                stage.press('r')
                assert camera() == original
                press('.fq-widen')
            if room == 'lobby':
                talk(.58, .5, 'Basile Surette', 'Nova Scotia Highlanders', 'months ahead')
            assert find('.fq-passage').inner_text() == 'Back to hall'
            press('.fq-passage')
            find('.pq-stage[data-place="quest"]').wait_for()
            assert find('.fq-progress').text_content() == '1/3'
        press('.fq-return')
        find('.class-start').wait_for()
        assert page.evaluate('current===null && trail.length===0')
        assert not errors, errors
        print(width, GAME, 'parish hall icons, actions, chats and both doors OK', flush=True)
    finally:
        context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--pictures', type=Path)
    opt = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage'])
        for size in (390, 1366):
            check(browser, size, opt.pictures)
        browser.close()
