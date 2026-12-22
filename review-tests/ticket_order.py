"""Play both routes in What the Box Remembers in offline Chromium.

Run python3 -B review-tests/ticket_order.py from the repository root.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


SCENES = {
    'sam': (35, [2, 4, 7, 12, 20, 26, 27, 29, 31, 34], 38,
            {'Timber to build with', 'Pit house (PIT house)', 'Coat', 'Breeches',
             'Hat', 'Gown', 'Cap', 'Ticket for Sierra Leone'}),
    'isaac': (227, [205], 233, {'Flat cap', 'Wool cloth', 'Order to report'}),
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
    art = find(f'#sheet svg[data-paper="{n}"]')
    url = SITE + 'what-the-box-remembers/'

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
        element.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
        page.evaluate("document.fonts.ready.then(()=>true)")
        page.wait_for_timeout(350)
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
    art.evaluate("s=>s.scrollIntoView({block:'center', behavior:'instant'})")
    page.wait_for_function("document.fonts.status === 'loaded'")
    page.wait_for_timeout(250)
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
    if n == 227:
        state = '[current, trail, RUNPATH, [...PACK]]'
        before = run(state)
        press('.office-print')
        assert '1915' in find('.folio-text p').inner_text()
        check_motion(find('.folio-canvas'), False)
        assert find('.folio-picks button').count() == 8
        for label in ('Recruiting poster', 'Attestation paper (ah-tess-TAY-shun)',
                      'Uniform', 'Puttees and boots', 'Flat cap', 'Wool cloth',
                      'Felt hat', 'Work boots'):
            press(find('.folio-picks').get_by_text(label, exact=True))
            assert find('.folio-text p').inner_text().startswith(label + ' — ')
        page.keyboard.press('Escape')
        page.wait_for_function("document.activeElement.matches('.office-print')")
        assert run(state) == before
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
    choose(next_page)
    undo(n)
    if n == 35:
        choose(39)
        undo(n)
    undo(parent)
    for side in ((36, 37) if n == 35 else (207, 231)):
        choose(side)
        assert art.count() == 0
        undo(parent)
    if n == 35:
        undo(31)
        undo(29)
        for branch in (32, 33):
            choose(branch)
            choose(34)
            choose(n)
            assert art.is_visible()
            undo(34)
            undo(branch)
            undo(29)
    else:
        undo(201)
        for step in (202, 205, 227, 233, 304):
            choose(step)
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
