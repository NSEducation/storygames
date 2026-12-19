"""Exercise Émile's yard link, animated tools and return to the walk offline.

Run with Playwright and Chromium. The shared WebGL probe checks the actual
uniforms and textures without rasterizing. Review rendered pictures separately.
"""
import argparse
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

from emile_walks import GAME, ORIGIN, PROBE, ROOT
from pubnico_motion import MOTION
from quest_graphics import GPU, POS, ROAM, SELECT


def check(browser, root, width, mode):
    phone = width == 390
    errors = []
    context = browser.new_context(viewport=dict(width=width, height=844 if phone else 768),
                                  has_touch=phone, is_mobile=phone, reduced_motion='no-preference',
                                  service_workers='block')

    def serve(route):
        req = route.request
        path = (root / unquote(urlsplit(req.url).path.lstrip('/'))).resolve()
        if path.is_dir():
            path /= 'index.html'
        if req.url.startswith(ORIGIN) and req.method == 'GET' and path.is_relative_to(root) and path.is_file():
            route.fulfill(path=path)
        else:
            errors.append(req.url[:140])
            route.abort()

    context.route('**/*', serve)
    context.add_init_script(PROBE.replace('FAST', 'true') + MOTION)
    page = context.new_page()
    page.set_default_timeout(30000)
    page.on('pageerror', lambda e: errors.append(str(e)[:240]))
    page.on('console', lambda m: errors.append(m.text[:240]) if m.type == 'error'
            or m.type == 'warning' and ('INVALID_' in m.text or 'GL_ERROR' in m.text) else None)
    find = page.locator
    stage = find(ROAM)
    canvas = find('.pq-world')

    def press(selector):
        button = find(selector)
        button.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def moving():
        stage.evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})")
        start = page.evaluate('pubnicoFrame()')
        page.wait_for_function('t=>pubnicoFrame()[0][0]>t+.14', arg=start[0][0])
        now = page.evaluate('pubnicoFrame()')
        assert now[0][1] == 1 and now[1] != start[1] and now[2] != start[2], (start, now)

    def frozen():
        pose = page.evaluate('pubnicoFrame()')
        page.wait_for_timeout(260)
        assert page.evaluate('pubnicoFrame()') == pose

    def tools():
        # A manual action must still work when the animation clock is stopped.
        press('.fq-view-hands')
        start = page.evaluate('pubnicoFrame()')
        press('.fq-lift')
        assert find('.fq-lift').inner_text() == 'Resume mending'
        now = page.evaluate('pubnicoFrame()')
        assert now[0] == start[0] and now[1][:2] != start[1][:2], (start, now)
        press('.fq-lift')
        assert page.evaluate('pubnicoFrame()') == start
        press('.fq-view-net')
        for value in [1, 0]:
            press('.fq-lift')
            assert page.evaluate('pubnicoFrame()[0][3]') == value
        frozen()

    def graphics():
        page.wait_for_function("!!document.querySelector('.pq-world')?.face")
        assert canvas.evaluate('c=>c.draws>0')
        assert min(canvas.evaluate(GPU)) >= 128
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        assert not errors, errors

    try:
        # Start with a real save on the other branch. Even a discovery in
        # the shared activity must not replace the student's place or trail.
        url = ORIGIN + GAME + '/'
        page.goto(url + '#character=emile')
        press('.class-start')
        press('button.choice:has-text("Ask Papa what he thinks about the war")')
        assert page.evaluate("placeLive('emile').at") == '702'
        saved = page.evaluate('localStorage.getItem(PLACE.key)')
        page.goto(url + '?graphics=' + mode + '#quest=703')
        stage.wait_for()
        assert find('.fq-view-shore').get_attribute('aria-pressed') == 'true'
        assert find(SELECT).input_value() == mode
        start = stage.evaluate(POS)
        graphics()
        moving()
        press('.fq-view-net')
        press('.fq-lift')
        page.wait_for_function('()=>pubnicoFrame()[0][3]>0 && pubnicoFrame()[0][3]<1')
        page.wait_for_function('()=>pubnicoFrame()[0][3]===1')
        press('.fq-pause')
        frozen()
        tools()
        press('.fq-pause')
        moving()
        press('.fq-view-face')
        press('.fq-ask-local')
        assert find('.fq-chat[open] h3').inner_text() == 'Mémère'
        frozen()
        press('.fq-questions button:first-child')
        assert 'wooden needle' in find('.fq-said').inner_text()
        press('.fq-questions button[data-follow]')
        assert 'practise' in find('.fq-said').inner_text()
        press('.fq-bye')
        moving()
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('()=>pubnicoFrame()[0][1]===0')
        assert not find('.fq-pause').is_visible()
        other = 'high' if mode == 'school' else 'school'
        find(SELECT).select_option(other)
        assert page.evaluate('pqSchool()') == (other == 'school')
        graphics()
        tools()
        press('.fq-view-shoes')
        assert find('.fq-view-shoes').get_attribute('aria-pressed') == 'true'
        press('.fq-watch')
        assert stage.evaluate(POS) == start and find('.pq-beacon:visible').count() == 3
        if phone:
            press('.pq-targets button:first-child')
        else:
            stage.press('1')
        find('.pq-detail').wait_for()
        assert stage.evaluate(POS) != start and 'Fishing net' in find('.pq-detail').inner_text()
        assert page.evaluate('current===null && trail.length===0')
        assert page.evaluate('localStorage.getItem(PLACE.key)') == saved
        graphics()
        print(width, mode, '→', other, 'yard link, tools, dialogue, pause, reduced motion, walk and save OK', flush=True)
    finally:
        context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage'])
        check(browser, args.root.resolve(), 1366, 'high')
        check(browser, args.root.resolve(), 390, 'school')
        browser.close()
