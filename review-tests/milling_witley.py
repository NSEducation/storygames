"""From the bedside to Witley Camp. Run python3 review-tests/milling_witley.py.

Play with and without the secret and revisit it after resuming. Compare both
answers and both choices about John. See milling_beside_john.py for the wider
ward routes, the market basket at the shelf and the alternate Halifax ward.
"""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Army hut': [(1620, 398), (1888, 302), (1709, 389), (1794, 350), (1846, 246)],
    'Officer': [(1127, 199), (1154, 250), (1196, 367), (1246, 491), (1146, 718), (1371, 731)],
    'Veil': [(1210, 95), (1267, 165), (1321, 284), (1350, 359), (1395, 553)],
    'Uniform': [(61, 425), (164, 407), (218, 675), (73, 532), (159, 772)],
    'Puttees and boots': [(629, 576), (653, 674), (659, 753), (890, 574), (865, 641), (844, 728), (926, 768)],
    'Service cap': [(239, 76), (349, 74), (111, 136), (755, 33), (802, 57)]}
CLEAR = [(322, 231), (411, 266), (616, 222), (790, 136), (729, 455), (845, 441),
         (1104, 397), (425, 579), (1467, 411), (1535, 412), (1730, 671)]
STILL = {'Mary, John, Émile and the gate': (0, 0, 1470, 809),
         'drill and reflections': (1415, 245, 1591, 809), 'huts and lane': (1560, 132, 1942, 522)}
MOTION = {'sky': (1480, 0, 1875, 93), 'puddle': (1590, 535, 1942, 809)}
EFFECTS = ['witley-cloud']*3 + ['witley-flight'] + ['witley-wings']*3 + ['london-ring']*6 + ['london-rain']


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
        if t % 8000 == 0:
            svg.page.wait_for_timeout(140)
        return frame(svg), state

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
        tab.set_default_timeout(30000)
        tab.route('**/*', offline)
        tab.on('pageerror', lambda e: errors.append(str(e)))
        tab.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
        tab.goto(SITE + 'milling-table/#character=mary', timeout=120000)
        return tab

    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="sM1"]')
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
    saved = '[current,trail,[...PACK],PROG.glints,PROG.secrets,PROG.visited,PROG.ff,PROG.chicks]'

    def resume():
        state = run(saved)
        page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
        at(511)
        assert run(saved) == state
        assert ward.is_visible() and not art.count()
        assert find('#sheet .story p').all_inner_texts() == run('STORY[511].p')

    press('.class-start')
    at(501)
    press(search)
    assert run("PACK.has('nursePencil')")
    choose(0, 503)
    read(504)
    read(505)
    market = width == 390
    origin = 507 if market else 506
    choose(int(market), origin)
    if market:
        press(search)
        assert run("PACK.has('mkbasket')")
    for n in (508, 509, 510):
        read(n)
    press('.pop-fact .popchip')
    panel = find('#sheet .pop-fact .poppanel:visible')
    assert run('STORY[510].fact') in panel.inner_text()
    press(panel.locator('.popclose'))
    read(511)
    assert run("quizSeen().has('510f')")
    assert glint.get_attribute('aria-label') == 'Something glints here'
    assert glint.get_attribute('role') == 'button' and glint.get_attribute('tabindex') == '0'
    assert not find(visit).count()
    inventory = run('[...PACK]')
    # Skip the glint. Both routes resume at the letter or basket memory.
    choose(int(market), 512 + int(market))
    read(514)
    assert run("walkMemory(514).to") == str(origin)
    assert run("!PROG.secrets.includes('sM1') && !PROG.visited.includes('sM1')")
    undo(512 + int(market))
    undo(511)
    if width == 320:
        resume()
    assert glint.is_visible() and not find(visit).count()
    press('#myJourney')
    assert 'Bramshott' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    press(glint, 'Space')
    at(511)
    assert run("PROG.glints.includes('g4') && PROG.secrets.includes('sM1')")
    assert not glint.count() and not run("PROG.visited.includes('sM1')")
    if width == 1366:
        resume()
    press(visit)
    at(511)
    assert run("PROG.visited.includes('sM1')")
    assert find('#undo').is_hidden() and not ward.count()
    assert run('GAME.secrets.sM1.p') == find('#sheet .story p').all_inner_texts()
    assert run('GAME.secrets.sM1.fact') in find('#sheet .fact').inner_text()
    assert 'was a training camp for Canadian soldiers' in find('.ffq').inner_text()
    assert art.get_attribute('role') == 'img'
    assert all(name in art.get_attribute('aria-label') for name in ('Mary', 'John', 'Émile', 'Witley'))
    assert art.locator('image').count() == 1
    assert not art.locator('animate,animateTransform,.story-lid,.anim-breathe,[data-tip-off],'
                           '[data-glint],[data-animal]').count()
    assert find('#sheet .folio-bar > span').last.text_content() == '6 details'
    assert run('[...PACK]') == inventory
    if run('canSpeak'):
        run("""() => {
            window.readback=[]
            speechSynthesis.speak=u=>{readback.push([u.lang,u.text]);setTimeout(()=>u.onend(),15)}
        }""")
        if not find('#speak').is_visible():
            press('#menuBtn')
        press('#speak')
        page.wait_for_function("readback.length && speakBtn.getAttribute('aria-pressed')==='false'")
        assert run("readback.every(a=>a[0]==='en-CA') && GAME.secrets.sM1.p.every(t=>"
                   "readback.map(a=>a[1]).join(' ').includes(t))")
    ready()
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(note for note, point in regions))
    assert notes == run('[MTX.armyhut, MTX.officer, MTX.veil, MTX.tunic, MTX.puttees, MTX.peaked]')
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
    print(width, len(regions), 'page targets passed', flush=True)

    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    playback(lens, False)
    assert lens.get_attribute('aria-label') == art.get_attribute('aria-label')
    board = modal.locator('.folio-canvas')
    words = modal.locator('.folio-text [aria-live]')
    unlabelled(lens)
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
    press('.folio-open')
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    board.evaluate("e=>e.scrollTo(e.scrollWidth,0)")
    playback(board, True)
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '200%'
    board.evaluate("e=>e.scrollTo(e.scrollWidth,0)")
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
    assert find('.ffbtns button').all_inner_texts() == ['Fact', 'Fiction']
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
    assert not glint.count()
    resume()
    assert run("GLINTED.has('g4') && PROG.visited.includes('sM1')")
    assert not glint.count()
    press(visit)
    assert 'already answered' in find('.ffbox .hint').inner_text()
    assert not find('.ffbtns').count() and find('.ffres').inner_text() == response
    assert run('[...PACK]') == inventory
    press(back)
    at(511)
    print(width, 'choice, replay, response and saved progress passed', flush=True)
    choose(int(not market), 513 - int(market))
    if market:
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
    else:
        assert 'John gets better without you' in find('.story').inner_text()
    read(514)
    assert run("walkMemory(514).object") == ('basket' if market else 'letter')
    assert run("walkMemory(514).to") == str(origin)
    undo(513 - int(market))
    undo(511)
    assert not glint.count()
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    press(visit)
    ready()
    page.wait_for_timeout(450)
    check_motion(art)
    press('.folio-open')
    lens.wait_for()
    check_motion(lens)
    press('.folio-close')
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
