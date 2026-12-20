"""Exercise Émile's yard link, action buttons and return to the story offline.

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

    def show(selector):
        control = find(selector)
        if not control.is_visible():
            if selector in (SELECT, '.fq-pause'):
                press('.fq-settings')
            elif selector.startswith(('.fq-view-', '.pq-targets', '.fq-progress')):
                press('.fq-explore-menu')
        control.wait_for()
        return control

    def press(selector):
        button = show(selector)
        button.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def clear_scene():
        assert not stage.locator('.pq-beacon,.pq-marker,.fq-way,.fq-exit,.fq-bubble,.fq-pennant,.fq-route').count()
        assert not find('.fq-pins').count()

    def point(x, y):
        stage.evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})")
        box = canvas.bounding_box()
        (page.touchscreen.tap if phone else page.mouse.click)(
            box['x'] + x * box['width'], box['y'] + y * box['height'])

    def target(number):
        clear_scene()
        if phone:
            point(*[(.215, .535), (.485, .52), (.695, .36)][number-1])
        else:
            stage.press(str(number))

    def reply(text):
        assert text in find('.fq-said').inner_text()
        assert not find('.fq-questions').is_visible()
        assert not find('.fq-asked').count()
        assert not find('.fq-bye').is_visible()
        press('.fq-continue')
        assert find('.fq-bye').is_visible()
        assert not find('.fq-said').is_visible()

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
        assert find('.fq-book, .fq-journal').count() == 0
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
        reply('wooden needle')
        press('.fq-questions button[data-follow]')
        reply('practise')
        press('.fq-bye')
        moving()
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('()=>pubnicoFrame()[0][1]===0')
        quality = show(SELECT)
        assert not find('.fq-pause').is_visible()
        other = 'high' if mode == 'school' else 'school'
        quality.select_option(other)
        assert page.evaluate('pqSchool()') == (other == 'school')
        graphics()
        tools()
        press('.fq-view-shoes')
        assert find('.fq-view-shoes').get_attribute('aria-pressed') == 'true'
        press('.fq-watch')
        assert stage.evaluate(POS) == start
        clear_scene()
        for _ in range(3):
            press('.fq-hint')
            hint = find('.fq-advice').inner_text().lower()
            assert 'marker' not in hint and 'highlighted hand' not in hint
            clear_scene()
        press('.fq-dismiss')
        for action in ('walk', 'look', 'use', 'talk'):
            assert find('.fq-main-actions [data-v=' + action + ']:visible').count() == 1, action
        # Hit the mesh beside the left post, away from the centre.
        press('.fq-verb-look')
        point(.215, .535)
        find('.fq-view-net[aria-pressed=true]').wait_for(state='attached')
        assert find('.fq-progress').text_content() == '0/3'
        press('.fq-watch')
        press('.fq-verb-walk')
        if phone:
            press('.pq-targets button:first-child')
        else:
            stage.press('1')
        find('.pq-detail').wait_for()
        assert stage.evaluate(POS) != start and 'Fishing net' in find('.pq-detail').inner_text()
        press('.fq-verb-walk')

        # Looking at Mémère and asking a question leave the task untouched.
        press('.fq-verb-look')
        eye = canvas.evaluate('c=>getComputedStyle(c).cursor')
        assert 'data:image/svg+xml' in eye and '16 16' in eye
        clear_scene()
        target(2)
        find('.fq-view-face[aria-pressed=true]').wait_for(state='attached')
        press('.fq-watch')
        press('.fq-talk-menu')
        assert not find('.fq-people').is_visible()
        point(.485, .52)
        find('.fq-chat[open]').wait_for()
        assert find('.fq-chat[open] h3').inner_text() == 'Mémère'
        assert not find('.fq-chat-label').count()
        assert find('.fq-questions button:visible').count() == 2
        assert find('.fq-bye').inner_text() == 'Goodbye'
        press('.fq-bye')
        assert find('.fq-progress').text_content() == '0/3'

        # The cat stays accessible even if it has walked off screen.
        press('.fq-explore-menu')
        press('.fq-cat-look')
        assert canvas.evaluate('c=>getComputedStyle(c).cursor') == eye
        press('.fq-verb-use')
        assert 'Prrrrr' in find('.fq-line').inner_text()
        press('.fq-talk-menu')
        assert find('.fq-chat[open] h3').inner_text() == 'The wharf cat'
        assert find('.fq-talk-menu').get_attribute('aria-pressed') == 'true'
        assert not find('.fq-chat .sg-full').is_visible()
        press('.fq-chat .sg-suggest')
        press('#sgFeedback .sg-cancel')
        press('.fq-questions button:first-child')
        reply('delicious')
        press('.fq-questions button[data-follow]')
        reply('gull')
        press('.fq-bye')
        press('.fq-verb-walk')
        press('.fq-talk-menu')
        # The same tap that opens the chat must never select a question.
        point(.34, .80)
        assert find('.fq-questions button:visible').count() == 2
        assert find('.fq-chat[open] h3').inner_text() == 'The wharf cat'
        press('.fq-questions button:last-child')
        reply('tying knots')
        press('.fq-questions button[data-follow]')
        reply('two of you')
        press('.fq-bye')
        press('.fq-verb-walk')
        assert find('.fq-progress').text_content() == '0/3'

        # The hand performs the first task and shows the net up close.
        press('.fq-verb-use')
        stage.evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})")
        before = page.evaluate('scrollY')
        target(1)
        find('.fq-view-net[aria-pressed=true]').wait_for(state='attached')
        assert 'wooden needle' in find('.fq-response').inner_text()
        assert 'wooden needle' in find('.fq-line').inner_text()
        assert abs(page.evaluate('scrollY') - before) <= 1
        assert find('.fq-verb-use').get_attribute('aria-pressed') == 'true'
        press('.fq-watch')
        assert show('.fq-progress').inner_text() == '1/3'
        press('.fq-explore-menu')

        # Apply the family story note to the snowshoes using the same hand.
        press('.fq-verb-use')
        target(2)
        find('.fq-view-face[aria-pressed=true]').wait_for(state='attached')
        press('.fq-watch')
        assert find('.fq-progress').text_content() == '2/3'
        press('.fq-item')
        assert find('.fq-item').get_attribute('aria-pressed') == 'true'
        target(3)
        find('.fq-finish').wait_for()
        assert find('.fq-item').is_disabled()
        assert find('.fq-progress').text_content() == '3/3'
        record = page.evaluate('''JSON.parse(localStorage.getItem(
            "storygames-perspective-discovery-v1:day-the-soldiers-came:703:field-v1"))''')
        assert record['used'] and sorted(record['done']) == [0, 1, 2]
        assert page.evaluate('current===null && trail.length===0')
        assert page.evaluate('localStorage.getItem(PLACE.key)') == saved
        graphics()
        press('.fq-return')
        find('.class-start').wait_for()
        assert page.evaluate("placeLive('emile').at") == '702'
        assert page.evaluate('localStorage.getItem(PLACE.key)') == saved
        assert not errors, errors
        print(width, mode, '→', other, 'yard actions, tools, dialogue, motion, graphics and story return OK', flush=True)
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
