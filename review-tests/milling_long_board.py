"""Check The long board in offline Chromium with python3 review-tests/milling_long_board.py."""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Coordinates in the 1942 by 809 painting, including small details near hands.
SPOTS = {
    'Log house': [(837, 72), (733, 191), (601, 177), (805, 111)],
    'Wool coat': [(450, 185), (309, 195), (502, 338), (1153, 217), (1446, 381), (1555, 321)],
    'Brogues': [(222, 671), (198, 685), (384, 725), (389, 742)],
    'Bonnet': [(345, 54), (393, 31), (1385, 61), (1287, 116)],
    'Stumps': [(638, 352), (835, 368), (1849, 499), (639, 265), (650, 296), (764, 308),
               (964, 397), (82, 270), (144, 286)],
    'Pine board': [(238, 385), (923, 588), (1673, 744), (1902, 673)],
    'Folded cloth': [(91, 314), (144, 333), (44, 329)],
    'Lachlan': [(380, 98), (411, 84), (404, 135), (390, 368), (358, 377), (207, 351), (229, 353)],
    'Angus': [(1399, 203), (1442, 242), (1314, 178), (1086, 316), (1103, 412), (1125, 442),
              (1655, 460), (1631, 562), (1680, 603), (1704, 628)],
    'Plane': [(1057, 541), (1157, 484), (1226, 477), (1290, 510), (1491, 583), (1620, 633)],
    'Shavings': [(317, 417), (399, 426), (565, 461), (685, 495), (782, 509), (1151, 619), (1312, 680), (1372, 701),
                 (1329, 504), (1388, 492)]}
MOVEMENT = {'camp-smoke': (627, 0, 893, 78), 'autumn-leaf': (1625, 44, 1807, 325),
            'chickadee-look': (1781, 345, 1911, 436)}


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == set(MOVEMENT), names
    assert not svg.evaluate('e=>e.getAnimations().length')
    svg.evaluate("""async e=>{
        const effects=e.getAnimations({subtree:true})
        effects.forEach(a=>a.pause())
        await Promise.all(effects.map(a=>a.ready))
    }""")
    initial = None
    changes = {name: 0 for name in MOVEMENT}
    for t in (0, 300, 560, 1000, 1540, 1930, 2240, 3100, 4090, 5300, 6690, 7350, 8000, 16000):
        # Seek every effect together and let Chromium finish painting before sampling.
        state = svg.evaluate("""async (e,t)=>{
            const effects=e.getAnimations({subtree:true})
            effects.forEach(a=>a.currentTime=t)
            await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
            return effects.map(a=>{
                const s=getComputedStyle(a.effect.target)
                return [a.animationName,a.playState,a.effect.getComputedTiming().progress.toFixed(12),
                        s.opacity,s.transform]
            })
        }""", t)
        if t % 8000 == 0:
            svg.page.wait_for_timeout(160)
        current = frame(svg)
        if initial is None:
            initial, start = current, state
            continue
        w, h = current.size
        diff = ImageChops.difference(initial, current)
        if t in (8000, 16000):
            assert state == start, (w, t, 'loop phase', start, state)
            if diff.getbbox():
                area = diff.crop(diff.getbbox())
                count = sum(any(pixel) for pixel in area.getdata())
                raise AssertionError((w, t, 'loop seam', diff.getbbox(), count, area.getextrema()))
        # All pixels outside the setting details, including the people, their
        # clothes and hands, the plane, cloth and board, must stay still.
        for name, (x, y, right, bottom) in MOVEMENT.items():
            box = (round(w*x/1942), round(h*y/809), round(w*right/1942), round(h*bottom/809))
            if t < 2000:
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)
            diff.paste('black', box)
        assert not diff.getbbox(), (w, t, 'unexpected movement', diff.getbbox())
    print(w, 'first two seconds', changes, flush=True)
    assert min(changes.values()) >= 5


def check(browser, width, height):
    touch = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=touch,
                            has_touch=touch, service_workers='block', reduced_motion='reduce')
    errors = []

    def offline(route):
        request = route.request
        if request.method != 'GET' or not request.url.startswith(SITE):
            errors.append((request.method, request.url[:90]))
            return route.abort()
        return local(route)

    page.route('**/*', offline)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="213"]')
    modal = find('dialog.folio[open]')
    lens = modal.locator('svg.art')
    bird = art.locator('[data-animal=chickadee]')
    search = find('#sheet .carry-search')

    def centre(node):
        node.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")

    def press(button, key='Enter'):
        if isinstance(button, str):
            button = find(button).first
        centre(button)
        if touch:
            button.tap()
        else:
            button.press(key)

    def at(target):
        assert run('Number(current)') == target, (target, errors)
        assert run('document.documentElement.scrollWidth <= innerWidth+1')
        assert not errors, errors

    def choose(i, target):
        press(find('#sheet button.choice').nth(i))
        at(target)

    def read(target):
        press('#sheet button.primary:has-text("Keep reading")')
        at(target)

    def undo(target):
        press('#undo')
        at(target)

    def ready():
        find('#toast').wait_for(state='hidden')
        centre(art)
        page.mouse.move(2, 2)

    def playback(node, on):
        centre(node)
        first = frame(node)
        for delay in (380, 470):
            page.wait_for_timeout(delay)
            if ImageChops.difference(first, frame(node)).getbbox():
                assert on, 'unexpected movement'
                return
        assert not on, 'expected movement'

    def discovery(card):
        text = card.inner_text()
        assert all(s in text for s in ['Chickadee', 'Jiji’kes', 'Mi’kma’ki all winter']), text
        assert card.locator('a').get_attribute('href') == 'https://mikmaqonline.org/'
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='chickadee').length") == 1
        assert bird.get_attribute('aria-label') == 'Chickadee'

    page.goto(SITE + 'milling-table/#character=angus', timeout=120000)
    press('.class-start')
    at(201)
    if touch:
        choose(0, 202)
        press(search)
        assert run('PACK.has("knife")')
    else:
        choose(2, 204)
    read(205)
    choose(int(touch), 206)
    read(207)
    if width == 390:
        choose(1, 209)
        read(210)
    else:
        choose(0, 208)
        choose(int(touch), 210)

    # Read all three approaches and the optional visit before leaving 214.
    def through_board(previous):
        at(213)
        assert art.count() == 1 and not run("PACK.has('board')")
        read(215)
        assert find('#sheet svg.art[data-clachan="215"]').count() == 1
        undo(213)
        undo(previous)

    choose(0, 211)
    read(213)
    through_board(211)
    undo(210)
    choose(1, 212)
    choose(0, 213)
    through_board(212)
    choose(1, 214)
    read(213)
    through_board(214)
    basket = width != 320
    if basket:
        press(search)
        read(213)
        through_board(214)
    press('#sheet [data-glint=g3]')
    press('#sheet button.secret')
    assert run("PROG.visited.includes('sA2')")
    press('#sheet button:has-text("Return to the story")')
    at(214)
    inventory = run('[...PACK]')
    read(213)
    ready()
    assert run("PACK.has('basket')") == basket
    assert not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
    assert bird.get_attribute('role') == 'button' and bird.get_attribute('tabindex') == '0'
    assert bird.get_attribute('aria-label') == 'An animal is hiding here'
    assert 'seventeen' in find('#sheet .story').inner_text()
    assert 'Mother and Effie' in find('#sheet .story').inner_text()
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angus'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'autumn 1830' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    press('.pop-fact .popchip')
    assert 'A’ Choille Ghruamach' in find('.pop-fact .poppanel').inner_text()
    press('.pop-fact .popclose')
    ready()
    playback(art, False)
    print(width, 'routes, portrait, journey and fact passed', flush=True)

    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(note for note, _ in regions))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    for key in ['logCB', 'coatCB', 'brogue', 'bonnet']:
        assert run('k=>MTX[k]', key) in notes

    def positions(svg):
        rect = svg.bounding_box()
        for label, points in SPOTS.items():
            for x, y in points:
                yield label, (round(rect['x'] + rect['width']*x/1942),
                              round(rect['y'] + rect['height']*y/809))

    for label, xy in positions(art):
        regions.append((next(n for n in notes if n.startswith(label+'|')), xy))
    tip = find('#looktip')
    for note, point in regions:
        assert point, (width, note)
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.move(*point)
        assert tip.is_visible(), (width, point, note)
        assert tip.locator('strong').inner_text() == note.split('|')[0], (point, note, tip.inner_text())
        assert tip.locator('span').inner_text() == note.split('|')[1]
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.move(4, 80)
        assert not tip.is_visible()
    if width == 390:
        press(bird.locator('.winter-target'))
        discovery(find('#animalpop'))
        press('#animalpop button')
        ready()
    print(width, len(regions), 'page targets passed', flush=True)
    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    playback(lens, False)
    words = modal.locator('.folio-text [aria-live]')
    for label, point in positions(lens):
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.click(*point)
        assert words.inner_text().startswith(label+' — '), (width, point, label, words.inner_text())
        press('.folio-fit')
    buttons = modal.locator('.folio-tip')
    assert buttons.count() == len(notes)+1
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert words.inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')
    assert buttons.last.inner_text() == ('Chickadee' if width == 390 else 'An animal is hiding here')
    press(lens.locator('.winter-target') if touch else buttons.last)
    discovery(words)
    assert buttons.last.inner_text() == 'Chickadee'
    press('.folio-fit')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    ready()
    if width != 390:
        for key in (['Enter'] if touch else ['Space', 'Enter']):
            press(bird.locator('.winter-target') if touch else bird, key)
            discovery(find('#animalpop'))
            press('#animalpop button')
    assert run('[...PACK]') == inventory
    ready()
    print(width, 'lens, zoom, bird and inventory passed', flush=True)

    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    press('.folio-open')
    board = modal.locator('.folio-canvas')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)
    check_motion(lens)
    press('.folio-close')
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == on
        playback(art, on)
    check_motion(art)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    playback(art, False)

    if basket:
        press('#sheet [data-item=basket]')
        assert 'We’koqma’q' in find('#sheet .carry-description').inner_text()
    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory+['board']
    press('#sheet [data-item=board]')
    assert 'A curl of pine' in find('#sheet .carry-description').inner_text()
    saved = run('[current, trail, [...PACK], PROG.chicks]')
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(213)
    assert run('[current, trail, [...PACK], PROG.chicks]') == saved
    assert bird.get_attribute('aria-label') == 'Chickadee' and search.is_disabled()
    read(215)
    press('#sheet [data-item=board]')
    assert 'A curl of pine' in find('#sheet .carry-description').inner_text()
    assert run("CARRY.uses[215].some(t=>t[0]==='board' && t[4]==='213')")
    assert not errors, errors
    print(width, 'motion, pickup, save, basket and frolic passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
