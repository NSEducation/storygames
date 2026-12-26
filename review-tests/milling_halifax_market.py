"""Play Mary’s market route with python3 review-tests/milling_halifax_market.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Officer': [(503, 445), (646, 470), (697, 618), (425, 749), (629, 362), (469, 679)],
    'Veil': [(534, 89), (709, 122), (459, 188), (571, 167), (626, 75)],
    'Blouse and skirt': [(121, 404), (176, 371), (188, 594), (133, 555)],
    'Button boots': [(135, 664), (131, 707), (153, 688)],
    'Wide hat': [(145, 285), (125, 310), (193, 291)],
    'Wool cloth': [(316, 328), (354, 379), (285, 455), (245, 379)],
    'Work boots': [(265, 682), (303, 675), (263, 713)],
    'Felt hat': [(266, 267), (288, 277)],
    'Flat cap': [(875, 262), (853, 268), (894, 253)],
    'Ash-splint baskets': [(1666, 176), (1718, 451), (1620, 343), (1530, 443), (1481, 737), (1743, 604),
                          (1702, 514), (1663, 550), (1698, 759), (1586, 662)],
    'Wrapping paper': [(690, 737), (1040, 736), (936, 793), (1098, 770)],
    'A basket with a lid': [(873, 636), (918, 703), (909, 746), (803, 657),
                            (958, 669), (775, 717), (830, 766), (878, 774), (939, 768)],
    'The price': [(1223, 463), (1196, 617), (1312, 671), (1187, 273), (1302, 436)],
    'Making change': [(950, 578), (989, 604), (1011, 602), (1038, 596), (901, 548),
                      (847, 562), (978, 619), (1086, 603)],
    'Eggs': [(986, 492), (1063, 487), (928, 492), (1034, 534)],
    'Fish': [(761, 447), (854, 433), (794, 481), (699, 418), (871, 466)]}
STILL = {'market and street': (0, 177, 1942, 809), 'tree and roofs': (382, 0, 1942, 177)}
MOTION = {'cloud': (54, 0, 340, 110), 'gull': (36, 109, 376, 166)}
EFFECTS = ['market-gull', 'market-wing', 'market-wing', 'market-cloud']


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
        tab.set_default_timeout(60000)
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
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="507"]')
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
    art = find('#sheet svg.art[data-clachan="507"]')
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
    ready()
    assert run("SND.playing") == '507'
    assert run('STORY[507].snd') == [['crowd', .6]]
    sound(False, 507)
    assert not run('GAME_AT[507] || crossOf(507) || sourcesAt(507).length')
    assert run('storyActivity(507).setting') == 'wardWalk507'
    assert run('CARRY.finds[507]') == ['mkbasket', 1]
    assert not find('#sheet .cross, #sheet [data-animal], #sheet [data-tip-off]').count()
    assert not art.locator('animate, animateTransform, .story-lid, .anim-breathe').count()
    paragraphs = run('STORY[507].p')
    paragraphs[0] = paragraphs[0].replace('Mi’kmaw', 'Mi’kmaw (say it: MEEG-maw)', 1)
    visible = find('#sheet .story p').all_inner_texts()
    assert visible == paragraphs, visible
    assert run("STORY[507].next") == 508
    assert art.get_attribute('aria-label') == (
        'At the Halifax street market, Mary pays a Mi’kmaw girl for a small lidded basket. '
        'The girl looks up at Mary, coins in her palm. Her mother holds out another ash-splint '
        'basket to a customer.')
    assert art.get_attribute('data-sky') == 'day'
    assert art.locator('image').count() == 1
    assert find('#sheet .folio-bar > span').last.text_content() == '16 details'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('.carry-story [data-item=nursePencil]')
    assert 'Mary’s pencil' in find('.carry-story .carry-description').inner_text()

    press(search)
    assert search.is_disabled() and run("SEARCHED.has('507')")
    inventory.append('mkbasket')
    assert run('[...PACK]') == inventory
    press('.carry-story [data-item=mkbasket]')
    assert 'A basket with a lid' in find('.carry-story .carry-description').inner_text()
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert len(notes) == len(SPOTS) and len(regions) == 18
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert notes[:3] == [next(n for n in notes if n.startswith(title + '|'))
                         for title in ('The price', 'Making change', 'A basket with a lid')]
    old = run('[MTX.officer, MTX.blouse, MTX.wboots, MTX.wide, MTX.jacket, MTX.mboots, MTX.felt, MTX.flatcap]')
    assert set(old) <= set(notes)
    veil = next(n for n in notes if n.startswith('Veil|'))
    assert 'service dress hat' in veil and 'At sea' in veil and 'white veil' in veil
    assert 'posted overseas' in veil
    assert 'hours' in notes[0] and 'price' in notes[0]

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
    assert run('STORY[507].fact') in panel.inner_text()
    press(panel.locator('.popclose'))
    assert not panel.count()


    question = run("quizData()['507f']")
    assert question[1:3] == ['Where did Mi’kmaw basket makers sell their work for many years?',
                             'The Halifax City Market']
    assert run("quizPool(507).some(x=>x.page==='507' && x.kind==='f' && x.saw)")
    press('#myJourney')
    assert 'Halifax' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    # With WebGL disabled this is the quest’s text route.
    press('.pq-launch')
    body = find('.pq-body')
    assert 'Using text view' in body.inner_text()
    clues = find('.pq-clues button')
    assert clues.all_inner_texts() == ['Fish for sale', 'Open basket', 'Seller’s table']
    item, target, hint, reply, where = run('CARRY.uses[507][0]')
    assert (item, target, where) == ('nursePencil', 2, '501')
    pencil = find('.carry-quest [data-item=nursePencil]')
    press(pencil)
    assert hint in body.inner_text()
    press(clues.first)
    assert 'Try another spot' in body.inner_text()
    press(clues.nth(target))
    assert reply in body.inner_text() and 'hours' in reply and 'price' in reply
    assert 'Used here' in pencil.get_attribute('aria-label')
    assert run("carrySolved.has('507.nursePencil')")
    # After comparing the weave the third action combines the basket and the price.
    actions = ['Think back to the boats', 'Compare the weave', 'Match the fine work to the hours behind the price']
    for i, action in enumerate(actions):
        press(clues.nth(i))
        press(body.get_by_role('button', name=action, exact=True))
    assert '3 of 3 viewpoints explored' in body.inner_text()
    assert run('[...PACK]') == inventory
    press('.fq-return')
    at(507)
    saved = '[current,trail,[...PACK],[...carrySolved],PROG.docs,PROG.chicks,PROG.forest,PROG.games]'
    state = run(saved)
    page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
    at(507)
    assert run(saved) == state and search.is_disabled()
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    print(width, 'fact, journal, pencil, basket, viewpoints and saved return passed', flush=True)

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
                assert run('STORY[507].fact') in find('.quizsaid').inner_text()
                found = True
            else:
                press(find('.quizopt').first)
            press('.quizout button.primary')
        assert found and f'of {count}.' in find('.quizq').inner_text()
        press('.mattered button')
        at(527)
        for n in (525, 524, 523, 522, 521, 520, 519, 518, 517, 516, 514):
            undo(n)
        print(width, '518, shelf, basket use and market quiz passed', flush=True)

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
        if memory_id == 507:
            to_shelf()
        for n in (visit, 511, 510, 509, 508, memory_id, 505):
            undo(n)
        assert not run('walkMemory(514)')

    # Re-open the fact after reload so it is prioritised in the quiz.
    press('.pop-fact .popchip')
    press('.pop-fact .popclose')
    assert run("quizSeen().has('507f')")
    to_hospital(513, 1, 507)
    choose(0, 506)
    assert run("STORY[506].snd") == [['roomtone', .3]]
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
    choose(1, 507)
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
