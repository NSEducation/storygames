"""Run python3 review-tests/milling_quest_return.py with Chromium and Playwright.

The walk must resume with the same position, clues and actions. A second
listener can bring the canvas back even when the first one throws an error.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_motion import SITE, local


def check(browser, width, height, passage=224):
    touch = width < 600
    mode = 'high' if touch else 'school'
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=touch,
                            has_touch=touch, reduced_motion='reduce', service_workers='block')
    page.set_default_timeout(90000)
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(error.stack or str(error)))
    page.on('console', lambda m: errors.append(m.text[:240]) if m.type == 'error' else None)
    find = page.locator
    stage = find('.pq-stage')
    quality = find('.fq-graphics select')

    def press(selector, index=0):
        button = find(selector).nth(index)
        button.evaluate("e => e.scrollIntoView({block:'center',behavior:'instant'})")
        if touch:
            button.tap()
        else:
            button.press('Enter')

    def state():
        position = stage.evaluate('e => [e.dataset.place, e.dataset.x, e.dataset.z]')
        return position, find('.pq-count').text_content(), find('.fq-progress').text_content()

    def verify_graphics(expected):
        find('.pq-stage.pq-roaming .pq-world').wait_for()
        assert quality.input_value() == expected
        assert page.evaluate('pqSchool()') == (expected == 'school')
        assert find('.pq-world').evaluate("""canvas => {
            const gl = canvas.getContext('webgl')
            return gl && !gl.isContextLost() && !gl.getError() &&
                gl.drawingBufferWidth > 0 && gl.drawingBufferHeight > 0
        }""")
        assert not errors, errors

    def target(index):
        if touch:
            press('.fq-explore-menu')
            press('.pq-targets button', index)
        else:
            stage.press(str(index+1))
        find('.fq-widen').wait_for()

    try:
        page.goto(SITE + 'milling-table/?graphics=' + mode + '#character=angus', timeout=120000)
        press('.class-start')
        page.evaluate('id => go(id, false)', str(passage))
        press('.pq-launch')
        verify_graphics(mode)
        start = state()
        target(0)
        assert state()[0] != start[0], 'Walk did not reach a new position'
        press('.fq-widen')
        press('.fq-verb-use')
        target(0)
        before = state()
        assert before[1:] == ('1 of 3 found', '1/3'), before

        press('.fq-settings')
        other = 'school' if mode == 'high' else 'high'
        quality.select_option(other)
        verify_graphics(other)
        assert state() == before
        press('.pq-text-toggle')
        find('.fq-reading').wait_for()
        assert find('.pq-world').is_hidden()
        assert find('.pq-text-toggle').inner_text() == '3D view'
        assert not errors, errors

        press('.pq-text-toggle')
        verify_graphics(other)
        assert find('.fq-reading').is_hidden()
        assert find('.pq-text-toggle').text_content() == 'Text view'
        assert state() == before, (before, state())
        press('.fq-verb-walk')
        target(1)
        assert state()[0] != before[0], 'Walk did not resume after Text view'
        press('.fq-widen')
        press('.fq-verb-use')
        target(1)
        assert state()[1:] == ('2 of 3 found', '2/3'), state()
        press('.fq-return')
        assert page.evaluate('Number(current)') == passage
        assert find('.pq-launch').get_attribute('aria-expanded') == 'false'
        assert not errors, errors
        print(width, passage, mode, 'to', other, 'and back from Text view. Two stops and Story passed.', flush=True)
    finally:
        page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                      args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
