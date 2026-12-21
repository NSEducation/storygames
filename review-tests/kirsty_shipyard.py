"""Offline checks for Kirsty's saved choices and model. See kirsty-shipyard.cjs for route coverage."""
import shutil
from playwright.sync_api import sync_playwright
from milling_motion import SITE, local


def check(browser, width, height):
    touch = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=touch, has_touch=touch,
                            reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)
    find = page.locator

    def press(selector):
        item = find(selector).first
        if touch:
            item.tap()
        else:
            item.press('Enter')

    def click(action):
        press(f'.yard-dialog [data-yard="{action}"]')

    def view(mode):
        dialog = find(f'.yard-dialog[open][data-view="{mode}"]')
        dialog.wait_for(state='visible')
        assert dialog.evaluate('e => e.scrollWidth <= e.clientWidth && e.contains(document.activeElement)')
        return dialog.inner_text()

    def respond(answer):
        view('ask')
        press(f'.yard-answer[data-value="{answer}"]')
        view('feedback')
        click('next')

    def resume():
        page.reload(timeout=90000)
        press('.class-start')
        press('.placebox button.primary')

    def choose(destination):
        index = page.evaluate('to => STORY[current].c.findIndex(c => c[1] === to)', destination)
        assert index >= 0
        press(f'#sheet .choices button.choice:nth-child({index+1})')

    page.goto(SITE + 'milling-table/?shipyard=1#character=kirsty', timeout=90000)
    press('.class-start')
    choose(4)
    choose(7)
    first = find('.yard-paper h2').inner_text()
    respond(1)
    second = view('ask')
    click('skip')
    press('#undo')
    resume()
    choose(8)
    assert view('ask') == second  # Same text and order after changing the destination.
    respond(1)
    respond(0)
    view('retry')
    click('read')
    assert first in view('read')  # Reopen the first miss, even if the last answer was correct.
    click('back')
    click('retry')
    respond(0)
    view('earned')
    click('skip')
    press('#undo')
    choose(7)
    view('earned')
    click('fit')
    view('placed')
    resume()
    view('placed')
    click('resume')
    assert page.evaluate('[...trail,current].join()') == '1,4,7'
    press('#undo')
    choose(8)
    assert not find('.yard-dialog[open]').count()
    assert page.evaluate('placeAll().h.kirsty.yd.parts') == [0]

    # Unlock the piper, skip two visits and finish both after the early ending.
    choose(9)
    press('#sheet button.primary:has-text("Keep reading")')
    choose(14)
    click('skip')
    assert not find('.yard-open').count()
    for _ in range(2):
        press('#sheet button.primary:has-text("Keep reading")')
    press('#sheet button.choice.door')
    view('ask')
    click('skip')
    assert page.evaluate('current') == '56'
    assert find('.quizbox').is_visible()
    page.reload(timeout=90000)
    for remaining in (2, 1):
        press('.yard-finished')
        assert find('[data-yard=visit]').count() == remaining
        click('visit')
        for answer in (0, 1, 0):
            respond(answer)
        click('fit')
        click('resume')
        click('close')
    page.reload(timeout=90000)
    press('.yard-finished')
    assert 'Your ship is complete' in view('model')
    assert page.evaluate('placeAll().h.kirsty.done') == 1
    assert 'yd' not in page.evaluate('placeCloud().h.kirsty')
    assert not errors, errors
    page.close()
    print(width, 'Undo, retries, mid-visit reload, hidden ending and saved model passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in ((390, 844), (1366, 768)):
            check(chromium, *size)
        chromium.close()
