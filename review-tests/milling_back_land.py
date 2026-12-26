"""Check Back Land in 242 with python3 review-tests/milling_back_land.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Angus': [(452, 68), (498, 129), (515, 169), (457, 196), (450, 440), (486, 493),
              (675, 273), (706, 311), (689, 327)],
    'Wool coat': [(381, 186), (322, 250), (272, 349), (329, 388), (370, 378),
                  (224, 478), (230, 566), (528, 234), (560, 293), (620, 287)],
    'Brogues': [(508, 738), (535, 716), (540, 771), (580, 770), (631, 710),
                (687, 689), (735, 732), (763, 738)],
    'Field stone': [(95, 576), (121, 682), (342, 644), (374, 699)],
    'Walking stick': [(700, 375), (731, 478), (751, 533), (793, 672), (813, 737)],
    'Log house': [(1333, 452), (1375, 370), (1430, 395), (1473, 467), (1550, 469), (1580, 431)],
    'Barn': [(1660, 451), (1718, 379), (1799, 427), (1849, 462), (1890, 446)],
    'Rails': [(798, 472), (877, 484), (955, 501), (1071, 513), (1175, 534), (1392, 565)],
    'Lake': [(884, 325), (975, 346), (1025, 370), (1214, 317), (1328, 318), (1521, 281)],
    'Woods': [(892, 244), (1002, 267), (1254, 245), (853, 402), (931, 421), (1206, 446)]}
FOX = [(1560, 630), (1640, 566), (1673, 583), (1701, 630), (1735, 530), (1752, 554)]
STILL = {'Angus, clothes, stick and stone': (0, 0, 748, 809),
         'lower stick': (738, 310, 846, 809),
         'fox and buildings': (1295, 324, 1942, 809),
         'hills, woods, water and fence': (0, 195, 1942, 550),
         'field stones and shadows': (0, 704, 1942, 809)}
MOTION = {'birds': (760, 68, 1330, 180), 'wisp': (1340, 0, 1810, 100),
          'grass': (858, 555, 1190, 675)}


def check_motion(svg, resumed=False):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == ['backland-grass', 'backland-sky', 'backland-wisp', 'field-wing', 'field-wing', 'field-wing'], names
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

    def capture(t, warm=False):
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
        if warm or t % 8000 == 0:
            svg.page.wait_for_timeout(160 if warm else 140)
        return frame(svg), state

    if resumed:
        # A direct seek to zero after restoring playback can retain a
        # previous wing position in Chromium. Draw the approach to the
        # seam, including both wing angles, before measuring the loop.
        for t in (2000, 4000, 7050, 7950):
            capture(t, warm=True)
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
    fresh.evaluate("go('242',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="242"]')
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
    art = find('#sheet svg.art[data-clachan="242"]')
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

    def activity():
        press('#sheet .gamelink')
        assert find('.gbox').is_visible()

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

    press('.class-start')
    at(201)
    if width != 320:
        press(search)
        assert run("PACK.has('netTwine')")
    if width == 1366:
        choose(0, 202)
        press(search)
        assert run("PACK.has('knife')")
    else:
        choose(2, 204)
    read(205)
    choose(0, 206)
    read(207)
    choose(1, 209)

    def fox(card):
        text = card.inner_text()
        assert all(k in text for k in ('Red fox', 'madadh-ruadh', 'MAT-ugh ROO-ugh', 'red dog', 'hens')), text
        assert card.locator('a').get_attribute('href') == 'https://www.cainntmomhathar.com/'
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='fox').length") == 1
        assert run("PROG.chicks.filter(k=>k==='fox').length") == 1
        assert animal.get_attribute('aria-label') == 'Red fox'

    animal = find('#sheet [data-animal="fox"]')
    if width == 1366:
        press(animal, 'Space')
        fox(find('#animalpop'))
        page.keyboard.press('Escape')
        assert not find('#animalpop').is_visible()
    read(210)
    if width == 1366:
        press(search)
        assert run("PACK.has('woodChalk')")
    if width == 390:
        choose(0, 211)
    else:
        choose(1, 212)
        activity()
        press('.mcard')
        assert find('.mcard.up').count() == 1
        resume(212)
        choose(1, 214)
        press('[data-glint=g3]')
        press('#sheet .secret')
        assert run("PROG.visited.includes('sA2') && PROG.secrets.includes('sA2')")
        at(214)
        press('#sheet button:has-text("Return to the story")')
        at(214)
        if width == 1366:
            press(search)
            assert run("PACK.has('basket')")
    read(213)
    if width == 1366:
        press(search)
        assert run("PACK.has('board')")
    read(215)
    inventory = run('[...PACK]')
    for route in (0, 1):
        i = route
        choose(i, 216)
        if not i:
            choose(1, 247)
            assert find('#undo').is_hidden()
            press('.mattered button')
            at(216)
        choose(0, 217)
        choose(i, 219 if i else 218)
        if i:
            read(218)
        read(220)
        assert 'three children' in find('#sheet .story').inner_text()
        choose(i, 222 if i else 221)
        paragraph = find('#sheet .story').inner_text()
        if i:
            assert 'Kate agrees, and then measures the meal herself' in paragraph
            assert 'the settlers have cut down the woods where they used to hunt' in paragraph
        else:
            assert 'forty miles' in paragraph and 'We’koqma’q' not in paragraph

        read(223)
        assert 'Kate looks at you' in find('#sheet .story').inner_text()
        if not i:
            for alternate in (245, 246):
                choose(alternate - 244, alternate)
                assert find('#undo').is_hidden()
                press('.mattered button')
                at(223)
        choose(0, 224)

        assert 'Mi’kmaq have sent a petition' in find('#sheet .story').inner_text()
        assert run('STORY[224].c.map(c=>c[1])') == [225, 226, 227]
        if i:
            for j, word in enumerate(['ree-ZURV', 'puh-TISH-un']):
                press(find('.story .term').nth(j))
                assert word in find('#wordpop').inner_text()
                page.keyboard.press('Escape')
                assert not find('#wordpop').is_visible()
            press('#sheet .popchip')
            popup = find('#sheet .poppanel:visible')
            assert run('STORY[224].hnote') in popup.inner_text()
            press(popup.locator('.popclose'))
            assert not popup.count()
            document('d2')
            assert find('.pq-vista img').evaluate('e=>e.complete && e.naturalWidth===640')
            assert 'Whose voice is missing?' in find('.pq-card').inner_text()
            sound(True, 224)
            press('.pq-launch')
            body = find('.pq-body')
            assert 'Using text view' in body.inner_text()
            press('.fq-hint')
            clues = find('.pq-clues button')
            labels = ['Mi’kmaw petition', 'Settler petition', 'The neighbour’s claim']
            assert clues.all_inner_texts() == labels
            recipes = run('CARRY.uses[224]')
            assert [(v[0], v[1], v[4]) for v in recipes] == [('basket', 2, '214'), ('netTwine', 1, '201')]
            for item, stop, task, reply, _ in recipes:
                slot = find(f'.carry-quest [data-item="{item}"]')
                if item not in inventory:
                    assert slot.count() == 0
                    continue
                press(slot)
                assert task in body.inner_text()
                press(clues.nth(stop))
                assert reply in body.inner_text()
                assert 'Used here' in slot.get_attribute('aria-label')
                assert run("key=>carrySolved.has('224.'+key)", item)
            assert '0 of 3 viewpoints' in body.inner_text() and run('[...PACK]') == inventory
            with page.expect_response(SITE + 'audio/bsb-0164.ogg') as recording:
                press(clues.first)
            assert recording.value.ok
            actions = ['Recall the Mi’kmaw petition', 'Compare the two requests', 'Ask why he wants Angus to sign']
            for i, name in enumerate(actions):
                if i:
                    press(clues.nth(i))
                press(body.get_by_role('button', name=name, exact=True))
            assert '3 of 3 viewpoints explored' in body.inner_text()
            assert 'The petition calls for protection' in body.inner_text()
            assert 'Settler neighbour' in body.inner_text()
            evidence = find('.pq-evidence')
            for i, text in enumerate(['who has the authority', 'Need does not create entitlement']):
                press(evidence.nth(i))
                press(find('.pq-answer .choice:visible').nth(i))
                assert text in body.inner_text()
                assert labels[i] in find('.pq-evidence-line').inner_text()
                assert 'What evidence or voice is missing' in body.inner_text()
            press('.pq-talk')
            for index, expected in enumerate(['before settlers cut down', 'want settlers to stop']):
                press(find('.pq-ask').nth(index))
                response = find('.pq-reply').inner_text()
                press('.pq-follow')
                assert expected in response + find('.pq-reply').inner_text()
                press('.pq-again' if not index else '.pq-back')
            press('.fq-return')
            at(224)
            assert find('.pq-launch').is_visible()

        choose(2, 227)

        assert not search.count() and not find('.pq-launch,.pq-vista').count()
        assert not run("SND.playing || storyActivity(227)")
        assert 'promise to remember who helped' in find('#sheet .story').inner_text()
        if route:
            assert run("placeLive('angus').at") == '227'
            state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved], PROG.words, PROG.forest, PROG.games, PROG.docs]'
            saved = run(state)
            page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
            at(227)
            assert run(state) == saved
        read(242)
        ready()
        assert run('STORY[242].end') == 'Back Land'
        assert run("load(KEY_FOUND, []).filter(n=>n==='Back Land').length") == 1
        assert run("placeAll().h.angus.done && !placeLive('angus')")
        assert run('STORY[242].snd') == [['wind', .4], ['crickets', .3]]
        assert run('sourcesAt(242)') == []
        assert not run('storyActivity(242) || GAME_AT[242] || CARRY.finds[242] || CARRY.uses[242] || isForestScene(242)')
        assert not find('.pq-launch, .pq-vista, .pq-card, .story-lid, #sheet .anim-breathe, #sheet [data-tip-off]').count()
        assert find('#undo').is_hidden()
        assert 'your grandson asks you' in find('#sheet .story').inner_text()
        assert 'I could have said something, and didn’t.' in find('#sheet .story').inner_text()
        assert animal.count() == 1 and animal.get_attribute('role') == 'button'
        assert animal.get_attribute('aria-label') == ('Red fox' if width == 1366 else 'An animal is hiding here')
        assert run('[...PACK]') == inventory
        if not route:
            direct = frame(art)
            press('.mattered button')
            at(224)
            for back in [223, 221, 220, 218, 217, 216, 215]:
                undo(back)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()

    if not run('SND.on'):
        sound(True, 242)
    # The old metadata mentions wind and crickets, but the playback engine
    # silences endings. There is no local recording for this page or fox.
    assert run('SND.on && quietPassage(242) && !SND.playing && !SCENE_RECORDINGS[242] && !BIRD_RECORDINGS.fox')
    sound(False, 242)
    assert 'sitting alone on a stone' in art.get_attribute('aria-label')
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusOld'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'The back land, many years later' in find('.jr-entry').first.inner_text()
    press('.jr-menu button:has-text("People")')
    assert 'Kate' in find('.jr-content').inner_text()
    press('.jr-menu button:has-text("Field book")')
    assert 'Mi’kmaw petition' in find('.jr-content').inner_text()
    press('.jr-menu button:has-text("Documents")')
    assert find('.jr-entry').count()
    press('.jr-close')
    press('.ha-launch')
    assert find('dialog.history-atlas svg').first.is_visible()
    press('.ha-menu button:has-text("Compare pictures")')
    assert find('.ha-pair img').evaluate_all('imgs=>imgs.length===2 && imgs.every(i=>i.naturalWidth)')
    press('.ha-compare button:has-text("Enlarge photograph")')
    press('.ha-compare button:has-text("Show both pictures")')
    press('dialog.history-atlas button:has-text("Close")')
    assert 'We’koqma’q' in find('#sheet').inner_text()
    press('.mapbigbtn')
    assert find('.mapwrap.zoomed').is_visible()
    press('.mapbigbtn')
    press('#sheet button:has-text("Show me on the big map")')
    assert 'Back Land' in find('.placeinfo').inner_text()
    assert 'We’koqma’q' in find('.placeinfo').inner_text()
    previous = run('PROG.forest')
    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('242')")
    assert run('[...PACK]') == inventory and run('PROG.forest') == previous
    assert not find('.fknow').count()
    ready()
    playback(art, False)
    print(width, 'two routes, four endings, Continue, portrait, map, archive, inventory', inventory, flush=True)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    for key in ['coatCB', 'brogue', 'logCB']:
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
        for x, y in FOX:
            point = (round(rect['x'] + rect['width']*x/1942), round(rect['y'] + rect['height']*y/809))
            assert run("p=>document.elementFromPoint(...p).closest('[data-animal]')?.dataset.animal", list(point)) == 'fox', point

    spots(art)
    if width == 320:
        press(animal)
        fox(find('#animalpop'))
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
    assert buttons.last.inner_text() == ('An animal is hiding here' if width == 390 else 'Red fox')
    press(lens.locator('[data-animal=fox]') if touch else buttons.last)
    fox(words)
    assert buttons.last.inner_text() == 'Red fox'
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
        fox(find('#animalpop'))
        page.keyboard.press('Escape')
        assert not find('#animalpop').is_visible()
        ready()
    print(width, 'enlargement, zoom and inventory passed', flush=True)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    check_motion(art, resumed=True)
    press('.folio-open')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)

    check_motion(lens, resumed=True)
    press('.folio-close')
    ready()
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == on
        playback(art, on)
    check_motion(art, resumed=True)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    playback(art, False)


    press('#sheet .pop-note .popchip')
    history = find('#sheet .pop-note .poppanel:visible')
    assert run('STORY[242].note') in history.inner_text()
    assert 'Many said nothing.' in history.inner_text()
    press(history.locator('.popclose'))
    assert not history.count()
    assert run('PATH_QUESTIONS.angus') in find('.reflection').inner_text()
    press('.ffbtns button:has-text("Fiction")')
    assert 'FICTION' in find('.ffres').inner_text()
    assert run("PROG.ff['Back Land']")
    press('.quizbody .primary')
    for i in range(6):
        count = find('.quizcount').text_content()
        assert count.startswith(f'Question {i+1} of 6'), count
        press(find('.quizopt').first)
        assert find('.quizsaid').inner_text()
        # Feedback can also contain glossary buttons.
        press('.quizout button.primary')
    assert 'of 6.' in find('.quizq').inner_text()
    press('#sheet button:has-text("Watch the journeys")')
    press('.vctrl button:has-text("Next")')
    assert 'part 2' in find('.place').first.inner_text()
    press('#sheet button:has-text("Close the map")')
    at(242)
    press('#sheet button:has-text("Epilogue: 2026")')
    assert 'Peigi' in find('.story').inner_text()
    resume(242)
    press('#myJourney')
    assert 'The back land, many years later' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    at(242)
    press('#sheet button:has-text("Put it in order")')
    assert find('.gorder').is_visible()
    resume(242)
    assert run("load(KEY_FOUND, []).filter(n=>n==='Back Land').length") == 1
    assert 'already answered' in find('.ffbox').inner_text()
    assert animal.get_attribute('aria-label') == 'Red fox'
    print(width, 'fox, motion controls, history, quiz, timeline, epilogue and returns passed', flush=True)
    press('.mattered button')
    at(224)
    choose(1, 226)
    assert 'It is their fight. He is asking you to be a witness.' in find('#sheet .story').inner_text()
    document('d4')
    assert run("SOURCES.d4.who === 'archives' && SOURCES.d4.at.join() === '225,226'")
    assert run("PROG.docs.includes('d4')")
    forest = run('pickForestKnow(226)')
    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory
    assert run("k=>PROG.forest.includes(k) && SEARCHED.has('226')", forest)
    assert run('k=>FOREST_KNOW[k][1]', forest) in find('.fknow').inner_text()

    undo(224)
    choose(0, 225)
    assert 'That is why.' in find('#sheet .story').inner_text()
    document('d4')
    # Play all six randomized questions using the game's actual document
    # excerpts. Check the attribution even when a different answer is chosen.
    activity()
    assert 'Who wrote this?' in find('#sheet h1').inner_text()
    for i in range(6):
        quote = find('.gquote').inner_text()[1:-1]
        source = run('q=>Object.values(SOURCES).find(s=>s.quote===q)', quote)
        choices = find('.gopts button')
        assert choices.count() == 4
        if source['who'] == 'archives':
            press(choices.filter(has_text='Nova Scotia Archives'))
            assert 'Right!' in find('.gbox').inner_text()
        else:
            press(choices.nth(i % 4))
        assert source['doc'] in find('.gbox').inner_text()
        press('.gnext')
    assert run("PROG.games.includes('who')")
    assert 'You matched' in find('.gwin').inner_text()
    resume(225)
    read(248)
    assert find('#undo').is_hidden()
    assert 'whole table comes in on the chorus' in find('#sheet .story').inner_text()
    activity()
    before = find('.gotext').all_inner_texts()
    press(find('.gomove').first.locator('button').nth(1))
    assert find('.gotext').all_inner_texts()[:2] == before[:2][::-1]
    press('.gbox button:has-text("Check my order")')
    assert find('.gorder .ok, .gorder .bad').count() == len(before)
    resume(248)

    # Keep reading from 225 to 248 adds no choice to RUNPATH.
    press('.mattered button')
    at(224)
    for i, n, title, phrase in [(0, 241, 'The Petition', 'Kate makes you copy it out again'),
                                (1, 240, 'Whose Are We?', 'teaches them to read it')]:
        if i:
            press('.mattered button')
            at(226)
        else:
            choose(1, 226)
        choose(i, n)
        assert find('#undo').is_hidden()
        assert run('STORY[current].end') == title
        assert phrase in find('#sheet .story').inner_text()
        assert 'We’koqma’q' in find('#sheet').inner_text()
    assert not errors, errors

    assert len(run('load(KEY_FOUND, [])')) == 7
    press('.mattered button')
    at(226)
    undo(224)
    run('HTMLDialogElement.prototype.showModal=undefined')
    choose(2, 227)
    read(242)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    press(animal)
    fox(find('#animalpop'))
    press('#animalpop button')
    if touch:
        press('#sheet button:has-text("Try a different path as Angus")')
        at(201)
    else:
        press('#sheet button:has-text("Back to the title page")')
        assert run('current') is None
    assert not errors, errors
    print(width, 'all seven endings, choices, equipment, Who wrote this?, fallback and replay passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
