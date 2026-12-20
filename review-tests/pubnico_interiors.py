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
