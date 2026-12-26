"""Hear the price and discover the otter and basket maker’s work in Angus 214.

Run python3 review-tests/milling_fair_price.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_lake(art):
    names = art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'harbour-gleam', 'otter-ring', 'otter-swim', 'twinkle'}, names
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

    # Only the swimming otter, rings, the little glint and lake highlights
    # change. Protect all three people, the fingers, clothing and basket.
    windows = {
        'otter': (0, 277, 313, 341), 'sparkle': (102, 675, 210, 782),
        'lake': (0, 236, 354, 284), 'near ripples': (0, 338, 228, 395)}
    for d in diffs:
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
    # Chromium can round the tiny translucent ripples differently at phone size.
    for seam in (diffs[-2], diffs[-1]):
        changed = sum(seam.convert('L').histogram()[8:])
        print(w, 'loop', changed, 'changed pixels', flush=True)
        # Identical effect styles above can still rasterize a fraction of a
        # phone pixel apart. Bound the total error as well as the brightest
        # change. The protected regions above have zero tolerance throughout.
        error = sum(level * count for level, count in enumerate(seam.convert('L').histogram()))
        assert error < w*h*.02 and max(high for _, high in seam.getextrema()) < 48, (w, error, seam.getextrema())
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
    art = find('#sheet svg.art[data-clachan="214"]')
    otter = art.locator('[data-animal="otter"]')
    glint = art.locator('[data-glint=g3]')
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

    def discovery(card):
        text = card.inner_text()
        assert all(t in text for t in ('Otter', 'dòbhran', 'DAW-run', 'rocky shores')), text
        assert card.locator('a').get_attribute('href') == 'https://www.cainntmomhathar.com/'
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='otter').length") == 1
        assert otter.get_attribute('aria-label') == 'Otter'
        assert run("PROG.chicks.includes('eagle')")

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
    if not touch:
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
    assert 'basket' in art.get_attribute('aria-label')
    assert 'a fair price for a week of work' in find('#sheet .story').inner_text()
    assert run('[...PACK]') == inventory
    assert otter.get_attribute('aria-label') == 'An animal is hiding here'
    assert glint.get_attribute('role') == 'button' and glint.get_attribute('tabindex') == '0'
    assert glint.get_attribute('aria-label') == 'Something glints here'
    assert not find('#sheet button.secret').count()
    assert not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
    assert otter.get_attribute('role') == 'button' and otter.get_attribute('tabindex') == '0'
    playback(art, False)
    print(width, '214, inventory and alternate paths passed', flush=True)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(s for s, _ in regions))
    home = 'Wikuom (WIG-oo-um)'
    spots = {
        home: [(1584, 89), (1578, 216), (1662, 177)],
        'Birchbark canoe': [(15, 467), (166, 474), (270, 362), (136, 561)],
        'Bonnet': [(571, 71), (655, 49)], 'Brogues': [(625, 733), (694, 776)],
        'Ash-splint baskets': [(879, 443), (804, 546), (970, 585), (894, 624), (845, 709)],
        'The boy': [(1195, 186), (1334, 102), (1306, 436), (1193, 661), (1436, 526)],
        'The raised hand': [(888, 180), (918, 161), (953, 178), (903, 264),
                            (916, 299), (962, 385)],
        'Angus': [(640, 189), (433, 383), (647, 438), (528, 650), (556, 675)],
        'Grandfather’s knife': [(581, 666), (595, 672)],
        'The woman': [(1770, 138), (1707, 272), (1725, 353), (1737, 359), (1833, 366), (1855, 343)],
        'Ash splints': [(1701, 451), (1748, 369), (1792, 350), (1654, 503), (1644, 554)]}
    assert {s.split('|')[0] for s in notes} == set(spots)
    for key in ['wikuomGl', 'canoe715', 'brogue', 'bonnet', 'basket2']:
        assert run('k=>MTX[k]', key) in notes
    assert sum(note.startswith(home+'|') for note, _ in regions) == 1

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
    # The glint is for the page only, as at the church and the shore.
    # Otter and canoe remain reachable in both views.
    def check_target(svg, selector, coords):
        for x, y in coords:
            assert svg.evaluate("""(e,[selector,x,y])=>{
                const r=e.getBoundingClientRect()
                return !!document.elementFromPoint(r.x+r.width*x/1942,r.y+r.height*y/809)?.closest(selector)
            }""", [selector, x, y]), (width, selector, x, y)

    animal_points = [(85, 302), (156, 292), (211, 300)]
    check_target(art, '[data-animal=otter]', animal_points)
    check_target(art, '[data-glint=g3]', [(156, 728), (129, 726), (176, 731)])
    if touch:
        press(otter.locator('.otter-target'))
        discovery(find('#animalpop'))
        press('#animalpop button')
    press('.folio-open')
    assert not modal.locator('[data-glint=g3]').is_visible()
    check_target(modal.locator('svg.art'), '[data-animal=otter]', animal_points)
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
    assert buttons.last.inner_text() == ('Otter' if touch else 'An animal is hiding here')
    press(modal.locator('.otter-target') if touch else buttons.last)
    discovery(modal.locator('.folio-text'))
    assert buttons.last.inner_text() == 'Otter'
    assert modal.locator('.folio-canvas').evaluate("""el => {
        const animal = el.querySelector('.otter-target').getBoundingClientRect();
        const bar = el.closest('dialog').querySelector('.folio-tools').getBoundingClientRect();
        const area = el.getBoundingClientRect();
        return animal.top >= Math.max(bar.bottom, area.top) && animal.bottom <= area.bottom
            && animal.left >= area.left && animal.right <= area.right;
    }""")
    press('.folio-fit')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() != '100%'
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    if not touch:
        for key in ('Space', 'Enter'):
            press(otter, key)
            discovery(find('#animalpop'))
            press('#animalpop button')
    at(214)
    print(width, 'lens, otter and saved discovery passed', flush=True)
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
    check_lake(art)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    undo(212)
    choose(1, 214)
    assert run('[...PACK]') == inventory
    assert otter.get_attribute('aria-label') == 'Otter'
    press(glint)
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
    assert otter.get_attribute('aria-label') == 'Otter'
    read(213)
    undo(214)
    assert glint.count() == 0 and search.is_disabled()
    page.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(214)
    assert run('[...PACK]') == inventory + ['basket']
    assert otter.get_attribute('aria-label') == 'Otter'
    assert not glint.count() and search.is_disabled()
    assert find('#sheet button.secret').count() == 1
    assert run("PROG.visited.includes('sA2')")
    press('.folio-open')
    assert buttons.last.inner_text() == 'Otter'
    press(buttons.last)
    discovery(modal.locator('.folio-text'))
    press('.folio-close')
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
    print(width, '214', len(regions), 'regions, otter, g3, visit, basket, Undo, save and later route passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
