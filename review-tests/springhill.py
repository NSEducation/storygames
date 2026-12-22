"""Play The Somme from Springhill through each route to the recruiting line.

Run python3 -B review-tests/springhill.py from the repository root.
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
    chapter = find('.chapter-view svg[data-spring="201"]')
    details = {'Pithead', 'Wool cloth', 'Work boots', 'Felt hat', 'Flat cap',
               'Blouse and skirt', 'Button boots', 'Wide hat', 'House sparrow'}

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
        art = find(f'#sheet svg[data-spring="{n}"]')
        assert art.is_visible() and run('document.documentElement.scrollWidth <= innerWidth+1')
        assert art.evaluate('s=>s.clientWidth') >= (339 if phone else 820)
        motion(art, False)
        notes = check_notes(art, details | extra)
        assert any('rails ran down a slope' in t for t in notes)
        press('.folio-open')
        assert find('.folio-text p').inner_text() == art.get_attribute('aria-label')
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

    page.goto(url + '#character=somme', timeout=120000)
    assert chapter.is_visible()
    assert find('#motionBtn').is_disabled()
    motion(chapter, False)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    motion(chapter, True)
    toggle()
    press('.class-start')
    assert run('Number(current)') == 201
    street = check_picture(201, {'Schoolchildren', 'Wagon'})
    crow = street.locator('[data-animal="crow"]')
    assert crow.get_attribute('aria-label') == 'An animal is hiding here'
    press(crow)
    assert run("PROG.chicks.includes('crow')")
    assert crow.get_attribute('aria-label') == run('ANIMALS.crow[0]')
    assert find('#animalpop').is_visible()
    page.keyboard.press('Escape')
    find('#toast').wait_for(state='hidden')
    press('.carry-search')
    assert run("PACK.has('pitcord')")
    find('#toast').wait_for(state='hidden')
    choose(203)
    pit = check_picture(203, {'Mr. Jenkins', 'Mr. MacPherson', 'Mrs. Doucette'})
    state = '[current, trail, RUNPATH, [...PACK]]'
    saved = run(state)
    page.goto(url + '?continue=somme', timeout=120000)
    assert run(state) == saved and pit.is_visible()
    assert run("PROG.chicks.includes('crow') && PACK.has('pitcord')")
    motion(pit, False)
    for step in (203, 202, 204):
        if step != 203:
            choose(step)
            assert not find('#sheet [data-spring]').count()
        choose(205)
        undo(step)
        undo(201)
        assert street.is_visible() and crow.get_attribute('aria-label') == run('ANIMALS.crow[0]')
    assert not errors, errors
    print(width, 'Springhill routes, crow, cord and saved settings passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in ((390, 844), (1366, 768)):
            check(chromium, *size)
        chromium.close()
