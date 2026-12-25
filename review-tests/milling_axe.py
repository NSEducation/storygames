"""Follow both winters to the axe in Angus 210 and test both summer choices.

Run python3 review-tests/milling_axe.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_spring(art):
    names = art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'camp-smoke', 'sea-crest'}, names
    assert not art.evaluate('e=>e.getAnimations().length')
    art.evaluate("""async svg=>{
        const effects=svg.getAnimations({subtree:true})
        effects.forEach(a=>a.pause())
        await Promise.all(effects.map(a=>a.ready))
    }""")
    # Compare the actual start of the recording with both loop boundaries.
    samples, phases = [], []
    for t in (0, 250, 480, 900, 1440, 1940, 2600, 3800, 4000, 5600, 7190, 8000):
        phases.append(art.evaluate("""(svg,t) => svg.getAnimations({subtree:true}).map(a=>{
            a.currentTime=t
            const css = getComputedStyle(a.effect.target)
            return [a.effect.getComputedTiming().progress.toFixed(5), css.transform, css.opacity]
        })""", t))
        samples.append(frame(art))
    diffs = [ImageChops.difference(samples[0], f) for f in samples[1:]]
    w, h = samples[0].size

    def rect(x, y, r, b):
        return round(x*w/1942), round(y*h/809), round(r*w/1942), round(b*h/809)

    # Protect both faces, the sleeves, hands, blade and every stretch of handle.
    for d in diffs:
        for box in [(0, 0, 1710, 390), (0, 390, 578, 809), (0, 495, 675, 809),
                    (0, 540, 1942, 809), (802, 390, 1942, 809), (732, 520, 1942, 809),
                    (1710, 163, 1942, 390)]:
            assert not d.crop(rect(*box)).getbbox(), (w, box, 'movement on a still subject')
    assert phases[0] == phases[8] == phases[-1]
    # Chromium can round the tiny translucent ripples differently at phone size.
    for seam in (diffs[7], diffs[-1]):
        changed = sum(seam.convert('L').histogram()[8:])
        print(w, 'loop', changed, 'changed pixels', flush=True)
        # Identical effect styles above can still rasterize a fraction of a
        # phone pixel apart. Bound the total error as well as the brightest
        # change. The protected regions above have zero tolerance throughout.
        error = sum(level * count for level, count in enumerate(seam.convert('L').histogram()))
        assert error < w*h*.02 and max(high for _, high in seam.getextrema()) < 48, (w, error, seam.getextrema())
    for what, box in [('smoke', (1710, 0, 1920, 160)), ('brook', (675, 395, 800, 530)),
                      ('past the tree', (580, 420, 643, 500))]:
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
    art = find('#sheet svg.art[data-clachan="210"]')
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

    def choose(i, target):
        press(find('#sheet button.choice').nth(i))
        at(target)

    page.goto(SITE + 'milling-table/#character=angus', timeout=120000)
    press('.class-start')
    at(201)
    choose(2, 204)
    press('#sheet button.primary:has-text("Keep reading")')
    at(205)
    choose(int(touch), 206)
    press('#sheet button.primary:has-text("Keep reading")')
    at(207)
    assert find('#sheet .shore-seal').count() == 1
    choose(0, 208)
    for i in (0, 1):
        choose(i, 210)
        assert 'axe' in art.get_attribute('aria-label')
        press('#undo')
        at(208)
    press('#undo')
    at(207)
    choose(1, 209)
    press('#sheet [data-animal=fox]')
    assert 'madadh-ruadh' in find('#animalpop').inner_text()
    press('#animalpop button')
    press('#sheet button.primary:has-text("Keep reading")')
    at(210)
    assert 'stump' in art.get_attribute('aria-label')
    press('#sheet .pop-fact .popchip')
    assert 'Gaels' in find('#sheet .pop-fact .poppanel').first.inner_text()
    press('#sheet .pop-fact .popchip')
    assert not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    assert {s.split('|')[0] for s in notes} == {
        'Stumps', 'Log house', 'Brook', 'Snow', 'Wool coat', 'Father',
        'Angus', 'Bonnet', 'Brogues', 'Axe', 'Wood chips'}
    assert any('bròg (brawg)' in note.lower() for note in notes)
    spots = {
        'Stumps': [(1000, 750), (690, 774), (1746, 459), (1868, 637), (1903, 381), (1592, 506)],
        'Log house': [(1686, 328), (1576, 242), (1804, 165)],
        'Brook': [(747, 482), (607, 464)],
        'Snow': [(1773, 376), (1896, 340)],
        'Wool coat': [(104, 292), (542, 439), (905, 386), (1002, 626), (1383, 279)],
        'Father': [(554, 146), (540, 224), (417, 526), (472, 698)],
        'Angus': [(1080, 159), (1085, 242), (1121, 509), (1154, 537), (1495, 422), (1483, 461)],
        'Bonnet': [(1116, 51), (334, 32)],
        'Brogues': [(1391, 733), (1489, 787)],
        'Axe': [(788, 539), (748, 591), (785, 727), (961, 557), (1297, 493), (1628, 421)],
        'Wood chips': [(1608, 741), (1559, 753)]}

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

    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    if touch:
        for label, point in painted_positions(modal.locator('svg.art')):
            page.touchscreen.tap(*point)
            assert modal.locator('.folio-text [aria-live]').inner_text().startswith(label+' — '), (point, label)
            press('.folio-fit')
    buttons = modal.locator('.folio-tip')
    assert buttons.count() == len(notes)
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert modal.locator('.folio-text [aria-live]').inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() != '100%'
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    at(210)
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
    check_spring(art)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    inventory = run('[...PACK]')
    for i, target in enumerate((211, 212)):
        choose(i, target)
        press('#undo')
        at(210)
        assert run('[...PACK]') == inventory
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(210)
    assert run("PROG.chicks.filter(k=>k==='fox').length===1")
    assert run('[...PACK]') == inventory
    press('.folio-open')
    assert buttons.count() == len(notes)
    press('.folio-close')
    assert not errors, errors
    print(width, '210', len(regions), 'regions, both winters, both summer choices, Undo and reload passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
