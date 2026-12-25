"""Follow the brook, study the basket work and discover the eagle in Angus 212.

Run python3 review-tests/milling_brook_question.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_arrival import check_eagle_view
from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_brook(art):
    names = art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'harbour-gleam', 'sea-crest', 'kinloch-bank', 'kinloch-stroke'}, names
    assert not art.evaluate('e=>e.getAnimations().length')
    art.evaluate("""async svg=>{
        const effects=svg.getAnimations({subtree:true})
        effects.forEach(a=>a.pause())
        await Promise.all(effects.map(a=>a.ready))
    }""")
    # Compare the actual start of the recording with both loop boundaries.
    samples, phases = [], []
    for t in (0, 250, 480, 900, 1440, 1940, 2600, 3800, 4300, 5600, 7190, 8000, 16000):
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

    # All four people, their work, the canoe, homes, forest and camera
    # are still. Only the bird and water inside these bounds may change.
    for d in diffs:
        still = d.copy()
        for region in [(1590, 2, 1850, 141), (1001, 398, 1270, 504),
                       (1180, 520, 1332, 569), (1605, 386, 1942, 466),
                       (1677, 466, 1942, 494), (1750, 490, 1942, 505)]:
            still.paste('black', rect(*region))
        assert not still.getbbox(), (w, still.getbbox(), 'movement outside water and eagle')
    # At zero displacement the browser can return a residual fraction
    # of a pixel in the matrix. Compare numeric values before rasterization.
    for end in (phases[-2], phases[-1]):
        assert len(end) == len(phases[0])
        error = max(abs(x-y) for a, b in zip(phases[0], end) for x, y in zip(a, b))
        print(w, 'largest change in phase, opacity or transform', error, flush=True)
        assert error < 1e-6, (w, error, [(a, b) for a, b in zip(phases[0], end) if a != b])
    # Chromium can round the tiny translucent ripples differently at phone size.
    for seam in (diffs[-2], diffs[-1]):
        changed = sum(seam.convert('L').histogram()[8:])
        print(w, 'loop', changed, 'changed pixels', flush=True)
        # Identical effect styles above can still rasterize a fraction of a
        # phone pixel apart. Bound the total error as well as the brightest
        # change. The protected regions above have zero tolerance throughout.
        error = sum(level * count for level, count in enumerate(seam.convert('L').histogram()))
        assert error < w*h*.02 and max(high for _, high in seam.getextrema()) < 48, (w, error, seam.getextrema())
    for what, box in [('brook', (1000, 401, 1260, 508)), ('brook mouth', (1180, 522, 1332, 564)),
                      ('lake', (1600, 389, 1942, 501)), ('eagle', (1590, 0, 1850, 140))]:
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
    art = find('#sheet svg.art[data-clachan="212"]')
    eagle = art.locator('[data-animal="eagle"]')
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

    def bird(card):
        text = card.inner_text()
        assert all(t in text for t in ('Eagle', 'iolaire', 'YUL-er-uh', 'Kitpu', 'messenger')), text
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='eagle').length") == 1
        assert eagle.get_attribute('aria-label') == 'Eagle'
        assert run("PROG.chicks.includes('fox')")

    page.goto(SITE + 'milling-table/#character=angus', timeout=120000)
    press('.class-start')
    at(201)
    early = width == 320
    if early:
        press('#sheet [data-animal=eagle]')
        assert 'iolaire' in find('#animalpop').inner_text()
        press('#animalpop button')
    search = find('#sheet .carry-search')
    if touch:
        choose(0, 202)
        press(search)
        at(202)
        assert run('PACK.has("knife")')
    else:
        choose(2, 204)

    def read(target):
        press('#sheet button.primary:has-text("Keep reading")')
        at(target)

    def undo(target):
        press('#undo')
        at(target)

    read(205)
    choose(int(touch), 206)
    read(207)
    choose(0, 208)
    for i in (0, 1):
        choose(i, 210)
        choose(1, 212)
        assert 'brook' in art.get_attribute('aria-label')
        undo(210)
        undo(208)
    undo(207)
    choose(1, 209)
    press('#sheet [data-animal=fox]')
    assert 'madadh-ruadh' in find('#animalpop').inner_text()
    press('#animalpop button')
    read(210)
    inventory = run('[...PACK]')
    choose(0, 211)
    read(213)
    undo(211)
    undo(210)
    choose(1, 212)
    assert 'Mi’kmaw' in art.get_attribute('aria-label')
    assert 'You do not know the words' in find('#sheet .story').inner_text()
    press(search)
    at(212)
    assert search.is_disabled() and run('[...PACK]') == inventory
    assert run("PROG.chicks.includes('eagle')") == early
    press('#sheet .gamelink:has-text("Word memory")')
    press('#sheet .mcard')
    assert find('#sheet .mcard.up').count() == 1
    press('#sheet button.secondary:has-text("← Back")')
    at(212)
    assert eagle.get_attribute('aria-label') == ('Eagle' if early else 'An animal is hiding here')
    assert not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
    assert eagle.get_attribute('role') == 'button' and eagle.get_attribute('tabindex') == '0'
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    home = 'Wikuom (WIG-oo-um)'
    spots = {
        home: [(218, 83), (329, 215), (614, 170), (668, 207)],
        'Birchbark canoe': [(1549, 487), (1705, 554), (1865, 599)],
        'Bonnet': [(1486, 69)], 'Brogues': [(1407, 737), (1468, 705)],
        'Ash-splint baskets': [(231, 531), (247, 452), (253, 338), (313, 421), (219, 437), (169, 467)],
        'The boy': [(789, 248), (1046, 262), (1077, 232), (847, 544), (872, 559), (878, 562), (746, 371)],
        'His little sister': [(442, 334), (435, 551), (462, 557), (444, 580), (475, 548), (438, 468)],
        'The woman': [(138, 356), (220, 226), (162, 425), (202, 433), (284, 434)],
        'Angus': [(1425, 268), (1450, 129), (1357, 443), (1519, 436)],
        'Ash splints': [(922, 565), (1078, 679), (498, 497), (395, 634)],
        'The brook': [(1134, 344), (1083, 421), (1244, 505)],
        'Clearing': [(1168, 234), (1241, 241)]}
    assert {s.split('|')[0] for s in notes} == set(spots)
    for key in ['wikuomGl', 'canoe715', 'brogue', 'bonnet', 'basket2']:
        assert run('k=>MTX[k]', key) in notes
    assert sum(note.startswith(home+'|') for note, _ in regions) == 2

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

    # The target stays in place as the eagle banks. Test both wings.
    def check_target(svg):
        for x, y in [(1728, 78), (1674, 45), (1782, 51)]:
            assert svg.evaluate('''(e,[x,y])=>{
                const r=e.getBoundingClientRect()
                return document.elementFromPoint(r.x+r.width*x/1942,r.y+r.height*y/809)
                    ?.closest('[data-animal]')?.dataset.animal==='eagle'
            }''', [x, y]), (width, x, y)

    check_target(art)
    if touch:
        press(eagle)
        bird(find('#animalpop'))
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
    assert buttons.last.inner_text() == ('Eagle' if touch else 'An animal is hiding here')
    press(modal.locator('[data-animal=eagle]') if touch else buttons.last)
    bird(modal.locator('.folio-text'))
    assert buttons.last.inner_text() == 'Eagle'
    check_eagle_view(modal.locator('.folio-canvas'))
    press('.folio-fit')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() != '100%'
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    if not touch:
        for key in ('Space', 'Enter'):
            press(eagle, key)
            bird(find('#animalpop'))
            press('#animalpop button')
    at(212)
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
    choose(0, 213)
    undo(212)
    assert run('[...PACK]') == inventory
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(212)
    assert run('[...PACK]') == inventory
    assert eagle.get_attribute('aria-label') == 'Eagle'
    press('.folio-open')
    assert buttons.last.inner_text() == 'Eagle'
    press(buttons.last)
    bird(modal.locator('.folio-text'))
    press('.folio-close')
    choose(1, 214)
    assert run('[...PACK]') == inventory
    press('#sheet [data-animal=otter]')
    assert 'Otter' in find('#animalpop').inner_text()
    press('#animalpop button')
    press('#sheet [data-glint=g3]')
    at(214)
    assert run("PROG.glints.includes('g3') && PROG.secrets.includes('sA2')")
    press('#sheet button.secret:has-text("The basket maker’s work")')
    assert run("PROG.visited.includes('sA2')")
    assert 'father' in find('#sheet .story').inner_text()
    press('#sheet button:has-text("Return to the story")')
    at(214)
    assert not find('#sheet [data-glint=g3]').count()
    press(search)
    at(214)
    assert run('[...PACK]') == inventory + ['basket']
    read(213)
    undo(214)
    assert run("PACK.has('basket') && PROG.chicks.includes('eagle')")
    read(213)
    read(215)
    choose(0, 216)
    choose(0, 217)
    choose(1, 219)
    assert 'basket' in find('#sheet .story').inner_text()
    read(218)
    read(220)
    choose(1, 222)
    assert 'two rabbits' in find('#sheet .story').inner_text()
    read(223)
    choose(0, 224)
    press('#sheet [data-item=basket]')
    assert 'We’koqma’q' in find('#sheet .carry-description').inner_text()
    assert run("CARRY.uses[224].some(t=>t[0]==='basket' && t[4]==='214')")
    assert not errors, errors
    print(width, '212', len(regions), 'regions, eagle, choices, Undo, save, basket, visit and later route passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
