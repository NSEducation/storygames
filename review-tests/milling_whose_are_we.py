"""Check Whose Are We? in 240 with python3 review-tests/milling_whose_are_we.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Log house': [(1864, 48), (1854, 201), (1902, 407), (1888, 615), (1337, 119)],
    'Wool coat': [(1161, 458), (1230, 394), (1267, 273), (1114, 389), (1256, 565)],
    'Brogues': [(850, 745), (910, 737), (930, 698), (969, 720), (989, 746)],
    'Linen cap': [(1482, 43), (1554, 61), (1593, 102), (1604, 167), (1592, 196)],
    'Snood': [(449, 179), (417, 213), (415, 274), (403, 308)]}
GULL = [(777, 82), (792, 108), (842, 107), (875, 110), (903, 77)]
# On the 340 px wide image x=165 rounds down to the last pixel of
# grass. Keep a separate guard on the hem and the raised shoe.
STILL = {'blue skirt': (123, 488, 325, 554),
         'hem and shoes': (178, 540, 325, 684),
         'seat, Kate, Angus, house and book': (1000, 0, 1942, 809),
         'hands, legs, shoes, fence, sheep and shadows': (178, 350, 1942, 809),
         'both grandchildren, hair and ribbon': (0, 158, 588, 522)}
MOTION = {'gull': (697, 7, 987, 190), 'lake': (600, 259, 806, 314),
          'grass': (4, 566, 164, 750)}
EFFECTS = ['hector-glide', 'gull-beat', 'gull-beat', 'backland-grass'] + ['harbour-gleam']*5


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
    phases = (300, 600, 920, 1320, 1700, 1920, 2250, 3100, 4000, 5300, 5900, 6690, 7350, 7950)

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

    for t in (0, 0, *phases, 8000, 16000):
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
    fresh.evaluate("go('240',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="240"]')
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
    art = find('#sheet svg.art[data-clachan="240"]')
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

    def document(key):
        assert run('sourcesAt(current).map(s=>s[0])') == [key]
        press('#sheet .pop-doc .popchip')
        popup = find('#sheet .poppanel:visible')
        for text in run('k=>[SOURCES[k].doc, SOURCES[k].quote, SOURCES[k].plain]', key):
            assert text in popup.inner_text(), text
        press(popup.locator('.popclose'))
        assert not popup.count()

    def gull(card):
        text = card.inner_text()
        assert all(k in text for k in ('Herring gull', 'faoileag', 'FOO-lak', run('ANIMALS.gull[4]'))), text
        assert card.locator('a').get_attribute('href') == 'https://www.cainntmomhathar.com/'
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='gull').length") == 1
        assert run("PROG.chicks.filter(k=>k==='gull').length") == 1
        assert animal.get_attribute('aria-label') == 'Herring gull'

    press('.class-start')
    at(201)
    animal = find('#sheet [data-animal="gull"]')
    choose(2, 204)
    read(205)
    if width == 1366:
        press(animal, 'Space')
        gull(find('#animalpop'))
        page.keyboard.press('Escape')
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
        choose(1, 226)
        assert 'He is asking you to be a witness.' in find('#sheet .story').inner_text()
        document('d4')
        if i:
            saved = '[current,trail,[...PACK],PROG.docs,PROG.chicks]'
            state = run(saved)
            page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
            at(226)
            assert run(saved) == state
        choose(0, 241)
        assert find('#undo').is_hidden()
        assert 'Kate makes you copy it out again' in find('#sheet .story').inner_text()
        assert 'We’koqma’q' in find('#sheet').inner_text()
        assert run("LEARN.ff[STORY[241].end][1] && !sourcesAt(241).length")
        assert run("quizData()['241n'][2]") == 'They sent many petitions'
        assert not animal.count()
        press('.mattered button')
        at(226)
        choose(1, 240)
        ready()
        assert run("STORY[240].end") == 'Whose Are We?'
        assert run("load(KEY_FOUND, []).filter(n=>n==='Whose Are We?').length") == 1
        assert run("placeAll().h.angus.done && !placeLive('angus')")
        assert find('#undo').is_hidden()
        assert run('STORY[240].snd') == [['birds', .4], ['crickets', .4]]
        assert not run('storyActivity(240) || GAME_AT[240] || CARRY.finds[240] || CARRY.uses[240] || isForestScene(240)')
        assert not find('.pq-launch, .pq-vista, .pq-card, .story-lid, #sheet .anim-breathe, #sheet [data-tip-off]').count()
        assert 'teaches them to read it' in find('#sheet .story').inner_text()
        assert 'whose home this has been for thousands of years, and still is' in find('#sheet .story').inner_text()
        assert animal.count() == 1 and animal.get_attribute('role') == 'button'
        assert animal.get_attribute('tabindex') == '0'
        assert animal.get_attribute('aria-label') == ('Herring gull' if width == 1366 else 'An animal is hiding here')
        assert run('[...PACK]') == inventory
        if not i:
            direct = frame(art)
            press('.mattered button')
            at(226)
            undo(224)
            choose(2, 227)
            read(242)
            assert find('#sheet [data-animal="fox"]').count() == 1
            press('.mattered button')
            at(224)
            choose(0, 225)
            read(248)
            press('.mattered button')
            at(224)
            for back in (223, 221, 220):
                undo(back)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()

    sound(True, 240)
    assert run('quietPassage(240) && !SND.playing')
    sound(False, 240)
    assert 'sitting outside a log house' in art.get_attribute('aria-label')
    assert art.get_attribute('data-sky') == 'dusk'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusOld'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    assert 'We’koqma’q' in find('#sheet').inner_text()
    press('.mapbigbtn')
    assert find('.mapwrap.zoomed').is_visible()
    press('.mapbigbtn')
    press('#sheet button:has-text("Show me on the big map")')
    assert 'Whose Are We?' in find('.placeinfo').inner_text()
    assert 'We’koqma’q' in find('.placeinfo').inner_text()
    previous = run('PROG.forest')
    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('240')")
    assert run('[...PACK]') == inventory and run('PROG.forest') == previous
    assert not find('.fknow').count()
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    for key in ['coatCB', 'brogue', 'logCB', 'kertch', 'snood']:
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

    def spots(svg):
        rect = svg.bounding_box()
        for x, y in GULL:
            point = (round(rect['x'] + rect['width']*x/1942), round(rect['y'] + rect['height']*y/809))
            assert run("p=>document.elementFromPoint(...p).closest('[data-animal]')?.dataset.animal", list(point)) == 'gull', point

    spots(art)
    if width == 320:
        press(animal)
        gull(find('#animalpop'))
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
    assert buttons.last.inner_text() == ('An animal is hiding here' if width == 390 else 'Herring gull')
    press(lens.locator('[data-animal=gull]') if touch else buttons.last)
    gull(words)
    assert buttons.last.inner_text() == 'Herring gull'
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
        gull(find('#animalpop'))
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
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '200%'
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

    document('d9')
    assert run("SOURCES.d9.at.join() === '220,240' && PROG.docs.includes('d9')")
    assert run('LEARN.timeline.filter(t=>t[2].includes(240)).map(t=>t[0])') == ['1830', '1841', '1845', '1864']
    history = find('#sheet .pop-note .popchip')
    assert history.count() == 2
    for i, key in enumerate(('hnote', 'note')):
        press(history.nth(i))
        panel = find('#sheet .pop-note .poppanel:visible')
        assert run('k=>STORY[240][k]', key) in panel.inner_text()
        press(panel.locator('.popclose'))
        assert not panel.count()
    assert run("quizPool(240).filter(x=>x.page==='240').map(x=>[x.kind,x.q[2],x.saw])") == [
        ['h', False, False], ['n', True, True]]
    press('.ffbtns button:has-text("Fiction")')
    assert 'FICTION' in find('.ffres').inner_text()
    assert run("PROG.ff['Whose Are We?']")
    press('.quizbody .primary')
    for i in range(6):
        assert find('.quizcount').text_content().startswith(f'Question {i+1} of 6')
        press(find('.quizopt').first)
        assert find('.quizsaid').inner_text()
        press('.quizout button.primary')
    assert 'of 6.' in find('.quizq').inner_text()
    press('#sheet button:has-text("Epilogue: 2026")')
    assert 'Peigi' in find('.story').inner_text()
    resume(240)
    press('#myJourney')
    assert 'The back land, 1860s' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    at(240)
    assert 'already answered' in find('.ffbox').inner_text()
    assert animal.get_attribute('aria-label') == 'Herring gull'
    print(width, 'two routes, Continue, gull, history, quiz, map, motion and epilogue passed', flush=True)
    press('.mattered button')
    at(226)
    run('HTMLDialogElement.prototype.showModal=undefined')
    choose(1, 240)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    press(animal)
    gull(find('#animalpop'))
    press('#animalpop button')

    # The cross-story view exists separately from the ending. Verify that
    # returning leaves the original story, choices and endings in place.
    page.reload(timeout=120000)
    for source, who in [(504, 'Mary'), (40, 'Kirsty')]:
        run("src=>go(String(src),false)", source)
        at(source)
        before = find('#sheet .story').inner_text()
        state = '[current,trail,PROG.seen,load(KEY_FOUND,[])]'
        saved = run(state)
        run("src=>glimpse('240',String(src),'language','Angus')", source)
        ready()
        assert all(t in find('#sheet .story').inner_text() for t in run('STORY[240].p'))
        assert not find('#sheet .end-name,#sheet .ffbox,#sheet .pop-note,#sheet .pop-doc,#sheet #myJourney').count()
        assert find('#sheet > .place + .art-wrap').evaluate('''wrap=>
            wrap.getBoundingClientRect().top > wrap.previousElementSibling.getBoundingClientRect().bottom''')
        assert [note for note, point in art.evaluate(POINTS) if point] == contours
        assert animal.get_attribute('aria-label') == 'Herring gull'
        press(animal)
        gull(find('#animalpop'))
        press('#animalpop button')
        press('.folio-open')
        assert buttons.all_inner_texts() == list(SPOTS) + ['Herring gull']
        for i, note in enumerate(notes):
            press(buttons.nth(i))
            assert words.inner_text() == note.replace('|', ' — ', 1)
        press(buttons.last)
        gull(words)
        press('.folio-close')
        press(f'#sheet button.primary:has-text("Back to {who}")')
        at(source)
        assert before == find('#sheet .story').inner_text()
        assert saved == run(state)
    assert not errors, errors
    page.close()
    print(width, 'fallback, reload and both language previews passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
