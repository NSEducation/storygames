"""Check The first winter in offline Chromium with python3 review-tests/milling_first_winter.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Coordinates in the 1942 by 809 painting, including small details near hands.
SPOTS = {
    'Wool coat': [(1825, 69), (1837, 216), (1872, 384), (1749, 325), (1780, 410)],
    'Brogues': [(311, 725), (364, 712), (404, 706), (466, 782), (493, 772)],
    'Bonnet': [(1716, 49), (1703, 109), (1753, 89)],
    'Linen cap': [(596, 70), (602, 127), (666, 29)],
    'Spinning wheel': [(39, 395), (122, 209), (146, 387), (173, 527), (301, 377),
                       (210, 590), (178, 702), (48, 713), (260, 752), (435, 750), (235, 329)],
    'Window': [(136, 48), (278, 117), (178, 166)],
    'Kate': [(673, 128), (723, 147), (607, 236), (775, 494), (493, 627), (786, 352)],
    'Angus': [(1344, 149), (1404, 41), (1225, 260), (1217, 468), (1422, 303), (1585, 454)],
    'Thread': [(391, 361), (437, 350), (546, 373), (618, 390), (659, 410)],
    'Hearth': [(955, 425), (1064, 289), (987, 324), (962, 576)],
    'Iron pot': [(1000, 123), (953, 216), (1030, 246)],
    'Milling board': [(1092, 635), (1280, 742), (1565, 711), (1870, 536), (1813, 651)],
    'Wet cloth': [(1160, 644), (1276, 584), (1384, 568), (1521, 495), (1706, 542), (1438, 465)],
    'Drop spindle': [(651, 696), (736, 701), (823, 713), (862, 714)],
    'Gaelic Bible': [(924, 710), (995, 701), (1073, 721)]}
MOVEMENT = {'snow': (107, 0, 290, 189), 'fire': (928, 222, 1104, 347),
            'reflection': (892, 501, 1020, 651)}


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'winterFallFar', 'camp-glow',
                          'camp-flame', 'camp-spark'}, names
    assert not svg.evaluate('e=>e.getAnimations().length')
    svg.evaluate("""async e=>{
        const effects=e.getAnimations({subtree:true})
        effects.forEach(a=>a.pause())
        await Promise.all(effects.map(a=>a.ready))
    }""")
    # Locator screenshots include fractional edge pixels. Register the painting
    # itself, including the fractional offset and any letterboxing in the dialog.
    x0, y0, dx, dy = svg.evaluate('''svg=>{
        const bounds=svg.getBoundingClientRect()
        const m=svg.querySelector('image').getScreenCTM()
        return [m.e-Math.floor(bounds.x),m.f-Math.floor(bounds.y),m.a,m.d]
    }''')

    def pixel(x, y):
        return int(x0 + dx*x), int(y0 + dy*y)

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
        # clothes and hands, the fleece, thread, spinning wheel and board, must stay still.
        for name, (x, y, right, bottom) in MOVEMENT.items():
            if t < 2000:
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)
        # Check the nearest edges of the spinning wheel, kettle, sleeve and chest.
        for x, y in [(126, 202), (1009, 272), (1121, 338), (938, 671), (865, 707)]:
            point = pixel(x, y)
            assert not any(diff.getpixel(point)), (w, t, 'unexpected movement', point)
        # The wooden window bars must not pick up any of the snow.
        for x, y, right, bottom in [(198, 0, 204, 182), (113, 71, 184, 76), (217, 76, 274, 81)]:
            a, b = pixel(x, y)
            c, d = pixel(right, bottom)
            assert not diff.crop((a, b, c+1, d+1)).getbbox(), (w, t, 'window bars')
        light = ImageDraw.Draw(diff)
        for polygon in [
            [(111, 0), (190, 0), (190, 64), (111, 60)],
            [(211, 0), (286, 0), (286, 69), (211, 65)],
            [(111, 85), (190, 89), (190, 184), (111, 184)],
            [(213, 91), (280, 94), (280, 108), (255, 110), (255, 181), (213, 181)],
            [(928, 348), (928, 285), (1104, 285), (1104, 310), (1000, 348)],
            [(1058, 285), (1067, 224), (1104, 224), (1104, 285)],
            [(894, 505), (1020, 505), (1020, 649), (894, 649)]
        ]:
            points = [pixel(x, y) for x, y in polygon]
            light.polygon(points, fill='black')
            # A clipped SVG edge can straddle neighbouring pixels.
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
    art = find('#sheet svg.art[data-clachan="218"]')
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
    if width != 320:
        press(search)
        assert run("PACK.has('netTwine')")
    choose(2, 204)
    read(205)
    choose(0, 206)
    read(207)
    choose(1, 209)
    read(210)
    choose(0, 211)
    read(213)
    if width != 320:
        press(search)
        assert run("PACK.has('board')")
    read(215)
    inventory = run('[...PACK]')
    assert run('STORY[215].c.map(c=>c[1])') == [216, 216]
    for i in [0, 1]:
        choose(i, 216)
        assert run('STORY[216].c.map(c=>c[1])') == [217, 247]
        choose(0, 217)
        assert run('STORY[217].c.map(c=>c[1])') == [218, 219]
        choose(i, 219 if i else 218)
        if i:
            assert 'Who helped.' in find('#sheet .story').inner_text()
            read(218)
        ready()
        assert art.count() == 1 and not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
        assert not art.locator('[data-animal], [data-glint]').count()
        assert run('[...PACK]') == inventory
        assert 'Kate says yes' in find('#sheet .story').inner_text()
        assert 'you both sing' in find('#sheet .story').inner_text()
        if not i:
            verse = frame(art)
            undo(217)
            undo(216)
            undo(215)
        else:
            assert not ImageChops.difference(verse, frame(art)).getbbox()
    assert run('STORY[218].snd') == [['fire', 0.6]]
    assert run('SCENE_RECORDINGS[218]') == {'entry': 'bsb-2856'}
    assert not run('RECIPE_AT[218] || CARRY.uses[218] || CARRY.finds[218] || GAME.search[218]')
    assert not find('.pq-launch').count()
    assert 'Kate draws out wool' in art.get_attribute('aria-label')
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'Your log house, 1839' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    ready()
    playback(art, False)
    print(width, 'verse, chorus, proposal, portrait and journey passed', flush=True)

    regions = art.evaluate(POINTS)
    original = [note for note, _ in regions]
    picture = art.locator('image').get_attribute('href')
    shapes = art.locator('[data-tip]').evaluate_all('paths=>paths.map(p=>p.getAttribute("d"))')
    notes = list(dict.fromkeys(note for note, _ in regions))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert any(note.startswith('Linen cap|') and 'married' in note for note in notes)
    assert any(note.startswith('Spinning wheel|') and 'stood' in note for note in notes)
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
    assert lens.get_attribute('aria-label') == art.get_attribute('aria-label')
    board = modal.locator('.folio-canvas')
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
    before = board.evaluate('e=>e.scrollLeft')
    board.press('ArrowRight')
    page.wait_for_function("x=>document.querySelector('.folio-canvas').scrollLeft>x", arg=before)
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
    # The local recording of the hearth is silent until the student asks for sound.
    assert not run('SND.on')
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    with page.expect_response(SITE + 'audio/bsb-2856.ogg') as hearth:
        press('#soundBtn')
    assert hearth.value.ok and run("SND.playing === '218'")
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert not run('SND.on')
    read(220)
    undo(218)
    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved]]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(218)
    assert run(state) == saved and search.is_disabled()
    assert run('STORY[220].c.map(c=>c[1])') == [221, 222]
    for i, target in enumerate([221, 222]):
        read(220)
        choose(i, target)
        assert ('forty miles' if i == 0 else 'two rabbits') in find('#sheet .story').inner_text()
        undo(220)
        undo(218)
        ready()
        assert not ImageChops.difference(verse, frame(art)).getbbox()
    undo(219)
    read(218)
    assert search.is_disabled() and run('[...PACK]') == inventory
    # The dormant cross-story renderer shares this painting with Kirsty.
    # Exercise it directly. The book does not mount crossBox.
    run("go('2',false)")
    at(2)
    run("glimpse('218','2','spindle','Angus')")
    ready()
    # Its extra heading shifts the image relative to the device pixel grid.
    # Compare the complete image bytes and the contours in picture coordinates.
    assert art.is_visible() and art.locator('image').get_attribute('href') == picture
    assert [text for text, _ in art.evaluate(POINTS)] == original
    assert art.locator('[data-tip]').evaluate_all('paths=>paths.map(p=>p.getAttribute("d"))') == shapes
    press('.folio-open')
    assert buttons.all_inner_texts() == [note.split('|')[0] for note in notes]
    press('.folio-close')
    press('#sheet button.primary:has-text("Back to Kirsty")')
    at(2)
    assert not errors, errors
    print(width, 'motion, search, audio, save, both exits from 220 and spindle preview passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
