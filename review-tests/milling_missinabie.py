"""Play both routes to the SS Missinabie with python3 review-tests/milling_missinabie.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'The older nurse': [(89, 219), (371, 203), (178, 57), (116, 623), (318, 548), (180, 784), (403, 305)],
    'Mary': [(761, 193), (488, 346), (641, 185), (694, 433), (597, 552), (789, 575), (571, 707),
             (695, 742), (750, 761), (941, 792), (473, 672)],
    'SS Missinabie': [(910, 123), (521, 133), (1198, 598), (949, 636), (1093, 49), (1282, 183),
                      (1751, 414), (1500, 360), (1563, 521), (1475, 440), (1482, 541), (1428, 545),
                      (1634, 521), (1767, 736), (1397, 761)],
    'Matron': [(1066, 152), (1067, 190), (1021, 279), (1103, 297), (1109, 371), (1020, 518),
               (1130, 567), (1069, 670), (1040, 631)],
    'Uniform': [(1392, 204), (1367, 281), (1401, 277), (1329, 365), (1345, 451), (1299, 489),
                (1333, 505), (1460, 311)],
    'Puttees and boots': [(1271, 543), (1280, 585), (1268, 636), (1274, 686), (1323, 698),
                          (1333, 568), (1330, 637), (1367, 679)],
    'Service cap': [(1417, 127), (1440, 137), (1467, 147), (1472, 166)]}
STILL = {'deck and everyone aboard': (0, 0, 1494, 809), 'railing and wake': (1494, 381, 1942, 809)}
MOTION = {'cloud': (1510, 0, 1942, 135), 'gull': (1510, 137, 1942, 226), 'waves': (1550, 265, 1942, 370)}
EFFECTS = ['missinabie-gull', 'gull-beat', 'gull-beat', 'missinabie-cloud', 'missinabie-wave']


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
    for t in (0, 0, 3500, 1950, 8000, 4000, 16000, *phases):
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
        # Protect the full diagonal top of the rail. At 3500 ms a
        # rectangular water clip used to tint its edge on a 320 px phone.
        for column in range(pixel(1494, 0)[0], width):
            u = (column - x0) / dx
            top = pixel(0, 315 + .225*(u - 1500))[1]
            rail = diff.crop((column, top, column + 1, current.height))
            assert not rail.getbbox(), (width, t, 'rail', column, top, rail.getbbox())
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
        tab.set_default_timeout(120000)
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
    fresh.locator('#sheet button.choice:visible').nth(0).press('Enter')
    fresh.wait_for_function('Number(current) === 503')
    fresh.locator('#toast').wait_for(state='hidden')
    for n in (504, 505):
        fresh.locator('#sheet button.primary:has-text("Keep reading")').press('Enter')
        fresh.wait_for_function('n=>Number(current)===n', arg=n)
    fresh.locator('#toast').wait_for(state='hidden')
    fresh.locator('#sheet button.choice:not(.pq-card *):visible').nth(1).press('Enter')
    fresh.wait_for_function('Number(current) === 507')
    fresh.locator('#sheet button.primary:has-text("Keep reading")').press('Enter')
    fresh.wait_for_function('Number(current) === 508')
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="508"]')
    scene.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
    fresh.mouse.move(2, 2)
    fresh.wait_for_timeout(540)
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
    art = find('#sheet svg.art[data-clachan="508"]')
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

    def sound(on, target):
        if not find('#soundBtn').is_visible():
            press('#menuBtn')
        press('#soundBtn')
        if touch:
            find('#soundBtn').wait_for(state='hidden')
        assert run('SND.on') == on
        if on:
            assert run('SND.playing') == ('' if run('quietPassage(current)') else str(target))

    press('.class-start')
    at(501)
    assert find('#sheet svg.port-hood').count() == 1 and not art.count()
    press(search)
    assert run("PACK.has('nursePencil')")
    inventory = run('[...PACK]')
    choose(0, 503)

    sound(True, 503)
    read(504)
    assert run("SND.on && !SND.playing && quietPassage(current)")
    assert not find('#sheet svg.art').first.evaluate('e=>e.getAnimations({subtree:true}).length')
    read(505)

    assert run("STORY[505].c.map(c=>c[1])") == [506, 507]
    assert run("SND.playing") == '505'

    choose(1, 507)
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('507')")
    inventory.append('mkbasket')
    read(508)
    ready()
    assert run("SND.playing") == '508'
    assert run('STORY[508].snd') == [['swell', .6], ['wind', .5], ['horn', .5]]
    sound(False, 508)
    assert not run('GAME_AT[508] || crossOf(508) || sourcesAt(508).length || storyActivity(508)')
    assert not run('CARRY.finds[508] || CARRY.uses[508]')
    assert not find('#sheet .cross, #sheet [data-animal], #sheet [data-tip-off], #sheet .pq-launch').count()
    assert not art.locator('animate, animateTransform, .story-lid, .anim-breathe').count()
    paragraphs = run('STORY[508].p')
    paragraphs[1] = paragraphs[1].replace('[[nursingsister|nursing sister]]', 'nursing sister')
    assert len(paragraphs) == 4 and find('#sheet .story p').all_inner_texts() == paragraphs
    assert run("STORY[508].next") == 509
    assert art.get_attribute('aria-label') == (
        'Mary sits up and turns to an older nurse on the deck of the SS Missinabie. Behind them, '
        'the matron reads a small book and a soldier leans on the rail above the waves.')
    assert art.get_attribute('data-sky') == 'grey'
    assert art.locator('image').count() == 1
    assert find('#sheet .folio-bar > span').last.text_content() == '7 details'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('.carry-story [data-item=nursePencil]')
    assert 'Mary’s pencil' in find('.carry-story .carry-description').inner_text()

    press(search)
    assert search.is_disabled() and run("SEARCHED.has('508')")
    assert run('[...PACK]') == inventory
    press('.carry-story [data-item=mkbasket]')
    assert 'A basket with a lid' in find('.carry-story .carry-description').inner_text()
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert len(notes) == len(SPOTS) and len(regions) == 8
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert notes[2:] == run('[MTX.steamer, MTX.matron, MTX.tunic, MTX.puttees, MTX.peaked]')
    assert 'army nurses' in notes[0] and 'Gaelic speaker' in notes[1]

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
    board.evaluate("e=>e.scrollTo(e.scrollWidth,0)")
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '200%'
    board.evaluate("e=>e.scrollTo(e.scrollWidth,0)")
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
    press('.pop-fact .popchip')
    panel = find('#sheet .pop-fact .poppanel:visible')
    assert run('STORY[508].fact') in panel.inner_text()
    press(panel.locator('.popclose'))
    assert not panel.count()

    press('#sheet .story .term')
    assert 'NUR-sing SIS-tur' in find('#wordpop').inner_text()
    assert run('GLOSSARY.nursingsister[2]').lower() in find('#wordpop').inner_text().lower()
    page.keyboard.press('Escape')
    assert not find('#wordpop').is_visible()
    question = run("quizData()['508f']")
    assert question[1:3] == ['What did soldiers call the Canadian nursing sisters?', 'Bluebirds']
    assert run("quizPool(508).some(x=>x.page==='508' && x.kind==='f' && x.saw)")
    press('#myJourney')
    assert 'Missinabie' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    body = find('.pq-body')
    clues = find('.pq-clues button')
    saved = '[current,trail,[...PACK],[...carrySolved],PROG.docs,PROG.chicks,PROG.forest,PROG.games]'
    state = run(saved)
    page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
    at(508)
    assert run(saved) == state and search.is_disabled()
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    print(width, 'fact, glossary, journal, pencil, basket and saved return passed', flush=True)

    def to_shelf():
        choose(1, 516)
        read(517)
        read(518)
        assert 'girl who counted the change' in find('#sheet .story').inner_text()
        for n in (519, 520, 521, 522):
            read(n)
        choose(0, 523)
        read(524)
        read(525)
        choose(1, 527)
        assert 'basket from the Halifax market' in find('#sheet .story').inner_text()
        key, stop, hint, reply, source = run('CARRY.uses[527][0]')
        assert (key, stop, source) == ('mkbasket', 0, '507')
        press('.pq-launch')
        press('.carry-quest [data-item=mkbasket]')
        assert hint in body.inner_text()
        press(clues.nth(stop))
        assert reply in body.inner_text()
        assert run("carrySolved.has('527.mkbasket') && PACK.has('mkbasket')")
        press('.fq-return')
        choose(1, 529)
        press('.quizbody .primary')
        count = int(find('.quizcount').text_content().split(' of ')[1].split()[0])
        found = False
        for _ in range(count):
            if find('.quizq').inner_text() == question[1]:
                press(find('.quizopt').filter(has_text=question[2]))
                assert question[2] in find('.quizopt.is-right').inner_text()
                assert run('STORY[508].fact') in find('.quizsaid').inner_text()
                found = True
            else:
                press(find('.quizopt').first)
            press('.quizout button.primary')
        assert found and f'of {count}.' in find('.quizq').inner_text()
        press('.mattered button')
        at(527)
        for n in (525, 524, 523, 522, 521, 520, 519, 518, 517, 516, 514):
            undo(n)
        print(width, '518, shelf, basket use and ship quiz passed', flush=True)

    def to_hospital(visit, choice, memory_id):
        for n in (509, 510, 511):
            read(n)
        choose(choice, visit)
        read(514)
        memory = run('walkMemory(514)')
        assert memory['to'] == str(memory_id)
        assert memory['object'] == ('letter' if memory_id == 506 else 'basket')
        press('.pq-launch')
        assert 'Using text view' in find('.pq-body').inner_text()
        press('.fq-memory summary')
        assert find('.fq-memory summary').inner_text() == 'Remember · ' + memory['title']
        assert find('.fq-memory p').inner_text() == memory['note']
        press('.fq-memory button')
        for i in (0, 2):
            assert find('.fq-recall').inner_text() == memory['turn'][i]
            press('.fq-recall')
            assert find('.fq-said').inner_text() == memory['turn'][i + 1]
            press('.fq-continue')
        press('.fq-bye')
        press('.fq-return')
        at(514)
        if memory_id == 507:
            to_shelf()
        for n in (visit, 511, 510, 509, 508, memory_id, 505):
            undo(n)
        assert not run('walkMemory(514)')

    # Re-open the fact after reload so it is prioritised in the quiz.
    press('.pop-fact .popchip')
    press('.pop-fact .popclose')
    assert run("quizSeen().has('508f')")
    to_hospital(513, 1, 507)
    choose(0, 506)
    assert run("STORY[506].snd") == [['roomtone', .3]]
    read(508)
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    to_hospital(512, 0, 506)
    for n in (504, 503, 501):
        undo(n)
    choose(1, 502)
    assert find('#sheet [data-animal=gull]').count()
    assert 'You set up as the district nurse' in find('#sheet .story').inner_text()
    press('.pop-doc .popchip')
    panel = find('#sheet .pop-doc .poppanel:visible')
    assert run('SOURCES.d10.quote') in panel.inner_text()
    press(panel.locator('.popclose'))
    assert run("PROG.docs.filter(k=>k==='d10').length") == 1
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
    read(504)
    read(505)
    run('HTMLDialogElement.prototype.showModal=undefined')
    choose(0, 506)
    read(508)
    ready()
    assert not find('.folio-open').count()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    assert not errors, errors
    page.close()
    print(width, 'both memories, district routes, quiz and dialog fallback passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
