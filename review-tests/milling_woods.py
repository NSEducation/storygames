"""Check Money in Your Boot in 247 with python3 review-tests/milling_woods.py."""
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Wool coat': [(468, 259), (575, 245), (605, 334), (665, 450), (688, 344),
                  (1336, 292), (1464, 295), (1547, 259), (1652, 431), (1845, 489), (1898, 637)],
    'Brogues': [(364, 732), (422, 736), (418, 701), (678, 696), (711, 669), (744, 659)],
    'Bonnet': [(409, 82), (449, 51), (470, 67)],
    'A taut line': [(1378, 392), (1401, 413), (1435, 467), (1479, 520),
                    (1535, 485), (1527, 600), (1573, 661), (1685, 666), (1801, 683)],
    'Axe': [(143, 247), (169, 245), (190, 239)],
    'Log hut': [(1030, 233), (1078, 199), (1120, 291), (1160, 310), (1237, 208), (1268, 261)]}
SNOW = [
    [(0, 0), (292, 0), (292, 165), (139, 162), (0, 176)],
    [(310, 0), (380, 0), (377, 145), (403, 224), (432, 301), (439, 390), (351, 372), (320, 286)],
    [(550, 0), (1018, 0), (1018, 202), (959, 249), (852, 268), (835, 316), (768, 328), (731, 290), (684, 188), (600, 107)],
    [(1215, 0), (1420, 0), (1410, 133), (1340, 171), (1271, 135), (1215, 135)],
    [(815, 344), (963, 325), (1196, 354), (1220, 423), (1155, 448), (1002, 413), (863, 382)]]
SMOKE = (1023, 0, 1210, 204)
BIRD = (7, 502, 136, 600)

STILL = {'distant worker, tool, cut': (118, 190, 245, 293),
         'hut below vent': (1029, 216, 1201, 329),
         'Angus’s face and bonnet': (394, 22, 522, 166),
         'Angus’s body': (465, 210, 652, 534),
         'mitt and branch': (691, 376, 799, 525),
         'all the lower foreground except the stump': (162, 483, 1942, 809),
         'brothers, line and timber': (1244, 320, 1942, 809),
         'brothers’ faces': (1435, 31, 1942, 388)}
MOTION = {'snow': (0, 0, 1018, 315), 'smoke': SMOKE, 'chickadee': BIRD}
EFFECTS = ['winterFallNear']*3 + ['winterFallFar']*2 + ['camp-smoke']*8 + ['chickadee-look']


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(EFFECTS), names
    assert not svg.evaluate('e=>e.getAnimations().length')
    svg.evaluate("""async e=>{
        const effects=e.getAnimations({subtree:true})
        effects.forEach(a=>a.pause())
        await Promise.all(effects.map(a=>a.ready))
    }""")
    x0, y0, dx, dy = svg.evaluate('''svg=>{
        const bounds=svg.getBoundingClientRect()
        const m=svg.querySelector('image').getScreenCTM()
        return [m.e-Math.floor(bounds.x),m.f-Math.floor(bounds.y),m.a,m.d]
    }''')

    def pixel(x, y):
        return int(x0 + dx*x), int(y0 + dy*y)

    initial = None
    changes = {name: 0 for name in MOTION}
    vent = []
    phases = (300, 600, 920, 1320, 1700, 2250, 3100, 5300, 5900, 6690, 7350, 7950)

    def capture(t):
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
            svg.page.wait_for_timeout(140)
        return frame(svg), state

    # Check both boundaries after seeking away from the start.
    for t in (0, 0, 1950, 8000, 4000, 16000, *phases):
        current, state = capture(t)
        if initial is None:
            initial, start = current, state
            continue
        width = current.width
        diff = ImageChops.difference(initial, current)
        if t in (0, 8000, 16000):
            assert state == start, (width, t, 'loop phase', start, state)
            assert not diff.getbbox(), (width, t, 'loop seam', diff.getbbox(), diff.getextrema())
        else:
            assert diff.getbbox(), (width, t, 'expected movement')
        if t < 2000:
            for name, (x, y, right, bottom) in MOTION.items():
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)

        for name, (x, y, right, bottom) in STILL.items():
            box = (*pixel(x, y), *pixel(right, bottom))
            assert not diff.crop(box).getbbox(), (width, t, 'movement on', name, diff.crop(box).getbbox())
        vent.append(diff.getpixel(pixel(1078, 199)))
        for points in SPOTS.values():
            for pt in points:
                if pt == (1078, 199):  # Vent where smoke enters the scene.
                    continue
                assert not any(diff.getpixel(pixel(*pt))), (width, t, 'unexpected movement', pt)
        # Allow the rasterized edge of each clip and its antialiasing.
        mask = Image.new('L', current.size)
        draw = ImageDraw.Draw(mask)
        for shape in SNOW:
            points = [pixel(*pt) for pt in shape]
            draw.polygon(points, fill=255)
            draw.line(points + [points[0]], fill=255, width=6, joint='curve')
        for x, y, right, bottom in (SMOKE, BIRD):
            left, top = pixel(x, y)
            r, b = pixel(right, bottom)
            draw.rectangle((left-1, top-1, r+1, b+1), fill=255)
        diff.paste('black', (0, 0, *current.size), mask)
        assert not diff.getbbox(), (width, t, 'unexpected movement', diff.getbbox())
    print(width, '0/8/16 exact. First two seconds', changes, flush=True)
    print(width, 'vent max RGB difference', tuple(map(max, zip(*vent))), flush=True)
    assert min(changes.values()) >= 1


def check(browser, width, height):
    touch = width < 600
    errors = []

    def offline(route):
        request = route.request
        if request.method != 'GET' or not request.url.startswith(SITE):
            errors.append((request.method, request.url[:90]))
            return route.abort()
        return local(route)

    def new_page(preference):
        tab = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=touch,
                               has_touch=touch, service_workers='block', reduced_motion=preference)
        tab.route('**/*', offline)
        tab.on('pageerror', lambda e: errors.append(str(e)))
        tab.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
        tab.goto(SITE + 'milling-table/#character=angus', timeout=120000)
        return tab

    # No switches or media changes in this fresh context. Every pixel in
    # both views must repeat exactly at zero, eight and sixteen seconds.
    fresh = new_page('no-preference')
    fresh.locator('.class-start').first.press('Enter')
    fresh.wait_for_function('Number(current) === 201')
    fresh.evaluate("go('247',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="247"]')
    scene.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
    fresh.mouse.move(2, 2)
    check_motion(scene)
    fresh.locator('#sheet .folio-open').press('Enter')
    enlarged = fresh.locator('dialog.folio[open] .folio-canvas svg.art')
    enlarged.wait_for()
    check_motion(enlarged)
    assert not errors, errors
    fresh.close()
    print(width, 'fresh page and enlargement repeated exactly at 0, 8 and 16 seconds', flush=True)

    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="247"]')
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
        press(find('#sheet button.choice:not(.pq-card *):visible').nth(i))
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
        page.wait_for_timeout(180)
        first = frame(node)
        for delay in (380, 470):
            page.wait_for_timeout(delay)
            if ImageChops.difference(first, frame(node)).getbbox():
                assert on, 'unexpected movement'
                return
        assert not on, 'expected movement'

    def resume(target):
        press('#sheet button:has-text("← Back")')
        at(target)

    def sound(on, target):
        if not find('#soundBtn').is_visible():
            press('#menuBtn')
        press('#soundBtn')
        assert run('SND.on') == on
        if on:
            assert run('SND.playing') == ('' if run('quietPassage(current)') else str(target))

    bird = find('#sheet [data-animal=chickadee]')

    def discovery(card):
        text = card.inner_text()
        assert all(s in text for s in ['Chickadee', 'Jiji’kes', 'Mi’kma’ki all winter']), text
        assert card.locator('a').get_attribute('href') == 'https://mikmaqonline.org/'
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='chickadee').length") == 1
        assert bird.get_attribute('aria-label') == 'Chickadee'

    press('.class-start')
    at(201)
    if touch:
        choose(0, 202)
        press(search)
        assert run("PACK.has('knife')")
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
    # All three approaches share the board and both choices at the frolic.
    if width == 390:
        choose(0, 211)
        read(213)
    else:
        choose(1, 212)
        if touch:
            choose(1, 214)
            press(search)
            read(213)
        else:
            choose(0, 213)
            press('#sheet [data-animal=chickadee]')
            discovery(find('#animalpop'))
            press('#animalpop button')
    read(215)
    inventory = run('[...PACK]')
    for i in range(2):
        choose(i, 216)
        choose(0, 217)
        assert 'Kate' in find('#sheet .story').inner_text()
        undo(216)
        if i:
            saved = '[current,trail,[...PACK],PROG.docs,PROG.chicks]'
            state = run(saved)
            page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
            at(216)
            assert run(saved) == state
        choose(1, 247)
        ready()
        assert run("STORY[247].end") == 'Money in Your Boot'
        assert run("load(KEY_FOUND, []).filter(n=>n==='Money in Your Boot').length") == 1
        assert run("placeAll().h.angus.done && !placeLive('angus')")
        assert find('#undo').is_hidden()
        assert run('STORY[247].snd') == [['wind', .4], ['handsaw', .5]]
        assert not run('sourcesAt(247).length || storyActivity(247) || GAME_AT[247] || CARRY.finds[247] || CARRY.uses[247] || isForestScene(247) || crossOf(247)')
        assert not find('.pq-launch, .pq-vista, .pq-card, .story-lid, #sheet .anim-breathe, #sheet [data-tip-off]').count()
        assert 'you walk home with money in your boot' in find('#sheet .story').inner_text()
        assert 'get back to the camp before dark' in find('#sheet').inner_text()
        assert bird.count() == 1 and not find('#sheet [data-glint]').count()
        assert run('[...PACK]') == inventory
        if not i:
            direct = frame(art)
            press('.mattered button')
            at(216)
            undo(215)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()

    sound(True, 247)
    assert run('quietPassage(247) && !SND.playing')
    sound(False, 247)
    assert art.get_attribute('aria-label') == (
        'Angus hauls a branch past two brothers stretching a line along a log. '
        'A fourth man cuts into a tall tree near the camp in the snowy woods.')
    assert art.get_attribute('data-sky') == 'winter'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angus'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    assert 'We’koqma’q' in find('#sheet .story').inner_text()
    press('.mapbigbtn')
    assert find('.mapwrap.zoomed').is_visible()
    press('.mapbigbtn')
    press('#sheet button:has-text("Show me on the big map")')
    assert 'Money in Your Boot' in find('.placeinfo').inner_text()
    assert 'Strait of Canso' in find('.placeinfo').inner_text()
    previous = run('PROG.forest')
    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('247')")
    assert run('[...PACK]') == inventory and run('PROG.forest') == previous
    assert not find('.fknow').count()
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    for key in ['coatCB', 'brogue', 'bonnet']:
        assert run('k=>MTX[k]', key) in notes
    assert notes[3:] == [
        'A taut line|Follow the line from one man’s fingers to the other’s. How do they hold it straight along the log?',
        'Axe|Find the cut in the tree. Which way does the trunk lean?',
        'Log hut|Look at the ends of the logs beside the open doorway. Where do the walls meet?']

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
    assert buttons.count() == len(notes) + 1
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert words.inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')

    assert buttons.last.inner_text() == ('An animal is hiding here' if width == 320 else 'Chickadee')
    press(lens.locator('.winter-target') if touch else buttons.last)
    discovery(words)
    assert buttons.last.inner_text() == 'Chickadee'
    press('.folio-fit')
    assert lens.evaluate('''e=>[...e.querySelectorAll('[id]')].every(n=>n.id.startsWith('study-')) &&
        [...e.querySelectorAll('use')].every(n=>e.querySelector(n.getAttribute('href')))''')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    before = board.evaluate('e=>e.scrollLeft')
    board.press('ArrowRight')
    page.wait_for_function("x=>document.querySelector('.folio-canvas').scrollLeft>x", arg=before)

    for _ in range(5):
        press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '400%'
    if touch:
        # Pan with an actual touch gesture.
        press('.folio-fit')
        press('.folio-zoom-in')
        box = board.bounding_box()
        before = board.evaluate('e=>e.scrollLeft')
        cdp = page.context.new_cdp_session(page)
        for i in range(10):
            point = {'x': box['x'] + box['width']*(.81-.065*i), 'y': box['y'] + box['height']*.55}
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove' if i else 'touchStart', 'touchPoints': [point]})
            page.wait_for_timeout(25)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        page.wait_for_function('x=>document.querySelector(".folio-canvas").scrollLeft>x', arg=before)
        cdp.detach()
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    ready()
    assert run('[...PACK]') == inventory
    for key in (['Enter'] if touch else ['Space', 'Enter']):
        press(bird.locator('.winter-target') if touch else bird, key)
        discovery(find('#animalpop'))
        press('#animalpop button')
    ready()
    print(width, 'enlargement, zoom and inventory passed', flush=True)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    press('.folio-open')
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    # Pan towards the stump and forest.
    board.evaluate("e=>e.scrollTo(0,0)")
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '200%'
    board.evaluate("e=>e.scrollTo(0,0)")
    playback(board, False)
    for on in (True, False):
        press('.folio-motion')
        playback(board, on)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    assert not find('.folio-motion').is_visible()
    playback(board, False)
    page.keyboard.press('Escape')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    ready()
    playback(art, False)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == on
        ready()
        playback(art, on)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    playback(art, False)

    history = find('#sheet .pop-note .popchip')
    assert history.count() == 1
    press(history)
    panel = find('#sheet .pop-note .poppanel:visible')
    assert run('STORY[247].note') in panel.inner_text()
    press(panel.locator('.popclose'))
    assert not panel.count()
    assert run("quizData()['247n'][2]") is True
    assert run("quizPool(247).some(x=>x.page==='247' && x.kind==='n' && x.saw)")
    press('.ffbtns button:has-text("Fact")')
    assert 'FACT' in find('.ffres').inner_text()
    assert run("PROG.ff['Money in Your Boot']")
    press('.quizbody .primary')
    total = int(find('.quizcount').text_content().split(' of ')[1].split()[0])
    assert 1 <= total <= 6
    for i in range(total):
        assert find('.quizcount').text_content().startswith(f'Question {i+1} of {total}')
        press(find('.quizopt').first)
        assert find('.quizsaid').inner_text()
        press('.quizout button.primary')
    assert f'of {total}.' in find('.quizq').inner_text()
    press('#sheet button:has-text("Epilogue: 2026")')
    assert 'Peigi' in find('.story').inner_text()
    resume(247)
    press('#myJourney')
    assert 'A lumber camp in the woods, winter 1832' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    at(247)
    assert 'already answered' in find('.ffbox').inner_text()
    print(width, 'two routes, Continue, history, quiz, map, motion and epilogue passed', flush=True)
    press('.mattered button')
    at(216)
    run('HTMLDialogElement.prototype.showModal=undefined')
    choose(1, 247)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    print(width, 'fallback passed', flush=True)
    press(bird.locator('.winter-target') if touch else bird)
    discovery(find('#animalpop'))
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
