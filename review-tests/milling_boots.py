"""Check Longuenesse, the train and Étaples from both Halifax choices.

Run python3 review-tests/milling_boots.py with offline Chromium.
"""
import base64
import shutil
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame

from milling_road_train import NOTES, sample

# Source coordinates on the 1942 × 809 illustration. The Red Ensign
# belongs to the folded cloth, never to either flag on the mast.
SPOTS = {
    '519': {
        'Stationary hospital': [(243, 361), (714, 343), (972, 341), (1440, 348), (1737, 272)],
        'The Red Ensign': [(1693, 605), (1821, 631)],
        'Officer': [(1209, 202), (1241, 401), (1139, 558), (1104, 731), (1313, 681)],
        'Veil': [(1174, 130), (1232, 26)],
        'Uniform': [(388, 273), (540, 187), (590, 346), (503, 466)],
        'Puttees and boots': [(448, 592), (452, 649), (596, 553), (691, 720)],
        'Service cap': [(607, 35), (640, 63)]},
    '521': {
        'Searchlights': [(977, 335), (1080, 227), (1148, 155), (1030, 62), (1245, 59), (1388, 350), (1088, 248), (1215, 15), (910, 12)],
        'Stationary hospital': [(219, 407), (836, 447), (1251, 505), (1486, 534), (1682, 561), (1856, 546)]}}
CLEAR = {
    '519': [(46, 324), (1624, 109), (1622, 145), (1563, 417),
            (792, 77), (852, 540), (918, 742), (1732, 766)],
    '521': [(726, 91), (366, 82), (1746, 297), (1414, 676), (1107, 757)]}
EFFECTS = {
    '519': {'field-snow', 'field-flurry', 'bubble-rings'},
    '521': {'camp-west', 'camp-east', 'camp-star', 'camp-cloud'}}
MOTION = {
    '519': {'snow on left': (163, 0, 295, 500), 'snow in gap': (700, 0, 1037, 531),
            'snow on right': (1460, 0, 1850, 465), 'water': (750, 642, 1010, 712)},
    '521': {'stars': (709, 75, 742, 106), 'left shaft': (798, 0, 1150, 440),
            'right shaft and cloud': (1150, 0, 1640, 490)}}
STILL = {
    '519': {'soldier': (307, 0, 687, 809), 'toe': (676, 674, 739, 754),
            'Mary': (1046, 0, 1443, 809), 'kit': (1557, 487, 1942, 809)},
    '521': {'foreground': (0, 498, 1942, 809), 'nearest tent': (0, 0, 695, 809),
            'second tent': (749, 384, 1004, 567), 'middle tent': (1140, 459, 1320, 589)}}

# Trace the individual peaks and poles. The second roof descends below
# y=369, with a sliver of lit sky beside the pole at (1016, 348).
SKY = [
    (798, 0), (798, 306), (838, 305), (838, 296), (849, 296), (849, 323),
    (886, 339), (928, 352), (981, 363), (1013, 369), (1013, 349), (1016, 347),
    (1019, 349), (1021, 372), (1043, 395), (1108, 440), (1196, 406),
    (1196, 386), (1207, 386), (1207, 405), (1246, 420), (1316, 434),
    (1316, 417), (1324, 417), (1324, 437), (1389, 484), (1439, 461),
    (1439, 448), (1446, 448), (1446, 461), (1502, 475), (1502, 465),
    (1505, 463), (1507, 465), (1508, 477), (1527, 484), (1576, 477),
    (1640, 470), (1640, 0)]


def check_motion(svg):
    key = svg.get_attribute('data-clachan')
    moving = MOTION[key]
    expected = EFFECTS[key]
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == expected, names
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

    # Allow one display pixel for antialiasing when mapping the sky
    # outline through the SVG's fractional scale and position.
    if key == '521':
        sky = Image.new('L', (clip['width'], clip['height']))
        # Round the projected vertices to the nearest pixel. Truncating
        # every vertex shifts the sloping roofs up and left, particularly
        # when the dialog starts a fraction of a pixel above the crop.
        outline = [(round(x0 + dx*x), round(y0 + dy*y)) for x, y in SKY]
        ImageDraw.Draw(sky).polygon(outline, fill=255)
        sky = sky.filter(ImageFilter.MaxFilter(3))
    initial = None
    changes = {name: 0 for name in moving if name != 'stars'}
    phases = (220, 430, 660, 820, 1150, 1350, 1680, 2250, 2750, 3100, 3690, 3950, 4080, 4900, 5300, 6120, 7250, 7950)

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
            for name in changes:
                x, y, right, bottom = moving[name]
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)

        # The small, faint star is dimmest at 21% of the loop and
        # brightest at 51%. Check its full range independently of the
        # two shafts, both of which must read in the first two seconds.
        if key == '521' and t in (1680, 4080):
            x, y, right, bottom = moving['stars']
            star = current.crop((*pixel(x, y), *pixel(right, bottom)))
            opacity = next(float(values[3]) for values in state if values[0] == 'camp-star')
            if t == 1680:
                assert abs(opacity - .02) < .001
                dim = star
            else:
                peak = ImageChops.difference(star, dim).convert('L').getextrema()[1]
                assert abs(opacity - .46) < .001
                # The radius can be less than one screen pixel.
                assert peak > 0, (width, 'faint star', peak)
                print(width, 'star brightness range', peak, flush=True)
        for name, (x, y, right, bottom) in STILL[key].items():
            box = (*pixel(x, y), *pixel(right, bottom))
            assert not diff.crop(box).getbbox(), (width, t, 'movement on', name, diff.crop(box).getbbox())
        mask = ImageDraw.Draw(diff)
        if key == '521':
            diff.paste('black', mask=sky)
        for region, (x, y, right, bottom) in moving.items():
            if key == '521' and region != 'stars':
                continue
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
            'PROG.visited,PROG.ff,PROG.riddles,PROG.games,PROG.chicks,PROG.docs]'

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
        assert art.get_attribute('data-sky') == ('winter' if key == '519' else 'night')
        assert art.get_attribute('aria-label') == {
            '519': 'Mary steps over the mud onto a board as a soldier finds his footing in falling snow. A folded Red Ensign lies with the kit at the door. A separate white flag with a red cross flies below the Union flag outside the hospital tents.',
            '521': 'Hospital tents in the dark, with beams of searchlights crossing a night sky above them'}[key]
        assert run('n=>ART.SET[n===519?"muddyPath":"hospitalNight"]("test").includes("data-clachan")', int(key))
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
        assert notes == run('[MTX.stationary, MTX.redensign, MTX.officer, MTX.veil, MTX.tunic, MTX.puttees, MTX.peaked]'
                            if key == '519' else '[MTX.searchlights, MTX.stationary]')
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
        press(search)
        assert run("PACK.has('nursePencil')")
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
            press(search)
            assert run("PACK.has('songbook')")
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

    def train():
        ready()
        assert art.get_attribute('data-clachan') == '520'
        regions = art.evaluate(POINTS)
        labels = list(dict.fromkeys(text for text, _ in regions))
        assert {text.split('|')[0] for text in labels} == NOTES[520]
        for note, point in regions:
            assert point, note
            if touch:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(*point)
            assert tip.is_visible() and tip.locator('strong').inner_text() == note.split('|')[0]
            assert tip.locator('span').inner_text() == note.split('|')[1]
            if touch:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(4, 80)
        press('.folio-open')
        assert find('.folio-tip').count() == 11
        for i, text in enumerate(labels):
            press(find('.folio-tip').nth(i))
            assert find('.folio-text [aria-live]').inner_text() == text.replace('|', ' — ', 1)
        press('.folio-close')
        ready()
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        sample(art, 520)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        press('#sheet .gamelink')
        press('.pa-bar button:has-text("Start")')
        press('.pa-bar button:has-text("Pause")')
        press('.pa-bar button:has-text("Carry on")')
        press('#sheet button:has-text("← Back")')
        at(520)
        assert art.get_attribute('data-clachan') == '520'

    def history():
        assert not search.count()
        assert run("QUIET.has(current) && quietPassage('521') && !STORY[521].snd.length")
        press('.pop-note .popchip')
        panel = find('#sheet .pop-note .poppanel:visible')
        assert run('STORY[521].hnote') in panel.inner_text()
        assert run("quizPool(521).some(x=>x.page==='521' && x.kind==='h' && x.saw)")
        press(panel.locator('.popclose'))

    def france(fallback):
        if fallback:
            run('() => {window.savedModal=HTMLDialogElement.prototype.showModal;'
                'HTMLDialogElement.prototype.showModal=undefined}')
        else:
            sound(True)
        read(519)
        if not fallback:
            assert run("SND.playing==='519'")
            sound(False)
            carry_item(519, 'nursePencil', '501')
            resume(519)
            assert run("carrySolved.has('519.nursePencil')")
        inspect('519', fallback)
        read(520)
        if not fallback:
            train()
            sound(True)
            assert run("SND.playing==='520'")
        read(521)
        history()
        if not fallback:
            assert run("SND.on && SND.playing===''")
            sound(False)
            resume(521)
            # The quiz prioritizes notes seen in this document only.
            history()
        inspect('521', fallback)
        if fallback:
            run('() => {HTMLDialogElement.prototype.showModal=window.savedModal}')
        read(522)
        undo(521)
        undo(520)
        undo(519)
        undo(518)
        for n in (519, 520, 521, 522):
            read(n)
        assert find('#sheet .door.locked').is_visible()
        if not fallback:
            carry_item(522, 'songbook', '512')

    def home(market):
        choose(int(market), 523 + int(market))
        if not market:
            read(524)
        read(525)
        choose(int(market), 526 + int(market))
        if not market:
            read(527)
        assert run("PACK.has('mkbasket')") == market
        choose(1, 529)
        question = run("quizData()['521h']")
        assert question[0] == 't' and question[2] is True
        press('.quizbody .primary')
        count = int(find('.quizcount').inner_text().split(' of ')[1].split()[0])
        seen = False
        for _ in range(count):
            if find('.quizq').inner_text() == question[1]:
                seen = True
                press(find('.quizopt').nth(int(market)))
                assert 'True' in find('.quizopt.is-right').inner_text()
                assert bool(find('.quizopt.is-wrong').count()) == market
                assert find('.quizsaid').inner_text() == run('STORY[521].hnote')
            else:
                press('.quizopt')
            press('.quizout button.primary')
        assert seen and f'of {count}.' in find('.quizq').inner_text()
        assert not errors, errors

    for market in (False, True):
        if market:
            page.close()
            page = new_page('reduce')
            find, run = page.locator, page.evaluate
            art = find('#sheet svg.art').first
            tip = find('#looktip')
            search = find('#sheet .carry-search')
            ward = find('#sheet svg.art[data-clachan="511"]')
            glint = ward.locator('[data-glint=g4]')
        approach(market)
        france(fallback=market)
        home(market)
        print(width, 'Halifax market' if market else 'John’s letter', 'to the quiz passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
