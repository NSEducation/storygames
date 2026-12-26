"""Check After the rain in offline Chromium with python3 review-tests/milling_after_the_rain.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Coordinates in the original 1942 by 809 painting.
SPOTS = {
    'Potato blight': [(35, 364), (86, 643), (185, 680), (938, 491),
                      (974, 574), (1057, 676), (1835, 445), (1791, 754)],
    'Log house': [(1849, 171), (1758, 267), (1728, 220), (1832, 278)],
    'Tree stumps': [(1092, 400), (1762, 348), (1891, 367)],
    'Split rail fence': [(931, 386), (1080, 367), (1575, 331), (1927, 291)],
    'Low cloud': [(978, 257), (1085, 246), (1568, 221)],
    'Angus': [(595, 194), (667, 202), (647, 268), (259, 368), (288, 553),
              (653, 623), (732, 601), (781, 563), (817, 566), (744, 660)],
    'Wool coat': [(318, 214), (451, 186), (459, 451), (524, 604), (654, 431)],
    'Bonnet': [(550, 27), (647, 74), (734, 106)],
    'Kate': [(1298, 95), (1340, 90), (1334, 132), (1191, 183), (1247, 346),
             (1309, 453), (1421, 402), (1446, 465), (1380, 623)],
    'Linen cap': [(1225, 57), (1266, 19), (1220, 93)],
    'Brogues': [(333, 667), (347, 729), (393, 763), (1226, 665), (1457, 658)],
    'Wilted stem': [(1414, 556), (1503, 598), (1551, 569)],
    'Rotten potatoes': [(761, 583), (784, 617), (813, 602), (595, 755),
                        (779, 781), (905, 748), (968, 778)]}

# Everything outside the moving low cloud, smoke and flock must stay still.
MOTION = {'mist': (832, 205, 1118, 301), 'smoke': (1817, 0, 1942, 150),
          'flight': (1451, 0, 1942, 125)}


def check_motion(svg, restored=False):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(['field-mist']*3 + ['field-smoke']*6 +
                                   ['field-wing']*3 + ['field-flight']*3), names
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
    # As in the gameplay recording, draw the preceding frame before the
    # first comparison so the browser has prepared all gradient layers.
    for t in (7950, 0, 0, 300, 560, 1000, 1540, 1930, 2240, 3100, 4090, 5300, 6690, 7350, 7900, 8000, 16000):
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
        current = frame(svg)
        if t == 7950:
            # After a switch Chromium sometimes paints the same paused
            # wing differently in the first seconds. Let the restored
            # view settle before comparing any pixels, including birds.
            if restored:
                svg.page.wait_for_timeout(4200)
            continue
        if initial is None:
            initial, start = current, state
            continue
        width = current.width
        diff = ImageChops.difference(initial, current)
        if t in (0, 8000, 16000):
            assert state == start, (width, t, 'loop phase', start, state)
            if diff.getbbox():
                # In a restored view Chromium sometimes rounds the edge of
                # the plume differently. Fresh views and all other pixels,
                # including the birds, must match exactly.
                # The smoke reaches the top and right edges. Use the
                # screenshot width for PIL's exclusive right boundary.
                x1, y2 = pixel(1820, 149)
                x2, y1 = width, 0
                left, top, right, bottom = diff.getbbox()
                report = (width, t, 'loop seam', diff.getbbox(), diff.getextrema())
                assert restored and t > 0, report
                assert x1 <= left and y1 <= top and right <= x2 and bottom <= y2, report
                assert max(high for _, high in diff.getextrema()) <= 2, report
                print('Smoke rounding after motion toggle', report, flush=True)
        else:
            assert diff.getbbox(), (width, t, 'expected movement')
        for name, (x, y, right, bottom) in MOTION.items():
            if t < 2000:
                # Do not count smoke pixels as part of the flock or vice versa.
                if name == 'flight':
                    right = 1810
                if name == 'smoke':
                    y = 110
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)
        for label, points in SPOTS.items():
            if label == 'Low cloud':
                continue
            for pt in points:
                assert not any(diff.getpixel(pixel(*pt))), (width, t, 'unexpected movement', pt)
        mask = ImageDraw.Draw(diff)
        for x, y, right, bottom in MOTION.values():
            a, b = pixel(x, y)
            c, d = pixel(right, bottom)
            mask.rectangle((a-1, b-1, c+1, d+1), fill='black')
        assert not diff.getbbox(), (width, t, 'unexpected movement', diff.getbbox())
    print(width, 'restored' if restored else 'fresh', '0/8/16. First two seconds', changes, flush=True)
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
    fresh.evaluate("go('220',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="220"]')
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
    art = find('#sheet svg.art[data-clachan="220"]')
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
    if width != 320:
        press(search)
        assert run("PACK.has('woodChalk')")
    if width == 390:
        choose(0, 211)
        read(213)
    else:
        choose(1, 212)
        if width == 1366:
            choose(1, 214)
            press(search)
            assert run("PACK.has('basket')")
            read(213)
        else:
            choose(0, 213)
    read(215)
    inventory = run('[...PACK]')
    for i in [0, 1]:
        choose(i, 216)
        choose(0, 217)
        choose(i, 219 if i else 218)
        if i:
            read(218)
        read(220)
        ready()
        assert art.count() == 1 and not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
        assert not art.locator('[data-glint], [data-animal]').count()
        assert 'three children' in find('#sheet .story').inner_text()
        assert 'the potatoes are rotten, soft and stinking' in find('#sheet .story').inner_text()
        assert run('[...PACK]') == inventory
        if not i:
            direct = frame(art)
            undo(218)
            undo(217)
            undo(216)
            undo(215)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()
    assert run('STORY[220].snd') == []
    assert not run('SCENE_RECORDINGS[220] || SCENE_IMG[220] || crossOf(220)')
    assert not run('RECIPE_AT[220] || CARRY.finds[220] || GAME.search[220]')
    assert 'Kate' in art.get_attribute('aria-label') and 'Angus' in art.get_attribute('aria-label')
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'The back land, autumn 1845' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    press('.ha-launch')
    assert find('dialog.history-atlas svg').first.is_visible()
    press('dialog.history-atlas button:has-text("Close")')
    press('.story .term')
    assert 'BLITE' in find('#wordpop').inner_text()
    page.keyboard.press('Escape')
    assert not find('#wordpop').is_visible()
    for kind, quote in [('note', 'South Lake Ainslie and Whycocomagh'),
                        ('doc', 'publish an agricultural manual in Gaelic')]:
        button = find('.pop-' + kind + ' .popchip')
        if kind == 'doc':
            assert '1845: A farm book in Gaelic' in button.inner_text()
        press(button)
        assert button.get_attribute('aria-expanded') == 'true'
        assert quote in find('.popwrap.open .poppanel').inner_text()
        assert find('.popwrap.open .ra-box').is_visible()
        page.keyboard.press('Escape')
        assert button.get_attribute('aria-expanded') == 'false'
    ready()
    playback(art, False)
    print(width, 'verse, chorus, proposal, portrait, map, glossary, history and source passed', flush=True)

    regions = art.evaluate(POINTS)
    picture = art.locator('image').first.get_attribute('href')
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(note for note, _ in regions))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert any(note.startswith('Linen cap|') and 'married' in note for note in notes)
    for key in ['coatCB', 'brogue', 'bonnet', 'logCB', 'blight']:
        assert run('k=>MTX[k]', key) in notes

    def positions(svg):
        rect = svg.bounding_box()
        for label, points in SPOTS.items():
            for x, y in points:
                yield label, (round(rect['x'] + rect['width']*x/1942),
                              round(rect['y'] + rect['height']*y/809))

    for label, xy in positions(art):
        regions.append((next(n for n in notes if n.startswith(label+'|')), xy))
    # The full-size potato and Angus’s thumbs share a very small edge. Only
    # the held potato should have a reduced hit stroke, even in the cloned SVG.
    def check_edge(node):
        paths = node.locator('.painted-detail').evaluate_all(
            'nodes=>nodes.map(n=>[n.getAttribute("d"), parseFloat(getComputedStyle(n).strokeWidth)])')
        assert len(paths) == len(contours)
        narrow = [(contours[i].split('|')[0], path) for i, (path, width) in enumerate(paths) if width < 1]
        assert len(narrow) == 1 and narrow[0][0] == 'Rotten potatoes'
        assert narrow[0][1].startswith('M724 580')

    check_edge(art)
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
    check_edge(lens)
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

    print(width, 'lens, zoom, keyboard pan and return focus passed', flush=True)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    check_motion(art, restored=True)
    press('.folio-open')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)
    check_motion(lens, restored=True)
    press('.folio-close')
    ready()
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == on
        playback(art, on)
    check_motion(art, restored=True)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    playback(art, False)

    # No sound here. The existing hearth recording should play on returning to 218.
    assert not run('SND.on')
    audio = []
    page.on('request', lambda req: audio.append(req.url) if req.url.endswith('.ogg') else None)
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert run("SND.on && !SND.playing && quietPassage('220')")
    ready()
    assert not audio, audio
    with page.expect_response(SITE + 'audio/bsb-2856.ogg') as hearth:
        undo(218)
    assert hearth.value.ok and run("SND.playing === '218'")
    read(220)
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert not run('SND.on')
    assert not search.count() and run("QUIET.has('220')")

    # Follow the optional quest in the WebGL fallback. Solving an inventory
    # problem never spends the object or automatically earns a viewpoint.
    recipes = run('CARRY.uses[220]')
    assert [(key, stop, source) for key, stop, _, _, source in recipes] == [
        ('basket', 1, '214'), ('netTwine', 2, '201'), ('woodChalk', 0, '210')]
    assert find('.pq-vista img').evaluate('img=>img.complete && img.naturalWidth>0')
    assert 'What can wait until spring?' in find('.pq-card').inner_text()
    press('.pq-launch')
    body = find('.pq-body')
    assert 'Using text view' in body.inner_text()
    clues = find('.pq-clues button')
    assert clues.all_inner_texts() == ['Harvest basket', 'Seed grain', 'Walking boots']
    for item, stop, task, reply, _ in recipes:
        slot = find(f'.carry-quest [data-item="{item}"]')
        if item not in inventory:
            assert slot.count() == 0
            continue
        press(slot)
        assert task in body.inner_text()
        press(clues.nth(stop))
        assert reply in body.inner_text()
        assert 'Used here' in slot.get_attribute('aria-label')
        assert run("key=>carrySolved.has('220.'+key)", item)
    assert '0 of 3 viewpoints' in body.inner_text() and run('[...PACK]') == inventory
    actions = ['Check the potato crop', 'Look ahead to planting', 'Consider the trip for meal']
    for index in (1, 0, 2):
        press(clues.nth(index))
        press(body.get_by_role('button', name=actions[index], exact=True))
    assert '3 of 3 viewpoints explored' in body.inner_text()
    press('.fq-return')
    at(220)
    assert find('.pq-launch').is_visible()
    ready()
    assert art.locator('image').first.get_attribute('href') == picture
    print(width, 'motion, audio and text view passed with', inventory, flush=True)

    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved], PROG.words]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(220)
    ready()
    assert run(state) == saved and not search.count()
    assert run('STORY[220].c.map(c=>c[1])') == [221, 222]
    for i, target in enumerate([221, 222]):
        choose(i, target)
        assert ('forty miles' if i == 0 else 'two rabbits') in find('#sheet .story').inner_text()
        read(223)
        assert 'The blight is finally easing' in find('#sheet .story').inner_text()
        undo(target)
        undo(220)
        ready()
        assert not search.count() and run('[...PACK]') == inventory
    run("HTMLDialogElement.prototype.showModal=undefined; go('220',false)")
    at(220)
    ready()
    assert not find('.folio-open').count()
    assert art.locator('image').first.get_attribute('href') == picture
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    choose(1, 222)
    assert not errors, errors
    print(width, 'save, both exits, 223, Undo and no-dialog page passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
