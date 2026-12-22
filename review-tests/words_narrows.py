"""Offline Chromium checks for The Words We Carry cover and its five routes.

Run python3 -B review-tests/words_narrows.py from the repository root.
Pass a directory to save the title, magnifier, chooser and opening views.
"""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

from milling_motion import SITE, local


# Each face is a real target in the painting, independent of the SVG outlines.
# Positions are fractions of the painting, followed by the first passage.
PEOPLE = {
    'Chickadee': ('Eight winters old, about 600 years ago.', .10, .58, 701),
    'Lizzie': ('Twelve years old in 1916.', .32, .33, 1),
    'Frank': ('Twenty-two when his story begins in 1915.', .52, .18, 900),
    'Theresa': ('Seven years old in 1959.', .69, .61, 201),
    'Muin': ('Thirteen years old in 2026.', .91, .23, 501),
}


def check(browser, width, height, output):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, service_workers='block',
                            reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    find = page.locator
    cover = find('.hp-pic [role="button"][aria-haspopup="dialog"]')
    art = cover.locator('svg.art')
    start = find('.hp-play:not(.place-go)')
    dialog = find('dialog.folio')
    level = find('.folio-level')
    motion = find('#motionBtn')

    def capture(name, element=None):
        if output:
            (element or page).screenshot(path=output / f'{name}-after-{width}.jpg', quality=93)

    def press(button):
        button.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def point(x, y):
        r = art.bounding_box()
        return r['x'] + r['width']*x, r['y'] + r['height']*y

    def enlarged():
        assert dialog.is_visible() and level.inner_text() == '100%'
        assert find('.folio-text p').inner_text() == description
        assert find('.folio-canvas').evaluate('e => e.scrollWidth <= e.clientWidth + 1')
        assert find('.folio-close:focus').count()

    def closed():
        dialog.wait_for(state='detached')
        assert cover.evaluate('e => document.activeElement === e')

    page.goto(SITE + 'words-we-carry/', timeout=90000)
    page.evaluate('document.fonts.ready')
    assert not errors, errors
    assert not find('.place-go').count()
    assert 'Start the story' in start.inner_text()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
    assert start.evaluate('e => e.getBoundingClientRect().bottom <= innerHeight')
    assert art.get_attribute('role') == 'img'
    description = art.get_attribute('aria-label')
    assert 'different times' in description and all(name in description for name in PEOPLE)
    assert motion.is_disabled() and motion.get_attribute('aria-pressed') == 'false'
    capture('book')

    tip = find('#looktip')
    for name, (note, x, y, _) in PEOPLE.items():
        target = point(x, y)
        if phone:
            page.touchscreen.tap(*target)
        else:
            page.mouse.move(*target)
        assert tip.is_visible() and not dialog.is_visible(), (width, name)
        assert tip.locator('strong').inner_text() == name
        assert tip.locator('span').inner_text() == note
        box = tip.bounding_box()
        assert 0 <= box['x'] <= width - box['width']
        assert 0 <= box['y'] <= height - box['height']
        if phone:
            page.touchscreen.tap(*target)
        else:
            page.mouse.move(5, 85)
        assert not tip.is_visible() and not dialog.is_visible()

    sky = point(.40, .10)
    if phone:
        page.touchscreen.tap(*sky)
    else:
        page.mouse.click(*sky)
    enlarged()
    capture('fit')
    assert find('.folio-tip').count() == len(PEOPLE)
    board = find('.folio-canvas')
    for name, (note, x, y, _) in PEOPLE.items():
        item = dialog.get_by_role('button', name=name, exact=True)
        press(item)
        assert item.get_attribute('aria-pressed') == 'true'
        assert find('.folio-text p').inner_text() == f'{name} — {note}'
        assert level.inner_text() == ('250%' if phone else '150%')
        # A correct caption is little help if the face lands outside the frame.
        visible = board.bounding_box()
        scene = board.locator('svg.art').bounding_box()
        for axis, size, fraction in [('x', 'width', x), ('y', 'height', y)]:
            pos = scene[axis] + fraction * scene[size] - visible[axis]
            assert 0 < pos < visible[size], (width, name, axis)
        capture('detail-' + name)
    press(find('.folio-fit'))
    assert level.inner_text() == '100%'
    press(find('.folio-zoom-in'))
    assert level.inner_text() == '150%'
    press(find('.folio-close'))
    closed()

    for key in ('Enter', 'Space'):
        page.keyboard.press(key)
        enlarged()
        board.press('=')
        assert level.inner_text() == '150%'
        board.press('-')
        assert level.inner_text() == '100%'
        page.keyboard.press('Escape')
        closed()
    page.mouse.move(1, 1)

    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    assert motion.get_attribute('aria-pressed') == 'true'
    if phone:
        press(find('#menuBtn'))
    assert find('#speak').is_visible()
    assert find('#soundBtn').get_attribute('aria-pressed') == 'false'
    press(find('#bigger'))
    press(find('#smaller'))
    press(motion)
    assert motion.get_attribute('aria-pressed') == 'false'
    assert find('html.still').count()
    if phone:
        press(find('#menuBtn'))
    press(motion)
    assert motion.get_attribute('aria-pressed') == 'true'
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    print(width, 'details, zoom, focus and motion passed', flush=True)

    for name, (_, _, _, number) in PEOPLE.items():
        press(start)
        if name == 'Chickadee':
            capture('cards', find('.cast-line'))
        press(find(f'.cast-card:has-text("{name}")'))
        assert page.evaluate('Number(current)') == number, (width, name)
        assert find('#sheet .cast-zoom .cast-print').get_attribute('data-character') == name.lower()
        assert find('#sheet .plate svg.art').first.is_visible()
        capture(name)
        if name == 'Muin':
            press(find('#sheet button.choice').first)
            assert page.evaluate('Number(current)') == 530
        press(find('#home'))
        assert cover.is_visible() and start.is_visible()
        assert not errors, errors
        print(width, name, number, flush=True)

    assert 'Muin' in find('.place-go').inner_text()
    press(find('.place-go'))
    assert page.evaluate('Number(current)') == 530
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, nargs='?')
    args = parser.parse_args()
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in ((390, 844), (1366, 768)):
            check(chromium, *size, args.output)
        chromium.close()
