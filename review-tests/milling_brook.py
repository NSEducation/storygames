"""Choose the backland, study the brook and find the hidden fox in Angus 209.

Run python3 review-tests/milling_brook.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_brook(art):
    names = art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'autumn-leaf', 'sea-crest'}, names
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

    # Nothing may move outside the channel and the trees above it.
    for d in diffs:
        for box in [(0, 0, 1304, 809), (1305, 0, 1501, 476), (1742, 225, 1942, 319)]:
            assert not d.crop(rect(*box)).getbbox(), (box, 'movement on a still subject')
    seam = diffs[-1]
    print(w, 'loop', seam.getbbox(), seam.getextrema(), flush=True)
    assert max(high for _, high in seam.getextrema()) <= 1
    for what, box in [('leaves', (1500, 0, 1780, 290)), ('falls', (1540, 440, 1675, 514)),
                      ('current', (1400, 563, 1630, 806))]:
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
    art = find('#sheet svg.art[data-clachan="209"]')
    back = art.locator('[data-animal="fox"]')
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

    def fox(card):
        text = card.inner_text()
        assert all(t in text for t in ('Red fox', 'madadh-ruadh')), text
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='fox').length") == 1
        assert back.get_attribute('aria-label') == 'Red fox'
        assert run("PROG.chicks.includes('eagle')")

    page.goto(SITE + 'milling-table/#character=angus', timeout=120000)
    press('.class-start')
    at(201)
    press('#sheet [data-animal=eagle]')
    assert 'iolaire' in find('#animalpop').inner_text()
    press('#animalpop button')
    press(find('#sheet button.choice').nth(2))
    at(204)
    press('#sheet button.primary:has-text("Keep reading")')
    at(205)
    press(find('#sheet button.choice').nth(int(touch)))
    at(206)
    press('#sheet button.primary:has-text("Keep reading")')
    at(207)
    assert find('#sheet .shore-seal').count() == 1
    press(find('#sheet button.choice').first)
    at(208)
    press('#undo')
    at(207)
    press(find('#sheet button.choice').nth(1))
    at(209)
    assert 'fox' in art.get_attribute('aria-label')
    press('#sheet .pop-fact .popchip')
    assert 'Mi’kmaq' in find('#sheet .pop-fact .poppanel').first.inner_text()
    press('#sheet .pop-fact .popchip')
    assert not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
    assert back.get_attribute('role') == 'button' and back.get_attribute('tabindex') == '0'
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    assert {s.split('|')[0] for s in notes} == {
        'Log house', 'Roof', 'Wool coat', 'Brogues', 'Bonnet', 'Linen cap', 'Snood', 'Pole',
        'Effie', 'Angus', 'Mother', 'Father', 'Stump', 'A stone', 'Brook'}
    spots = {'Log house': [(803, 190), (965, 144)], 'Roof': [(684, 69)],
             'Wool coat': [(841, 386)], 'Brogues': [(706, 715), (921, 686)],
             'Bonnet': [(936, 252), (1420, 144)], 'Linen cap': [(396, 79)],
             'Snood': [(671, 216), (726, 245)], 'Pole': [(1161, 470), (1133, 351)],
             'Mother': [(474, 224), (363, 701), (405, 773)], 'Effie': [(652, 237), (596, 271)],
             'Father': [(1399, 178), (1347, 366)], 'Angus': [(976, 319), (881, 605)],
             'A stone': [(454, 611)], 'Stump': [(1043, 636)], 'Brook': [(1586, 687), (1640, 391), (1713, 341)]}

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
        press(back)
        fox(find('#animalpop'))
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
        if note.startswith('A stone|'):
            # The question asks about the grip. Both hands must be in view.
            board = modal.locator('.folio-canvas').bounding_box()
            image = modal.locator('svg.art').bounding_box()
            for x, y in ((290, 600), (355, 751), (550, 622), (502, 699)):
                px = image['x'] + image['width']*x/1942
                py = image['y'] + image['height']*y/809
                assert board['x'] <= px <= board['x']+board['width']
                assert board['y'] <= py <= board['y']+board['height']
    press('.folio-fit')
    assert buttons.last.inner_text() == ('Red fox' if touch else 'An animal is hiding here')
    press(modal.locator('[data-animal=fox]') if touch else buttons.last)
    fox(modal.locator('.folio-text'))
    assert buttons.last.inner_text() == 'Red fox'
    press('.folio-fit')
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    if not touch:
        for key in ('Space', 'Enter'):
            press(back, key)
            fox(find('#animalpop'))
            press('#animalpop button')
    at(209)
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
    check_brook(art)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    press('#sheet button.primary:has-text("Keep reading")')
    at(210)
    press('#undo')
    at(209)
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(209)
    assert run("PROG.chicks.filter(k=>k==='fox').length===1")
    press('.folio-open')
    assert buttons.last.inner_text() == 'Red fox'
    press('.folio-close')
    assert not errors, errors
    print(width, '209', len(regions), 'regions, fox, both winters, Undo and reload passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
