"""Check Who helped in offline Chromium with python3 review-tests/milling_who_helped.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Points in the 1942 by 809 painting, including hands, ties and the edge of the wood.
SPOTS = {
    'Wool coat': [(1480, 549), (1576, 604), (1577, 673), (1570, 714), (1656, 589)],
    'Brogues': [(1693, 699), (1746, 648), (1778, 630), (1829, 639), (1803, 712)],
    'Bonnet': [(1513, 482), (1574, 486), (1641, 466)],
    'Linen cap': [(1674, 512), (1732, 492), (1768, 525)],
    'Log house': [(304, 169), (363, 213), (332, 267), (466, 254)],
    'Window': [(416, 247), (408, 272)],
    'Kate': [(634, 199), (681, 259), (753, 352), (608, 517), (675, 562),
             (780, 630), (793, 760), (897, 472)],
    'Angus': [(1233, 170), (1281, 73), (1097, 288), (1256, 573), (1330, 673),
              (1113, 664), (1418, 581)],
    'Snood': [(837, 199), (859, 223), (878, 252)],
    'Two children': [(127, 235), (195, 181), (142, 508), (65, 610),
                     (347, 382), (455, 477), (301, 580), (420, 702)],
    'The bench': [(1427, 635), (1491, 617), (1819, 566)],
    'Clearing': [(1485, 401), (1628, 402), (1861, 438)],
    'Chimney': [(413, 134), (428, 161), (417, 91), (458, 32)]}
MOVEMENT = {'smoke': (379, 0, 551, 120), 'window': (398, 239, 427, 281),
            'owl': (1375, 0, 1942, 224)}


def owl_centre(svg):
    return svg.evaluate("""e=>{
        const bird=e.querySelector('[data-animal=owl] image')
        const r=bird.getBoundingClientRect()
        const x=Math.round(r.x+r.width/2), y=Math.round(r.y+r.height/2)
        if(!document.elementFromPoint(x,y)?.closest('[data-animal=owl]'))
            throw Error('Owl target missed at '+x+','+y)
        return [x,y]
    }""")


def visible_owl(svg):
    assert svg.evaluate("""e=>{
        const r=e.querySelector('[data-animal=owl] image').getBoundingClientRect()
        const area=e.closest('.folio-canvas').getBoundingClientRect()
        return r.top>=area.top && r.bottom<=area.bottom && r.left>=area.left && r.right<=area.right
    }""")


def check_motion(svg, restored=False):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'dusk-light', 'dusk-smoke', 'dusk-bank', 'dusk-glide'}, names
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
    changes = {name: 0 for name in MOVEMENT}
    # As in the recording, first draw the last frame. This lets Chromium
    # prepare all six smoke gradients before the two reference frames.
    for t in (7950, 0, 0, 300, 560, 1000, 1540, 1930, 2240, 3100, 4090, 5300, 6690, 7350, 8000, 16000, 2100):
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
        if t <= 2240 or 6690 <= t <= 7350:
            cx, cy = owl_centre(svg)
            if t == 0:
                start_x = cx
            if t == 2100:
                assert cx < start_x - dx*170, (cx, start_x)
        current = frame(svg)
        if t == 7950:
            continue
        if initial is None:
            initial, start = current, state
            continue
        w, h = current.size
        diff = ImageChops.difference(initial, current)
        if t in (0, 8000, 16000):
            assert state == start, (w, t, 'loop phase', start, state)
            if diff.getbbox():
                # Chromium can round the translucent smoke slightly differently
                # after restoring motion. Keep the phase, first captures and all
                # pixels outside that plume exact, including the moving owl.
                left, top, right, bottom = diff.getbbox()
                bounds = (*pixel(379, 0), *pixel(551, 120))
                x1, y1, x2, y2 = bounds
                report = (w, t, 'loop seam', diff.getbbox(), diff.getextrema())
                assert restored and t > 0, report
                assert x1 <= left and y1 <= top and right <= x2 and bottom <= y2, report
                assert max(high for low, high in diff.getextrema()) <= 2, report
                print('Smoke rounding after motion toggle', report, flush=True)
        for name, (x, y, right, bottom) in MOVEMENT.items():
            if t < 2000:
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)
        # Check the nearest hair, the chimney, frame, ridge and moon separately.
        for point in [(569, 110), (1371, 115), (1363, 172), (414, 135), (390, 262),
                      (1600, 249), (1835, 54)]:
            assert not any(diff.getpixel(pixel(*point))), (w, t, 'unexpected movement', point)
        # Subtract the three small areas where the evening changes. Nothing
        # else in the frame, including hair, hands and clothes, should move.
        light = ImageDraw.Draw(diff)
        for polygon in [
            [(376, 0), (553, 0), (510, 65), (450, 118), (383, 118)],
            [(401, 241), (425, 241), (425, 281), (401, 281)],
            [(1341, 0), (1942, 0), (1942, 224), (1380, 224),
             (1374, 168), (1379, 145), (1380, 89), (1369, 64), (1340, 38)]
        ]:
            points = [pixel(x, y) for x, y in polygon]
            light.polygon(points, fill='black')
            light.line(points + points[:1], fill='black', width=3, joint='curve')
        assert not diff.getbbox(), (w, t, 'unexpected movement', diff.getbbox())
    print(w, 'first two seconds', changes, flush=True)
    assert min(changes.values()) >= 3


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
    fresh.evaluate("go('219',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="219"]')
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
    art = find('#sheet svg.art[data-clachan="219"]')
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
        press(find('#sheet button.choice').nth(i))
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
        first = frame(node)
        for delay in (380, 470):
            page.wait_for_timeout(delay)
            if ImageChops.difference(first, frame(node)).getbbox():
                assert on, 'unexpected movement'
                return
        assert not on, 'expected movement'

    press('.class-start')
    at(201)
    if width != 320:
        press(search)
        assert run("PACK.has('netTwine')")
    choose(2, 204)
    read(205)
    choose(0, 206)
    read(207)
    choose(1, 209)
    read(210)
    if width == 390:
        choose(0, 211)
        read(213)
    else:
        choose(1, 212)
        if width == 1366:
            choose(1, 214)
            read(213)
        else:
            choose(0, 213)
    if width != 320:
        press(search)
        assert run("PACK.has('board')")
    read(215)
    inventory = run('[...PACK]')
    assert run('STORY[215].c.map(c=>c[1])') == [216, 216]
    for i in [0, 1]:
        choose(i, 216)
        assert run('STORY[216].c.map(c=>c[1])') == [217, 247]
        choose(0, 217)
        assert run('STORY[217].c.map(c=>c[1])') == [218, 219]
        choose(i, 219 if i else 218)
        if i:
            ready()
            assert art.count() == 1 and not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
            assert not art.locator('[data-glint]').count()
            assert 'Who helped.' in find('#sheet .story').inner_text()
            assert 'The Mi’kmaw girl on the snow.' in run('STORY[219].p[0]')
            assert 'the boy at We’koqma’q' in run('STORY[219].p[2]')
            assert run('[...PACK]') == inventory
            read(218)
        winter = find('#sheet svg.art[data-clachan="218"]')
        find('#toast').wait_for(state='hidden')
        centre(winter)
        page.mouse.move(2, 2)
        page.wait_for_timeout(175)
        assert 'Kate says yes' in find('#sheet .story').inner_text()
        assert 'you both sing' in find('#sheet .story').inner_text()
        if not i:
            verse = frame(winter)
            undo(217)
            undo(216)
            undo(215)
        else:
            assert not ImageChops.difference(verse, frame(winter)).getbbox()
            undo(219)
            ready()
    assert run('STORY[219].snd') == [['birds', 0.4], ['crickets', 0.4]]
    assert not run('SCENE_RECORDINGS[219] || BIRD_RECORDINGS.owl || SCENE_IMG[219]')
    assert not run('RECIPE_AT[219] || CARRY.uses[219] || CARRY.finds[219] || GAME.search[219]')
    assert not find('.pq-launch').count()
    assert 'Kate' in art.get_attribute('aria-label') and 'Angus' in art.get_attribute('aria-label')
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'A farm on the back land' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    ready()
    playback(art, False)
    print(width, 'verse, chorus, proposal, portrait and journey passed', flush=True)

    regions = art.evaluate(POINTS)
    original = [note for note, _ in regions]
    picture = art.locator('image').first.get_attribute('href')
    shapes = art.locator('[data-tip]').evaluate_all('paths=>paths.map(p=>p.getAttribute("d"))')
    notes = list(dict.fromkeys(note for note, _ in regions))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert any(note.startswith('Linen cap|') and 'married' in note for note in notes)
    assert any(note.startswith('Snood|') and 'ribbon' in note for note in notes)
    for key in ['coatCB', 'brogue', 'bonnet', 'logCB']:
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
    owl = art.locator('[data-animal="owl"]')
    assert owl.count() == 1
    assert owl.get_attribute('role') == 'button' and owl.get_attribute('tabindex') == '0'
    assert owl.get_attribute('aria-label') == 'An animal is hiding here'
    bird = owl.locator('image').get_attribute('href')

    def discovered(card):
        text = card.inner_text()
        assert 'Ku’ku’kwes' in text and 'Barred owl' in text and 'Who cooks for you?' in text
        assert card.locator('a[href="https://mikmaqonline.org/"]').is_visible()
        assert run("PROG.chicks.filter(k=>k==='owl').length") == 1
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='owl').length") == 1
        assert owl.get_attribute('aria-label') == 'Barred owl'

    def hit_owl(svg):
        x, y = owl_centre(svg)
        if touch:
            page.touchscreen.tap(x, y)
        else:
            page.mouse.click(x, y)

    if width == 390:
        hit_owl(art)
        discovered(find('#animalpop'))
        press('#animalpop button')
        ready()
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
    assert buttons.count() == len(notes)+1
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert words.inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')
    assert buttons.last.inner_text() == ('Barred owl' if width == 390 else 'An animal is hiding here')
    if touch:
        hit_owl(lens)
    else:
        press(buttons.last)
    discovered(words)
    assert buttons.last.inner_text() == 'Barred owl'
    visible_owl(lens)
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
    if not touch:
        for key in ('Space', 'Enter'):
            press(owl, key)
            discovered(find('#animalpop'))
            press('#animalpop button')
        ready()
    print(width, 'lens, zoom, owl and inventory passed', flush=True)

    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    check_motion(art, restored=True)
    press('.folio-open')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)
    # Freeze the flight, tap the bird and read the card.
    check_motion(lens, restored=True)
    hit_owl(lens)
    discovered(words)
    visible_owl(lens)
    press('.folio-close')
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == on
        playback(art, on)
    check_motion(art, restored=True)
    hit_owl(art)
    discovered(find('#animalpop'))
    press('#animalpop button')
    ready()
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    playback(art, False)

    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory
    # No sound is mapped to the owl or this passage. The old hearth cue
    # should start only on the next page, with the sound enabled.
    assert not run('SND.on')
    audio = []
    page.on('request', lambda req: audio.append(req.url) if req.url.endswith('.ogg') else None)
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert run("SND.playing === '219'")
    ready()
    hit_owl(art)
    discovered(find('#animalpop'))
    press('#animalpop button')
    assert not audio, audio
    with page.expect_response(SITE + 'audio/bsb-2856.ogg') as hearth:
        read(218)
    assert hearth.value.ok and run("SND.playing === '218'")
    undo(219)
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert not run('SND.on')
    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved], PROG.chicks]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(219)
    ready()
    assert run(state) == saved and search.is_disabled()
    assert owl.get_attribute('aria-label') == 'Barred owl'
    assert run('STORY[220].c.map(c=>c[1])') == [221, 222]
    for i, target in enumerate([221, 222]):
        read(218)
        read(220)
        choose(i, target)
        assert ('forty miles' if i == 0 else 'two rabbits') in find('#sheet .story').inner_text()
        undo(220)
        undo(218)
        undo(219)
        ready()
        assert search.is_disabled() and run('[...PACK]') == inventory
    # Exercise the dormant cross-story renderer directly. The book does
    # not mount crossBox. The extra heading can shift the device pixel grid.
    run("go('24',false)")
    at(24)
    run("glimpse('219','24','helped','Angus')")
    ready()
    assert art.is_visible() and art.locator('image').first.get_attribute('href') == picture
    assert owl.locator('image').get_attribute('href') == bird
    assert [text for text, _ in art.evaluate(POINTS)] == original
    assert art.locator('[data-tip]').evaluate_all('paths=>paths.map(p=>p.getAttribute("d"))') == shapes
    press('.folio-open')
    assert buttons.all_inner_texts() == [note.split('|')[0] for note in notes] + ['Barred owl']
    press(buttons.last)
    discovered(words)
    press('.folio-close')
    press('#sheet button.primary:has-text("Back to Kirsty")')
    at(24)
    # If native dialogs are unavailable, the page and discovery still work.
    run("HTMLDialogElement.prototype.showModal=undefined; go('219',false)")
    at(219)
    ready()
    assert not find('.folio-open').count()
    hit_owl(art)
    discovered(find('#animalpop'))
    press('#animalpop button')
    read(218)
    assert not errors, errors
    print(width, 'motion, search, audio, save, both exits from 220 and Who helped preview passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
