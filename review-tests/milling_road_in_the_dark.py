"""Check the silent walk in 227 with python3 review-tests/milling_road_in_the_dark.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Artwork coordinates. Check the pale cuffs separately from the coat,
# both feet and the turns of the road behind and in front of the lantern.
SPOTS = {
    'Angus': [(1240, 90), (1252, 119), (1287, 103), (1306, 121), (1283, 144),
              (1279, 185), (1272, 309), (1262, 439), (1232, 588), (1308, 608)],
    'Wool coat': [(1175, 185), (1146, 269), (1160, 310), (1206, 383), (1158, 509),
                  (1368, 208), (1404, 293), (1361, 387), (1390, 491)],
    'Bonnet': [(1240, 52), (1278, 35), (1294, 49), (1316, 45)],
    'Brogues': [(1238, 722), (1243, 753), (1266, 761), (1302, 680), (1312, 707), (1326, 721)],
    'Pockets': [(1169, 363), (1185, 352), (1172, 378), (1374, 352), (1391, 362), (1397, 374)],
    'Lantern': [(848, 535), (857, 573), (820, 645), (876, 639), (853, 676), (863, 709)],
    'The road': [(300, 481), (348, 514), (494, 552), (686, 579), (974, 636),
                 (1109, 706), (1497, 723), (1743, 763)],
    'Woodland': [(809, 150), (941, 126), (910, 354), (720, 337), (1032, 441),
                 (1720, 258), (1824, 314), (1633, 481)],
    'Lake': [(375, 377), (409, 381), (475, 383), (493, 378)],
    'Moonlight': [(523, 72), (505, 57), (555, 87)]}
STILL = {'Angus, the forest and shadows': (1084, 0, 1942, 809),
         'moon': (455, 19, 585, 114), 'lake': (323, 357, 524, 411),
         'road and trees': (0, 208, 797, 809), 'lantern handle and top': (800, 511, 899, 616),
         'candle and base': (801, 672, 896, 729)}
MOTION = {'needles': (78, 0, 310, 111), 'cloud': (281, 122, 603, 192),
          'star': (324, 57, 338, 71), 'second star': (627, 14, 641, 28),
          'flame': (841, 625, 864, 664), 'pool': (901, 690, 1065, 752)}


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == ['petition-gleam', 'petition-wick', 'road-bough', 'road-cloud', 'road-star', 'road-star'], names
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
    fresh.evaluate("go('227',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="227"]')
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
    art = find('#sheet svg.art[data-clachan="227"]')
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

        choose(2, 227)
        ready()
        passage = find('#sheet .story').inner_text()
        assert all(word in passage for word in [
            'You say nothing.', 'your hands in your pockets', 'The petition goes to Halifax',
            'Yours is not there.', 'At home, Kate is spinning.', 'promise to remember who helped',
            'You don’t sleep much that night.'])
        assert run('STORY[227].next') == 242
        assert run('sourcesAt(227)') == []
        assert run("QUIET.has('227') && quietPassage('227') && !SND.playing")
        assert art.evaluate("e=>chickSpot(e,227)") is None
        assert not run('storyActivity(227) || GAME_AT[227]')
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

    assert run('STORY[227].snd') == []
    assert not run('GAME.search[227] || CARRY.finds[227] || CARRY.uses[227] || RECIPE_AT[227] || crossOf(227) || SCENE_IMG[227]')
    assert run("SND.on && !SND.playing")
    sound(False, 227)
    assert all(word in art.get_attribute('aria-label') for word in ['Angus', 'road', 'lantern', 'pockets'])
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'The road home from the schoolhouse, 1855' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    press('.ha-launch')
    assert find('dialog.history-atlas svg').first.is_visible()
    press('dialog.history-atlas button:has-text("Close")')

    press(find('.story .term').first)
    assert 'puh-TISH-un' in find('#wordpop').inner_text()
    page.keyboard.press('Escape')
    assert not find('#wordpop').is_visible()
    ready()
    playback(art, False)
    print(width, 'both approaches, map, history, equipment, documents and portrait passed', inventory, flush=True)

    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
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

    # Quiet passages omit Search entirely, even with equipment in the pack.
    assert not search.count() and run("!SEARCHED.has('227')")
    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved], PROG.words, PROG.forest, PROG.games, PROG.docs]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(227)
    ready()
    assert run(state) == saved and not search.count()
    print(width, 'motion, quiet state, clues, evidence, recording and saved progress passed', inventory, flush=True)

    undo(224)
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

    run("go('224',false)")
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
    run("HTMLDialogElement.prototype.showModal=undefined;go('224',false)")
    choose(2, 227)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    read(242)
    assert find('#undo').is_hidden()
    assert run('STORY[current].end') == 'Back Land'
    assert 'your grandson asks you' in find('#sheet .story').inner_text()
    assert 'I could have said something, and didn’t.' in find('#sheet .story').inner_text()
    press('#sheet .pop-note .popchip')
    history = find('#sheet .pop-note .poppanel:visible')
    assert run('STORY[242].note') in history.inner_text()
    assert 'Many said nothing.' in history.inner_text()
    press(history.locator('.popclose'))
    assert not history.count()
    assert not errors, errors
    print(width, 'all replies, Who wrote this?, timeline, fallback and four endings passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
