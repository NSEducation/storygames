"""Play both routes in The Day the Soldiers Came in offline Chromium.

Run python3 -B review-tests/shore_notice.py from the repository root.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


SCENES = {
    'anne': (100, [24, 26, 5, 12, 4], 36,
             {'White cap', 'Wool and linen', 'Stockings and moccasins', 'Anne',
              'The captain’s list', 'Spyglass'}),
    'pierre': (203, [], 205,
               {'Felt hat', 'Home-made clothes', 'Stockings and moccasins',
                'Wool and linen', 'Tuque (TOOK)', 'Saint-Charles church',
                'The notice', 'Pierre', 'Étienne'}),
}


def check(browser, width, height, hero):
    n, route, next_page, labels = SCENES[hero]
    phone = width == 390
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce',
                            service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda e: errors.append(e.text[:140]) if e.type == 'error' else None)
    find, run = page.locator, page.evaluate
    art = find(f'#sheet svg[data-letter="{n}"]')
    url = SITE + 'day-the-soldiers-came/'

    def press(button):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("b=>b.scrollIntoView({block:'center',behavior:'instant'})")
        button.tap() if phone else button.press('Enter')

    def choose(step):
        if run('STORY[current].next') == step:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            choices = run('STORY[current].c.map(row=>row[1])')
            press(find('#sheet button.choice').nth(choices.index(step)))
        assert run('Number(current)') == step

    def undo(step):
        press('#undo')
        assert run('Number(current)') == step

    def check_motion(element, moves):
        element.scroll_into_view_if_needed()
        a = frame(element)
        page.wait_for_timeout(760)
        delta = changes(a, frame(element))
        assert (delta > 5 if moves else delta == 0), (n, width, moves, delta)

    page.goto(url + '#character=' + hero, timeout=120000)
    press('.class-start')
    for step in route:
        choose(step)
    parent = run('Number(current)')
    choose(n)
    assert art.is_visible() and run('document.documentElement.scrollWidth <= innerWidth+1')
    page.mouse.move(1, 1)
    assert find('#motionBtn').is_disabled()
    check_motion(art, False)
    # The old bird discovery must remain reachable with no movement.
    if n == 203:
        goose = art.locator('[data-animal="goose"]')
        press(goose)
        assert run("PROG.birds.includes('goose:203')")
        assert goose.get_attribute('aria-label') == run("BIRDS.goose[1]")
        find('#toast').wait_for(state='hidden')

    art.evaluate("s=>s.scrollIntoView({block:'center', behavior:'instant'})")
    points = art.evaluate("""s=>[...s.querySelectorAll('[data-tip]')].map(t=>{
        const r=t.getBoundingClientRect();
        for(const i of [5,4,6,3,7,2,8])for(const j of [5,4,6,3,7,2,8]){
            const x=Math.round(r.x+i*r.width/10),y=Math.round(r.y+j*r.height/10);
            if(document.elementFromPoint(x,y)===t)return [t.dataset.tip,x,y];
        }
        throw Error(t.dataset.tip);
    })""")
    assert {t.split('|')[0] for t, x, y in points} == labels
    for text, x, y in points:
        name, note = text.split('|')
        page.touchscreen.tap(x, y) if phone else page.mouse.move(x, y)
        assert find('#looktip').is_visible(), name
        assert find('#looktip strong').inner_text() == name
        assert find('#looktip span').inner_text() == note
        page.touchscreen.tap(x, y) if phone else page.mouse.move(1, 1)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    check_motion(art, True)
    press('.folio-open')
    assert find('.folio-text p').inner_text() == art.get_attribute('aria-label')
    check_motion(find('.folio-canvas'), False)
    for text, x, y in points:
        press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
        assert find('.folio-text p').inner_text() == text.replace('|', ' — ')
        assert find('.folio-level').inner_text() == ('250%' if phone else '150%')
        assert find('.folio-canvas').evaluate("""b=>{
            const r=b.querySelector('.folio-hit').getBoundingClientRect();
            return b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        }"""), (n, text)
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    for enabled in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == enabled
        check_motion(art, enabled)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    check_motion(art, False)
    assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') is True
    state = '[current, trail, RUNPATH, [...PACK]]'
    saved = run(state)
    page.goto(url + '?continue=' + hero, timeout=120000)
    assert run(state) == saved and art.is_visible()
    if n == 203:
        assert run("PROG.birds.includes('goose:203')")
    choose(next_page)
    undo(n)
    undo(parent)
    # Both other choices rejoin the route without showing this painting.
    for side in ((35, 36) if n == 100 else (202, 204)):
        choose(side)
        assert art.count() == 0
        if side != next_page:
            choose(next_page)
            undo(side)
        undo(parent)
    assert not errors, errors
    print('Passed', width, hero, n, len(points), 'notes, motion, save and alternate choices')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for person in SCENES:
            for size in ((390, 844), (1366, 768)):
                check(chromium, *size, person)
        chromium.close()
