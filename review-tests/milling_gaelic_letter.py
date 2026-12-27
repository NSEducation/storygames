"""Play both paths to Mary's letter and the hidden songbook in offline Chromium.

Run python3 review-tests/milling_gaelic_letter.py. Check both paintings at
reading size, in Look closer and on saved returns with and without the book.
"""
import base64
import shutil
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    '516': {
        'Letter': [(292, 614), (647, 561), (695, 716), (420, 674), (860, 721)],
        'Blacked-out words': [(390, 600), (511, 578), (399, 642), (524, 616)]},
    'sM2': {
        'Songbook': [(136, 410), (328, 686), (472, 420), (703, 466),
                     (1001, 451), (1046, 266), (1308, 532)],
        'Nurse’s veil': [(1344, 282), (1498, 447), (1714, 313), (1860, 746)]}}
CLEAR = {
    '516': [(225, 474), (1025, 703), (862, 560), (798, 584), (823, 471),
            (541, 457), (1101, 688), (1379, 134), (1637, 361), (1915, 604)],
    'sM2': [(116, 310), (480, 211), (1152, 243), (1443, 572),
            (1518, 668), (1140, 729), (386, 772)]}
MOTION = {
    '516': {'lamp': (0, 0, 300, 378), 'wood': (0, 636, 197, 809),
            'dust': (300, 42, 480, 377)},
    'sM2': {'brass': (0, 0, 290, 213), 'wood': (0, 224, 332, 337),
            'dust': (296, 0, 815, 216)}}
STILL = {
    '516': {'Mary and pen': (703, 0, 1942, 809),
            'letter, hand and ink': (202, 392, 1942, 809), 'ink': (136, 397, 314, 590)},
    'sM2': {'veil and upper fold': (831, 0, 1942, 809),
            'print and pages': (0, 358, 1942, 809), 'spine': (345, 233, 1000, 809)}}


def check_motion(svg):
    key = svg.get_attribute('data-clachan')
    moving = MOTION[key].copy()
    expected = ['writing-lamp'] + ['letter-dust']*10
    if svg.locator('[data-glint=g5]').is_visible():
        moving['glint'] = (510, 130, 603, 226)
        expected.append('twinkle')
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

    def paragraphs(target):
        return run(r"n=>STORY[n].p.map(p=>p.replace(/\[\[[^|]+\|([^\]]+)\]\]/g,'$1'))", target)

    def resume(target):
        state = run(saved)
        page.goto(SITE + 'milling-table/?continue=mary', timeout=180000)
        at(target)
        assert run(saved) == state
        assert find('#sheet .story p').all_inner_texts() == paragraphs(target)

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
        read(509)
        bird_state(False)
        if not market:
            page_bird()
            bird_state(True)
        for n in (510, 511):
            read(n)
        assert glint.is_visible() and not find(visit).count()
        assert run("STORY[511].c.map(c=>c[1])") == [512, 513]

    def detail_keys():
        ready()
        targets = art.locator('[data-tip]')
        assert targets.count() == 2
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

    def bird_state(found):
        mark = find('#sheet [data-animal=blackbird]')
        assert mark.count() == find('#sheet [data-animal]').count() == 1
        assert mark.get_attribute('tabindex') == '0' and mark.get_attribute('role') == 'button'
        name = 'Blackbird' if found else 'An animal is hiding here'
        assert mark.get_attribute('aria-label') == name
        assert mark.evaluate("e=>e.classList.contains('found')") == found
        assert run('PROG.chicks') == (['blackbird'] if found else [])
        assert min(mark.bounding_box()[k] for k in ('width', 'height')) >= 44

    def check_bird(card):
        bird_state(True)
        assert 'lòn-dubh' in card.inner_text() and 'lawn DOO' in card.inner_text()
        link = card.locator('a[href="https://www.cainntmomhathar.com/"]')
        assert 'Cainnt mo Mhàthar' in link.inner_text()
        assert link.get_attribute('target') == '_blank' and link.get_attribute('rel') == 'noopener'

    def page_bird():
        mark = find('#sheet [data-animal=blackbird]')
        press(mark, 'Space')
        pop = find('#animalpop')
        assert pop.is_visible() and 'lòn-dubh · Blackbird' in pop.inner_text()
        check_bird(pop)
        assert run("document.activeElement.matches('#animalpop button')")
        page.keyboard.press('Escape')
        assert not pop.is_visible()

    def read_news(previous, found):
        choose(previous-512, previous)
        assert run("STORY[current].next") == 514
        if previous == 512:
            assert find('.pop-riddle .popchip').is_visible()
        else:
            assert find('.pop-med .popchip').is_visible()
        read(514)
        bird_state(found)
        assert find('#sheet .story p').all_inner_texts() == run('STORY[514].p')
        assert run('STORY[514].c') == [['Read the lists of names', 515], ['Write to your mother instead', 516]]
        assert run('STORY[514].snd') == [['wind', .4], ['rain', .2]]
        assert find('#sheet .forestbox button.secret').is_visible()
        assert run("FOREST.scenes[514].items") == ['songbook']

    def glint_target():
        mark = art.locator('[data-glint=g5]')
        assert mark.get_attribute('role') == 'button' and mark.get_attribute('tabindex') == '0'
        assert mark.get_attribute('aria-label') == 'Something glints here'
        assert mark.evaluate("""g=>{
            const m=g.getScreenCTM(), x=m.e+172*m.a, y=m.f+55*m.d
            return [[0,0],[0,-21],[0,21],[-21,0],[21,0]].every(([dx,dy])=>
                document.elementFromPoint(x+dx,y+dy)?.closest('.glint')===g)
        }""")
        return mark

    def inspect(key, fallback=False):
        nonlocal notes
        ready()
        spots = SPOTS[key]
        assert art.get_attribute('data-clachan') == key
        assert art.get_attribute('role') == 'group'
        assert art.get_attribute('data-sky') == 'room'
        assert art.get_attribute('aria-label') == {
            '516': 'Mary pauses with her pen over a letter to her mother in Gaelic. Two strokes of black ink cross the writing beside the lamp.',
            'sM2': 'A small, worn songbook in English and Gaelic lies open in lamplight beside a nursing sister’s white veil.'}[key]
        assert art.locator('image').count() == 1
        assert not art.locator('animate,animateTransform,.story-lid,.anim-breathe,'
                               '[data-tip-off],[data-animal]').count()
        if key == '516':
            glint_target()
        else:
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
        if key == '516':
            assert notes == run("[MTX.letter+' '+STORY_ASIDES[516].Letter, MTX.censor]")
        else:
            assert notes == run('[MTX.songbook, MTX.veilDesk]')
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
        assert find('#sheet .folio-bar > span').last.text_content() == '2 details'
        press('.folio-open')
        assert not find('.folio-motion').is_visible()
        assert find('.folio-level').inner_text() == '100%'
        playback(lens, False)
        assert lens.get_attribute('aria-label') == art.get_attribute('aria-label')
        board = modal.locator('.folio-canvas')
        words = modal.locator('.folio-text [aria-live]')
        unlabelled(lens)
        assert not lens.locator('[role=button],[tabindex]').count()
        assert not lens.locator('[data-glint=g5]').is_visible()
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
        if key == '516':
            glint_target()
        check_motion(art)
        press('.folio-open')
        playback(board, True)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '150%'
        board.evaluate('e=>e.scrollTo(0,0)')
        playback(board, True)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '200%'
        board.evaluate('e=>e.scrollTo(0,0)')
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
                if key == '516':
                    ready()
                    glint_target()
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
    secret = '#sheet button.secret:has-text("The songbook")'

    def write():
        choose(1, 516)
        assert find('#sheet .story p').all_inner_texts() == paragraphs(516)
        assert run("STORY[516].snd") == [['roomtone', .3]]
        assert run("STORY[516].next===517 && PACK.has('nursePencil')")
        assert art.get_attribute('data-clachan') == '516'

    def later(previous):
        read(517)
        assert 'You vote.' in find('#sheet .story').inner_text()
        read(518)
        assert 'Kepe’kek' in find('#sheet .story').inner_text()
        undo(517)
        undo(previous)
        undo(514)

    def visit_book(early):
        inventory = run('[...PACK]')
        assert ('songbook' in inventory) == early
        assert not find(secret).count()
        inspect('516', fallback=early)
        ready()
        press(glint_target(), 'Space')
        assert not art.locator('[data-glint]').count()
        assert run("PROG.glints.includes('g5') && PROG.secrets.includes('sM2')")
        assert not run("PROG.visited.includes('sM2')")
        if not early:
            resume(516)
            assert not art.locator('[data-glint]').count()
        press(secret)
        assert run("PROG.visited.includes('sM2')")
        assert run('GAME.secrets.sM2.p') == find('#sheet .story p').all_inner_texts()
        assert run('GAME.secrets.sM2.fact') in find('#sheet .fact').inner_text()
        assert find('#undo').is_hidden()
        inspect('sM2', fallback=early)
        if early:
            run('() => { HTMLDialogElement.prototype.showModal = window.savedModal }')
        press(back)
        at(516)
        assert run("!('sM2' in PROG.ff)") and not art.locator('[data-glint]').count()
        assert run('[...PACK]') == inventory
        press(secret)
        assert find('.ffbtns button').all_inner_texts() == ['Fact', 'Fiction']
        press(find('.ffbtns button').nth(int(early)))
        reply = find('.ffres').inner_text()
        assert ('Yes!' if early else 'Not quite.') in reply
        assert 'FICTION' in reply and 'English and Gaelic' in reply
        press(back)
        resume(516)
        assert run('PROG.ff.sM2') == early
        assert not art.locator('[data-glint]').count()
        press(secret)
        assert 'already answered' in find('.ffbox .hint').inner_text()
        assert not find('.ffbtns').count() and find('.ffres').inner_text() == reply
        assert art.get_attribute('data-clachan') == 'sM2'
        assert run('[...PACK]') == inventory
        press(back)
        assert art.get_attribute('data-clachan') == '516'
        print(width, 'saved songbook and return to writing. Already in bag', early, flush=True)

    enter(True)
    read_news(513, False)
    assert run("!PROG.visited.includes('sM1') && !PACK.has('songbook')")
    assert run("!trail.includes('506') && trail.includes('507') && !trail.includes('512')")
    memory(True)
    write()
    assert run("!trail.includes('515') && PACK.has('mkbasket')")
    resume(516)
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    for on in (True, False):
        if not find('#soundBtn').is_visible():
            press('#menuBtn')
        press('#soundBtn')
        if touch:
            find('#soundBtn').wait_for(state='hidden')
        assert run('SND.on') == on
        if on:
            assert run("SND.playing==='516'")
    press(search)
    assert run("PACK.has('letter')")
    visit_book(False)
    later(516)
    choose(0, 515)
    assert art.get_attribute('data-clachan') == '515'
    later(515)
    undo(513)
    undo(511)
    read_news(512, False)
    write()
    assert not art.locator('[data-glint]').count() and find(secret).is_visible()
    assert not run("PACK.has('songbook')")
    for n in (517, 518, 519, 520, 521, 522):
        read(n)
    assert not run("PACK.has('songbook')")
    page.close()

    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art').first
    ward = find('#sheet svg.art[data-clachan="511"]')
    glint = ward.locator('[data-glint=g4]')
    search = find('#sheet .carry-search')
    tip = find('#looktip')
    enter(False)
    detour(True)
    read_news(513, True)
    write()
    later(516)
    assert not run("PROG.secrets.includes('sM2')")
    undo(513)
    undo(511)
    choose(0, 512)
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
    resume(512)
    assert search.is_disabled() and run("PACK.has('songbook') && PROG.riddles.includes('r4')")
    read(514)
    memory(False)
    carry_item(514, 'songbook', '512')
    choose(0, 515)
    later(515)
    run('() => { window.savedModal = HTMLDialogElement.prototype.showModal }')
    run('HTMLDialogElement.prototype.showModal=undefined')
    write()
    press(search)
    assert run("PACK.has('letter')")
    visit_book(True)
    carry_item(516, 'nursePencil', '501')
    press('.pop-fact .popchip')
    fact = find('.pop-fact .poppanel:visible')
    assert 'Mac-Talla' in fact.inner_text() and '1892 to 1904' in fact.inner_text()
    assert run("quizPool(516).some(x=>x.page==='516' && x.kind==='f' && x.saw)")
    press(fact.locator('.popclose'))
    question = run("quizData()['516f']")
    assert question[1] == 'What was Mac-Talla?'
    for n in (517, 518, 519, 520, 521, 522):
        read(n)
    carry_item(522, 'songbook', '512')
    choose(0, 523)
    read(524)
    read(525)
    choose(1, 527)
    carry_item(527, 'letter', '516')
    choose(1, 529)
    assert run("carrySolved.has('514.songbook') && carrySolved.has('522.songbook')")
    press('.quizbody .primary')
    count = int(find('.quizcount').text_content().split(' of ')[1].split()[0])
    found = False
    for _ in range(count):
        if find('.quizq').inner_text() == question[1]:
            press(find('.quizopt').filter(has_text=question[2]))
            assert question[2] in find('.quizopt.is-right').inner_text()
            assert '1892 to 1904' in find('.quizsaid').inner_text()
            found = True
        else:
            press(find('.quizopt').first)
        press('.quizout button.primary')
    assert found and f'of {count}.' in find('.quizq').inner_text()
    assert not errors, errors
    print(width, 'both choices, fallback, later book and both quizzes passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
