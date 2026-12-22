"""Play What the Box Remembers from the cover to Ruth’s first catch.

Run python3 -B review-tests/first_catch.py from the repository root.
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
    url = SITE + 'what-the-box-remembers/'
    title = find('.hp-pic svg[data-catch="cover"]')
    art = find('#sheet svg[data-catch="519"]')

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
                if(document.elementFromPoint(x,y)===t)return [t.dataset.tip,x,y];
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

    page.goto(url, timeout=120000)
    assert title.is_visible() and find('.hp-play').is_visible()
    assert run('document.documentElement.scrollWidth <= innerWidth+1')
    page.evaluate("document.fonts.ready.then(()=>true)")
    check_notes(title, {'Hannah', 'Isaac', 'Ruth', 'Pine box', 'Seaview'})
    assert find('#motionBtn').is_disabled()
    motion(title, False)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    motion(title, True)
    toggle()
    motion(title, False)
    glint = title.locator('[data-glint="g1"]')
    assert glint.get_attribute('aria-label') == 'Something glints here'
    press(glint)
    assert run("PROG.glints.includes('g1') && PACK.has('stone')")
    assert find('button:has-text("Play as")').count() >= 3
    print(width, 'Title, stone, controls and labels passed', flush=True)
    press('button:has-text("Play as Ruth")')
    assert run('Number(current)') == 501
    choose(519)
    assert art.is_visible() and run('document.documentElement.scrollWidth <= innerWidth+1')
    assert run("PROG.glints.includes('g1')")
    motion(art, False)
    toggle()
    motion(art, True)
    bird = art.locator('[data-animal="heron"]')
    assert bird.get_attribute('aria-label') == 'A bird is flying here'
    press(bird)
    assert run("PROG.birds.includes('heron:519')")
    assert bird.get_attribute('aria-label') == run('BIRDS.heron[1]')
    find('#toast').wait_for(state='hidden')
    notes = check_notes(art, {'Fishing', 'Ruth’s hand line', 'Grandpa’s hand line'})
    press('.folio-open')
    assert find('.folio-text p').inner_text() == art.get_attribute('aria-label')
    motion(find('.folio-canvas'), False)
    for text in notes:
        press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
        assert find('.folio-text p').inner_text() == text.replace('|', ' — ')
        assert find('.folio-level').inner_text() == ('250%' if phone else '150%')
        assert find('.folio-canvas').evaluate("""b=>{
            const r=b.querySelector('.folio-hit').getBoundingClientRect();
            return b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        }"""), text
    press('.folio-fit')
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    motion(art, False)
    assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') is True
    state = '[current, trail, RUNPATH, [...PACK]]'
    saved = run(state)
    page.goto(url + '?continue=ruth', timeout=120000)
    assert run(state) == saved and art.is_visible()
    assert run("PROG.birds.includes('heron:519') && PROG.glints.includes('g1')")
    choose(502)
    choose(505)
    undo(502)
    undo(519)
    choose(504)
    choose(505)
    undo(504)
    undo(519)
    undo(501)
    for step in (502, 503):
        choose(step)
        assert not art.count()
        undo(501)
    choose(519)
    choose(504)
    choose(610)
    assert not find("#undo").is_visible()  # Endings finish this path.
    for person, first in (('Sam', 1), ('Isaac', 201), ('Ruth', 501)):
        page.goto(url, timeout=120000)
        press('.hp-play:not(.place-go)')
        press(f'button:has-text("Play as {person}")')
        assert run('Number(current)') == first
        assert find('#sheet svg.art').first.is_visible()
    assert not errors, errors
    print(width, 'Ruth, heron, zoom, motion, save and alternate paths passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in ((390, 844), (1366, 768)):
            check(chromium, *size)
        chromium.close()
