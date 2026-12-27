"""Check Mary's News from France with python3 review-tests/milling_news_from_france.py.

Play both routes to Bramshott, both memories, both visits and the choice
between the lists and writing home. Check all five notes and one blackbird.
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
    'Officer': [(145, 409), (185, 536), (229, 690), (293, 487), (358, 591), (174, 764)],
    'Veil': [(159, 141), (273, 61), (351, 34), (146, 248)],
    'Uniform': [(1261, 268), (1349, 306), (1226, 364), (1310, 417), (1398, 409)],
    'Puttees and boots': [(1252, 592), (1247, 658), (1267, 702), (1358, 582),
                          (1369, 651), (1413, 691)],
    'Service cap': [(1311, 127), (1339, 135), (1351, 150)]}
CLEAR = [(43, 303), (382, 182), (458, 259), (502, 660), (708, 664), (752, 103),
         (841, 314), (969, 612), (1128, 251), (1139, 584), (1323, 180), (1220, 464),
         (1414, 466), (1311, 637), (1333, 746), (1599, 663), (1855, 438)]
MOTION = {'bird': (1451, 0, 1922, 166), 'clouds': (1393, 0, 1809, 166),
          'puddles': (1465, 615, 1936, 767)}
STILL = {'nurses, hands, paper, threshold and lane': (0, 0, 1180, 809),
         'cap and face': (1180, 0, 1384, 225),
         'soldier, hands and boots': (1180, 218, 1451, 809),
         'huts and lane': (1452, 180, 1941, 609)}
EFFECTS = ['thrush-flight', 'thrush-far', 'thrush-profile', 'thrush-near', 'thrush-beat',
           'thrush-beat', 'news-cloud'] + ['news-ripple']*4


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(EFFECTS), names
    assert svg.locator('[mask] [clip-path] .news-cloud').count() == 1
    moving = MOTION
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
        assert svg.evaluate("""e=>{
            const g=e.querySelector('[data-animal=blackbird]'), r=g.querySelector('rect').getBoundingClientRect()
            const bird=g.querySelector('.thrush-flight ellipse').getBoundingClientRect()
            return [bird.left,bird.right].every(x=>[bird.top,bird.bottom].every(y=>
                x>=r.left && x<=r.right && y>=r.top && y<=r.bottom &&
                document.elementFromPoint(x,y)?.closest('[data-animal]')===g))
        }"""), (t, 'bird outside target')
        assert offset == page.evaluate('[scrollX, scrollY]')
        pixels = session.send('Page.captureScreenshot', dict(format='png', clip=document_clip,
                                                             optimizeForSpeed=True))
        picture = Image.open(BytesIO(base64.b64decode(pixels['data']))).convert('RGB')
        assert picture.size == (clip['width'], clip['height'])
        return picture, state

    # Visit both banks and each wing position before measuring. After
    # 400% zoom Chromium can reuse an earlier, lower-resolution raster
    # of a wing or ring until that shape has been repainted once.
    for t in (50, 7900, 0, 3500, 1950, 8000, 275, 16000):
        capture(t)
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
            # Chromium may antialias the feather edges differently after a seek.
            # Only the start pose may vary. Every other pixel must match.
            if diff.getbbox():
                bounds = (*pixel(1628, 27), *pixel(1772, 114))
                print(width, t, 'loop raster', diff.getbbox(), diff.getextrema(), flush=True)
                assert max(high for _, high in diff.getextrema()) <= 8, (width, t, 'loop seam')
                outside = diff.copy()
                ImageDraw.Draw(outside).rectangle(bounds, fill='black')
                assert not outside.getbbox(), (width, t, 'loop seam outside bird', outside.getbbox())
        else:
            assert diff.getbbox(), (width, t, 'expected movement')
        if t < 2000:
            for name, (x, y, right, bottom) in moving.items():
                if name == 'clouds':
                    right = 1465  # Count sky clear of the bird.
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
    art = find('#sheet svg.art[data-clachan="514"]')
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
        page.goto(SITE + 'milling-table/?continue=mary', timeout=180000)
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
        assert targets.count() == 5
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
        ready()
        bird_state(found)
        assert find('#sheet .story p').all_inner_texts() == run('STORY[514].p')
        assert run('STORY[514].c') == [['Read the lists of names', 515], ['Write to your mother instead', 516]]
        assert run('STORY[514].snd') == [['wind', .4], ['rain', .2]]
        assert find('#sheet .forestbox button.secret').is_visible()
        assert run("FOREST.scenes[514].items") == ['songbook']

    def follow_up():
        choose(0, 515)
        assert 'Émile Landry' in find('#sheet .story').inner_text() and 'Basile' in find('#sheet .story').inner_text()
        assert find('#sheet .story .term').count()
        read(517)
        undo(515)
        undo(514)
        bird_state(True)
        choose(1, 516)
        assert 'mother in Gaelic' in find('#sheet .story').inner_text()
        read(517)
        undo(516)
        undo(514)
        bird_state(True)

    enter(True)
    read_news(513, False)
    assert run("!PROG.visited.includes('sM1') && !PACK.has('songbook')")
    assert art.get_attribute('role') == 'group'
    assert art.get_attribute('aria-label') == (
        'Mary and another nursing sister hold a newspaper between them. A soldier looks their way '
        'from the wet path between the hospital huts.')
    assert art.get_attribute('data-sky') == 'grey'
    assert art.locator('image').count() == 1
    assert not art.locator('animate,animateTransform,.story-lid,.anim-breathe,[data-tip-off],'
                           '[data-glint]').count()
    assert find('#sheet .folio-bar > span').last.text_content() == '5 details'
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
        assert run("readback.every(a=>a[0]==='en-CA') && STORY[514].p.every(t=>"
                   "readback.map(a=>a[1]).join(' ').includes(t))")
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(note for note, point in regions))
    assert notes == run('[MTX.officer, MTX.veil, MTX.tunic, MTX.puttees, MTX.peaked]')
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
    assert buttons.count() == len(notes) + 1
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert words.inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')

    assert buttons.last.inner_text() == 'An animal is hiding here'
    target = lens.locator('[data-animal=blackbird]')
    if touch:
        target.tap()
    else:
        target.click()
    check_bird(words)
    assert buttons.last.inner_text() == 'Blackbird'
    buttons.last.press('Enter')
    buttons.last.press('Space')
    check_bird(words)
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

    page_bird()
    resume(514)
    bird_state(True)
    press('.folio-open')
    assert modal.locator('.folio-tip').last.inner_text() == 'Blackbird'
    press('.folio-close')
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory
    for on in (True, False):
        if not find('#soundBtn').is_visible():
            press('#menuBtn')
        press('#soundBtn')
        if touch:
            find('#soundBtn').wait_for(state='hidden')
        assert run('SND.on') == on
        if on:
            assert run("SND.playing==='514'")
    press('.ha-launch')
    assert find('.history-atlas[open] svg').first.is_visible()
    page.keyboard.press('Escape')
    at(514)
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
            assert buttons.all_inner_texts() == list(SPOTS) + ['Blackbird']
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
    memory(True)
    follow_up()
    undo(513)
    for i in range(2):
        state = run(saved)
        press('.pop-med .popchip')
        press('.pop-med button:has-text("Read more")')
        press(find('button.primary:has-text("Back to the story")').nth(i))
        at(513)
        assert state == run(saved)
        read(514)
        bird_state(True)
        undo(513)
    for n in (511, 510, 509):
        undo(n)
    bird_state(True)
    page_bird()
    read(510)
    read(511)
    read_news(512, True)
    memory(True)
    undo(512)
    undo(511)
    detour(False)
    read_news(513, True)
    memory(True)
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
    bird_state(True)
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
    art = find('#sheet svg.art[data-clachan="514"]')
    ward = find('#sheet svg.art[data-clachan="511"]')
    glint = ward.locator('[data-glint=g4]')
    search = find('#sheet .carry-search')
    tip = find('#looktip')
    enter(False)

    read_news(513, True)
    assert run("!PROG.visited.includes('sM1')")
    page_bird()
    resume(514)
    bird_state(True)
    press('.folio-open')
    assert find('.folio-tip').last.inner_text() == 'Blackbird'
    find('.folio-tip').last.press('Enter')
    check_bird(find('dialog[open] .folio-text [aria-live]'))
    press('.folio-close')
    memory(False)
    follow_up()
    undo(513)
    undo(511)
    read_news(512, True)
    memory(False)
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
    read_news(513, True)
    page_bird()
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
    memory(False)
    print(width, 'letter memory, both answers, both choices and dialog fallback passed', flush=True)

    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
