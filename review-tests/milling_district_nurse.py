"""Check The district nurse in 502 with python3 review-tests/milling_district_nurse.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Officer': [(537, 470), (547, 526), (525, 564), (583, 560)],
    'Veil': [(619, 115), (658, 69), (702, 64), (740, 73)],
    'Blouse and skirt': [(1423, 537), (1566, 395), (1640, 581), (1602, 737), (1858, 495)],
    'Button boots': [(599, 695), (699, 668), (696, 703), (690, 761)],
    'Wide hat': [(1411, 97), (1580, 81), (1645, 48), (1740, 139)]}
STILL = {'Mary’s face and hat': (550, 0, 871, 205),
         'Mary, hands, coat, bag and feet': (465, 205, 871, 809),
         'Mother, house and gate': (871, 0, 1942, 809),
         'island': (0, 230, 460, 277),
         'fence and road': (0, 366, 465, 809)}
MOTION = {'cloud': (0, 0, 249, 190), 'gull': (249, 0, 520, 159),
          'flight': (0, 159, 461, 225), 'water': (0, 280, 350, 361)}
EFFECTS = (['district-cloud', 'district-flight', 'hector-glide']
           + ['gull-beat']*4 + ['district-wave']*2 + ['harbour-gleam']*8)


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
        for points in SPOTS.values():
            for pt in points:
                assert not any(diff.getpixel(pixel(*pt))), (width, t, 'unexpected movement', pt)
        mask = ImageDraw.Draw(diff)
        for x, y, right, bottom in MOTION.values():
            left, top = pixel(x, y)
            r, b = pixel(right, bottom)
            mask.rectangle((left-1, top-1, r+1, b+1), fill='black')
        assert not diff.getbbox(), (width, t, 'unexpected movement', diff.getbbox())
    print(width, '0/8/16 exact. First two seconds', changes, flush=True)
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
        tab.goto(SITE + 'milling-table/#character=mary', timeout=120000)
        return tab

    # No switches or media changes in this fresh context. Every pixel in
    # both views must repeat exactly at zero, eight and sixteen seconds.
    fresh = new_page('no-preference')
    fresh.locator('.class-start').first.press('Enter')
    fresh.wait_for_function('Number(current) === 501')
    fresh.locator('#sheet button.choice:visible').nth(1).press('Enter')
    fresh.wait_for_function('Number(current) === 502')
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="502"]')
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
    art = find('#sheet svg.art[data-clachan="502"]')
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

    bird = find('#sheet [data-animal=gull]')

    def discovery(card):
        text = card.inner_text()
        assert all(s in text for s in ['Herring gull', 'faoileag', 'FOO-lak', 'fishing boats']), text
        assert card.locator('a').get_attribute('href') == 'https://www.cainntmomhathar.com/'
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='gull').length") == 1
        assert bird.get_attribute('aria-label') == 'Herring gull'

    press('.class-start')
    at(501)
    assert find('#sheet svg.port-hood').count() == 1 and not art.count()
    press(search)
    assert run("PACK.has('nursePencil')")
    inventory = run('[...PACK]')
    choose(1, 502)
    ready()
    assert run('STORY[502].snd') == [['wind', .4], ['waves', .3], ['birds', .3]]
    assert not run('storyActivity(502) || GAME_AT[502] || CARRY.finds[502] || CARRY.uses[502]')
    assert not find('#sheet .story-lid, #sheet .anim-breathe, #sheet [data-tip-off]').count()
    assert 'You set up as the district nurse' in find('#sheet .story').inner_text()
    assert bird.count() == 1 and bird.get_attribute('aria-label') == 'An animal is hiding here'
    assert run('[...PACK]') == inventory
    sound(True, 502)
    sound(False, 502)
    assert art.get_attribute('aria-label') == (
        'Mary carries her nursing bag and lifts her skirt to step around a puddle on the Port Hood road. '
        'Her mother watches from the gate.')
    assert art.get_attribute('data-sky') == 'morning'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('.carry-story [data-item=nursePencil]')
    assert 'Mary’s pencil' in find('.carry-story .carry-description').inner_text()
    previous = run('PROG.forest')
    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('502')")
    assert run('[...PACK]') == inventory and run('PROG.forest') != previous
    assert find('.fknow').count()
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert 'Port Hood' in notes[0] and 'officer rank' in notes[0]
    assert '2,845' in notes[1] and 'bluebirds' in notes[1]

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
    if width != 320:
        press(bird)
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

    assert buttons.last.inner_text() == ('An animal is hiding here' if width == 320 else 'Herring gull')
    press(lens.locator('[data-animal=gull]') if touch else buttons.last)
    discovery(words)
    assert buttons.last.inner_text() == 'Herring gull'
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
    print(width, 'enlargement, zoom and inventory passed', flush=True)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    press('.folio-open')
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    # Keep the sky in view during the zoom.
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

    print(width, "motion and controls passed", flush=True)
    for kind, source in [('fact', 'STORY[502].fact'), ('doc', 'SOURCES.d10.quote')]:
        press('.pop-' + kind + ' .popchip')
        panel = find('#sheet .pop-' + kind + ' .poppanel:visible')
        assert run(source) in panel.inner_text()
        press(panel.locator('.popclose'))
        assert not panel.count()
    assert run("PROG.docs.filter(k=>k==='d10').length") == 1
    assert run("quizData()['502f'][2]") is True
    assert run("quizPool(502).some(x=>x.page==='502' && x.kind==='f' && x.saw)")
    press('#sheet .story .term:visible:has-text("Beinn Bhreagh")')
    assert 'Beinn Bhreagh' in find('#wordpop').inner_text()
    page.keyboard.press('Escape')
    press('#myJourney')
    assert 'Port Hood, spring 1916' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    print(width, "sources and glossary passed", flush=True)
    saved = '[current,trail,[...PACK],PROG.docs,PROG.chicks,PROG.forest]'
    state = run(saved)
    page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
    at(502)
    assert run(saved) == state
    assert bird.get_attribute('aria-label') == 'Herring gull'
    print(width, "continue passed", flush=True)
    read(532)
    winter = find('#sheet svg.art').first
    assert not art.count() and not winter.locator('image').count()
    assert winter.get_attribute('aria-label') == (
        'Mary and her mother look at each other in silence on the road by their house.')
    assert 'Halifax is asking' in find('#sheet .story').inner_text()
    assert run('CARRY.uses[532][0][0]') == 'nursePencil'
    press(search)
    assert run("PACK.has('parcelString')")
    choose(1, 534)
    assert 'best quilt' in find('.story').inner_text()
    read(530)
    undo(534)
    undo(532)
    choose(0, 533)
    assert 'Boston' in find('.story').inner_text()
    choose(0, 530)
    undo(533)
    choose(1, 535)
    press('.quizbody .primary')
    total = int(find('.quizcount').text_content().split(' of ')[1].split()[0])
    assert 1 <= total <= 6
    for i in range(total):
        assert find('.quizcount').text_content().startswith(f'Question {i+1} of {total}')
        press(find('.quizopt').first)
        assert find('.quizsaid').inner_text()
        press('.quizout button.primary')
    assert f'of {total}.' in find('.quizq').inner_text()
    press('.mattered button')
    at(533)
    undo(532)
    undo(502)
    undo(501)
    choose(0, 503)
    assert 'Sadie MacIsaac' in find('.story').inner_text()
    read(504)
    read(505)
    assert 'Your mother' in find('.story').inner_text()
    for n in (504, 503, 501):
        undo(n)
    run('HTMLDialogElement.prototype.showModal=undefined')
    choose(1, 502)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    press(bird)
    discovery(find('#animalpop'))
    print(width, 'routes, history, quiz, save, glossary, documents, gull and fallback passed', flush=True)
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
