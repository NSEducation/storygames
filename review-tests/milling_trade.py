"""Trade at the shore, examine the catch and discover the herring in Angus 211.

Run python3 review-tests/milling_trade.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_shore(art):
    names = art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'harbour-gleam', 'sea-crest'}, names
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
            const m = new DOMMatrixReadOnly(css.transform)
            return [a.effect.getComputedTiming().progress, Number(css.opacity), m.a, m.b, m.c, m.d, m.e, m.f]
        })""", t))
        samples.append(frame(art))
    diffs = [ImageChops.difference(samples[0], f) for f in samples[1:]]
    w, h = samples[0].size

    def rect(x, y, r, b):
        return round(x*w/1942), round(y*h/809), round(r*w/1942), round(b*h/809)

    # Only the wash on the shore and the two groups of glints can change.
    # In particular, protect all three people, both fish, the boat and the rope.
    for d in diffs:
        for box in [(0, 0, 1942, 95), (316, 0, 543, 809), (0, 290, 540, 809),
                    (541, 228, 939, 329), (674, 250, 740, 341), (737, 236, 821, 371),
                    (811, 240, 898, 387), (896, 270, 943, 425), (923, 0, 1180, 809),
                    (1150, 164, 1250, 809), (1180, 264, 1942, 809), (1500, 0, 1942, 809),
                    (1450, 206, 1942, 809),
                    (0, 513, 1942, 809)]:
            assert not d.crop(rect(*box)).getbbox(), (w, box, 'movement on a still subject')
    # At zero displacement the browser can return a residual fraction
    # of a pixel in the matrix. Compare numeric values before rasterization.
    for end in (phases[8], phases[-1]):
        assert len(end) == len(phases[0])
        error = max(abs(x-y) for a, b in zip(phases[0], end) for x, y in zip(a, b))
        print(w, 'largest change in phase, opacity or transform', error, flush=True)
        assert error < 1e-6, (w, error, [(a, b) for a, b in zip(phases[0], end) if a != b])
    # Chromium can round the tiny translucent ripples differently at phone size.
    for seam in (diffs[7], diffs[-1]):
        changed = sum(seam.convert('L').histogram()[8:])
        print(w, 'loop', changed, 'changed pixels', flush=True)
        # Identical effect styles above can still rasterize a fraction of a
        # phone pixel apart. Bound the total error as well as the brightest
        # change. The protected regions above have zero tolerance throughout.
        error = sum(level * count for level, count in enumerate(seam.convert('L').histogram()))
        assert error < w*h*.02 and max(high for _, high in seam.getextrema()) < 48, (w, error, seam.getextrema())
    for what, box in [('near wash', (558, 333, 891, 483)), ('far wash', (70, 149, 300, 276)),
                      ('glints by Angus', (551, 108, 899, 222)), ('glints offshore', (1210, 110, 1500, 238))]:
        changes = max(sum(d.crop(rect(*box)).convert('L').histogram()[8:]) for d in diffs[:5])
        print(w, what, changes, 'changed pixels', flush=True)
        assert changes > 4, (w, what, 'weak movement')


def check(browser, width, height):
    touch = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=touch,
                            has_touch=touch, service_workers='block', reduced_motion='reduce')
    errors = []

    def offline(route):
        req = route.request
        if req.method != 'GET' or not req.url.startswith(SITE):
            errors.append((req.method, req.url[:90]))
            return route.abort()
        return local(route)

    page.route('**/*', offline)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="211"]')
    herring = art.locator('[data-animal="herring"]')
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

    def fish(card):
        text = card.inner_text()
        assert all(t in text for t in ('Herring', 'sgadan', 'SKAT-an', 'shoals')), text
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='herring').length") == 1
        assert herring.get_attribute('aria-label') == 'Herring'
        assert run("PROG.chicks.includes('fox')")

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
        choose(0, 211)
        assert 'cod' in art.get_attribute('aria-label')
        press('#undo')
        at(210)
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
    pack = run('[...PACK]')
    choose(1, 212)
    for i, target in enumerate((213, 214)):
        choose(i, target)
        if target == 214:
            press('#sheet button.primary:has-text("Keep reading")')
            at(213)
            press('#undo')
            at(214)
        press('#undo')
        at(212)
    press('#undo')
    at(210)
    assert run('[...PACK]') == pack
    choose(0, 211)
    assert 'Landry' in art.get_attribute('aria-label')
    press('#sheet .pop-fact .popchip')
    assert 'Chéticamp' in find('#sheet .pop-fact .poppanel').first.inner_text()
    press('#sheet .pop-fact .popchip')
    assert not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
    assert herring.get_attribute('role') == 'button' and herring.get_attribute('tabindex') == '0'
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    boat = 'Chaloupe (shah-LOOP)'
    spots = {
        'Unama’ki': [(173, 50)], 'Waves': [(152, 196), (715, 411), (871, 457)],
        'Seaweed': [(219, 426), (580, 535)], 'Brogues': [(388, 728), (519, 695)],
        'Angus': [(469, 149), (451, 275), (612, 268)], 'Bonnet': [(402, 100)], 'Butter': [(646, 246)],
        'Landry': [(957, 152), (974, 195), (758, 354), (868, 372)], 'Straw hat': [(1026, 79)],
        'Atlantic cod': [(711, 298), (796, 283), (853, 308), (887, 312), (946, 338)],
        boat: [(1157, 666), (1377, 548), (1888, 392), (1422, 690), (1408, 760)],
        'The second fisher': [(1700, 182), (1642, 536), (1704, 542), (1780, 479), (1741, 544), (1808, 504), (1695, 565)],
        'Rope': [(1580, 607), (1646, 650), (1752, 633), (1772, 552), (1723, 476)],
        'Oar': [(1806, 695), (1894, 526)]}
    assert {s.split('|')[0] for s in notes} == set(spots)
    assert any('bròg (BRAWG)' in note and 'untanned hide' in note for note in notes)
    assert boat + '|A small open boat with oars or a sail.' in notes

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

    # The painted herring lies between the rope and oar. Check both ends.
    def check_target(svg):
        for x, y in [(1488, 699), (1603, 711), (1717, 716), (1720, 742)]:
            assert svg.evaluate('''(e,[x,y])=>{
                const r=e.getBoundingClientRect()
                return document.elementFromPoint(r.x+r.width*x/1942,r.y+r.height*y/809)
                    ?.closest('[data-animal]')?.dataset.animal==='herring'
            }''', [x, y]), (width, x, y)

    check_target(art)
    if touch:
        press(herring)
        fish(find('#animalpop'))
        press('#animalpop button')
    press('.folio-open')
    check_target(modal.locator('svg.art'))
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
    assert buttons.last.inner_text() == ('Herring' if touch else 'An animal is hiding here')
    press(modal.locator('[data-animal=herring]') if touch else buttons.last)
    fish(modal.locator('.folio-text'))
    assert buttons.last.inner_text() == 'Herring'
    press('.folio-fit')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() != '100%'
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    if not touch:
        for key in ('Space', 'Enter'):
            press(herring, key)
            fish(find('#animalpop'))
            press('#animalpop button')
    at(211)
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
    inventory = run('[...PACK]')
    press('#sheet button.primary:has-text("Keep reading")')
    at(213)
    press('#undo')
    at(211)
    assert run('[...PACK]') == inventory
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(211)
    assert run('[...PACK]') == inventory
    assert herring.get_attribute('aria-label') == 'Herring'
    press('.folio-open')
    assert buttons.last.inner_text() == 'Herring'
    press(buttons.last)
    fish(modal.locator('.folio-text'))
    press('.folio-close')
    assert not errors, errors
    print(width, '211', len(regions), 'regions, herring, both winters, both summer choices, Undo and reload passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
