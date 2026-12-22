"""Follow the Home Front family from Tom’s news to the telegram route.

Run python3 -B review-tests/truro.py from the repository root.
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
    chapter = find('.chapter-view svg[data-truro="401"]')
    details = {'Blouse and skirt', 'Button boots', 'Schoolchildren'}

    press, choose, undo, motion, toggle, check_notes, zoom_and_motion = picture_controls(page, phone)

    def check_picture(n, extra):
        art = find(f'#sheet svg[data-truro="{n}"]')
        assert art.is_visible() and run('document.documentElement.scrollWidth <= innerWidth+1')
        assert art.evaluate('s=>s.clientWidth') >= (339 if phone else 820)
        motion(art, False)
        notes = check_notes(art, details | extra)
        if n == 401:
            assert any('So can the dishes' in t for t in notes)
        else:
            assert 'window' in art.get_attribute('aria-label')
            assert any('Telegrams brought' in t for t in notes)
        zoom_and_motion(art, notes)
        print(width, n, 'Notes, zoom, animation and both motion settings passed', flush=True)
        return art

    page.goto(url + '#character=home', timeout=120000)
    assert chapter.is_visible()
    assert find('#motionBtn').is_disabled()
    motion(chapter, False)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    motion(chapter, True)
    toggle()
    press('.class-start')
    assert run('Number(current)') == 401
    kitchen = check_picture(401, {'Railway yard', 'Kitchen stove', 'Oil lamp',
                                  'Wool cloth', 'Work boots', 'Cap', 'Counting',
                                  'Tea towel', 'Ellie', 'Hugh', 'Grandmother'})
    press('.carry-search')
    assert run("PACK.has('teatowel')")
    find('#toast').wait_for(state='hidden')
    towel = find('.carry-story [data-item="teatowel"]')
    assert towel.is_visible()
    press(towel)
    assert towel.get_attribute('aria-pressed') == 'true'
    press(towel)
    for first, second, third in [(402, 403, 404), (405, 406, 407), (408, 409, 410),
                                 (411, 412, 413), (415, 416, 417)]:
        if first == 415:
            choose(414)
        start = run('Number(current)')
        choose(first)
        choose(third)
        undo(first)
        undo(start)
        if start == 401:
            assert kitchen.is_visible()
        choose(second)
        choose(third)
    choose(419)
    street = check_picture(419, {'Picket fence', 'Telegraph boy’s bicycle', 'Wide hat',
                                 'House sparrow', 'Mayflower', 'Dandelion', 'Window', 'Gate number', 'Telegraph boy'})
    state = '[current, trail, RUNPATH, [...PACK]]'
    saved = run(state)
    page.goto(url + '?continue=home', timeout=120000)
    assert run(state) == saved and street.is_visible() and towel.is_visible()
    motion(street, False)
    choose(420)
    undo(419)
    undo(417)
    choose(418)
    assert not find('#sheet [data-truro]').count()
    choose(420)
    choose(421)
    choose(423)
    undo(421)
    undo(420)
    choose(422)
    choose(423)
    assert not errors, errors
    print(width, 'Truro choices, tea towel, progress and settings passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in ((390, 844), (1366, 768)):
            check(chromium, *size)
        chromium.close()
