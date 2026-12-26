"""Check Close to the floor in offline Chromium with python3 review-tests/milling_close_to_the_floor.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Coordinates in the 1942 by 809 painting, including small details near hands.
SPOTS = {
    'Wool coat': [(132, 264), (37, 328), (1444, 263), (1621, 245), (1704, 285)],
    'Brogues': [(1081, 671), (1056, 666), (1266, 651), (1304, 678), (1450, 610), (1004, 582)],
    'Bonnet': [(1535, 143), (1576, 161), (1801, 138), (1830, 147)],
    'Linen cap': [(723, 24), (777, 46), (911, 184), (936, 166)],
    'Older dancer': [(697, 82), (734, 108), (727, 283), (604, 435), (612, 472), (897, 431),
                      (733, 536), (729, 743), (789, 752), (859, 698), (901, 738)],
    'Keeping time': [(969, 206), (979, 278), (1012, 259), (1021, 329)],
    'Angus': [(1191, 100), (1219, 239), (1083, 392), (1091, 424), (1329, 391), (1335, 414),
              (1111, 589), (1274, 560)],
    'Watching': [(1522, 218), (1468, 381), (1602, 381), (1755, 182), (1798, 215), (1795, 264)],
    'Pine board': [(1482, 462), (1630, 439), (1730, 464), (1917, 468)],
    'Folded cloth': [(1809, 354), (1912, 316), (1870, 366)],
    'Effie': [(1586, 589), (1583, 651), (1653, 642), (1701, 691), (1839, 586)],
    'Hearth': [(429, 438), (498, 408), (493, 502), (469, 708)],
    'Lantern': [(1378, 73), (1380, 30)],
    'Fiddler': [(156, 111), (209, 147), (193, 420), (259, 419), (471, 226), (490, 215)],
    'Fiddle': [(248, 210), (387, 218), (557, 243), (361, 109), (294, 322), (257, 481)]}
MOVEMENT = {'lantern': (1279, 0, 1486, 181), 'fire': (347, 333, 581, 549),
            'reflection': (420, 643, 528, 809)}


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'hold-light', 'hold-flame', 'beam-light', 'camp-glow',
                          'camp-flame', 'camp-spark'}, names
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
        # clothes and hands, the fiddle, bow, cloth and board, must stay still.
        for name, (x, y, right, bottom) in MOVEMENT.items():
            if t < 2000:
                box = (round(w*x/1942), round(h*y/809), round(w*right/1942), round(h*bottom/809))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)
        # Protect the sleeve and knee along the edge of the hearth as well as
        # the shoulders and bonnet next to the moving light on the wall.
        # The fiddler’s cuff runs close to the upper left edge of the fire.
        for x, y in [(369, 412), (380, 416), (395, 397), (400, 386), (414, 368)]:
            point = (round(w*x/1942), round(h*y/809))
            assert not any(diff.getpixel(point)), (w, t, 'cuff', point)
        light = ImageDraw.Draw(diff)
        for polygon in [
            [(1279, 0), (1486, 0), (1486, 164), (1418, 181), (1325, 181), (1298, 130), (1279, 130)],
            [(365, 451), (411, 411), (459, 344), (535, 344), (574, 392), (559, 514),
             (542, 541), (377, 541), (355, 527)],
            [(444, 643), (528, 643), (528, 809), (420, 809), (420, 696)],
        ]:
            points = [(w*x//1942, h*y//809) for x, y in polygon]
            light.polygon(points, fill='black')
            # A clipped SVG edge can straddle the two neighbouring pixels.
            light.line(points + points[:1], fill='black', width=3, joint='curve')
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
    art = find('#sheet svg.art[data-clachan="216"]')
    modal = find('dialog.folio[open]')
    lens = modal.locator('svg.art')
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

    page.goto(SITE + 'milling-table/#character=angus', timeout=120000)
    press('.class-start')
    at(201)
    choose(2, 204)
    read(205)
    choose(0, 206)
    read(207)
    choose(1, 209)
    read(210)
    choose(0, 211)
    read(213)
    if touch:
        press(search)
        assert run("PACK.has('board')")
    read(215)
    inventory = run('[...PACK]')
    assert run('STORY[215].c.map(c=>c[1])') == [216, 216]
    for i in [0, 1]:
        choose(i, 216)
        ready()
        assert art.count() == 1 and not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
        assert run('[...PACK]') == inventory
        if not i:
            verse = frame(art)
        else:
            assert not ImageChops.difference(verse, frame(art)).getbbox()
        choose(0, 217)
        assert 'Kate' in find('#sheet .story').inner_text()
        undo(216)
        if not i:
            undo(215)
    ready()
    assert run('STORY[216].snd') == [['fire', 0.6], ['crowd', 0.4]]
    assert run('RECIPE_AT[216]') == ['oatcakes']
    assert not run('SCENE_RECORDINGS[216]')
    assert run('STORY[216].c.map(c=>c[1])') == [217, 247]
    assert 'Effie sleeps under the board' in art.get_attribute('aria-label')
    assert 'Effie falls asleep' in find('#sheet .story').inner_text()
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angus'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'later that night' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    press('.pop-fact .popchip')
    assert 'step dancing' in find('.pop-fact .poppanel').inner_text()
    press('.pop-fact .popclose')
    ready()
    playback(art, False)
    print(width, 'verse, chorus, wedding, portrait, journey and fact passed', flush=True)

    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(note for note, _ in regions))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert any(note.startswith('Linen cap|') and 'curch' in note for note in notes)
    for key in ['coatCB', 'brogue', 'bonnet']:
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
    assert buttons.count() == len(notes)
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert words.inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    ready()
    assert run('[...PACK]') == inventory
    print(width, 'lens, zoom and inventory passed', flush=True)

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

    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory
    saved = run('[current, trail, [...PACK], [...SEARCHED]]')
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(216)
    assert run('[current, trail, [...PACK], [...SEARCHED]]') == saved
    assert search.is_disabled()
    choose(1, 247)
    assert 'Money in Your Boot' in find('.end-name').inner_text()
    assert run("load(KEY_FOUND, []).includes('Money in Your Boot')")
    assert find('#undo').is_hidden()
    page.goto(SITE + 'milling-table/', timeout=120000)
    press('.hp-grid button:has-text("The Kitchen")')
    press('.rcard:has-text("Oatcakes")')
    assert 'Oatcakes' in find('#sheet h1').first.inner_text()
    assert 'Angus eats them at the milling frolic' in find('#sheet').inner_text()
    assert not errors, errors
    print(width, 'motion, search, save, forest ending and oatcakes passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
