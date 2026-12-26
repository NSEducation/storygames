"""Check the speech in 226 with python3 review-tests/milling_standing_to_speak.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Artwork coordinates. Include both hands separately from the sleeves,
# the edge of the foreground figure and all partly hidden listeners.
SPOTS = {
    'Angus': [(1319, 156), (1352, 118), (1390, 157), (1365, 230), (1351, 410),
              (1244, 475), (1281, 514), (1588, 539), (1612, 560), (1620, 579), (1256, 670), (1380, 699)],
    'Wool coat': [(1216, 289), (1197, 410), (1180, 649), (1458, 262),
                  (1453, 489), (1544, 404), (1571, 483)],
    'Bonnet': [(1328, 40), (1395, 52), (1435, 60)],
    'The neighbour': [(33, 125), (165, 305), (69, 478), (239, 625), (353, 754)],
    'At the bench': [(669, 272), (686, 338), (644, 376), (665, 451), (726, 488), (764, 606)],
    'Conversations': [(319, 200), (312, 311), (325, 401), (449, 227), (422, 295),
                      (523, 291), (564, 370), (435, 452), (666, 616), (738, 723)],
    'Listeners': [(796, 251), (771, 319), (993, 178), (1000, 260), (898, 287),
                  (929, 354), (991, 582), (1070, 552), (892, 649), (1658, 229), (1644, 372)],
    'Brogues': [(914, 760), (938, 739), (942, 782), (959, 778)],
    'Walking stick': [(1782, 290), (1800, 349), (1713, 442), (1719, 491), (1725, 533),
                      (1830, 547), (1894, 749)],
    'Ink': [(533, 739), (519, 773), (556, 792)],
    'Candle': [(427, 613), (436, 675), (423, 716), (452, 767)],
    'Window': [(1095, 98), (1151, 123), (1204, 102), (1144, 232)]}
STILL = {'foreground': (0, 0, 392, 809), 'conversations': (0, 123, 985, 516),
         'coat and cap': (390, 260, 500, 515), 'waistcoats and skirts': (515, 160, 1080, 713),
         'Angus and benches': (696, 0, 1942, 809), 'candle and holder': (388, 587, 499, 809),
         'ink bottle': (501, 724, 576, 809), 'wall sconce': (482, 108, 543, 176)}
MOTION = {'desk flame': (409, 525, 450, 576), 'reflection': (582, 764, 678, 804),
          'wall flame': (503, 73, 525, 98)}


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == ['petition-gleam', 'petition-wick', 'petition-wick'], names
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
    for t in (0, 0, *phases, 8000, 16000):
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
        current = frame(svg)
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
    fresh.evaluate("go('226',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="226"]')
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
    art = find('#sheet svg.art[data-clachan="226"]')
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
            assert run('SND.playing') == str(target)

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
    for i in (0, 1):
        choose(i, 216)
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
            press('.fq-return')
            at(224)
            assert find('.pq-launch').is_visible()

        choose(1, 226)
        ready()
        passage = find('#sheet .story').inner_text()
        assert all(word in passage for word in [
            'Your knees are shaking.', 'About eight thousand sheep', 'a landlord who called it a kindness',
            'Half the room is angry.', 'with fewer names', 'The next week, a Mi’kmaw man',
            'It is their fight. He is asking you to be a witness.'])
        assert run('STORY[226].c') == [['Write the letter', 241], ['Say you will think about it', 240]]
        assert not run('storyActivity(226) || GAME_AT[226]')
        assert not find('.pq-launch, .pq-vista, .pq-card').count()
        assert art.count() == 1
        assert not art.locator('.story-lid, .anim-breathe, [data-tip-off], [data-animal]').count()
        assert run('[...PACK]') == inventory
        if not i:
            direct = frame(art)
            for back in [224, 223, 221, 220, 218, 217, 216, 215]:
                undo(back)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()

    assert run('STORY[226].snd') == [['crowd', 0.4]]
    assert not run('GAME.search[226] || CARRY.finds[226] || CARRY.uses[226] || RECIPE_AT[226] || crossOf(226) || SCENE_IMG[226]')
    assert run("SND.playing === '226'")
    sound(False, 226)
    assert all(word in art.get_attribute('aria-label') for word in ['Angus', 'schoolhouse', 'stand'])
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'Whycocomagh, 1855' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    press('.ha-launch')
    assert find('dialog.history-atlas svg').first.is_visible()
    press('dialog.history-atlas button:has-text("Close")')

    press(find('.story .term').first)
    assert 'puh-TISH-un' in find('#wordpop').inner_text()
    page.keyboard.press('Escape')
    assert not find('#wordpop').is_visible()
    document('d4')
    assert run("SOURCES.d4.who === 'archives' && SOURCES.d4.at.join() === '225,226'")
    assert run("PROG.docs.includes('d4')")
    ready()
    playback(art, False)
    print(width, 'both approaches, map, history, equipment, documents and portrait passed', inventory, flush=True)

    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    picture = art.locator('image').first.get_attribute('href')
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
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
    print(width, 'enlargement, zoom and inventory passed', flush=True)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    check_motion(art)
    press('.folio-open')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)

    check_motion(lens)
    press('.folio-close')
    ready()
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

    forest = run('pickForestKnow(226)')
    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory
    assert run("k=>PROG.forest.includes(k) && SEARCHED.has('226')", forest)
    assert run('k=>FOREST_KNOW[k][1]', forest) in find('.fknow').inner_text()

    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved], PROG.words, PROG.forest, PROG.games, PROG.docs]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(226)
    ready()
    assert run(state) == saved and search.is_disabled()
    print(width, 'motion, Search, clues, evidence, recording and saved progress passed', inventory, flush=True)


    undo(224)
    choose(2, 227)
    assert 'Kate is spinning' in find('#sheet .story').inner_text()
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

    run("go('224',false)")
    run("HTMLDialogElement.prototype.showModal=undefined")
    choose(1, 226)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    for i, n, title, phrase in [(0, 241, 'The Petition', 'Kate makes you copy it out again'),
                                (1, 240, 'Whose Are We?', 'teaches them to read it')]:
        if i:
            run("go('224',false)")
            choose(1, 226)
        choose(i, n)
        assert find('#undo').is_hidden()
        assert run('STORY[current].end') == title
        assert phrase in find('#sheet .story').inner_text()
        assert 'We’koqma’q' in find('#sheet').inner_text()
    assert not errors, errors
    print(width, 'three replies, Who wrote this?, fallback and both endings passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
