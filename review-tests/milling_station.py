"""Play Mary’s Antigonish departure with python3 review-tests/milling_station.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Train': [(183, 240), (200, 195), (313, 231), (443, 242), (564, 283)],
    'Blouse and skirt': [(1715, 608), (1791, 473), (1640, 788)],
    'Button boots': [(176, 710), (150, 703), (215, 722), (157, 733)],
    'Wide hat': [(1700, 160), (1559, 195), (1839, 242)],
    'Wool cloth': [(485, 412), (467, 323), (538, 430)],
    'Work boots': [(495, 640), (505, 645), (490, 612)],
    'Flat cap': [(471, 268), (456, 271), (483, 266)],
    'Felt hat': [(849, 301), (839, 297)],
    'Officer': [(1053, 502), (1051, 371), (1155, 476), (1082, 664), (924, 642)],
    'Veil': [(1044, 205), (1021, 202), (986, 218), (966, 262), (1120, 210)],
    'Matron': [(680, 425), (674, 282), (675, 343), (709, 611), (616, 753)],
    'Uniform': [(356, 465), (349, 368), (396, 357)],
    'Puttees and boots': [(360, 652), (318, 619), (352, 707), (314, 694)],
    'Service cap': [(304, 264), (298, 278), (315, 257)],
    'The band': [(1341, 452), (1296, 261)],
    'Sandwiches': [(260, 443), (285, 373), (229, 457)],
    'Station bench': [(1468, 587), (1517, 531), (1432, 571)],
    'A wave': [(1254, 411), (1276, 361), (1634, 498), (1590, 531)],
    'Mary’s bag': [(881, 767), (859, 737), (894, 685)]}
STILL = {'faces, clothes, hands, luggage and band': (0, 210, 1942, 809),
         'Mary’s hat, tree, flags, station and Mother': (930, 0, 1942, 210)}
MOTION = {'smoke': (160, 25, 520, 180), 'cloud': (526, 106, 917, 202),
          'bird': (526, 4, 917, 105)}
EFFECTS = ['station-smoke', 'station-cloud', 'station-flight'] + ['station-beat']*2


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
    scene = fresh.locator('#sheet svg.art[data-clachan="505"]')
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
    art = find('#sheet svg.art[data-clachan="505"]')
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
    ready()
    assert run("SND.playing") == '505'
    assert run('STORY[505].snd') == [['train', .6], ['crowd', .5], ['snare', .3]]
    sound(False, 505)
    assert not run('GAME_AT[505] || CARRY.finds[505] || sourcesAt(505).length')
    assert not find('#sheet .cross, #sheet [data-animal], #sheet [data-tip-off]').count()
    assert not art.locator('animate, animateTransform, .story-lid, .anim-breathe').count()
    assert find('#sheet .story p').all_inner_texts() == run('STORY[505].p')
    assert run("STORY[505].c.map(c=>c[1])") == [506, 507]
    assert art.get_attribute('aria-label') == (
        'Mary lifts a hand to her mother, who holds a hand to her chest. Behind them the matron turns '
        'towards the train, a woman offers a soldier a sandwich and a band plays in the crowd.')
    assert art.get_attribute('data-sky') == 'morning'
    assert art.locator('image').count() == 1
    assert find('#sheet .folio-bar > span').last.text_content() == '19 details'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('.carry-story [data-item=nursePencil]')
    assert 'Mary’s pencil' in find('.carry-story .carry-description').inner_text()
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('505')")
    assert run('[...PACK]') == inventory
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert [s.split('|')[0] for s in notes] == list(SPOTS)
    keys = ['train505', 'blouse', 'wboots', 'wide', 'jacket', 'mboots', 'flatcap', 'felt',
            'officer', 'veil', 'matron', 'tunic', 'puttees', 'peaked']
    for i, key in enumerate(keys):
        if key == 'veil':
            assert all(t in notes[i] for t in ('wears a hat', 'white veil', '2,845', 'bluebirds'))
        else:
            assert notes[i] == run('key=>MTX[key]', key)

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
    assert run('STORY[505].fact') in panel.inner_text()
    press(panel.locator('.popclose'))
    assert not panel.count()

    # Check the fact the book uses. The departure date awaits historical review.
    assert run("quizPool(505).some(x=>x.page==='505' && x.kind==='f' && x.saw)")
    press('#myJourney')
    assert 'Antigonish' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    assert run("storyActivity(505).title") == 'A sandwich for the journey'
    # With WebGL disabled, the optional walk opens in Text view.
    press('.pq-launch')
    body = find('.pq-body')
    assert 'Using text view' in body.inner_text()
    clues = find('.pq-clues button')
    assert clues.all_inner_texts() == ['Band drum', 'Sandwich basket', 'Station bench']
    item, target, hint, reply, where = run('CARRY.uses[505][0]')
    assert (item, target, where) == ('nursePencil', 2, '501')
    pencil = find('.carry-quest [data-item=nursePencil]')
    press(pencil)
    assert hint in body.inner_text()
    press(clues.first)
    assert 'Try another spot' in body.inner_text()
    press(clues.nth(target))
    assert reply in body.inner_text()
    assert 'Used here' in pencil.get_attribute('aria-label')
    assert run("carrySolved.has('505.nursePencil')")
    assert run('[...PACK]') == inventory
    for i, action in enumerate(['Imagine the noise', 'Compare the music with the untouched food',
                                'Think back one night']):
        press(clues.nth(i))
        press(body.get_by_role('button', name=action, exact=True))
    assert '3 of 3 viewpoints explored' in body.inner_text()
    press('.fq-return')
    at(505)
    saved = '[current,trail,[...PACK],[...carrySolved],PROG.docs,PROG.chicks,PROG.forest]'
    state = run(saved)
    page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
    at(505)
    assert run(saved) == state
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    print(width, 'fact, journal, pencil, three viewpoints and saved return passed', flush=True)
    if not run('SND.on'):
        sound(True, 505)
    sound(False, 505)
    choose(0, 506)
    read(508)
    undo(506)
    undo(505)
    choose(1, 507)
    read(508)
    for n in (507, 505, 504, 503, 501):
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

    # Leaving has no ordinary link on these reading pages. Exercise
    # the detached helper and verify that each return preserves the route.
    assert run("CROSS.leaving.m.map(m=>m[0])") == [[4, 7], [205], [246], [505], [529]]
    for source, who in [(4, 'Kirsty'), (7, 'Kirsty'), (205, 'Angus'), (246, 'Angus')]:
        run('n=>go(String(n),false)', source)
        at(source)
        assert run('n=>crossOf(n)[0]', source) == 'leaving'
        assert not find('#sheet .cross').count()
        before = find('#sheet .story').inner_text()
        state = run(saved)
        run("""n=>Array.from(crossBox(n).querySelectorAll('button'))
            .find(b=>b.textContent.includes('Mary')).click()""", source)
        ready()
        assert find('#sheet .story p').all_inner_texts() == run('STORY[505].p')
        assert [n for n, point in art.evaluate(POINTS) if point] == contours
        press('.folio-open')
        assert buttons.all_inner_texts() == list(SPOTS)
        press('.folio-close')
        press(f'#sheet button.primary:has-text("Back to {who}")')
        at(source)
        assert before == find('#sheet .story').inner_text()
        assert state == run(saved)

    # Mary has two entries on this thread. The helper filters out both
    # on her own pages and chooses only the first seen page in each group.
    run("go('529',false)")
    assert not find('#sheet .cross').count()
    assert not run("crossBox(529).innerText.includes('Read Mary')")
    # Both are Mary’s, so this one requires a direct call.
    state = run(saved)
    run("glimpse(505,529,'leaving','Mary')")
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    press('#sheet button.primary:has-text("Back to Mary")')
    at(529)
    assert state == run(saved)
    run("go('505',false)")
    assert run("crossBox(505).querySelectorAll('button').length") == 3
    for target, who in [(4, 'Kirsty'), (7, 'Kirsty'), (205, 'Angus'), (246, 'Angus')]:
        state = run(saved)
        run("([n,name])=>glimpse(n,505,'leaving',name)", [target, who])
        assert find('#sheet .story').inner_text()
        press('#sheet button.primary:has-text("Back to Mary")')
        at(505)
        assert state == run(saved)
    run('HTMLDialogElement.prototype.showModal=undefined')
    run("go('505',false)")
    ready()
    assert not find('.folio-open').count()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    assert not errors, errors
    page.close()
    print(width, 'both branches, Leaving previews, returns and dialog fallback passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
