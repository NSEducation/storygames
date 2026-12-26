"""Play Mary’s letter route with python3 review-tests/milling_johns_letter.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Letter': [(824, 279), (1030, 309), (883, 391), (757, 442), (652, 531),
               (1095, 520), (1221, 439), (1282, 317), (1290, 378), (1273, 469),
               (1256, 556), (1236, 650), (1198, 734), (947, 670), (554, 689)],
    'Envelope': [(1381, 353), (1575, 283), (1810, 394), (1573, 514), (1345, 398),
                 (1320, 498), (1305, 585), (1277, 639), (1660, 652), (1811, 680)],
    'Service dress hat': [(108, 117), (260, 48), (520, 59), (598, 105), (691, 234),
                          (372, 297), (294, 216), (105, 274), (26, 387), (193, 435),
                          (432, 403), (605, 329)]}
STILL = {'hat': (0, 0, 729, 809), 'letters and desk': (730, 244, 1942, 809)}
MOTION = {'left': (730, 8, 1060, 195), 'right': (1060, 8, 1450, 230)}
EFFECTS = ['letter-dust']*10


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
    fresh.locator('#sheet button.choice:visible').nth(0).press('Enter')
    fresh.wait_for_function('Number(current) === 503')
    fresh.locator('#toast').wait_for(state='hidden')
    for n in (504, 505):
        fresh.locator('#sheet button.primary:has-text("Keep reading")').press('Enter')
        fresh.wait_for_function('n=>Number(current)===n', arg=n)
    fresh.locator('#toast').wait_for(state='hidden')
    fresh.locator('#sheet button.choice:not(.pq-card *):visible').nth(0).press('Enter')
    fresh.wait_for_function('Number(current) === 506')
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="506"]')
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
    art = find('#sheet svg.art[data-clachan="506"]')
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
    choose(0, 506)
    ready()
    assert run("SND.playing") == '506'
    assert run('STORY[506].snd') == [['roomtone', .3]]
    sound(False, 506)
    assert run('GAME_AT[506]') == ['decode']
    assert not run('storyActivity(506) || crossOf(506) || CARRY.finds[506] || sourcesAt(506).length')
    assert not find('#sheet .cross, #sheet [data-animal], #sheet [data-tip-off]').count()
    assert not art.locator('animate, animateTransform, .story-lid, .anim-breathe').count()
    # This branch first encounters the pronunciation guide on the letter.
    paragraphs = run('STORY[506].p')
    paragraphs[-1] = paragraphs[-1].replace('Mi’kmaw', 'Mi’kmaw (say it: MEEG-maw)', 1)
    visible = find('#sheet .story p').all_inner_texts()
    assert visible == paragraphs, visible
    assert run("STORY[506].next") == 508
    assert art.get_attribute('aria-label') == (
        'John’s creased letter lies across an open envelope on a wooden desk. '
        'Mary’s navy blue service dress hat rests beside it.')
    assert art.get_attribute('data-sky') == 'room'
    assert art.locator('image').count() == 1
    assert find('#sheet .folio-bar > span').last.text_content() == '3 details'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('.carry-story [data-item=nursePencil]')
    assert 'Mary’s pencil' in find('.carry-story .carry-description').inner_text()
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('506')")
    assert run('[...PACK]') == inventory
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert [s.split('|')[0] for s in notes] == list(SPOTS)

    assert notes[:2] == run('[MTX.letter506, MTX.envelope]')
    assert 'white veil' in notes[2] and 'wide-brimmed hat' in notes[2]
    assert len(regions) == 3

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
    # Keep the light in view during the zoom.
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
    press('.pop-fact .popchip')
    panel = find('#sheet .pop-fact .poppanel:visible')
    assert run('STORY[506].fact') in panel.inner_text()
    press(panel.locator('.popclose'))
    assert not panel.count()


    # The book tracks the opened fact. This page has no quiz question of its own.
    assert run("quizSeen().has('506f') && !quizPool(506).some(x=>x.page==='506')")
    press('#myJourney')
    assert 'Halifax' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    saved = '[current,trail,[...PACK],[...carrySolved],PROG.docs,PROG.chicks,PROG.forest,PROG.games]'
    state = run(saved)
    press('#sheet button:has-text("John’s coded note")')
    assert find('.gbox').is_visible()
    assert 'A scrap of paper' in find('.gbox').inner_text()
    press('.inkhint')
    assert 'Kirsty' in find('.gbox .hint').inner_text()
    press('.gshiftrow button:last-child')
    press('.gshiftrow button:first-child')
    assert find('.gshift').inner_text() == '0'
    press('#sheet button:has-text("← Back")')
    at(506)
    assert run(saved) == state
    page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
    at(506)
    assert run(saved) == state
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    print(width, 'fact, journal, note controls and saved return passed', flush=True)

    def to_hospital(visit, choice, memory_id):
        for n in (508, 509, 510, 511):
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
        for n in (visit, 511, 510, 509, 508, memory_id, 505):
            undo(n)
        assert not run('walkMemory(514)')

    to_hospital(512, 0, 506)
    choose(1, 507)
    to_hospital(513, 1, 507)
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
