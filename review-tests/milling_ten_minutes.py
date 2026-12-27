"""Play both routes to Mary's night shift with python3 review-tests/milling_ten_minutes.py.

Check the three bedside notes with and without the magnifier, the weather,
the medicines page, both memories, the optional visit and John's other route.
"""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Wounded soldier': [(1611, 219), (1557, 310), (1506, 349), (1655, 375), (1742, 283),
                        (1469, 554), (1420, 662), (1515, 730), (1491, 646), (1694, 662), (1847, 733)],
    'Officer': [(976, 218), (1071, 242), (1092, 305), (1018, 394), (1006, 536),
                (1164, 523), (887, 581), (688, 588), (819, 614), (745, 679)],
    'Veil': [(1037, 109), (1101, 131), (1142, 193), (1165, 261), (1193, 329), (1227, 374)]}
CLEAR = [(56, 327), (184, 538), (177, 248), (400, 261), (419, 394), (633, 675),
         (761, 333), (851, 514), (975, 741), (1281, 186), (1279, 559), (1338, 399),
         (1389, 332), (1576, 87), (1874, 397), (1296, 704)]
MOTION = {'grille': (38, 314, 85, 367), 'floor': (31, 465, 92, 570),
          'far panes': (680, 140, 755, 233), 'near glass': (1456, 12, 1559, 178),
          'upper panes': (1581, 0, 1756, 114), 'last panes': (1803, 0, 1938, 174)}
STILL = {'speaking man, hands, rows of beds': (117, 0, 665, 809),
         'sleeping man and pillow': (650, 246, 909, 538), 'Mary': (903, 66, 1263, 809),
         'hand and sleeve': (610, 515, 1022, 808), 'mug and chart': (1264, 0, 1419, 569),
         'young man and blanket': (1300, 190, 1942, 809), 'hair': (1567, 124, 1786, 190)}
EFFECTS = ['bramshott-drop']*12 + ['bramshott-coals']


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(EFFECTS), names
    moving = MOTION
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
    changes = {name: 0 for name in moving}
    phases = (220, 430, 660, 820, 1150, 1350, 1680, 2250, 2750, 3100, 3690, 3950, 4900, 5300, 6120, 7250, 7950)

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
        if t % 4000 == 0:
            svg.page.wait_for_timeout(140)
        return frame(svg), state

    # Check both boundaries after seeking away from the start.
    for t in (0, 0, 3500, 1950, 4000, 1950, 8000, 275, 16000, *phases):
        current, state = capture(t)
        if initial is None:
            initial, start = current, state
            continue
        width = current.width
        diff = ImageChops.difference(initial, current)
        if t in (0, 4000, 8000, 16000):
            assert state == start, (width, t, 'loop phase', start, state)
            assert not diff.getbbox(), (width, t, 'loop seam', diff.getbbox(), diff.getextrema())
        else:
            assert diff.getbbox(), (width, t, 'expected movement')
        if t < 2000:
            for name, (x, y, right, bottom) in moving.items():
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
        for x, y, right, bottom in moving.values():
            left, top = pixel(x, y)
            r, b = pixel(right, bottom)
            mask.rectangle((left-1, top-1, r+1, b+1), fill='black')
        assert not diff.getbbox(), (width, t, 'unexpected movement', diff.getbbox())
    print(width, '0/4/8/16 exact. First two seconds', changes, flush=True)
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
        tab.set_default_timeout(30000)
        tab.route('**/*', offline)
        tab.on('pageerror', lambda e: errors.append(str(e)))
        tab.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
        tab.goto(SITE + 'milling-table/#character=mary', timeout=120000)
        return tab

    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="513"]')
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

    ward = find('#sheet svg.art[data-clachan="511"]')
    glint = ward.locator('[data-glint=g4]')
    visit = '#sheet button.secret:has-text("Witley Camp")'
    back = '#sheet button.primary:has-text("Return to the story")'
    saved = '[current,trail,[...PACK],[...carrySolved],[...SEARCHED],PROG.glints,PROG.secrets,' \
            'PROG.visited,PROG.ff,PROG.riddles,PROG.games,PROG.chicks]'

    def resume(target):
        state = run(saved)
        page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
        at(target)
        assert run(saved) == state
        assert find('#sheet .story p').all_inner_texts() == run('STORY[current].p')

    def enter(market):
        press('.class-start')
        at(501)
        press(search)
        assert run("PACK.has('nursePencil')")
        choose(0, 503)
        read(504)
        read(505)
        choose(int(market), 507 if market else 506)
        if market:
            press(search)
            assert run("PACK.has('mkbasket')")
        read(508)
        press('#sheet .story .term')
        assert 'NUR-sing SIS-tur' in find('#wordpop').inner_text()
        page.keyboard.press('Escape')
        for n in (509, 510, 511):
            read(n)
        assert glint.is_visible() and not find(visit).count()
        assert run("STORY[511].c.map(c=>c[1])") == [512, 513]

    def detail_keys():
        ready()
        targets = art.locator('[data-tip]')
        assert targets.count() == 3
        targets.first.focus()
        for i, note in enumerate(notes):
            target = targets.nth(i)
            assert target.evaluate("e=>document.activeElement===e && e.tabIndex===0")
            assert target.get_attribute('role') == 'button'
            name, text = note.split('|')
            assert target.get_attribute('aria-label') == name
            assert target.get_attribute('aria-description') == text
            page.keyboard.press('Space' if i == 1 else 'Enter')
            assert tip.is_visible() and tip.locator('strong').inner_text() == name
            assert tip.locator('span').inner_text() == text
            if i == 0:
                page.keyboard.press('Escape')
            page.keyboard.press('Tab')
            assert not tip.is_visible()

    def memory(market):
        event = run('walkMemory(514)')
        assert event['to'] == ('507' if market else '506')
        assert event['object'] == ('basket' if market else 'letter')
        press('.pq-launch')
        assert 'Using text view' in find('.pq-body').inner_text()
        press('.fq-memory summary')
        assert find('.fq-memory p').inner_text() == event['note']
        press('.fq-memory button')
        for i in (0, 2):
            assert find('.fq-recall').inner_text() == event['turn'][i]
            press('.fq-recall')
            assert find('.fq-said').inner_text() == event['turn'][i+1]
            press('.fq-continue')
        press('.fq-bye')
        press('.fq-return')
        at(514)

    def songbook(target):
        key, stop, hint, reply, source = run("CARRY.uses[current].find(a=>a[0]==='songbook')")
        assert (key, stop, source) == ('songbook', 1, '512')
        press('.pq-launch')
        press('.carry-quest [data-item=songbook]')
        assert hint in find('.pq-body').inner_text()
        press(find('.pq-clues button').nth(stop))
        assert reply in find('.pq-body').inner_text()
        assert run("carrySolved.has(current+'.songbook') && PACK.has('songbook')")
        press('.fq-return')
        at(target)

    def detour(right):
        press(glint, 'Space')
        assert run("PROG.glints.includes('g4') && PROG.secrets.includes('sM1')")
        press(visit)
        assert run("PROG.visited.includes('sM1')")
        assert find('#sheet .story p').all_inner_texts() == run('GAME.secrets.sM1.p')
        assert find('.ffbtns button').all_inner_texts() == ['Fact', 'Fiction']
        press(find('.ffbtns button').nth(int(not right)))
        response = find('.ffres').inner_text()
        assert ('Yes!' if right else 'Not quite.') in response
        assert 'FACT' in response and 'Surrey' in response
        press(back)
        at(511)
        assert not glint.count() and run('PROG.ff.sM1') == right
        assert ward.is_visible()

    def ten_minutes():
        choose(1, 513)
        ready()
        assert art.is_visible()
        assert find('#sheet .story p').all_inner_texts() == run('STORY[513].p')
        assert 'John gets better without you' in find('.story').inner_text()
        assert not find('#sheet .pop-riddle,#sheet .gamelink').count()
        assert not run('GAME_AT[513] || GAME.search[513]')
        assert find('.pop-med .popchip').is_visible()

    def john():
        choose(0, 512)
        assert not art.count()
        other = find('#sheet svg.art[data-clachan="512"]')
        assert other.is_visible() and other.locator('.question-cloud').count() == 1
        assert other.locator('.bramshott-drop').count() == 10
        assert other.locator('[role=button][tabindex="0"]').count() == 3
        assert find('#sheet .story p').all_inner_texts() == run('STORY[512].p')
        assert find('#sheet .pop-riddle').is_visible() and not find('.pop-med').count()
        assert run('GAME_AT[512]') == ['memory']

    def bird():
        mark = find('#sheet [data-animal=blackbird]')
        print(width, '514 before opening bird', mark.get_attribute('aria-label'), run('PROG.chicks'))
        press(mark)
        assert 'lòn-dubh · Blackbird' in find('#animalpop').inner_text()
        assert run('PROG.chicks') == ['blackbird']
        page.keyboard.press('Escape')

    enter(True)
    ten_minutes()
    assert run("!PROG.visited.includes('sM1')")
    assert run('STORY[513].next') == 514
    assert run('STORY[513].snd') == [['roomtone', .4]]
    assert art.get_attribute('role') == 'group'
    assert art.get_attribute('aria-label') == (
        'At night Mary speaks in Gaelic with the young man from Mabou. He grips his blanket and '
        'looks at her. Two beds over, a man leans forward to join in. The man between them rests '
        'with his eyes closed.')
    assert art.get_attribute('data-sky') == 'wardnight'
    assert art.locator('image').count() == 1
    assert not art.locator('animate,animateTransform,.story-lid,.anim-breathe,[data-tip-off],'
                           '[data-glint],[data-animal]').count()
    assert find('#sheet .folio-bar > span').last.text_content() == '3 details'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    inventory = run('[...PACK]')
    if run('canSpeak'):
        run("""() => {
            window.readback=[]
            speechSynthesis.speak=u=>{readback.push([u.lang,u.text]);setTimeout(()=>u.onend(),15)}
        }""")
        if not find('#speak').is_visible():
            press('#menuBtn')
        press('#speak')
        page.wait_for_function("readback.length && speakBtn.getAttribute('aria-pressed')==='false'")
        assert run("readback.every(a=>a[0]==='en-CA') && STORY[513].p.every(t=>"
                   "readback.map(a=>a[1]).join(' ').includes(t))")
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(note for note, point in regions))
    assert notes == run('[MTX.patient, MTX.officer, MTX.veil]')
    assert list(SPOTS) == [s.split('|')[0] for s in notes]

    def unlabelled(svg):
        for x, y in CLEAR:
            assert not svg.evaluate("""(s,[x,y])=>{
                const rect=s.getBoundingClientRect()
                return !!document.elementFromPoint(rect.x+rect.width*x/1942,rect.y+rect.height*y/809)
                    ?.closest('[data-tip],.folio-mark,[data-animal]')
            }""", [x, y])

    unlabelled(art)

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
    detail_keys()
    print(width, len(regions), 'page targets passed', flush=True)

    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    playback(lens, False)
    assert lens.get_attribute('aria-label') == art.get_attribute('aria-label')
    board = modal.locator('.folio-canvas')
    words = modal.locator('.folio-text [aria-live]')
    unlabelled(lens)
    assert not lens.locator('[role=button],[tabindex]').count()
    assert lens.get_attribute('role') == 'img'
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
        [...e.querySelectorAll('[clip-path]')].every(n=>e.querySelector(n.getAttribute('clip-path').slice(4,-1))) &&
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
    check_motion(art)
    press('.folio-open')
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    board.evaluate("e=>e.scrollTo((e.scrollWidth-e.clientWidth)/2,0)")
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '200%'
    board.evaluate("e=>e.scrollTo((e.scrollWidth-e.clientWidth)/2,0)")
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

    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    press('.folio-open')
    lens.wait_for()
    check_motion(lens)
    press('.folio-close')
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    print(width, "enlargement, motion and controls passed", flush=True)
    press('#myJourney')
    assert 'Bramshott' in find('.jr-entry').first.inner_text()
    press('.jr-close')

    # Both return buttons must restore the passage as well as its text.
    state = run(saved)
    for i in range(2):
        press('.pop-med .popchip')
        assert find('.pop-med .poppanel p').inner_text() == run('window.__medBoxes[513]')
        press('.pop-med button:has-text("Read more")')
        assert 'Medicines and Healing' in find('#sheet h1').inner_text()
        assert find('.medsec a').count()
        assert run("current===null && undoBtn.hidden")
        links = find('button.primary:has-text("Back to the story")')
        assert links.count() == 2
        press(links.nth(i))
        at(513)
        assert state == run(saved)
        detail_keys()
        read(514)
        assert run("trail.at(-1)") == '513'
        undo(513)
        assert run('trail.at(-1)') == '511'
        state = run(saved)
    resume(513)
    detail_keys()
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory
    print(width, 'medicines and return passed', flush=True)
    read(514)
    assert run("!PACK.has('songbook')")
    bird()
    memory(True)
    undo(513)
    resume(513)
    detail_keys()
    undo(511)
    john()
    read(514)
    assert run('walkMemory(514).object') == 'basket'
    bird()
    undo(512)
    undo(511)
    detour(False)
    ten_minutes()
    assert run("PROG.visited.includes('sM1')")
    resume(513)
    assert run('PROG.ff.sM1') is False
    detail_keys()
    press('.folio-open')
    assert modal.locator('.folio-tip').all_inner_texts() == list(SPOTS)
    press('.folio-close')
    read(514)
    memory(True)
    undo(513)
    undo(511)
    john()
    press('.pop-riddle .popchip')
    press('.pop-riddle button:has-text("Hear the riddle")')
    answer = find('.pop-riddle input')
    answer.fill('thank you')
    answer.press('Enter')
    assert run('GAME.riddles.r4.hint') in find('.pop-riddle .hint').inner_text()
    answer.fill('tapadh leat')
    answer.press('Enter')
    assert run("PROG.riddles.includes('r4')")
    press(search)
    assert search.is_disabled() and run("PACK.has('songbook')")
    press('#sheet .gamelink:has-text("Word memory")')
    cards = find('#sheet .mcard')
    assert cards.count() == 12
    press(cards.first)
    assert find('#sheet .mcard.up').count() == 1
    press('#sheet button.secondary:has-text("Back")')
    at(512)
    resume(512)
    assert search.is_disabled() and run("PACK.has('songbook') && PROG.riddles.includes('r4')")
    assert run("PROG.ff.sM1") is False
    press('.pop-note .popchip')
    panel = find('#sheet .pop-note .poppanel:visible')
    assert run('STORY[512].hnote') in panel.inner_text()
    press(panel.locator('.popclose'))
    question = run("quizData()['512h']")
    assert question[1] == 'What happened to the 185th Battalion in February 1918?'
    assert run("quizPool(512).some(x=>x.page==='512' && x.kind==='h' && x.saw)")
    print(width, 'saved return, riddle, hint, songbook, Word memory and History Note passed', flush=True)
    read(514)
    memory(True)
    songbook(514)
    choose(1, 516)
    press('#sheet [data-glint=g5]')
    press('#sheet .secret')
    assert run("PROG.visited.includes('sM2') && PACK.has('songbook')")
    assert run('GAME.secrets.sM2.p') == find('#sheet .story p').all_inner_texts()
    press(back)
    at(516)
    for n in (517, 518, 519, 520, 521, 522):
        read(n)
    songbook(522)
    choose(0, 523)
    read(524)
    read(525)
    choose(1, 527)
    choose(1, 529)
    assert run("carrySolved.has('514.songbook') && carrySolved.has('522.songbook')")
    press('.quizbody .primary')
    count = int(find('.quizcount').text_content().split(' of ')[1].split()[0])
    found = False
    for _ in range(count):
        if find('.quizq').inner_text() == question[1]:
            press(find('.quizopt').filter(has_text=question[2]))
            assert question[2] in find('.quizopt.is-right').inner_text()
            assert run('STORY[512].hnote') in find('.quizsaid').inner_text()
            found = True
        else:
            press(find('.quizopt').first)
        press('.quizout button.primary')
    assert found and f'of {count}.' in find('.quizq').inner_text()
    print(width, 'basket memory, later songbook and quiz passed', flush=True)
    page.close()

    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="513"]')
    ward = find('#sheet svg.art[data-clachan="511"]')
    glint = ward.locator('[data-glint=g4]')
    search = find('#sheet .carry-search')
    tip = find('#looktip')
    enter(False)
    ten_minutes()
    assert run("!PROG.visited.includes('sM1')")
    read(514)
    memory(False)
    undo(513)
    undo(511)
    john()
    read(514)
    assert run("walkMemory(514).object") == "letter"
    undo(512)
    undo(511)
    detour(True)
    resume(511)
    assert run('PROG.ff.sM1') is True
    press(visit)
    assert 'already answered' in find('.ffbox .hint').inner_text()
    assert not find('.ffbtns').count()
    press(back)
    run('() => { window.savedModal = HTMLDialogElement.prototype.showModal }')
    run('HTMLDialogElement.prototype.showModal=undefined')
    ten_minutes()
    assert not find('.folio-open').count()
    detail_keys()
    ready()
    for note, point in art.evaluate(POINTS):
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.move(*point)
        assert tip.is_visible() and tip.locator('strong').inner_text() == note.split('|')[0]
        assert tip.locator('span').inner_text() == note.split('|')[1]
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.move(2, 2)
    # Restore native dialogs for the separate, optional 3D conversation.
    run('() => { HTMLDialogElement.prototype.showModal = window.savedModal }')
    read(514)
    memory(False)
    print(width, 'letter memory, both answers, both choices and dialog fallback passed', flush=True)

    # The same Medicines and Healing button serves Kirsty and another Mary ending.
    # Start just before each page, then use both visible return buttons.
    for passage, previous in ((12, 9), (528, 527)):
        run('id=>{go(String(id),false)}', previous)
        if passage == 12:
            read(12)
        else:
            choose(0, 528)
        for i in range(2):
            before = run('[current, trail, document.querySelector("#sheet .story").innerText]')
            press('.pop-med .popchip')
            assert find('.pop-med .poppanel p').inner_text() == run('window.__medBoxes[current]')
            press('.pop-med button:has-text("Read more")')
            assert run('current===null && undoBtn.hidden')
            links = find('button.primary:has-text("Back to the story")')
            assert links.count() == 2
            press(links.nth(i))
            at(passage)
            assert run('[current, trail, document.querySelector("#sheet .story").innerText]') == before
            if passage == 12:
                choose(i, 13+i)
                undo(12)
            else:
                assert find('#undo').is_hidden()
    press('.mattered button')
    at(527)
    run('homePage()')
    for i in range(2):
        press('.hp-tile:has-text("Medicines and Healing")')
        assert run('current===null && undoBtn.hidden && !trail.length')
        assert not find('button.primary:has-text("Back to the story")').count()
        press(find('#sheet button.secondary:has-text("Home")').nth(i))
        assert find('.hp-play').first.is_visible()
    assert not errors, errors
    page.close()
    print(width, 'both medicine returns, both choices in 12, ending 528 and standalone Home passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
