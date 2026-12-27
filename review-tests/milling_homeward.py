"""Check both paths into 524 and the separate ending at 542 in Mary’s story.

Run python3 review-tests/milling_homeward.py with offline Chromium.
"""
import base64
import shutil
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# The paper label opens Wounded soldier. At 524 the chart does too.
ALT = {
    '524': 'Frank looks out of the window, his hands resting on the blue blanket. Mary sits watching him with her hands on a closed book. The next bed is empty.',
    '542': 'Mary sits beside Frank’s bed, one hand open as she tells her family’s story. Frank turns towards her, listening. Evening light falls across the wall.',
}
SPOTS = {
    '524': {
        'Wounded soldier': [(68, 727), (233, 761), (1063, 98)],
        'Officer': [(1430, 369), (1472, 469), (1643, 460), (1511, 632), (1304, 748)],
        'Veil': [(1488, 88), (1571, 188), (1640, 294), (1704, 438)]},
    '542': {
        'Wounded soldier': [(1229, 777), (1403, 778), (1561, 786)],
        'Officer': [(201, 470), (408, 494), (544, 421), (603, 621), (323, 744)],
        'Veil': [(338, 52), (252, 150), (195, 271), (134, 401)]}}
CLEAR = {
    '524': [(714, 159), (962, 414), (575, 537), (718, 615), (1311, 663),
            (1496, 685), (157, 633), (583, 710), (1820, 349), (1283, 378)],
    '542': [(1583, 192), (1283, 574), (1580, 456), (1892, 290), (1328, 721),
            (1508, 684), (112, 565), (578, 210), (807, 182), (824, 552)]}
MOTION = {
    '524': {'window': (79, 66, 250, 234), 'jamb': (313, 88, 389, 250),
            'dust': (397, 36, 567, 228)},
    '542': {'window': (790, 46, 961, 216), 'sill': (714, 259, 858, 341),
            'dust': (723, 339, 984, 457)}}
STILL = {
    '524': {'Frank and headboard': (577, 0, 1180, 809), 'Mary and book': (1180, 0, 1942, 809),
            'beds, sleeves and hands': (0, 261, 1942, 809)},
    '542': {'Mary and veil': (0, 0, 682, 809), 'Frank and pillow': (1014, 0, 1942, 809),
            'arms, hands, bedding and label': (0, 477, 1942, 809)}}


def check_motion(svg):
    key = svg.get_attribute('data-clachan')
    moving = MOTION[key]
    expected = ['bramshott-light'] + ['letter-dust']*5
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(expected), names
    assert not svg.evaluate('e=>e.getAnimations().length')
    svg.evaluate("""async e=>{
        const effects=e.getAnimations({subtree:true})
        effects.forEach(a=>a.pause())
        await Promise.all(effects.map(a=>a.ready))
    }""")
    clip, x0, y0, dx, dy = svg.evaluate('''svg=>{
        const bounds=svg.getBoundingClientRect()
        const m=svg.querySelector('image').getScreenCTM()
        const x=Math.round(bounds.x), y=Math.round(bounds.y)
        const clip={x, y, width:Math.round(bounds.width), height:Math.round(bounds.height)}
        return [clip,m.e-x,m.f-y,m.a,m.d]
    }''')

    # Use the gallery's fixed viewport throughout. Locator screenshots can
    # scroll a fractionally positioned dialog and capture the scrollbar.
    page = svg.page
    session = page.context.new_cdp_session(page)
    offset = page.evaluate('[scrollX, scrollY]')
    document_clip = dict(clip, x=clip['x']+offset[0], y=clip['y']+offset[1], scale=1)

    def pixel(x, y):
        return int(x0 + dx*x), int(y0 + dy*y)

    initial = None
    changes = {name: 0 for name in moving}
    phases = (220, 430, 660, 820, 1150, 1350, 1680, 2250, 2750, 3100, 3690, 3950, 4900, 5300, 6120, 7250, 7950)

    def capture(t):
        state = svg.evaluate("""async (e,t)=>{
            const effects=e.getAnimations({subtree:true})
            effects.forEach(a=>a.currentTime=t)
            await Promise.all(effects.map(a=>a.ready))
            await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
            return effects.map(a=>{
                const s=getComputedStyle(a.effect.target)
                return [a.animationName,a.playState,a.effect.getComputedTiming().progress.toFixed(12),
                        s.opacity,s.transform]
            })
        }""", t)
        if t % 8000 == 0:
            svg.page.wait_for_timeout(140)
        assert offset == page.evaluate('[scrollX, scrollY]')
        pixels = session.send('Page.captureScreenshot', dict(format='png', clip=document_clip,
                                                             optimizeForSpeed=True))
        picture = Image.open(BytesIO(base64.b64decode(pixels['data']))).convert('RGB')
        assert picture.size == (clip['width'], clip['height'])
        return picture, state

    # Check both boundaries after seeking away from the start.
    for t in (0, 0, 3500, 1950, 8000, 275, 16000, *phases):
        current, state = capture(t)
        if initial is None:
            initial, start = current, state
            continue
        width = current.width
        diff = ImageChops.difference(initial, current)
        if t in (0, 8000, 16000):
            assert state == start, (width, t, 'loop phase', start, state)
            assert not diff.getbbox(), (width, t, 'loop seam', diff.getbbox())
        else:
            assert diff.getbbox(), (width, t, 'expected movement')
        if t < 2000:
            for name, (x, y, right, bottom) in moving.items():
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)

        for name, (x, y, right, bottom) in STILL[key].items():
            box = (*pixel(x, y), *pixel(right, bottom))
            assert not diff.crop(box).getbbox(), (width, t, 'movement on', name, diff.crop(box).getbbox())
        for points in SPOTS[key].values():
            for pt in points:
                assert not any(diff.getpixel(pixel(*pt))), (width, t, 'unexpected movement', pt)
        mask = ImageDraw.Draw(diff)
        for x, y, right, bottom in moving.values():
            left, top = pixel(x, y)
            r, b = pixel(right, bottom)
            mask.rectangle((left-1, top-1, r+1, b+1), fill='black')
        assert not diff.getbbox(), (width, t, 'unexpected movement', diff.getbbox())
    session.detach()
    print(width, '0/8/16 phases exact. First two seconds', changes, flush=True)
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
        tab.set_default_timeout(45000)
        tab.route('**/*', offline)
        tab.on('pageerror', lambda e: errors.append(str(e)))
        tab.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
        tab.goto(SITE + 'milling-table/#character=mary', timeout=180000)
        return tab

    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art').first
    tip = find('#looktip')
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
        assert run('Number(current)') == target, (target, run('current'), errors)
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
            'PROG.visited,PROG.ff,PROG.riddles,PROG.games,PROG.chicks,PROG.docs,PROG.words]'

    def paragraphs(target):
        return run(r"n=>STORY[n].p.map(p=>p.replace(/\[\[[^|]+\|([^\]]+)\]\]/g,'$1'))", target)

    def resume(target):
        state = run(saved)
        page.goto(SITE + 'milling-table/?continue=mary', timeout=180000)
        at(target)
        assert run(saved) == state
        assert find('#sheet .story p').all_inner_texts() == paragraphs(target)

    def detail_keys():
        ready()
        targets = art.locator('[data-tip]')
        labels = targets.evaluate_all("nodes=>nodes.map(n=>n.dataset.tip)")
        assert list(dict.fromkeys(labels)) == notes
        targets.first.focus()
        for i, note in enumerate(labels):
            target = targets.nth(i)
            assert target.evaluate("e=>document.activeElement===e && e.tabIndex===0")
            assert target.get_attribute('role') == 'button'
            name, text = note.split('|')
            assert target.get_attribute('aria-label') == name
            assert target.get_attribute('aria-description') == text
            page.keyboard.press('Space' if i % 2 else 'Enter')
            assert tip.is_visible() and tip.locator('strong').inner_text() == name
            assert tip.locator('span').inner_text() == text
            if i == 0:
                page.keyboard.press('Escape')
            page.keyboard.press('Tab')
            assert not tip.is_visible()

    def carry_item(target, item, origin):
        key, stop, hint, reply, source = run('id=>CARRY.uses[current].find(a=>a[0]===id)', item)
        assert (key, stop, source) == (item, 1, origin)
        press('.pq-launch')
        press(f'.carry-quest [data-item={item}]')
        assert hint in find('.pq-body').inner_text()
        press(find('.pq-clues button').nth(stop))
        assert reply in find('.pq-body').inner_text()
        assert run("id=>carrySolved.has(current+'.'+id) && PACK.has(id)", item)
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

    def inspect(key, fallback=False):
        nonlocal notes
        ready()
        spots = SPOTS[key]
        assert art.get_attribute('data-clachan') == key
        assert art.get_attribute('role') == 'group'
        assert art.get_attribute('data-sky') == 'room'
        assert art.get_attribute('aria-label') == ALT[key]
        assert run('n=>ART.SET[n===524?"frankHome":"whoHelped"]("test").includes("data-clachan")', int(key))
        assert art.locator('image').count() == 1
        assert not art.locator('animate,animateTransform,.story-lid,.anim-breathe,'
                               '[data-tip-off],[data-animal]').count()
        assert not art.locator('[data-glint]').count()
        inventory = run('[...PACK]')
        if not fallback and run('canSpeak'):
            run("""() => {
                window.readback=[]
                speechSynthesis.speak=u=>{readback.push([u.lang,u.text]);setTimeout(()=>u.onend(),15)}
            }""")
            if not find('#speak').is_visible():
                press('#menuBtn')
            press('#speak')
            page.wait_for_function("readback.length && speakBtn.getAttribute('aria-pressed')==='false'")
            assert run("readback.every(a=>a[0]==='en-CA') && [...document.querySelectorAll('#sheet .story p')].every(n=>"
                       "readback.map(a=>a[1]).join(' ').includes(n.textContent))")
        ready()
        playback(art, False)
        regions = art.evaluate(POINTS)
        notes = list(dict.fromkeys(note for note, point in regions))
        assert notes == run('[MTX.patient, MTX.officer, MTX.veil]')
        assert list(spots) == [s.split('|')[0] for s in notes]

        def unlabelled(svg):
            for x, y in CLEAR[key]:
                assert not svg.evaluate("""(s,[x,y])=>{
                    const rect=s.getBoundingClientRect()
                    return !!document.elementFromPoint(rect.x+rect.width*x/1942,rect.y+rect.height*y/809)
                        ?.closest('[data-tip],.folio-mark,[data-animal]')
                }""", [x, y]), (x, y)

        unlabelled(art)

        def positions(svg):
            rect = svg.bounding_box()
            for label, points in spots.items():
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

        if fallback:
            assert not find('.folio-open').count()
            return
        assert find('#sheet .folio-bar > span').last.text_content() == f'{len(notes)} details'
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
        for i, note in enumerate(notes):
            press(buttons.nth(i))
            assert words.inner_text() == note.replace('|', ' — ', 1)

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
        board.evaluate('e=>e.scrollTo(e.scrollWidth/2-e.clientWidth/2,0)')
        playback(board, True)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '200%'
        board.evaluate('e=>e.scrollTo(e.scrollWidth/2-e.clientWidth/2,0)')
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
        for selector, size in (('#bigger', 27), ('#smaller', 20)):
            for _ in range(3):
                if not find(selector).is_visible():
                    press('#menuBtn')
                press(selector)
            if touch:
                press('#menuBtn')
            assert run('SIZES[sizeIx]') == size
            if size == 27:
                detail_keys()
                press('.folio-open')
                assert buttons.all_inner_texts() == list(spots)
                wrapped = []
                for i, note in enumerate(notes):
                    press(buttons.nth(i))
                    assert words.inner_text() == note.replace('|', ' — ', 1)
                    centre(words)
                    assert words.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                    room, text, extra = words.evaluate("""e=>{
                        const box=e.closest('dialog'), bar=box.querySelector('.folio-tools')
                        return [box.clientHeight-bar.offsetHeight,e.offsetHeight,box.scrollHeight-box.clientHeight]
                    }""")
                    assert room > 0 and text > 0
                    wrapped.append((note.split('|')[0], text, room, extra))
                print(width, '27px note, text height, space under toolbar, dialog scroll', wrapped, flush=True)
                press('.folio-close')

    notes = []

    def approach(market):
        press('.class-start')
        at(501)
        choose(0, 503)
        read(504)
        read(505)
        choose(int(market), 506 + int(market))
        if market:
            press(search)
            assert run("PACK.has('mkbasket')")
        read(508)
        press('#sheet .story .term')
        assert 'NUR-sing SIS-tur' in find('#wordpop').inner_text()
        page.keyboard.press('Escape')
        for n in (509, 510, 511):
            read(n)
        detour(market)
        choose(int(market), 512 + int(market))
        if not market:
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
            assert run("PACK.has('songbook') && PROG.riddles.includes('r4')")
        read(514)
        choose(int(market), 515 + int(market))
        if market:
            press(art.locator('[data-glint=g5]'), 'Space')
            press('#sheet button.secret:has-text("The songbook")')
            assert run("PROG.visited.includes('sM2') && !PACK.has('songbook')")
            press(back)
            at(516)
        for n in (517, 518):
            read(n)
            assert art.get_attribute('data-clachan') == str(n)

    def sound(on):
        if not find('#soundBtn').is_visible():
            press('#menuBtn')
        press('#soundBtn')
        assert run("SND.on") == on
        if touch:
            # This menu folds on a timer after activating a tool.
            find('#soundBtn').wait_for(state='hidden')

    def glossary(key):
        name, say, meaning = run("k=>GLOSSARY[k]", key)
        term = find('#sheet .story .term').filter(has_text=name).first
        press(term)
        pop = find('#wordpop')
        assert pop.is_visible() and pop.locator('.wp-word').inner_text() == name
        assert say in pop.inner_text() and say in term.get_attribute('aria-label')
        assert meaning.lower() in pop.inner_text().lower()
        assert run("k=>knowsWords(k)", key)
        if key == 'welalin':
            link = pop.locator('a.wp-src')
            assert link.get_attribute('href') == run("HEAR.welalin[1]")
            assert link.get_attribute('target') == '_blank'
            assert run('HEAR.welalin[0]') in pop.inner_text()
        page.keyboard.press('Escape')
        assert not pop.is_visible()

    def history(n):
        field, kind = ('hnote', 'h') if n == 524 else ('note', 'n')
        press('.pop-note .popchip')
        panel = find('#sheet .pop-note .poppanel:visible')
        assert run(f'STORY[{n}].{field}') in panel.inner_text()
        assert run(f"quizPool({n}).some(x=>x.page==='{n}' && x.kind==='{kind}' && x.saw)")
        press(panel.locator('.popclose'))

    def journal(n, word):
        state = run(saved)
        press('#myJourney')
        press('.jr-now summary')
        assert find('.jr-now .jr-prose').all_inner_texts() == paragraphs(n)
        press('.jr-menu button:has-text("People")')
        # The book indexes the matron but leaves Frank in the prose.
        assert 'Sadie MacIsaac' in find('#journeyEntries').inner_text()
        press('.jr-menu button:has-text("Words")')
        assert run('k=>GLOSSARY[k][2]', word) in find('#journeyEntries').inner_text()
        press('.jr-close')
        at(n)
        assert run(saved) == state

    def quiz(n, wrong):
        # The two true/false questions have opposite answers. Each belongs
        # only to a path through its page, even after a visit to the other.
        key = '524h' if n == 524 else '542n'
        question = run('k=>quizData()[k]', key)
        assert question[0] == 't' and question[2] == (n == 542)
        assert run("quizPool(current).filter(x=>['524','542'].includes(x.page)).map(x=>x.page)") == [str(n)]
        press('.quizbody .primary')
        count = int(find('.quizcount').inner_text().split(' of ')[1].split()[0])
        seen = False
        for _ in range(count):
            if find('.quizq').inner_text() == question[1]:
                seen = True
                press(find('.quizopt').nth(int(question[2] == wrong)))
                assert str(question[2]) in find('.quizopt.is-right').inner_text()
                assert bool(find('.quizopt.is-wrong').count()) == wrong
                text = run('STORY[524].hnote' if n == 524 else 'STORY[542].note')
                assert find('.quizsaid').inner_text() == text
            else:
                press('.quizopt')
            press('.quizout button.primary')
        assert seen and f'of {count}.' in find('.quizq').inner_text()
        assert not errors, errors

    def home(market):
        if market:
            choose(1, 524)
            assert run("!trail.includes('523') && !seenAny(523)")
            assert run("RUNPATH.at(-1).label") == 'Ask Frank what he will do when he goes home'
        else:
            choose(0, 523)
            assert run('RUNPATH.at(-1).label') == 'Ask Frank to teach you a word in Mi’kmaw'
            glossary('welalin')
            glossary('tapadhleat')
            assert art.get_attribute('data-clachan') == '523'
            read(524)
            assert run("trail.at(-1)==='523' && knowsWords('welalin','tapadhleat')")
            sound(True)
            assert run("!quietPassage('524') && SND.playing==='524'")
            sound(False)
        assert find('#sheet .story p').all_inner_texts() == paragraphs(524)
        assert paragraphs(524)[0] == 'Frank thinks about your question for a long time.'
        inspect('524', market)
        glossary('indianagent')
        press('#sheet .story .histterm')
        hist = find('#histpop')
        assert hist.is_visible() and run('HISTORY_POP.indianact.title') in hist.inner_text()
        assert hist.locator('p').all_inner_texts() == run('HISTORY_POP.indianact.p')
        page.keyboard.press('Escape')
        assert not hist.is_visible()
        if not market:
            resume(524)
            journal(524, 'indianagent')
        history(524)
        read(525)
        choose(int(market), 526 + int(market))
        if not market:
            read(527)
        assert run("PACK.has('mkbasket')") == market
        choose(1, 529)
        quiz(524, market)

    def cross(other, target, index, who):
        # The book does not put crossBox on the page. Exercise its preview
        # in isolation and verify it comes back to the unchanged history.
        assert not find('#sheet .cross').count()
        assert run('crossOf(current)[0]') == 'helped'
        state = run(saved)
        run('''([name,index])=>[...crossBox(current).querySelectorAll('button')]
            .filter(b=>b.textContent.includes('Read '+name))[index].click()''', [who, index])
        ready()
        assert find('#sheet .story p').all_inner_texts() == paragraphs(other)
        assert run("PROG.cross.includes('helped')")
        if other == 542:
            assert art.get_attribute('aria-label') == ALT['542']
            press('.folio-open')
            assert lens.get_attribute('aria-label') == ALT['542']
            assert find('.folio-tip').all_inner_texts() == list(SPOTS['542'])
            press('.folio-close')
        press('#sheet button.primary:has-text("Back to")')
        at(target)
        assert run(saved) == state

    def follow(route):
        for n in route:
            if run('STORY[current].next') == n:
                read(n)
            else:
                index = run('n=>STORY[current].c.findIndex(c=>c[1]===n)', n)
                assert index >= 0
                choose(index, n)

    def begin(hero, target, route):
        page.goto(SITE + 'milling-table/?check=' + hero + '#character=' + hero, timeout=180000)
        press('.class-start')
        at(target)
        follow(route)

    def winter(lesson):
        if not lesson:
            begin('angus', 201, [202, 205, 206, 207, 208, 210, 212, 214, 213, 215, 216, 217, 219])
            assert run('crossOf(219)[0]') == 'helped'
            assert not run("crossBox('219').querySelector('button')")
            follow([218, 220, 222])
            assert run('seenAny(219) && seenAny(222) && !DOORS[522].need()')
        begin('kirsty', 1, [4, 8, 9, 12, 13, 15, 16, 17, 19, 20, 21, 23 if lesson else 22, 24])
        assert run('seenAny(24) && !seenAny(25) && DOORS[522].need()')
        assert run("crossOf(24)[0]==='helped' && crossOf(25)[0]==='spindle'")
        assert not run("crossBox('24').textContent.includes('Read Mary')")
        if lesson:
            choose(0, 25)
            assert run('seenAny(25) && DOORS[522].need()')

    def open_door():
        at(522)
        assert art.get_attribute('data-clachan') == '522'
        hidden = find('#sheet button.choice.door')
        assert hidden.is_visible() and run('DOORS[522].label') in hidden.get_attribute('aria-label')
        assert 'Who Helped' not in find('#sheet').inner_text()
        assert not find('#sheet [data-clachan="542"]').count()
        press(hidden)
        at(542)
        assert run("PROG.doors.includes('522') && trail.at(-1)==='522'")
        assert run("!trail.includes('523') && !trail.includes('524')")
        assert run("RUNPATH.at(-1).door && RUNPATH.at(-1).to==='542'")
        assert find('#sheet .story p').all_inner_texts() == paragraphs(542)
        assert find('.the-end').inner_text() == 'The End'
        assert find('.end-name').inner_text() == 'Ending: Who Helped'
        assert run("!placeLive('mary') && placeAll().h.mary.done===1")
        assert run("load(KEY_FOUND,[]).filter(s=>s==='Who Helped').length") == 1
        assert find('#undo').is_hidden()
        assert run('DOORS[522].label') in find('.mattered').inner_text()

    def ending(lesson):
        open_door()
        if lesson:
            assert run('!seenAny(523,524)')
        else:
            sound(True)
            assert run("quietPassage('542') && SND.playing===''")
            sound(False)
        inspect('542', lesson)
        glossary('piktuk')
        history(542)
        if not lesson:
            journal(542, 'piktuk')
        item = run("LEARN.ff['Who Helped']")
        assert find('.ffq').inner_text() == item[0] and item[1] is False
        press(find('.ffbtns button').nth(int(not lesson)))
        assert item[2] in find('.ffres').inner_text()
        assert run("PROG.ff['Who Helped']") == (not lesson)
        assert 'Étaples, France' in find('.mapbox').first.inner_text()
        journey_map = find('#sheet .mapbox .mapwrap').first
        assert not journey_map.evaluate("w=>w.classList.contains('zoomed')")
        press('#sheet .mapbox .mapbigbtn')
        assert journey_map.evaluate("w=>w.classList.contains('zoomed')")
        print(width, 'Map enlarged', find('#sheet .mapbox .mapbigbtn').first.inner_text(), flush=True)
        press('#sheet .mapbox .mapbigbtn')
        assert not journey_map.evaluate("w=>w.classList.contains('zoomed')")
        press('#sheet button:has-text("Show me on the big map")')
        assert 'Étaples, France' in find('.mapbox').first.inner_text()
        # The quiz pool is built on rendering an ending. Return from the
        # epilogue after opening its History Note so it has priority.
        for title in ('Epilogue: 2026', 'Watch the journeys', 'Big Questions', 'The Gaels Today', 'Put it in order'):
            press(f'#sheet button:has-text("{title}")')
            close = 'Close the map' if title == 'Watch the journeys' else '← Back'
            press(f'#sheet button:has-text("{close}")')
            at(542)
            assert art.get_attribute('data-clachan') == '542'
            assert 'already answered' in find('.ffbox').inner_text()
        quiz(542, lesson)
        press('.mattered button')
        at(522)
        assert not run("RUNPATH.some(x=>x.to==='542')")
        open_door()
        assert run("PROG.doors.filter(d=>d==='522').length") == 1
        if lesson:
            press('.mattered button')
            at(522)
            home(True)
        else:
            cross(24, 542, 0, 'Kirsty')
            cross(219, 542, 0, 'Angus')
            cross(222, 542, 1, 'Angus')
            press('#sheet button:has-text("Play as Angus")')
            press('.placebox button.primary')
            at(222)
            cross(542, 222, 0, 'Mary')
            undo(220)
            undo(218)
            undo(219)
            cross(542, 219, 0, 'Mary')
            page.goto(SITE + 'milling-table/?continue=kirsty', timeout=180000)
            at(24)
            cross(542, 24, 0, 'Mary')

    approach(False)
    follow([519, 520, 521, 522])
    assert run("!DOORS[522].need() && !seenAny(24,25,542)")
    door = find('#sheet .door.locked')
    assert door.is_visible() and run('DOORS[522].lock') in door.inner_text()
    assert find('#sheet .choices button.choice').all_inner_texts() == run('STORY[522].c.map(c=>c[0])')
    carry_item(522, 'songbook', '512')
    resume(522)
    assert run("carrySolved.has('522.songbook')")
    home(False)
    print(width, 'Through 523 and 524 to the quiz passed', flush=True)
    winter(False)
    begin('mary', 501, [503, 504, 505, 506, 508, 509, 510, 511, 512, 514, 515,
                        517, 518, 519, 520, 521, 522])
    ending(False)
    print(width, 'First winter at 24, ending, second trip and preview returns passed', flush=True)
    page.close()

    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art').first
    tip = find('#looktip')
    modal = find('dialog.folio[open]')
    lens = modal.locator('svg.art')
    search = find('#sheet .carry-search')
    ward = find('#sheet svg.art[data-clachan="511"]')
    glint = ward.locator('[data-glint=g4]')
    winter(True)
    page.goto(SITE + 'milling-table/?second#character=mary', timeout=180000)
    approach(True)
    follow([519, 520, 521, 522])
    run('HTMLDialogElement.prototype.showModal=undefined')
    # Rebuild 522 only on the return. Both new views must work without
    # the native enlargement dialog in either direction.
    ending(True)
    press('#sheet button:has-text("Try a different path as Mary")')
    at(501)
    assert run("!trail.length && DOORS[522].need()")
    print(width, 'Snowshoes at 25, both quizzes, direct path and fallback passed', flush=True)
    page.close()
    assert not errors, errors


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
