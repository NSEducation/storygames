"""Check The meal in the barrel in offline Chromium with python3 review-tests/milling_meal_in_the_barrel.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Coordinates in the original 1942 by 809 painting.
SPOTS = {
    'Winter window': [(115, 42), (170, 124), (283, 89), (248, 162)],
    'Tree stumps': [(103, 190), (172, 217)],
    'The man from We’koqma’q': [(386, 157), (534, 167), (574, 231), (420, 411),
                               (151, 497), (279, 590), (353, 647), (650, 616), (715, 618),
                               (742, 619), (769, 640)],
    'Two parcels': [(339, 742), (436, 691), (484, 693), (613, 764),
                    (553, 625), (711, 696), (827, 727)],
    'Kate': [(1008, 170), (1061, 149), (1097, 254), (817, 319), (945, 523),
             (880, 386), (981, 374), (1000, 403), (1009, 402), (1267, 453), (1254, 496),
             (1262, 450), (1226, 516)],
    'Linen cap': [(915, 36), (960, 20), (882, 99), (890, 145)],
    'Meal barrel': [(657, 459), (617, 504), (737, 517), (799, 571), (857, 632)],
    'Wooden scoop': [(1025, 390), (1030, 391), (1044, 396), (1086, 390), (1128, 386), (1149, 428)],
    'Bag of oatmeal': [(1102, 467), (1201, 471), (1159, 509), (1100, 605), (1227, 669)],
    'Angus': [(1511, 171), (1508, 238), (1633, 186), (1246, 566), (1224, 624), (1291, 603)],
    'Wool coat': [(1513, 367), (1559, 467), (1816, 314), (1392, 610), (1538, 595)],
    'Bonnet': [(1499, 48), (1600, 45), (1713, 95)],
    'Child at the table': [(1667, 531), (1706, 580), (1816, 489), (1890, 666),
                           (1551, 749), (1824, 755)],
    'Cooking pot': [(1371, 192), (1378, 231), (1417, 255)],
    'Hearth': [(1276, 216), (1328, 324), (1402, 318), (1360, 362)]}

# Allow movement only inside the four panes, under the pot and on the
# stones to its left. Keep even the snow on the visitor’s shoulders still.
MASKS = [
    [(72, 0), (194, 0), (194, 61), (72, 61)],
    [(222, 0), (318, 0), (318, 61), (222, 61)],
    [(72, 86), (193, 86), (193, 242), (190, 248), (72, 248)],
    [(222, 88), (291, 88), (291, 146), (270, 186), (222, 219)],
    [(1250, 126), (1320, 126), (1320, 274), (1250, 274)],
    [(1260, 281), (1458, 281), (1458, 377), (1260, 377)]]
MOTION = {'snow': (72, 0, 318, 248), 'fire': (1260, 281, 1458, 377),
          'stone': (1250, 126, 1320, 274)}


def check_motion(svg, restored=False):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(['meal-snow']*16 + ['meal-flame']*6 + ['meal-glow']*2), names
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

    def check_still(diff, width, t):
        for label, points in SPOTS.items():
            if label in ('Winter window', 'Tree stumps', 'Hearth'):
                continue
            for pt in points:
                assert not any(diff.getpixel(pixel(*pt))), (width, t, 'unexpected movement', pt)
        mask = ImageDraw.Draw(diff)
        for area in MASKS:
            points = [pixel(x, y) for x, y in area]
            mask.polygon(points, fill='black')
            mask.line(points+points[:1], fill='black', width=3, joint='curve')
        assert not diff.getbbox(), (width, t, 'unexpected movement', diff.getbbox())

    lead_in = []
    initial = None
    changes = {name: 0 for name in MOTION}
    # Chromium may rasterize a newly re-enabled flame differently the
    # first time it reaches a phase. Draw a cycle in restored views
    # before the strict comparisons. Leave fresh captures untouched.
    phases = (300, 560, 1000, 1540, 1930, 2240, 3100, 4090, 5300, 6690, 7350, 7900)
    warmup = (0, *phases) if restored else (7950,)
    for i, t in enumerate((*warmup, 0, 0, *phases, 8000, 16000)):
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
        if i < len(warmup):
            lead_in.append((t, current))
            continue
        if initial is None:
            initial, start = current, state
            # People, tools and the rest of the room must stay still
            # during the lead-in too, including the first restored zero.
            for phase, earlier in lead_in:
                check_still(ImageChops.difference(initial, earlier), initial.width, phase)
            lead_in.clear()
            continue
        width = current.width
        diff = ImageChops.difference(initial, current)
        if t in (0, 8000, 16000):
            assert state == start, (width, t, 'loop phase', start, state)
            assert not diff.getbbox(), (width, t, 'loop seam', diff.getbbox(), diff.getextrema())
        else:
            assert diff.getbbox(), (width, t, 'expected movement')
        if t < 2000:
            for name, (x, y, right, bottom) in MOTION.items():
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)
        check_still(diff, width, t)
    print(width, '0/8/16 exact. First two seconds', changes, flush=True)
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
    fresh.evaluate("go('222',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="222"]')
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
    art = find('#sheet svg.art[data-clachan="222"]')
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
        page.wait_for_timeout(180)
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

        assert 'three children' in find('#sheet .story').inner_text()
        assert run('STORY[220].c.map(c=>c[1])') == [221, 222]
        choose(0, 221)
        assert 'forty miles' in find('#sheet .story').inner_text()
        assert 'We’koqma’q' not in find('#sheet .story').inner_text()
        read(223)
        assert 'The blight is finally easing' in find('#sheet .story').inner_text()
        undo(221)
        undo(220)
        choose(1, 222)
        ready()
        assert art.count() == 1 and not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
        assert not art.locator('[data-glint], [data-animal]').count()
        assert not find('#sheet .cross, .pq-launch, .carry-search').count()
        paragraph = find('#sheet .story').inner_text()
        assert 'Kate agrees, and then measures the meal herself' in paragraph
        assert 'the settlers have cut down the woods where they used to hunt' in paragraph
        assert 'two rabbits and goes away with a bag of oatmeal' in paragraph
        assert run('[...PACK]') == inventory
        if not i:
            direct = frame(art)
            read(223)
            undo(222)
            undo(220)
            undo(218)
            undo(217)
            undo(216)
            undo(215)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()
    assert run('STORY[222].snd') == []
    assert not run('SCENE_RECORDINGS[222] || SCENE_IMG[222] || GAME.search[222]')
    assert not run('CARRY.finds[222] || CARRY.uses[222] || sourcesAt(222).length')
    assert run('RECIPE_AT[222]') == ['porridge']
    assert run('crossOf(222)[0]') == 'helped'
    alt = art.get_attribute('aria-label')
    assert all(word in alt for word in ['Kate', 'Angus', 'We’koqma’q', 'child'])
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'Your log house, winter 1847' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    press('.ha-launch')
    assert find('dialog.history-atlas svg').first.is_visible()
    press('dialog.history-atlas button:has-text("Close")')
    press('.story .term')
    assert 'BLITE' in find('#wordpop').inner_text()
    page.keyboard.press('Escape')
    assert not find('#wordpop').is_visible()

    ready()
    playback(art, False)
    print(width, 'both ways to 218 and 223, portrait, journey, map and glossary passed', flush=True)

    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    picture = art.locator('image').first.get_attribute('href')
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert any(note.startswith('Linen cap|') and 'married' in note for note in notes)
    for key in ['coatCB', 'bonnet']:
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


    # 222 and 220 stay quiet even with sound on. The existing recording
    # should return only after going back to the hearth in 218.
    assert not run('SND.on')
    audio = []
    page.on('request', lambda req: audio.append(req.url) if req.url.endswith('.ogg') else None)
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert run("SND.on && !SND.playing && quietPassage('222') && QUIET.has('222')")
    ready()
    undo(220)
    assert not audio, audio
    with page.expect_response(SITE + 'audio/bsb-2856.ogg') as hearth:
        undo(218)
    assert hearth.value.ok and run("SND.playing === '218'")
    read(220)
    choose(1, 222)
    assert not run('SND.playing')
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert not run('SND.on')

    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved], PROG.words, PROG.seen]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(222)
    ready()
    assert run(state) == saved
    read(223)
    assert 'The blight is finally easing' in find('#sheet .story').inner_text()
    undo(222)
    assert run('[...PACK]') == inventory
    print(width, 'audio, save, continue and Undo passed with', inventory, flush=True)

    # The book does not mount crossBox. Exercise its existing preview directly.
    run("go('24',false)")
    at(24)
    assert not find('#sheet .cross').count()
    assert run("CROSS.helped.m.map(([ids])=>ids)") == [[24, 25], [219], [222], [542]]
    run("glimpse('222','24','helped','Angus')")
    ready()
    assert [text for text, _ in art.evaluate(POINTS)] == contours
    assert paragraph == find('#sheet .story').inner_text()
    assert art.locator('image').first.get_attribute('href') == picture
    playback(art, False)
    press('.folio-open')
    assert buttons.all_inner_texts() == [note.split('|')[0] for note in notes]
    press(buttons.last)
    assert words.inner_text() == notes[-1].replace('|', ' — ', 1)
    press('.folio-close')
    ready()
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    check_motion(art, restored=True)
    press('.folio-open')
    playback(board, True)
    check_motion(lens, restored=True)
    press('.folio-close')
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    press('#sheet button.primary:has-text("Back to Kirsty")')
    at(24)
    # The picture and its labels also work without a native dialog.
    run("HTMLDialogElement.prototype.showModal=undefined; go('222',false)")
    at(222)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    press('#home')
    press('#sheet .hp-tile:has-text("The Kitchen")')
    press('#sheet .rcard:has-text("Porridge")')
    assert find('#sheet h1').inner_text() == 'Porridge'
    assert 'Oatmeal Porridge with Molasses' in find('#sheet .where').inner_text()
    ingredient = find('#sheet ul.checklist li').first
    assert 'rolled oats' in ingredient.inner_text()
    press(ingredient)
    assert ingredient.get_attribute('aria-checked') == 'true'
    assert not errors, errors
    print(width, 'Who helped preview, no-dialog view and Kitchen passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
