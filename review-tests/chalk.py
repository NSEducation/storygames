"""Test the shared trench cover and every opening at phone and Chromebook sizes.

Run python3 -B review-tests/chalk.py from the repository root.
"""
import shutil
from playwright.sync_api import sync_playwright
from war_pictures import picture_controls
from milling_motion import SITE, local


def check(browser, width, height):
    phone = width == 390
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce',
                            service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda e: errors.append(e.text[:140]) if e.type == 'error' else None)
    page.set_default_timeout(12000)
    find, run = page.locator, page.evaluate
    url = SITE + 'world-war-one/'
    press, _, _, motion, toggle, check_notes, _ = picture_controls(page, phone)
    original = {'Barbed wire', 'Sandbags', 'Duckboards', 'Canadian soldier', 'Uniform',
                'Steel helmet', 'Puttees and boots'}
    details = {'Frank', 'Respirator bag', 'Chalk', 'Belt pouches', 'Timber braces',
               'Rifle', 'Rolled blanket', 'Kit', 'Skylark'}
    page.goto(url, timeout=120000)
    cover = find('.hp-pic svg[data-chalk]')
    assert cover.is_visible() and 'Frank' in cover.get_attribute('aria-label')
    assert run('document.documentElement.scrollWidth <= innerWidth+1')
    assert find('#motionBtn').is_disabled()
    motion(cover, False)
    notes = check_notes(cover, original | details)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    page.mouse.move(1, 1)
    motion(cover, True)
    toggle()
    motion(cover, False)
    page.reload(timeout=120000)
    motion(cover, False)
    toggle()
    motion(cover, True)
    for label, first in [('Vimy Ridge', 1), ('The Somme', 201),
                         ('The Nursing Sister', 301), ('The Home Front', 401)]:
        page.goto(url, timeout=120000)
        assert cover.is_visible()
        press(find('.hp-play:not(.place-go)').first)
        press(find('button.primary').filter(has_text='Play ' + label))
        assert run('Number(current)') == first
        assert not cover.count() and find('#sheet svg.art').first.is_visible()
        assert find('.folio-open').first.is_visible()
        assert run('document.documentElement.scrollWidth <= innerWidth+1')
    assert not errors, errors
    print(width, len(notes), 'cover targets, both motion settings and all four starts passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in ((390, 844), (1366, 768)):
            check(chromium, *size)
        chromium.close()
