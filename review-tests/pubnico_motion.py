"""Run offline with Python, Playwright and Chromium. Test both routes to West Pubnico.

Observe the WebGL pose sent by the actual walk. As in emile_walks, skip the
expensive raster step so this test can run separately from visual reviews.
"""
import argparse
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

from emile_walks import GAME, PREVIEW, ROOT, ORIGIN, PROBE


MOTION = """
(() => {
  const gl = WebGLRenderingContext.prototype, names = new WeakMap();
  const locate = gl.getUniformLocation, send = gl.uniform4f;
  gl.getUniformLocation = function(program, name) {
    const location = locate.call(this, program, name);
    if (location) names.set(location, name);
    return location;
  };
  gl.uniform4f = function(location, ...values) {
    const name = names.get(location);
    if (['harbourMotion', 'workPose', 'eyePose'].includes(name)) this.canvas[name] = values;
    return send.call(this, location, ...values);
  };
  window.pubnicoFrame = () => {
    const c = document.querySelector('.pq-world');
    return [c.harbourMotion, c.workPose, c.eyePose];
  };
})();
"""


def check(browser, root, slug, width):
    errors = []
    context = browser.new_context(viewport=dict(width=width, height=844 if width < 600 else 768),
                                  reduced_motion='no-preference', service_workers='block')

    def serve(route):
        req = route.request
        path = (root / unquote(urlsplit(req.url).path.lstrip('/'))).resolve()
        if path.is_dir():
            path /= 'index.html'
        if (req.url.startswith(ORIGIN) and req.method == 'GET'
                and path.is_relative_to(root) and path.is_file()):
            route.fulfill(path=path)
        else:
            errors.append(req.url[:140])
            route.abort()

    context.route('**/*', serve)
    context.add_init_script(PROBE.replace('FAST', 'true') + MOTION)
    page = context.new_page()
    page.set_default_timeout(120000)
    page.on('pageerror', lambda err: errors.append(str(err)[:240]))
    page.on('console', lambda msg: errors.append(msg.text[:240]) if msg.type == 'error'
            or msg.type == 'warning' and ('INVALID_' in msg.text or 'GL_ERROR' in msg.text) else None)
    locate = page.locator
    stage = locate('.pq-stage.pq-roaming')

    def press(button):
        locate(button).press('Enter')

    def moving():
        stage.evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})")
        before = page.evaluate('pubnicoFrame()')
        page.wait_for_function('t=>pubnicoFrame()[0][0]>t+.14', arg=before[0][0], timeout=30000)
        now = page.evaluate('pubnicoFrame()')
        assert now[0][1] == 1 and now[1] != before[1] and now[2] != before[2], (before, now)

    def frozen():
        before = page.evaluate('pubnicoFrame()')
        # Longer than six scheduled School frames. Verify the clock as well
        # as both poses in case a timer keeps advancing behind a dialog.
        page.wait_for_timeout(350)
        assert page.evaluate('pubnicoFrame()') == before, (before, page.evaluate('pubnicoFrame()'))

    def lift(tool, live):
        for target, verb in [(1, 'Lift'), (0, 'Lower')]:
            assert locate('.fq-lift').inner_text() == f'{verb} the {tool}'
            before = page.evaluate('pubnicoFrame()')
            press('.fq-lift')
            if live:
                page.wait_for_function('()=>pubnicoFrame()[0][3]>0 && pubnicoFrame()[0][3]<1', timeout=30000)
                page.wait_for_function('w=>pubnicoFrame()[0][3]===w', arg=target, timeout=30000)
            else:
                frozen()
            now = page.evaluate('pubnicoFrame()')
            assert now[0][3] == target and now[1][0] != before[1][0], (before, now)
            if not live:
                assert now[0][0] == before[0][0]

    try:
        view = '#character=emile' if slug == GAME else '&view=wharf#' + GAME + '/701'
        page.goto(ORIGIN + slug + '/?graphics=high' + view)
        if slug == GAME:
            press('.class-start')
            press('.pq-launch')
            locate('.dory-note[hidden]').wait_for(state='attached')
            press('.dory-walk')
        if not stage.is_visible():
            press('.pq-walk')
        stage.wait_for()
        locate('.pq-world').wait_for()
        assert locate('.fq-graphics select').input_value() == 'high'
        moving()
        press('.fq-watch')
        press('.fq-gear')
        lift('gauge', True)
        press('.fq-pause')
        frozen()
        lift('gauge', False)
        press('.fq-pause')
        moving()
        for button, dialog, close in [('.fq-ask-local', '.fq-chat[open]', '.fq-bye'),
                                       ('.fq-book', '.fq-bookbar', '.fq-close')]:
            press(button)
            locate(dialog).wait_for()
            frozen()
            press(close)
            locate(dialog).wait_for(state='hidden')
            moving()
        press('.fq-watch')
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('()=>pubnicoFrame()[0][1]===0')
        assert not locate('.fq-pause').is_visible()
        frozen()
        press('.fq-passage')
        locate('.pq-stage[data-place=store]').wait_for()
        for key, label in [('1', 'Fishing net'), ('2', 'Barrel and rope')]:
            stage.press(key)
            locate('.fq-widen').wait_for()
            assert label in locate('.fq-heading').text_content()
            stage.press('q')
            stage.press('q')
            assert locate('.fq-left').is_disabled()
            stage.press('r')
            assert locate('.fq-left').is_enabled()
            press('.fq-widen')
            assert not locate('.fq-widen').is_visible()
        press('.fq-watch')
        press('.fq-gear')
        assert page.evaluate('pubnicoFrame()[0]') == [0, 0, 1, 0]
        lift('line', False)
        position = 's=>[s.dataset.place,s.dataset.x,s.dataset.z]'
        before = stage.evaluate(position)
        locate('.fq-graphics select').select_option('school')
        assert page.evaluate('pqSchool()') and before == stage.evaluate(position)
        frozen()
        page.emulate_media(reduced_motion='no-preference')
        moving()
        lift('line', True)
        assert locate('.pq-world').evaluate("c=>c.draws>0 && !c.getContext('webgl').getError()")
        assert not errors, errors
        print(slug, width, 'crew, tools, pause, dialogs, reduced motion and School OK', flush=True)
    finally:
        context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage'])
        for game, size in [(GAME, 1366), (PREVIEW, 390)]:
            check(browser, args.root.resolve(), game, size)
        browser.close()
