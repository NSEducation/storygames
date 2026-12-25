"""Open Angus’s hidden township from the shore, inspect the house and return.

Run python3 review-tests/milling_township.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check(browser, width, height):
    touch = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=touch,
                            has_touch=touch, service_workers='block', reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="sA1"]')
    modal = find('dialog.folio[open]')

    def press(button, key='Enter'):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("el=>el.scrollIntoView({behavior:'instant',block:'center'})")
        if touch:
            button.tap()
        else:
            button.press(key)

    def at(n):
        assert run('Number(current)') == n, (n, errors)
        find('#toast').wait_for(state='hidden')
        assert run('document.documentElement.scrollWidth <= innerWidth+1')
        assert not errors, errors

    def still(el):
        el.evaluate("e=>e.scrollIntoView({behavior:'instant',block:'center'})")
        assert not el.evaluate("e=>e.getAnimations({subtree:true}).length")
        first = frame(el)
        page.wait_for_timeout(1400)
        assert not ImageChops.difference(first, frame(el)).getbbox()

    page.goto(SITE + 'milling-table/#character=angus', timeout=120000)
    press('.class-start')
    at(201)
    press('#sheet [data-animal=eagle]')
    assert 'iolaire' in find('#animalpop').inner_text()
    press('#animalpop button')
    press(find('#sheet button.choice').nth(2))
    at(204)
    press('#sheet button.primary:has-text("Keep reading")')
    at(205)
    progress = run('[...PACK]')
    visit = 'button.secret:has-text("The empty township")'
    assert not find(visit).count()
    press('.pop-riddle .popchip')
    press('.pop-riddle .gamebtn')
    answer = find('.pop-riddle input')
    answer.fill('Angus')
    answer.press('Enter')
    assert 'Hint' in find('.pop-riddle .hint').inner_text()
    assert not find(visit).count()
    answer.fill('Lachlan')
    answer.press('Enter')
    at(205)
    press(visit)
    at(205)
    assert run("PROG.visited.includes('sA1') && PROG.secrets.includes('sA1')")
    assert art.get_attribute('role') == 'img'
    assert 'cooking pot' in art.get_attribute('aria-label')
    assert not art.locator('[data-tip-off]').count()
    still(art)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    spots = {'Open door': [(409, 280), (520, 395)], 'Cooking pot': [(330, 650), (330, 478), (244, 502)],
             'Blackhouse': [(170, 298), (1301, 255), (1694, 308), (1330, 284), (1705, 340), (527, 108)], 'Crops': [(1695, 409)],
             'Thatch': [(767, 47)], 'Sheep': [(840, 466), (955, 364), (938, 731)]}
    assert {s.split('|')[0] for s in notes} == set(spots)

    def painted_positions(svg):
        rect = svg.bounding_box()
        for label, points in spots.items():
            for x, y in points:
                yield label, (round(rect['x'] + rect['width']*x/1942),
                              round(rect['y'] + rect['height']*y/809))

    for label, xy in painted_positions(art):
        regions.append((next(n for n in notes if n.startswith(label+'|')), xy))
    tip = find('#looktip')
    for note, point in regions:
        assert point, (width, note)
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.move(*point)
        assert tip.is_visible(), (point, note)
        assert tip.locator('strong').inner_text() == note.split('|')[0], (point, note, tip.inner_text())
        assert tip.locator('span').inner_text() == note.split('|')[1]
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.move(4, 80)
        assert not tip.is_visible()

    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    if touch:
        for label, point in painted_positions(modal.locator('svg.art')):
            page.touchscreen.tap(*point)
            assert modal.locator('.folio-text [aria-live]').inner_text().startswith(label+' — '), (point, label)
            press('.folio-fit')
    buttons = modal.locator('.folio-tip')
    assert buttons.count() == len(notes)
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert modal.locator('.folio-text [aria-live]').inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    still(art)
    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    still(modal.locator('svg.art'))
    press('.folio-close')
    # Exercise a different answer in each independent browser context.
    press(find('.ffbtns button').nth(int(touch)))
    assert '1828' in find('#sheet .fact').inner_text()
    assert 'FICTION' in find('.ffres').inner_text()
    assert 'a few shepherds and one family of islanders' in find('.ffres').inner_text()
    assert run('PROG.ff.sA1') == touch
    at(205)
    press('button:has-text("Return to the story")')
    at(205)
    assert run('[...PACK]') == progress
    assert find('#sheet svg[data-clachan="205"] [data-animal="gull"]').count() == 1
    for ship in (0, 1):
        press(find('#sheet button.choice').nth(ship))
        at(206)
        press('#undo')
        at(205)
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(205)
    press(visit)
    assert run('PROG.ff.sA1') == touch
    assert 'already answered' in find('.ffbox .hint').inner_text()
    assert not find('.ffbtns').count()
    press('button:has-text("Return to the story")')
    at(205)
    assert run('[...PACK]') == progress
    assert not errors, errors
    print(width, 'sA1', len(regions), 'targets, quiz, still, return, both ships and reload passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
