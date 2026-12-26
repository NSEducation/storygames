"""Visit the basket maker at 214, inspect his work and try both answers.

Run python3 review-tests/milling_basket_maker.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_lake(art):
    names = art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'harbour-gleam'}, names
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

    # Pixels outside three bands of lake water must be identical throughout.
    # This includes hands, ribbons, both people, the log and the wikuom.
    windows = {'far water': (0, 205, 379, 285),
               'middle water': (0, 285, 348, 339),
               'near ripples': (0, 339, 332, 437)}
    # Use shared edges at 285 and 339. Rounding separate edges can
    # leave a single row of open water out at some fitted phone sizes.
    for d in diffs:
        # Protect the sleeve edge and stones inside the near rectangle.
        for edge in [(338, 351, 1942, 809), (206, 405, 1942, 809)]:
            assert not d.crop(rect(*edge)).getbbox(), (w, edge, 'moving shore')
        still = d.copy()
        for region in windows.values():
            still.paste('black', rect(*region))
        assert not still.getbbox(), (w, still.getbbox(), 'unexpected movement')
    # At zero displacement the browser can return a residual fraction
    # of a pixel in the matrix. Compare numeric values before rasterization.
    for end in (phases[-2], phases[-1]):
        assert len(end) == len(phases[0])
        error = max(abs(x-y) for a, b in zip(phases[0], end) for x, y in zip(a, b))
        print(w, 'largest change in phase, opacity or transform', error, flush=True)
        assert error < 1e-6, (w, error, [(a, b) for a, b in zip(phases[0], end) if a != b])
    for seam in (diffs[-2], diffs[-1]):
        assert not seam.getbbox(), (w, seam.getbbox(), seam.getextrema())
    for what, box in windows.items():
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
    art = find('#sheet svg.art[data-clachan="sA2"]')
    price = find('#sheet svg.art[data-clachan="214"]')
    otter = price.locator('[data-animal="otter"]')
    glint = price.locator('[data-glint=g3]')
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
    if width == 390:
        choose(1, 209)
        read(210)
    else:
        choose(0, 208)
        choose(int(touch), 210)
    inventory = run('[...PACK]')
    if not touch or width == 390:
        choose(0, 211)
        read(213)
        undo(211)
        undo(210)
    choose(1, 212)
    assert 'You do not know the words' in find('#sheet .story').inner_text()
    press('#sheet [data-animal=eagle]')
    assert 'Kitpu' in find('#animalpop').inner_text()
    press('#animalpop button')
    choose(0, 213)
    undo(212)
    choose(1, 214)
    assert 'basket' in price.get_attribute('aria-label')
    assert 'a fair price for a week of work' in find('#sheet .story').inner_text()
    assert run('[...PACK]') == inventory
    assert otter.get_attribute('aria-label') == 'An animal is hiding here'
    assert glint.get_attribute('role') == 'button' and glint.get_attribute('tabindex') == '0'
    assert glint.get_attribute('aria-label') == 'Something glints here'
    assert not find('#sheet button.secret').count()

    visit = '#sheet button.secret:has-text("The basket maker’s work")'
    back = '#sheet button:has-text("Return to the story")'
    # The visit does not require the basket or automatically give it.
    have_basket = width != 390
    if have_basket:
        press(search)
        at(214)
    assert run('[...PACK]') == inventory + (['basket'] if have_basket else [])
    press(otter.locator('.otter-target') if touch else otter)
    assert 'dòbhran' in find('#animalpop').inner_text()
    press('#animalpop button')
    assert not find(visit).count()
    press(glint)
    at(214)
    assert run("PROG.glints.includes('g3') && PROG.secrets.includes('sA2')")
    assert not glint.count() and not run("PROG.visited.includes('sA2')")
    press(visit)
    at(214)
    assert run("PROG.visited.includes('sA2')")
    assert 'The boy’s father invites you to watch him work.' in find('#sheet .story').inner_text()
    assert 'still make, sell and teach' in find('#sheet .fact').inner_text()
    assert 'cut black ash into strips with a saw.' in find('.ffq').inner_text()
    assert art.get_attribute('role') == 'img'
    assert 'girl' in art.get_attribute('aria-label')
    assert not art.locator('[data-tip-off],[data-animal],[data-glint],.story-lid,.anim-breathe').count()
    assert not find('#undo').is_visible()
    playback(art, False)
    print(width, '214, otter, sparkle, basket and invitation passed', flush=True)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    spots = {'Black ash log': [(12, 631), (155, 631), (333, 701), (290, 723)],
             'His hands': [(545, 591),
                           (662, 636),
                           (724, 610),
                           (757, 628),
                           (645, 696),
                           (1179, 436),
                           (1163, 505),
                           (1113, 513),
                           (1082, 541),
                           (1078, 577),
                           (1106, 594),
                           (756, 677),
                           (754, 691),
                           (771, 662),
                           (783, 654)],
             'Loose splints': [(1334, 653), (1451, 652), (1392, 677), (1524, 622)],
             'Splitting the strip': [(637, 791),
                                     (700, 704),
                                     (703, 672),
                                     (748, 654),
                                     (821, 596),
                                     (910, 551),
                                     (946, 439),
                                     (956, 388),
                                     (979, 249),
                                     (969, 147),
                                     (1010, 541),
                                     (1151, 577),
                                     (1232, 650),
                                     (1306, 791)],
             'The basket maker': [(704, 100),
                                  (647, 80),
                                  (799, 128),
                                  (734, 234),
                                  (544, 355),
                                  (778, 403),
                                  (1083, 329)],
             'The girl': [(1521, 257),
                          (1516, 305),
                          (1646, 336),
                          (1726, 158),
                          (1732, 473),
                          (1828, 680)],
             'The lake': [(30, 229), (230, 293), (70, 372), (163, 418)],
             'Wikuom (WIG-oo-um)': [(1199, 44), (1196, 178), (1126, 195), (1295, 190)]}
    assert {s.split('|')[0] for s in notes} == set(spots)
    assert run('MTX.wikuomGl') in notes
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

    print(width, 'page labels passed', flush=True)

    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    lens = modal.locator('svg.art')
    playback(lens, False)
    for label, point in painted_positions(lens):
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.click(*point)
        assert modal.locator('.folio-text [aria-live]').inner_text().startswith(label+' — '), (point, label)
        press('.folio-fit')
    buttons = modal.locator('.folio-tip')
    assert buttons.count() == len(notes)
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert modal.locator('.folio-text [aria-live]').inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    print(width, 'Look closer labels and zoom passed', flush=True)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    press('.folio-open')
    board = modal.locator('.folio-canvas')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)
    check_lake(lens)
    press('.folio-close')
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        playback(art, on)
    check_lake(art)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')

    # Pick Fiction at 390 and Fact elsewhere. Score and result must survive
    # a reload, even if the player had no basket when choosing the answer.
    right = width == 390
    press(find('.ffbtns button').nth(int(right)))
    at(214)
    assert ('Yes!' if right else 'Not quite.') in find('.ffres').inner_text()
    assert 'FICTION' in find('.ffres').inner_text()
    assert 'along its yearly rings' in find('.ffres').inner_text()
    assert run('PROG.ff.sA2') == right
    press(back)
    at(214)
    assert run('[...PACK]') == inventory + (['basket'] if have_basket else [])
    assert otter.get_attribute('aria-label') == 'Otter'
    assert not glint.count() and search.is_disabled() == have_basket
    read(213)
    undo(214)
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(214)
    assert run('[...PACK]') == inventory + (['basket'] if have_basket else [])
    assert not glint.count() and search.is_disabled() == have_basket
    assert otter.get_attribute('aria-label') == 'Otter'
    assert find(visit).count() == 1
    press(visit)
    at(214)
    assert run('PROG.ff.sA2') == right
    assert 'already answered' in find('.ffbox .hint').inner_text()
    assert not find('.ffbtns').count()
    assert ('Yes!' if right else 'Not quite.') in find('.ffres').inner_text()
    assert art.evaluate('s=>[...new Set([...s.querySelectorAll("[data-tip]")].map(n=>n.dataset.tip))]') == notes
    press(back)
    at(214)
    if not have_basket:
        press(search)
        at(214)
    assert run('[...PACK]') == inventory + ['basket']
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
    print(width, 'sA2', len(regions), 'targets, quiz, return, basket, Undo, save and later route passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
