"""Follow the Home Front family from Tom’s news to the telegram route.

Run python3 -B review-tests/truro.py from the repository root.
"""
import shutil
from playwright.sync_api import sync_playwright
from milling_choices import changes, frame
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

    def motion(element, moves):
        element.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
        page.evaluate("document.fonts.ready.then(()=>true)")
        page.wait_for_timeout(400)
        first = frame(element)
        page.wait_for_timeout(760)
        delta = changes(first, frame(element))
        assert (delta > 5 if moves else delta == 0), (width, moves, delta)

    def toggle():
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')

    def check_notes(element, expected):
        element.evaluate("s=>s.scrollIntoView({block:'center', behavior:'instant'})")
        page.mouse.move(1, 1)
        points = element.evaluate("""s=>[...s.querySelectorAll('[data-tip]')].map(t=>{
            const r=t.getBoundingClientRect();
            for(const i of [5,4,6,3,7,2,8])for(const j of [5,4,6,3,7,2,8]){
                const x=Math.round(r.x+i*r.width/10),y=Math.round(r.y+j*r.height/10);
                if(t.contains(document.elementFromPoint(x,y)))return [t.dataset.tip,x,y];
            }
            throw Error(t.dataset.tip);
        })""")
        assert {t.split('|')[0] for t, x, y in points} == expected, points
        for text, x, y in points:
            name, _, note = text.partition('|')
            page.touchscreen.tap(x, y) if phone else page.mouse.move(x, y)
            assert find('#looktip').is_visible(), name
            assert find('#looktip strong').inner_text() == name
            if note:
                assert find('#looktip span').inner_text() == note
            page.touchscreen.tap(x, y) if phone else page.mouse.move(1, 1)
        return [text for text, _, _ in points]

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
        press('.folio-open')
        assert find('.folio-text p').inner_text() == art.get_attribute('aria-label')
        assert find('.folio-level').inner_text() == '100%'
        motion(find('.folio-canvas'), False)
        for text in dict.fromkeys(notes):
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert find('.folio-text p').inner_text() == text.replace('|', ' — '), text
            assert find('.folio-level').inner_text() == ('250%' if phone else '150%')
            assert find('.folio-canvas').evaluate("""b=>{
                const r=b.querySelector('.folio-hit').getBoundingClientRect();
                return b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
            }"""), text
        press('.folio-fit')
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")
        page.mouse.move(1, 1)
        toggle()
        motion(art, True)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        motion(art, False)
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') is True
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        toggle()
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
