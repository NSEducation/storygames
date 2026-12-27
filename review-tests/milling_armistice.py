"""Follow both routes into and out of the Armistice in Mary’s story.

Run python3 review-tests/milling_armistice.py with offline Chromium.
"""
import base64
import shutil
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


ALT = {
    '525': 'Mary gathers her apron and looks back across the lane. A fellow nurse stands beside her. Under strings of flags one soldier waves and another sits listening.'}
SPOTS = {
    '525': {
        'Flags': [(789, 108), (997, 122), (1200, 110), (1356, 88), (1525, 53), (1113, 187), (1291, 158)],
        'Blouse and skirt': [(973, 319), (981, 483), (1018, 586)],
        'Button boots': [(936, 657), (946, 700), (981, 661), (1000, 690)],
        'Wide hat': [(977, 203), (1031, 195)],
        'Wool cloth': [(1165, 327), (1147, 403), (1883, 334), (1853, 512), (740, 310)],
        'Work boots': [(1123, 701), (1156, 674), (1200, 685), (1793, 731)],
        'Flat cap': [(1140, 209)],
        'Felt hat': [(1876, 142)],
        'Officer': [(373, 165), (548, 475), (321, 550), (637, 186), (659, 377), (714, 591)],
        'Veil': [(213, 177), (135, 414), (543, 215)],
        'Uniform': [(1439, 255), (1542, 274), (1511, 404), (1540, 528), (1708, 369)],
        'Puttees and boots': [(1450, 624), (1571, 678), (1442, 717), (1619, 743),
                              (1691, 491), (1692, 577), (1789, 498), (1785, 579)],
        'Service cap': [(1565, 154), (1738, 270)]}}
CLEAR = {
    '525': [(40, 509), (625, 67), (857, 57), (1303, 37), (1268, 223), (1323, 566),
            (1133, 248), (1036, 335), (1077, 770), (876, 667), (1365, 747), (736, 230),
            (1469, 189), (1541, 190), (1612, 476), (1754, 435), (1883, 182), (1817, 192)]}
MOTION = {
    '525': {'flight': (805, 3, 1230, 86), 'cloud': (1236, 3, 1412, 61)}}
STILL = {
    '525': {'crowd, hands, clothes and both soldiers': (0, 134, 1942, 809),
            'both nurses, faces, aprons and veils': (0, 0, 788, 809),
            'wave and both service caps': (1420, 0, 1942, 809),
            'middle pennants': (813, 99, 1199, 145)}}


def check_motion(svg):
    key = svg.get_attribute('data-clachan')
    moving = MOTION[key]
    expected = ['armistice-cloud'] + ['armistice-flight']*3 + ['armistice-wing']*6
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

    # Keep the viewport fixed throughout. Locator screenshots can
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
    assert min(changes.values()) >= 2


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
        assert art.get_attribute('data-sky') == 'grey'
        assert art.get_attribute('aria-label') == ALT[key]
        assert run('ART.SET.armistice("test").includes("data-clachan")')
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
        assert len(regions) == 26
        notes = list(dict.fromkeys(note for note, point in regions))
        assert notes == run('[MTX.flags525, MTX.blouse, MTX.wboots, MTX.wide, MTX.jacket, MTX.mboots,'
                            ' MTX.flatcap, MTX.felt, MTX.officer, MTX.veil, MTX.tunic, MTX.puttees, MTX.peaked]')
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

    def quiz(wrong):
        question = run("quizData()['525f']")
        assert question[:3] == ['m', 'Where are the nursing sisters of the Llandovery Castle remembered?',
                                'On the Halifax Memorial in Point Pleasant Park']
        assert run("quizPool(current).filter(x=>x.page==='525' && x.kind==='f' && x.saw).length") == 1
        assert run("!quizPool(current).some(x=>x.page==='542')")
        press('.quizbody .primary')
        count = int(find('.quizcount').inner_text().split(' of ')[1].split()[0])
        seen = False
        for _ in range(count):
            if find('.quizq').inner_text() == question[1]:
                seen = True
                press(find('.quizopt').filter(has_text=question[3 if wrong else 2]))
                assert question[2] in find('.quizopt.is-right').inner_text()
                assert bool(find('.quizopt.is-wrong').count()) == wrong
                assert find('.quizsaid').inner_text() == run('STORY[525].fact')
            else:
                press('.quizopt')
            press('.quizout button.primary')
        assert seen and f'of {count}.' in find('.quizq').inner_text()
        assert not errors, errors

    def reach_armistice(market):
        approach(market)
        for n in (519, 520, 521, 522):
            read(n)
        assert not run("DOORS[522].need()")
        if market:
            choose(1, 524)
            assert run("!trail.includes('523') && !seenAny(523)")
            assert run("RUNPATH.at(-1).label") == 'Ask Frank what he will do when he goes home'
        else:
            carry_item(522, 'songbook', '512')
            choose(0, 523)
            glossary('welalin')
            glossary('tapadhleat')
            read(524)
            assert run("trail.at(-1)==='523' && knowsWords('welalin','tapadhleat')")
        glossary('indianagent')
        if market:
            # The ordinary reading surface must work without native dialogs.
            run('HTMLDialogElement.prototype.showModal=undefined')
        read(525)
        assert run('STORY[525].place') == 'Étaples, November 11, 1918'
        assert run('STORY[525].snd') == [['churchbell', .6], ['crowd', .5], ['snare', .3]]
        assert find('#sheet .story p').all_inner_texts() == paragraphs(525)
        assert find('#sheet .choices button.choice').all_inner_texts() == run('STORY[525].c.map(c=>c[0])')
        sound(True)
        assert run("!quietPassage('525') && SND.playing==='525'")
        sound(False)
        inspect('525', market)
        press('.pop-fact .popchip')
        panel = find('#sheet .pop-fact .poppanel:visible')
        assert run('STORY[525].fact') in panel.inner_text()
        press(panel.locator('.popclose'))
        if not market:
            resume(525)
            journal(525, 'indianagent')
        undo(524)
        read(525)
        assert art.get_attribute('aria-label') == ALT['525']
        choose(int(market), 526 + int(market))
        if not market:
            read(527)
        assert run("PACK.has('mkbasket')") == market
        assert run("trail.includes('526')") != market
        choose(1, 529)
        quiz(market)
        print(width, 'Armistice, departure, return and quiz passed', market, flush=True)
        page.close()

    reach_armistice(False)
    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art').first
    tip = find('#looktip')
    search = find('#sheet .carry-search')
    ward = find('#sheet svg.art[data-clachan="511"]')
    glint = ward.locator('[data-glint=g4]')
    reach_armistice(True)

    # The third choice belongs to a different ending. No Armistice
    # picture or quiz question should appear on this path.
    page = new_page('reduce')
    find, run = page.locator, page.evaluate

    def begin(hero, target, route):
        page.goto(SITE + 'milling-table/?check=' + hero + '#character=' + hero, timeout=180000)
        press('.class-start')
        at(target)
        for n in route:
            if run('STORY[current].next') == n:
                read(n)
            else:
                index = run('n=>STORY[current].c.findIndex(c=>c[1]===n)', n)
                assert index >= 0
                choose(index, n)

    begin('kirsty', 1, [4, 8, 9, 12, 13, 15, 16, 17, 19, 20, 21, 22, 24])
    assert run('seenAny(24) && !seenAny(25) && DOORS[522].need()')
    begin('mary', 501, [503, 504, 505, 506, 508, 509, 510, 511, 512, 514, 515,
                        517, 518, 519, 520, 521, 522])
    press('#sheet button.choice.door')
    at(542)
    assert run("PROG.doors.includes('522') && trail.at(-1)==='522'")
    assert run("!seenAny(523,524,525) && !quizPool(current).some(x=>x.page==='525')")
    assert find('#sheet .art').first.get_attribute('data-clachan') == '542'
    assert find('.end-name').inner_text() == 'Ending: Who Helped'
    page.close()
    assert not errors, errors


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
