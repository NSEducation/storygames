"""Check Across the Strait in 245 with python3 review-tests/milling_strait.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Wool coat': [(373, 435), (395, 566), (628, 415), (649, 535), (651, 667), (751, 517)],
    'Brogues': [(69, 689), (132, 749), (146, 713), (171, 665), (231, 724)],
    'Bonnet': [(379, 317), (439, 298), (449, 247), (506, 280)],
    'Linen cap': [(1039, 37), (1011, 99), (996, 154), (1081, 17)],
    'Snood': [(1843, 437), (1876, 473), (1915, 446), (1855, 527), (1924, 574)]}
EAGLE = [(150, 58), (209, 92), (233, 97), (257, 105), (314, 62)]
STILL = {'sky past the eagle': (380, 0, 1942, 183),
         'family and luggage': (335, 183, 1942, 809),
         'boat and brogues': (0, 452, 333, 809),
         'distant vessel and shore': (0, 183, 333, 355)}
MOTION = {'eagle': (86, 5, 365, 168), 'water': (8, 360, 325, 443)}
EFFECTS = ['kinloch-bank', 'kinloch-stroke', 'kinloch-stroke'] + ['harbour-gleam']*12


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

    # Seek out from both a downstroke and a bank to measure the loop
    # boundaries independently. Check the other phases through 7.95 s.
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
        tab.goto(SITE + 'milling-table/#character=angus', timeout=120000)
        return tab

    # No switches or media changes in this fresh context. Every pixel in
    # both views must repeat exactly at zero, eight and sixteen seconds.
    fresh = new_page('no-preference')
    fresh.locator('.class-start').first.press('Enter')
    fresh.wait_for_function('Number(current) === 201')
    fresh.evaluate("go('245',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="245"]')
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
    art = find('#sheet svg.art[data-clachan="245"]')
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

    def eagle(card):
        text = card.inner_text()
        assert all(k in text for k in ('Eagle', 'iolaire', 'YUL-er-uh', 'Kitpu', run('ANIMALS.eagle[4]'))), text
        assert card.locator('a').evaluate_all('aa=>aa.map(a=>a.href)') == [
            'https://www.cainntmomhathar.com/', 'https://mikmaqonline.org/']
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='eagle').length") == 1
        assert run("PROG.chicks.filter(k=>k==='eagle').length") == 1
        assert animal.get_attribute('aria-label') == 'Eagle'

    press('.class-start')
    at(201)
    animal = find('#sheet [data-animal="eagle"]')
    if width == 1366:
        press(animal, 'Space')
        eagle(find('#animalpop'))
        page.keyboard.press('Escape')
    choose(2, 204)
    read(205)
    choose(0, 206)
    read(207)
    choose(1, 209)
    read(210)
    choose(0, 211)
    read(213)
    read(215)
    choose(1, 216)
    choose(0, 217)
    choose(1, 219)
    read(218)
    read(220)
    inventory = run('[...PACK]')
    for i, via in enumerate((221, 222)):
        choose(i, via)
        read(223)
        choose(0, 224)
        undo(223)
        choose(2, 246)
        assert find('#undo').is_hidden()
        assert 'Lachlan' in find('#sheet .story').inner_text()
        press('.mattered button')
        at(223)
        if i:
            saved = '[current,trail,[...PACK],PROG.docs,PROG.chicks]'
            state = run(saved)
            page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
            at(223)
            assert run(saved) == state
        choose(1, 245)
        ready()
        assert run("STORY[245].end") == 'Across the Strait'
        assert run("load(KEY_FOUND, []).filter(n=>n==='Across the Strait').length") == 1
        assert run("placeAll().h.angus.done && !placeLive('angus')")
        assert find('#undo').is_hidden()
        assert run('STORY[245].snd') == [['waves', .5], ['gulls', .4], ['wind', .4]]
        assert not run('sourcesAt(245).length || storyActivity(245) || GAME_AT[245] || CARRY.finds[245] || CARRY.uses[245] || isForestScene(245)')
        assert not find('.pq-launch, .pq-vista, .pq-card, .story-lid, #sheet .anim-breathe, #sheet [data-tip-off]').count()
        assert 'Kate brings the spindle.' in find('#sheet .story').inner_text()
        assert run('crossOf(245)[0]') == 'spindle'
        assert animal.count() == 1 and animal.get_attribute('role') == 'button'
        assert animal.get_attribute('tabindex') == '0'
        assert animal.get_attribute('aria-label') == ('Eagle' if width == 1366 else 'An animal is hiding here')
        assert run('[...PACK]') == inventory
        if not i:
            direct = frame(art)
            press('.mattered button')
            at(223)
            for back in (221, 220):
                undo(back)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()

    sound(True, 245)
    assert run('quietPassage(245) && !SND.playing')
    sound(False, 245)
    assert 'green valley shore in Newfoundland' in art.get_attribute('aria-label')
    assert art.get_attribute('data-sky') == 'morning'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    assert 'Codroy' in find('#sheet').inner_text()
    press('.mapbigbtn')
    assert find('.mapwrap.zoomed').is_visible()
    press('.mapbigbtn')
    press('#sheet button:has-text("Show me on the big map")')
    assert 'Across the Strait' in find('.placeinfo').inner_text()
    assert 'Codroy' in find('.placeinfo').inner_text()
    previous = run('PROG.forest')
    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('245')")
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
    assert notes[-2:] == [
        'Linen cap|A linen cap could be called a mutch. Look at the gathers behind the brim. A cap alone cannot tell us who is married.',
        'Snood|A snood was a ribbon worn around the head. This girl has tied her ribbon on her braid.']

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

    def spots(svg):
        rect = svg.bounding_box()
        for x, y in EAGLE:
            point = (round(rect['x'] + rect['width']*x/1942), round(rect['y'] + rect['height']*y/809))
            assert run("p=>document.elementFromPoint(...p).closest('[data-animal]')?.dataset.animal", list(point)) == 'eagle', point

    spots(art)
    if width == 320:
        press(animal)
        eagle(find('#animalpop'))
        press('#animalpop button')
        ready()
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

    spots(lens)
    assert buttons.last.inner_text() == ('An animal is hiding here' if width == 390 else 'Eagle')
    press(lens.locator('[data-animal=eagle]') if touch else buttons.last)
    eagle(words)
    assert buttons.last.inner_text() == 'Eagle'
    press('.folio-fit')
    assert lens.evaluate('''e=>[...e.querySelectorAll('[id]')].every(n=>n.id.startsWith('study-')) &&
        [...e.querySelectorAll('use')].every(n=>n.href.baseVal.startsWith('#study-') && e.querySelector(n.href.baseVal))''')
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
    for key in ('Space', 'Enter'):
        animal.press(key)
        eagle(find('#animalpop'))
        page.keyboard.press('Escape')
        assert not find('#animalpop').is_visible()
        ready()
    print(width, 'enlargement, zoom and inventory passed', flush=True)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    press('.folio-open')
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    # The centre crop is a perfectly still group of people. Pan left
    # to watch the bay and eagle in both enlarged views.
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
    assert run('STORY[245].note') in panel.inner_text()
    press(panel.locator('.popclose'))
    assert not panel.count()
    assert run("quizData()['245n'][2]") == 'The Codroy Valley in Newfoundland'
    assert run("quizPool(245).some(x=>x.page==='245' && x.kind==='n' && x.saw)")
    press('.ffbtns button:has-text("Fact")')
    assert 'FACT' in find('.ffres').inner_text()
    assert run("PROG.ff['Across the Strait']")
    press('.quizbody .primary')
    for i in range(6):
        assert find('.quizcount').text_content().startswith(f'Question {i+1} of 6')
        press(find('.quizopt').first)
        assert find('.quizsaid').inner_text()
        press('.quizout button.primary')
    assert 'of 6.' in find('.quizq').inner_text()
    press('#sheet button:has-text("Epilogue: 2026")')
    assert 'Peigi' in find('.story').inner_text()
    resume(245)
    press('#myJourney')
    assert 'The Codroy Valley, Newfoundland, 1852' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    at(245)
    assert 'already answered' in find('.ffbox').inner_text()
    assert animal.get_attribute('aria-label') == 'Eagle'
    print(width, 'two routes, Continue, eagle, history, quiz, map, motion and epilogue passed', flush=True)
    press('.mattered button')
    at(223)
    run('HTMLDialogElement.prototype.showModal=undefined')
    choose(1, 245)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    press(animal)
    eagle(find('#animalpop'))
    press('#animalpop button')

    # The normal journey includes 218, which the cross-story helper
    # selects first. Exercise its buttons directly on a fresh profile
    # with 245 as the only seen Angus spindle scene. This helper is not
    # mounted on ordinary story pages.
    page.close()
    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="245"]')
    animal = find('#sheet [data-animal="eagle"]')
    modal = find('dialog.folio[open]')
    words = modal.locator('.folio-text [aria-live]')
    buttons = modal.locator('.folio-tip')
    press('.class-start')
    run("go('245',false)")
    ready()
    press(animal)
    eagle(find('#animalpop'))
    press('#animalpop button')
    for source in (2, 25, 55):
        run("src=>go(String(src),false)", source)
        at(source)
        before = find('#sheet .story').inner_text()
        state = '[current,trail,PROG.seen,load(KEY_FOUND,[])]'
        saved = run(state)
        run("src=>crossBox(String(src)).querySelector('button').click()", source)
        ready()
        assert all(t in find('#sheet .story').inner_text() for t in run('STORY[245].p'))
        assert not find('#sheet .end-name,#sheet .ffbox,#sheet .pop-note,#sheet .pop-doc,#sheet #myJourney').count()
        assert find('#sheet > .place + .art-wrap').evaluate('''wrap=>
            wrap.getBoundingClientRect().top > wrap.previousElementSibling.getBoundingClientRect().bottom''')
        assert [note for note, point in art.evaluate(POINTS) if point] == contours
        assert animal.get_attribute('aria-label') == 'Eagle'
        press(animal)
        eagle(find('#animalpop'))
        press('#animalpop button')
        press('.folio-open')
        assert buttons.all_inner_texts() == list(SPOTS) + ['Eagle']
        for i, note in enumerate(notes):
            press(buttons.nth(i))
            assert words.inner_text() == note.replace('|', ' — ', 1)
        press(buttons.last)
        eagle(words)
        press('.folio-close')
        press('#sheet button.primary:has-text("Back to Kirsty")')
        at(source)
        assert before == find('#sheet .story').inner_text()
        assert saved == run(state)
    run("go('245',false)")
    ready()
    for i in range(3):
        run("i=>crossBox('245').querySelectorAll('button')[i].click()", i)
        press('#sheet button.primary:has-text("Back to Angus")')
        at(245)
    assert not errors, errors
    page.close()
    print(width, 'fallback and spindle previews passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
