"""Play Angus's landing by touch and keyboard, including the two winter choices.

Run python3 review-tests/milling_angus.py from the repository root.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


# Painted coordinates, including every original label from Look closer.
POINTS = [
    ('Emigrant ship', 1746, 252), ('Rowboat', 1414, 341),
    ('Wool coat', 87, 525), ('Wool coat', 589, 651),
    ('Brogues', 1170, 764), ('Bonnet', 644, 212), ('Linen cap', 410, 112),
    ('Lachlan', 240, 175), ('Marion', 414, 227), ('Angus', 696, 349),
    ('A cousin', 932, 248), ('A cousin', 939, 463),
    ('The family’s bundle', 341, 496), ('Fish', 1327, 717),
    ('Unama’ki', 1402, 221), ('seal', 1769, 454),
]


def sample(art):
    """Check the first two seconds separately from the complete eight-second loop."""
    art.evaluate("""async el => {
        const animations = el.getAnimations({subtree:true});
        animations.forEach(a => a.pause());
        await Promise.all(animations.map(a => a.ready));
    }""")
    frames = []
    for ms in [0, 320, 670, 1060, 1430, 1920, *range(2200, 8000, 400), 8000, 16000]:
        art.evaluate('(el,t) => el.getAnimations({subtree:true}).forEach(a => a.currentTime=t)', ms)
        frames.append(frame(art))
    assert not changes(frames[-2], frames[-1]), 'loop did not close'
    w, h = frames[0].size
    for moving, name, x, y, right, bottom in [
        (True, 'gull', 1612, 8, 1942, 95),
        (True, 'seal', 1710, 425, 1858, 469),
        (True, 'water', 1440, 498, 1900, 703),
        (False, 'family, cousin, older man and stick', 0, 105, 1221, 809),
        (False, 'basket', 1241, 646, 1399, 789),
        (False, 'crew', 1344, 276, 1479, 327),
        (False, 'rowboat', 1323, 326, 1497, 364),
        (False, 'ship', 1682, 108, 1821, 266),
    ]:
        box = int(x*w/1942), int(y*h/809), int(right*w/1942), int(bottom*h/809)
        first = frames[0].crop(box)
        delta = max(changes(first, f.crop(box)) for f in (frames[1:6] if moving else frames[1:]))
        assert (delta >= 5 if moving else delta == 0), (w, name, delta)
        print(w, name, delta, 'pixels changed', flush=True)


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce',
                            service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    find = page.locator
    run = page.evaluate
    art = find('#sheet svg.art')
    board = find('.folio-canvas')
    label = find('.folio-text > [aria-live]')

    def press(button):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("b => b.scrollIntoView({block:'center', behavior:'instant'})")
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def at(n):
        assert run('Number(current)') == n, (width, n, run('current'), errors)
        assert run("Number(placeLive('angus').at)") == n
        if n == 207:
            assert art.get_attribute('data-clachan') == '207'
            assert art.get_attribute('role') == 'img' and art.get_attribute('aria-label')
            assert run('document.documentElement.scrollWidth <= innerWidth + 1')

    def choose(n, ship=0):
        if run('STORY[current].next') == n:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            choices = run('STORY[current].c')
            index = [i for i, c in enumerate(choices) if c[1] == n][ship]
            press(find('#sheet button.choice').nth(index))
            assert run('RUNPATH.at(-1).label') == choices[index][0]
        at(n)

    def discover(card):
        for word in ('Grey seal', 'ròn', 'RAWN'):
            assert word in card.inner_text(), card.inner_text()
        assert card.locator('a[href="https://www.cainntmomhathar.com/"]').count()
        assert run("JSON.parse(localStorage['milling-table-game']).chicks.filter(k=>k==='seal').length") == 1

    def details():
        art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        notes = set(art.locator('[data-tip]').evaluate_all('all=>all.map(n=>n.dataset.tip)'))
        for key in ('rumShip', 'boat207', 'coatCB', 'brogue', 'bonnet', 'kertch'):
            assert run('k=>MTX[k]', key) in notes, key
        assert {n.split('|')[0] for n in notes} | {'seal'} == {name for name, x, y in POINTS}
        for name, x, y in POINTS:
            px, py, hit = art.evaluate("""(el,[x,y])=>{
                const m=el.querySelector('image').getScreenCTM();
                const p=new DOMPoint(x,y).matrixTransform(m);
                const hit=document.elementFromPoint(p.x,p.y)?.closest('[data-tip],[data-animal]');
                return [p.x,p.y,hit?.dataset.animal || hit?.dataset.tip.split('|')[0]];
            }""", [x, y])
            assert name == hit, (width, name, x, y, hit)
            if name == 'seal':
                animal = art.locator('[data-animal="seal"]')
                assert animal.get_attribute('role') == 'button' and animal.get_attribute('tabindex') == '0'
                if phone:
                    page.touchscreen.tap(px, py)
                else:
                    press(animal)
                discover(find('#animalpop'))
                press('#animalpop button')
                find('#toast').wait_for(state='hidden')
                continue
            if phone:
                page.touchscreen.tap(px, py)
            else:
                page.mouse.move(px, py)
            tip = find('#looktip')
            assert tip.is_visible() and tip.locator('strong').inner_text() == name, (width, name, tip.inner_text())
            assert name + '|' + tip.locator('span').inner_text() in notes
            if phone:
                page.touchscreen.tap(px, py)
            else:
                page.mouse.move(4, 80)
            assert not tip.is_visible()
        print(width, len(POINTS), 'regions,', len(notes), 'notes and the seal', flush=True)
        press('.folio-open')
        assert label.inner_text() == art.get_attribute('aria-label')
        assert not find('.folio-motion').is_visible()
        assert find('.folio-level').inner_text() == '100%'
        assert find('.folio-tip').count() == len(notes) + 1
        assert find('.folio-tip').evaluate_all('all => all.every(b => b.offsetHeight >= 44)')
        for text in sorted(notes):
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert find('.folio-hit').count() > 0
            assert label.inner_text() == text.replace('|', ' — ', 1)
        press(find('.folio-picks').get_by_text('Grey seal', exact=True))
        discover(label)
        assert board.evaluate("""el => {
            const r = el.querySelector('[data-animal=seal] ellipse').getBoundingClientRect();
            const area = el.getBoundingClientRect();
            return r.top >= area.top && r.bottom <= area.bottom && r.left >= area.left && r.right <= area.right;
        }""")
        press('.folio-fit')
        assert find('.folio-level').inner_text() == '100%'
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '150%'
        press('.folio-zoom-out')
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")

    def motion(element, expected):
        element.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        first = frame(element)
        page.wait_for_timeout(650)
        delta = changes(first, frame(element))
        assert (delta > 0) == expected, (width, element, expected, delta)

    def playback():
        motion(art, False)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        motion(art, True)
        press('.folio-open')
        motion(board, True)
        press('.folio-motion')
        motion(board, False)
        press('.folio-motion')
        motion(board, True)
        press('.folio-close')
        for enabled in (False, True):
            if not find('#motionBtn').is_visible():
                press('#menuBtn')
            press('#motionBtn')
            assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == enabled
            motion(art, enabled)
            if not enabled:
                press('.folio-open')
                assert not find('.folio-motion').is_visible()
                motion(board, False)
                press('.folio-close')
        sample(art)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        motion(art, False)

    def portrait(selector):
        assert find(selector).evaluate('img=>img.src===castPlates.angus && img.naturalWidth>0')

    page.goto(SITE + 'milling-table/#character=angus', timeout=90000)
    press('.class-start')
    choose(202)
    choose(205)
    for ship in (0, 1):
        choose(206, ship)
        choose(207)
        find('#toast').wait_for(state='hidden')
        if ship == 0:
            details()
            playback()
            portrait('.cast-zoom .cast-print')
            press('.cast-zoom')
            portrait('.cast-view .cast-print')
            press('.cast-close')
            press('#myJourney')
            portrait('.jr-portrait')
            press('.jr-close')
            press('.pq-launch')
            press('.fq-return')
            at(207)
            saved = '[current, trail, RUNPATH, [...PACK], PROG.chicks, PROG.words, PROG.visited]'
            state = run(saved)
            page.goto(SITE + 'milling-table/?continue=angus', timeout=90000)
            assert run(saved) == state
            at(207)
        for route in (208, 209):
            choose(route)
            choose(210)
            press('#undo')
            at(route)
            press('#undo')
            at(207)
        press('#undo')
        at(206)
        press('#undo')
        at(205)
    assert not errors, errors
    print(width, 'both ships, both winter choices and undo passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768), (320, 680)]:
            check(chromium, *size)
        chromium.close()
