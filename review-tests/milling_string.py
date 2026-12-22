"""Follow both ship choices from the beach and find the whale.

Run python3 review-tests/milling_string.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_sea(art):
    names = art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'whale-breath', 'whale-mist', 'sea-crest'}, names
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

    # On the wider page Chromium can round a translucent crest by one
    # colour level. Require a full loop and exact still regions below.
    seam = diffs[-1]
    changed = sum(w*h - channel.histogram()[0] for channel in seam.split())
    print(w, '8-second loop', seam.getbbox(), changed, seam.getextrema(), flush=True)
    assert changed <= 3 and max(high for _, high in seam.getextrema()) <= 1
    for d in diffs:
        for box in [(585, 0, 1942, 809), (0, 480, 1942, 809),
                    (380, 310, 1942, 809), (180, 390, 1942, 809)]:
            assert not d.crop(rect(*box)).getbbox(), (box, 'movement on a still subject')
    for what, box in [('blow', (171, 67, 241, 187)), ('crests', (6, 212, 360, 283))]:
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
    art = find('#sheet svg.art[data-clachan="206"]')
    back = art.locator('[data-animal="whale"]')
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

    def whale(card):
        text = card.inner_text()
        assert all(t in text for t in ('Whale', 'muc-mhara')), text
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='whale').length") == 1
        assert back.get_attribute('aria-label') == 'Whale'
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
    selected = None
    for i in (0, 1):
        press(find('#sheet button.choice').nth(i))
        at(206)
        src = art.locator('image').first.get_attribute('href')
        if not i:
            selected = src
            press('#undo')
            at(205)
        else:
            assert src == selected
    assert 'knots' in art.get_attribute('aria-label')
    assert not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
    assert back.get_attribute('role') == 'button' and back.get_attribute('tabindex') == '0'
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    assert {s.split('|')[0] for s in notes} == {
        'On deck', 'Brogues', 'Bonnet', 'Snood', 'Gown and apron', 'Linen cap',
        'Effie', 'Angus', 'Grandfather', 'Mother', 'Knotted string', 'Coiled rope', 'Cask', 'Sea chest'}
    spots = {'On deck': [(837, 745), (342, 435)], 'Snood': [(1187, 186), (1125, 356)],
             'Knotted string': [(1155, 645), (1272, 702), (1395, 667), (1470, 535)],
             'Effie': [(1286, 261)], 'Grandfather': [(865, 91)], 'Mother': [(1516, 86), (1594, 311)],
             'Linen cap': [(1465, 48), (1457, 85)], 'Bonnet': [(1740, 80), (781, 28)]}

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
        whale(find('#animalpop'))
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
    assert buttons.last.inner_text() == ('Whale' if touch else 'An animal is hiding here')
    press(modal.locator('.atlantic-whale') if touch else buttons.last)
    whale(modal.locator('.folio-text'))
    assert buttons.last.inner_text() == 'Whale'
    press('.folio-fit')
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    if not touch:
        for key in ('Space', 'Enter'):
            press(back, key)
            whale(find('#animalpop'))
            press('#animalpop button')
    at(206)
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
    check_sea(art)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    press('#sheet button.primary:has-text("Keep reading")')
    at(207)
    assert find('#sheet .shore-seal').count() == 1
    press('#undo')
    at(206)
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(206)
    assert run("PROG.chicks.filter(k=>k==='whale').length===1")
    press('.folio-open')
    assert buttons.last.inner_text() == 'Whale'
    press('.folio-close')
    assert not errors, errors
    print(width, '206', len(regions), 'regions, whale, both ships, Undo and reload passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
