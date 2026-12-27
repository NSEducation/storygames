"""Play both routes to John’s bedside with python3 review-tests/milling_beside_john.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Wounded soldier': [(1367, 448), (1440, 531), (1498, 466), (1325, 506), (1381, 600),
                        (1039, 609), (938, 619), (1247, 643), (1510, 759), (1485, 707)],
    'Officer': [(516, 313), (466, 245), (396, 355), (394, 444), (222, 528), (447, 610),
                (340, 705), (491, 465), (245, 663), (531, 702)],
    'Veil': [(382, 137), (303, 201), (205, 343), (156, 420), (121, 492), (75, 645), (58, 698)]}
STILL = {'Mary and the other beds': (0, 0, 875, 809), 'patients and bedding': (875, 288, 1942, 809),
         'chart': (1111, 0, 1445, 309), 'lamp': (1748, 253, 1930, 553)}
MOTION = {'moonlit window': (885, 24, 1108, 275), 'near panes': (1458, 50, 1648, 240),
          'far pane': (1790, 10, 1866, 214)}
EFFECTS = ['bramshott-drop'] * 8


def check_motion(svg, sparkle):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(EFFECTS + ['twinkle']*sparkle), names
    moving = MOTION.copy()
    if sparkle:
        moving['Witley glint'] = (1670, 120, 1760, 210)
    else:
        assert not svg.locator('[data-glint=g4]').is_visible()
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
    phases = (220, 430, 660, 820, 1150, 1350, 1680, 2250, 2750, 3100, 3690, 3950)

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
    for t in (0, 0, 3500, 1950, 4000, 275, 8000, *phases):
        current, state = capture(t)
        if initial is None:
            initial, start = current, state
            continue
        width = current.width
        diff = ImageChops.difference(initial, current)
        if t in (0, 4000, 8000):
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
    print(width, '0/4/8 exact. First two seconds', changes, flush=True)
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

    # No switches or media changes in this fresh context. Every pixel in
    # both views must repeat exactly at zero, four and eight seconds.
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
    fresh.locator('#sheet button.primary:has-text("Keep reading")').press('Enter')
    fresh.wait_for_function('Number(current) === 508')
    fresh.locator('#sheet button.primary:has-text("Keep reading")').press('Enter')
    fresh.wait_for_function('Number(current) === 509')
    fresh.locator('#sheet button.primary:has-text("Keep reading")').press('Enter')
    fresh.wait_for_function('Number(current) === 510')
    fresh.locator('#sheet button.primary:has-text("Keep reading")').press('Enter')
    fresh.wait_for_function('Number(current) === 511')
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="511"]')
    scene.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
    fresh.mouse.move(2, 2)
    fresh.wait_for_timeout(540)
    check_motion(scene, True)
    fresh.locator('#sheet .folio-open').press('Enter')
    enlarged = fresh.locator('dialog.folio[open] .folio-canvas svg.art')
    enlarged.wait_for()
    check_motion(enlarged, False)
    fresh.locator('.folio-close').press('Enter')
    assert fresh.evaluate('PROG.chicks') == []
    # Leave the glint alone, skip the visit and make either decision.
    assert fresh.locator('#sheet [data-glint=g4]').is_visible()
    assert not fresh.locator('#sheet button.secret').count()
    fresh.locator('#sheet button.choice:not(.pq-card *):visible').nth(1).press('Enter')
    assert fresh.evaluate('Number(current) === 513')
    fresh.locator('#undo').press('Enter')
    assert fresh.evaluate("Number(current) === 511 && !PROG.glints.includes('g4')")
    # A reader who missed the London bird can still find one at Bramshott.
    fresh.emulate_media(reduced_motion='reduce')
    for n in (512, 514):
        if n == 512:
            fresh.locator('#sheet button.choice:not(.pq-card *):visible').first.press('Enter')
        else:
            fresh.locator('#sheet button.primary:has-text("Keep reading")').press('Enter')
        assert fresh.evaluate('Number(current)') == n
    fresh.locator('#sheet [data-animal=blackbird]').press('Space')
    assert fresh.evaluate('PROG.chicks') == ['blackbird']
    assert 'lòn-dubh · Blackbird' in fresh.locator('#animalpop').inner_text()
    fresh.keyboard.press('Escape')
    for n in (512, 511, 510, 509):
        fresh.locator('#undo').press('Enter')
        assert fresh.evaluate('Number(current)') == n
    scene = fresh.locator('#sheet svg.art[data-clachan="509"]')
    assert scene.locator('[data-animal=blackbird]').get_attribute('aria-label') == 'Blackbird'
    scene.locator('[data-animal=blackbird]').press('Enter')
    assert fresh.evaluate('PROG.chicks') == ['blackbird']
    assert not errors, errors
    fresh.close()
    print(width, 'fresh page and enlargement repeated exactly at 0, 4 and 8 seconds', flush=True)

    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="511"]')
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
    press(search)
    assert search.is_disabled() and run("SEARCHED.has('507')")
    inventory.append('mkbasket')
    read(508)
    assert run("SND.playing") == '508'
    assert run('STORY[508].snd') == [['swell', .6], ['wind', .5], ['horn', .5]]
    press('.pop-fact .popchip')
    panel = find('#sheet .pop-fact .poppanel:visible')
    assert run('STORY[508].fact') in panel.inner_text()
    press(panel.locator('.popclose'))
    press('#sheet .story .term')
    assert 'NUR-sing SIS-tur' in find('#wordpop').inner_text()
    page.keyboard.press('Escape')
    assert not find('#wordpop').is_visible()
    question = run("quizData()['508f']")
    assert question[1:3] == ['What did soldiers call the Canadian nursing sisters?', 'Bluebirds']
    assert run("quizPool(508).some(x=>x.page==='508' && x.kind==='f' && x.saw)")
    read(509)
    assert run("SND.playing") == '509'
    assert run('STORY[509].snd') == [['rain', .6], ['crowd', .2]]
    press('#sheet [data-animal=blackbird]')
    assert run('PROG.chicks') == ['blackbird']
    page.keyboard.press('Escape')
    read(510)
    assert run("SND.playing") == '510'
    assert run('STORY[510].snd') == [['roomtone', .5], ['rain', .3]]
    assert run('STORY[510].next') == 511
    press('.pop-fact .popchip')
    assert run('STORY[510].fact') in panel.inner_text()
    press(panel.locator('.popclose'))
    question = run("quizData()['510f']")
    assert question[0] == 't' and question[2] and 'influenza' in question[1]
    assert run("quizPool(510).some(x=>x.page==='510' && x.kind==='f' && x.saw)")
    read(511)
    ready()
    assert run("SND.playing") == '511'
    assert run('STORY[511].snd') == [['roomtone', .4]]
    sound(False, 511)
    assert not run('GAME_AT[511] || crossOf(511) || storyActivity(511)')
    assert not run('CARRY.finds[511] || CARRY.uses[511]')
    assert not find('#sheet .cross, #sheet [data-tip-off], #sheet .pq-launch').count()
    assert not art.locator('animate, animateTransform, .story-lid, .anim-breathe, [data-animal]').count()
    paragraphs = run('STORY[511].p')
    assert len(paragraphs) == 3 and find('#sheet .story p').all_inner_texts() == paragraphs
    assert run('STORY[511].c.map(c=>c[1])') == [512, 513]
    assert art.get_attribute('aria-label') == (
        'Mary sits beside her brother John in the lamplit ward. His eyes are closed and his hand '
        'rests over hers. Two other men lie in beds by the windows.')
    assert art.get_attribute('data-sky') == 'wardnight'
    glint = art.locator('[data-glint=g4]')
    assert glint.get_attribute('role') == 'button' and glint.get_attribute('tabindex') == '0'
    assert glint.get_attribute('aria-label') == 'Something glints here'
    assert not find('#sheet button.secret').count()
    assert art.locator('image').count() == 1
    assert find('#sheet .folio-bar > span').last.text_content() == '3 details'
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('.carry-story [data-item=nursePencil]')
    assert 'Mary’s pencil' in find('.carry-story .carry-description').inner_text()

    press(search)
    assert search.is_disabled() and run("SEARCHED.has('511')")
    assert run('[...PACK]') == inventory
    press('.carry-story [data-item=mkbasket]')
    assert 'A basket with a lid' in find('.carry-story .carry-description').inner_text()
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert len(notes) == len(SPOTS) and len(regions) == 3
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert notes == run('[MTX.patient, MTX.officer, MTX.veil]')

    # Keep the hands, cloth, bedding, lamp, chart and the two men behind them clear.
    def unlabelled(svg):
        for x, y in [(657, 676), (734, 689), (803, 631), (1416, 392), (1221, 758),
                     (653, 345), (900, 380), (1823, 344), (1185, 243), (1674, 513)]:
            assert not svg.evaluate("""(s,[x,y])=>{
                const rect=s.getBoundingClientRect()
                return !!document.elementFromPoint(rect.x+rect.width*x/1942,rect.y+rect.height*y/809)
                    ?.closest('[data-tip],.folio-mark,[data-animal]')
            }""", [x, y])

    unlabelled(art)
    assert glint.evaluate('''g=>{
        const {x,y,width,height}=g.querySelector("circle").getBoundingClientRect()
        return [[0,0],[-21,0],[21,0],[0,-21],[0,21]].every(([dx,dy])=>
            document.elementFromPoint(x+width/2+dx,y+height/2+dy)?.closest('[data-glint]')===g)
    }''')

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
    unlabelled(lens)
    assert not lens.locator('[data-glint=g4]').is_visible()
    assert not lens.locator('[data-glint=g4][tabindex]').count()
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
    # Keep the moonlit window in view.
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

    print(width, "enlargement, motion and controls passed", flush=True)
    press('#myJourney')
    assert 'Bramshott' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    body = find('.pq-body')
    clues = find('.pq-clues button')
    saved = '[current,trail,[...PACK],[...carrySolved],PROG.docs,PROG.chicks,PROG.forest,PROG.games]'
    state = run(saved)
    page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
    at(511)
    assert run(saved) == state and search.is_disabled()
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    assert run('PROG.chicks') == ['blackbird']
    press('.folio-open')
    assert modal.locator('.folio-tip').all_inner_texts() == list(SPOTS)
    press('.folio-close')
    print(width, 'fact, glossary, journal, pencil, basket, bird and saved return passed', flush=True)

    def witley():
        visit = '#sheet button.secret:has-text("Witley Camp")'
        back = '#sheet button.primary:has-text("Return to the story")'
        assert glint.is_visible() and not find(visit).count()
        press(glint, 'Space')
        at(511)
        assert run("PROG.glints.includes('g4') && PROG.secrets.includes('sM1')")
        assert not glint.count() and not run("PROG.visited.includes('sM1')")
        press(visit)
        assert run("PROG.visited.includes('sM1')")
        assert find('#undo').is_hidden() and not art.count()
        assert run('GAME.secrets.sM1.p') == find('#sheet .story p').all_inner_texts()
        assert run('GAME.secrets.sM1.fact') in find('#sheet .fact').inner_text()
        press('.folio-open')
        assert modal.locator('.folio-tip').all_inner_texts() == [
            'Army hut', 'Officer', 'Veil', 'Uniform', 'Puttees and boots', 'Service cap']
        press('.folio-close')
        assert find('.ffbtns button').all_inner_texts() == ['Fact', 'Fiction']
        # Leave the question unanswered on the first visit on a small phone.
        if width == 320:
            press(back)
            assert run("!('sM1' in PROG.ff)") and not glint.count()
            press(visit)
        right = width != 390
        press(find('.ffbtns button').nth(int(not right)))
        response = find('.ffres').inner_text()
        assert ('Yes!' if right else 'Not quite.') in response
        assert 'FACT' in response and 'Surrey' in response
        assert run('PROG.ff.sM1') == right
        press(back)
        at(511)
        assert not glint.count() and search.is_disabled()
        state = run(saved)
        page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
        at(511)
        assert run(saved) == state and not glint.count()
        assert run("GLINTED.has('g4') && PROG.visited.includes('sM1')")
        press(visit)
        assert 'already answered' in find('.ffbox .hint').inner_text()
        assert not find('.ffbtns').count() and find('.ffres').inner_text() == response
        press(back)
        at(511)
        ready()
        assert [n for n, point in art.evaluate(POINTS) if point] == contours
        assert run('[...PACK]') == inventory
        print(width, 'Witley, quiz, saved visit, return and labels passed', flush=True)

    def hidden(n, glint, key):
        press('#sheet [data-glint='+glint+']')
        press('#sheet .secret')
        assert run('key=>PROG.visited.includes(key) && PROG.secrets.includes(key)', key)
        assert find('#undo').is_hidden()
        press('#sheet button.primary:has-text("Return to the story")')
        at(n)

    def to_shelf():
        choose(1, 516)
        hidden(516, 'g5', 'sM2')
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
                press(find('.quizopt').filter(has_text='True'))
                assert 'True' in find('.quizopt.is-right').inner_text()
                assert run('STORY[510].fact') in find('.quizsaid').inner_text()
                found = True
            else:
                press(find('.quizopt').first)
            press('.quizout button.primary')
        assert found and f'of {count}.' in find('.quizq').inner_text()
        press('.mattered button')
        at(527)
        for n in (525, 524, 523, 522, 521, 520, 519, 518, 517, 516, 514):
            undo(n)
        print(width, '518, shelf, basket use and ward quiz passed', flush=True)

    def to_hospital(visit, choice, memory_id):
        at(511)
        if memory_id == 507:
            witley()
        choose(choice, visit)
        if visit == 512:
            assert 'A promise is a promise' in find('.story').inner_text()
            press('.pop-riddle .popchip')
            press('.pop-riddle button:has-text("Hear the riddle")')
            answer = find('.pop-riddle input')
            answer.fill('thank you')
            answer.press('Enter')
            assert 'Not quite' in find('.pop-riddle .hint').inner_text()
            answer.fill('tapadh leat')
            answer.press('Enter')
            assert run("PROG.riddles.includes('r4')")
            press(search)
            assert run("PACK.has('songbook')")
            press('#sheet .gamelink:has-text("Word memory")')
            cards = find('#sheet .mcard')
            assert cards.count() == 12
            press(cards.first)
            assert find('#sheet .mcard.up').count() == 1
            press('#sheet button.secondary:has-text("Back")')
            at(512)
            assert run("PACK.has('songbook') && PROG.riddles.includes('r4')")
            print(width, 'Gaelic riddle, songbook and Word memory passed', flush=True)
        else:
            assert 'John gets better without you' in find('.story').inner_text()
        read(514)
        press('#sheet [data-animal=blackbird]')
        assert 'lòn-dubh · Blackbird' in find('#animalpop').inner_text()
        assert run('PROG.chicks') == ['blackbird']
        page.keyboard.press('Escape')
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

    assert run("quizSeen().has('510f')")
    to_hospital(513, 1, 507)
    choose(0, 506)
    assert run("STORY[506].snd") == [['roomtone', .3]]
    read(508)
    read(509)
    read(510)
    read(511)
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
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
    assert not art.count() and not winter.locator('image').count()
    assert winter.get_attribute('aria-label').startswith('A long hospital ward')
    assert run('PROG.chicks').count('blackbird') == 1
    centre(winter)
    press('.folio-open')
    assert modal.locator('.folio-tip').all_inner_texts() == list(SPOTS)
    assert lens.get_attribute('aria-label') == winter.get_attribute('aria-label')
    press('.folio-close')
    state = run(saved)
    page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
    at(533)
    assert run(saved) == state
    assert winter.get_attribute('aria-label').startswith('A long hospital ward')
    assert not art.count() and not winter.locator('image').count()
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
    choose(0, 506)
    read(508)
    read(509)
    read(510)
    read(511)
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
