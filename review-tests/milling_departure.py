"""Check all approaches to the shore, Grandfather's question and both ships.

Run python3 review-tests/milling_departure.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_shore(art):
    names = art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'hector-glide', 'kinloch-swash', 'harbour-gleam', 'gull-beat'}, names
    assert not art.evaluate('e=>e.getAnimations().length')
    samples = []
    for t in (0, 250, 480, 900, 1440, 1940, 2600, 3800, 5600, 7190, 8000):
        art.evaluate("""(svg,t) => svg.getAnimations({subtree:true}).forEach(a=>{
            a.pause()
            a.currentTime=t
        })""", t)
        samples.append(frame(art))
    diffs = [ImageChops.difference(samples[0], f) for f in samples[1:]]
    w, h = samples[0].size

    def rect(x, y, r, b):
        return round(x*w/1942), round(y*h/809), round(r*w/1942), round(b*h/809)

    assert not diffs[-1].getbbox(), 'visible seam'
    for d in diffs:
        for box in [(0, 0, 508, 809), (516, 288, 722, 450), (532, 318, 564, 682),
                    (963, 0, 1942, 809), (931, 470, 1942, 809), (0, 580, 1942, 809)]:
            assert not d.crop(rect(*box)).getbbox(), (box, 'movement on a still subject')
    for what, box in [('gull', (529, 1, 714, 130)), ('foam', (578, 507, 904, 569)),
                      ('water', (808, 318, 928, 460))]:
        changes = max(sum(d.crop(rect(*box)).convert('L').histogram()[8:]) for d in diffs[:5])
        print(w, what, changes, 'changed pixels', flush=True)
        assert changes > 4, (w, what, 'weak movement')


def check(browser, width, height):
    touch = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=touch,
                            has_touch=touch, service_workers='block', reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="205"]')
    bird = art.locator('[data-animal="gull"]')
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

    def playback(el, on):
        el.evaluate("e=>e.scrollIntoView({behavior:'instant',block:'center'})")
        start = frame(el)
        for t in (350, 440, 600):
            page.wait_for_timeout(t)
            if ImageChops.difference(start, frame(el)).getbbox():
                assert on, 'unexpected movement'
                return
        assert not on, 'expected movement'

    def gull(card):
        text = card.inner_text()
        assert all(t in text for t in ('Herring gull', 'faoileag')), text
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='gull').length") == 1
        assert bird.get_attribute('aria-label') == 'Herring gull'
        assert run("PROG.chicks.includes('eagle')")

    page.goto(SITE + 'milling-table/#character=angus', timeout=120000)
    press('.class-start')
    at(201)
    press('#sheet [data-animal=eagle]')
    assert 'iolaire' in find('#animalpop').inner_text()
    press('#animalpop button')
    # Any approach must carry its own memory. An earlier visit must not override it.
    for i, memory in ((2, 'bench'), (1, 'rock'), (0, 'net')):
        press(find('#sheet button.choice').nth(i))
        at(202+i)
        if not i:
            press('.carry-search')
            assert run("PACK.has('knife')")
        press('#sheet button.primary:has-text("Keep reading")')
        at(205)
        assert run("walkMemory(205).object") == memory
        if i:
            press('#undo')
            at(202+i)
            press('#undo')
            at(201)
            assert not run("walkMemory(205)")
    assert 'dog' in art.get_attribute('aria-label')
    assert not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
    assert bird.get_attribute('role') == 'button' and bird.get_attribute('tabindex') == '0'
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    assert {s.split('|')[0] for s in notes} == {
        'Emigrant ship', 'Rowboat', 'Brogues', 'Bonnet', 'Snood', 'Gown and apron',
        'Linen cap', 'Coat and trousers', 'Effie', 'Angus', 'The dog', 'Grandfather', 'Mother', 'Bundles'}
    spots = {'Emigrant ship': [(702, 225), (870, 203)], 'Rowboat': [(692, 416)],
             'Snood': [(1651, 164), (1785, 273)], 'The dog': [(1410, 348)],
             'Effie': [(1566, 219), (1507, 560)], 'Grandfather': [(467, 115), (506, 225)],
             'Mother': [(329, 208), (415, 413)],
             'Linen cap': [(321, 141), (315, 155)], 'Bonnet': [(1258, 55)]}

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

    if touch:
        press(bird)
        gull(find('#animalpop'))
        press('#animalpop button')
    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    if touch:
        for label, point in painted_positions(modal.locator('svg.art')):
            page.touchscreen.tap(*point)
            assert modal.locator('.folio-text [aria-live]').inner_text().startswith(label+' — '), (point, label)
            press('.folio-fit')
    buttons = modal.locator('.folio-tip')
    assert buttons.count() == len(notes)+1
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert modal.locator('.folio-text [aria-live]').inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')
    assert buttons.last.inner_text() == ('Herring gull' if touch else 'An animal is hiding here')
    press(modal.locator('.winter-animal') if touch else buttons.last)
    gull(modal.locator('.folio-text'))
    assert buttons.last.inner_text() == 'Herring gull'
    press('.folio-fit')
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    if not touch:
        for key in ('Space', 'Enter'):
            press(bird, key)
            gull(find('#animalpop'))
            press('#animalpop button')
    at(205)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    press('.folio-open')
    board = modal.locator('.folio-canvas')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)
    press('.folio-close')
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        playback(art, on)
    check_shore(art)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    press('.pop-riddle .popchip')
    press('.pop-riddle .gamebtn')
    answer = find('.pop-riddle input')
    answer.fill('Angus')
    answer.press('Enter')
    assert 'Hint' in find('.pop-riddle .hint').inner_text()
    answer.fill('Lachlan')
    answer.press('Enter')
    at(205)
    assert run("PROG.secrets.includes('sA1')")
    press('button.secret:has-text("The empty township")')
    assert run("PROG.visited.includes('sA1')")
    press('button:has-text("Return to the story")')
    at(205)
    for ship in (0, 1):
        press(find('#sheet button.choice').nth(ship))
        at(206)
        press('#undo')
        at(205)
    assert run("PACK.has('knife')")
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(205)
    assert run("PROG.chicks.filter(k=>k==='gull').length===1")
    assert run("walkMemory(205).object === 'net'")
    press('.folio-open')
    assert buttons.last.inner_text() == 'Herring gull'
    press('.folio-close')
    # Exercise the dormant preview renderer directly. The story does not mount crossBox.
    run("go('4',false)")
    at(4)
    run("glimpse('205','4','leaving','Angus')")
    assert art.is_visible()
    assert len(art.evaluate(POINTS)) == len(regions)-sum(map(len, spots.values()))
    press('#sheet button.primary:has-text("Back to Kirsty")')
    at(4)
    assert not errors, errors
    print(width, '205', len(regions), 'regions, all memories, gull, secret, both ships, reload and preview passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
