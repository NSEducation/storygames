"""Check the 1851 farewell with python3 review-tests/milling_board_against_the_wall.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Check hands, the edges of the board, the strap on each shoe and both loads.
SPOTS = {
    'Log house': [(15, 321), (86, 505), (360, 102), (386, 213), (279, 327), (343, 105), (345, 196), (63, 780)],
    'Window': [(247, 122), (282, 232), (305, 203)],
    'Milling board': [(66, 18), (103, 137), (158, 190), (215, 283), (226, 351),
                      (256, 441), (309, 554), (280, 624), (313, 712), (310, 786)],
    'Angus': [(461, 100), (502, 145), (530, 208), (516, 224), (643, 150), (574, 272),
              (606, 473), (622, 600), (665, 710), (571, 788)],
    'Wool coat': [(428, 249), (468, 362), (351, 443), (408, 567), (521, 682),
                  (402, 728), (704, 299), (744, 422), (770, 581)],
    'Bonnet': [(488, 29), (558, 56), (629, 79), (678, 51)],
    'Kate': [(904, 152), (876, 183), (880, 243), (950, 213), (757, 311),
             (924, 462), (1109, 460), (1055, 542), (959, 571), (981, 610), (937, 740)],
    'Linen cap': [(924, 92), (976, 109), (1035, 169), (1044, 201), (1012, 241)],
    'Tree stumps': [(1076, 290), (1142, 292), (1510, 417), (1544, 379)],
    'A farewell': [(1181, 276), (1273, 281), (1183, 371), (1335, 316),
                   (1334, 357), (1321, 399), (1251, 473), (1299, 718)],
    'Snood': [(1148, 434), (1167, 431), (1189, 436), (1140, 480), (1164, 488)],
    'Tied bundle': [(1407, 197), (1434, 222), (1383, 292), (1435, 300), (1448, 336),
                    (1455, 371), (1478, 356), (1420, 445), (1368, 598)],
    'Brogues': [(65, 642), (88, 665), (107, 727), (152, 629), (180, 657), (215, 714),
                (1359, 655), (1404, 665), (1410, 630), (1435, 636)],
    'Cart': [(1712, 361), (1691, 399), (1671, 480), (1814, 325), (1836, 422),
             (1868, 480), (1900, 382), (1930, 379)],
    'Neighbours': [(1686, 246), (1654, 251), (1663, 280), (1720, 322), (1745, 344), (1597, 416),
                   (1603, 497), (1794, 222), (1757, 261), (1812, 304), (1834, 313), (1836, 315)]}
HARE = [(1687, 655), (1698, 644), (1715, 598), (1731, 600), (1771, 678),
        (1816, 710), (1718, 734), (1772, 730)]

# Each face, hand, garment and prop stays still, including both people
# at the cart. Check the hare's head and body separately from its ears.
STILL = {
    'Angus': (300, 0, 814, 809),
    'Kate': (740, 56, 1140, 809),
    'Girl': (1110, 214, 1353, 809),
    'Youth with bundle': (1345, 174, 1455, 695),
    'Bundle': (1410, 281, 1495, 400),
    'Neighbour with sacks': (1540, 220, 1765, 522),
    'Neighbour at rail': (1710, 190, 1845, 329),
    'Cart': (1640, 280, 1942, 529),
    'Hare eye': (1691, 642, 1700, 650),
    'Hare below ears': (1677, 661, 1836, 740)}
MOTION = {'birds': (1305, 0, 1942, 129), 'cloud': (1458, 145, 1758, 202),
          'ears': (1686, 576, 1759, 644)}


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(['farewell-cloud']*3 + ['farewell-flight']*2 +
                                   ['farewell-wing']*2 + ['farewell-near', 'farewell-far',
                                                         'farewell-listen']), names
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
    phases = (300, 600, 920, 1320, 1700, 1920, 2240, 3100, 4000, 5300, 5900, 6690, 7350, 7950)
    for t in (0, 0, *phases, 8000, 16000):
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
            for name, (x, y, right, bottom) in MOTION.items():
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
        for x, y, right, bottom in MOTION.values():
            left, top = pixel(x, y)
            r, b = pixel(right, bottom)
            mask.rectangle((left-1, top-1, r+1, b+1), fill='black')
        assert not diff.getbbox(), (width, t, 'unexpected movement', diff.getbbox())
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
    fresh.evaluate("go('223',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="223"]')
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
    art = find('#sheet svg.art[data-clachan="223"]')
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

    for i in (0, 1):
        choose(i, 216)
        choose(0, 217)
        choose(i, 219 if i else 218)
        if i:
            read(218)
        read(220)
        assert 'three children' in find('#sheet .story').inner_text()
        choose(i, 222 if i else 221)
        paragraph = find('#sheet .story').inner_text()
        if i:
            assert 'Kate agrees, and then measures the meal herself' in paragraph
            assert 'the settlers have cut down the woods where they used to hunt' in paragraph
        else:
            assert 'forty miles' in paragraph and 'We’koqma’q' not in paragraph
        read(223)
        ready()
        assert 'Kate looks at you' in find('#sheet .story').inner_text()
        assert run('STORY[223].c.map(c=>c[1])') == [224, 245, 246]
        assert art.count() == 1 and not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
        assert not find('#sheet .cross, .pq-launch, [data-glint]').count()
        assert run('[...PACK]') == inventory
        if not i:
            direct = frame(art)
            choose(0, 224)
            assert 'Mi’kmaq have sent a petition' in find('#sheet .story').inner_text()
            for back in [223, 221, 220, 218, 217, 216, 215]:
                undo(back)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()
    assert run('STORY[223].snd') == [['wind', 0.4], ['birds', 0.3]]
    assert not run('SCENE_RECORDINGS[223] || BIRD_RECORDINGS.hare || SCENE_IMG[223]')
    assert not run('GAME.search[223] || CARRY.finds[223] || CARRY.uses[223] || sourcesAt(223).length')
    assert not run('RECIPE_AT[223] || crossOf(223)')
    alt = art.get_attribute('aria-label')
    assert all(word in alt for word in ['Kate', 'Angus', 'milling board', 'bundle', 'cart'])
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'The back land, 1851' in find('.jr-entry').first.inner_text()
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
    hare = art.locator('[data-animal="hare"]')
    assert hare.count() == 1
    assert hare.get_attribute('role') == 'button' and hare.get_attribute('tabindex') == '0'
    assert hare.get_attribute('aria-label') == 'An animal is hiding here'

    def discovered(card):
        text = card.inner_text()
        assert all(word in text for word in ['geàrr', 'GYAHR', 'Apli’kmuj', 'Snowshoe hare'])
        for domain in ('mikmaqonline.org', 'www.cainntmomhathar.com'):
            assert card.locator(f'a[href="https://{domain}/"]').is_visible()
        assert run("PROG.chicks.filter(k=>k==='hare').length") == 1
        assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='hare').length") == 1
        assert hare.get_attribute('aria-label') == 'Snowshoe hare'

    def hit_hare(svg, spot):
        x, y = svg.evaluate('''(e, [x,y])=>{
            const b=e.getBoundingClientRect()
            const px=Math.round(b.x+x*b.width/1942), py=Math.round(b.y+y*b.height/809)
            if (!document.elementFromPoint(px,py)?.closest('[data-animal=hare]'))
                throw Error('Missing hare at '+x+','+y)
            return [px,py]
        }''', spot)
        if touch:
            page.touchscreen.tap(x, y)
        else:
            page.mouse.click(x, y)
    if width == 390:
        hit_hare(art, HARE[0])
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
    assert buttons.last.inner_text() == ('Snowshoe hare' if width == 390 else 'An animal is hiding here')

    for point in HARE:
        hit_hare(lens, point)
        discovered(words)
        assert buttons.last.inner_text() == 'Snowshoe hare'
        press('.folio-fit')
    press(buttons.last)
    discovered(words)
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
            press(hare, key)
            discovered(find('#animalpop'))
            press('#animalpop button')
        ready()
    print(width, 'lens, zoom, hare and inventory passed', flush=True)

    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    check_motion(art)
    press('.folio-open')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)

    check_motion(lens)
    hit_hare(lens, HARE[1])
    discovered(words)
    press('.folio-close')
    ready()
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == on
        playback(art, on)
    check_motion(art)
    hit_hare(art, HARE[3])
    discovered(find('#animalpop'))
    press('#animalpop button')
    ready()
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    playback(art, False)

    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory

    assert 'Leaving home' in find('.fknow').inner_text()
    assert run("PROG.forest.includes('leaving') && SEARCHED.has('223')")
    # No recording is assigned to 223 or the hare. Confirm that sound
    # still works at the hearth, then return by the coast road.
    audio = []
    page.on('request', lambda req: audio.append(req.url) if req.url.endswith('.ogg') else None)
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert run("SND.on && SND.playing === '223'")
    ready()
    for point in HARE:
        hit_hare(art, point)
        discovered(find('#animalpop'))
        press('#animalpop button')
        ready()
    undo(222)
    undo(220)
    assert not audio, audio
    with page.expect_response(SITE + 'audio/bsb-2856.ogg') as hearth:
        undo(218)
    assert hearth.value.ok and run("SND.playing === '218'")
    read(220)
    choose(0, 221)
    read(223)
    assert search.is_disabled()
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert not run('SND.on')
    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved], PROG.chicks, PROG.forest]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(223)
    ready()
    assert run(state) == saved
    assert hare.get_attribute('aria-label') == 'Snowshoe hare'
    assert search.is_disabled()
    print(width, 'Search, hare, recordings, save and continue passed', inventory, flush=True)

    # Check the two endings separately. Both retire the Undo button.
    choose(1, 245)
    assert find('#undo').is_hidden()
    assert 'The Codroy Valley' in find('#sheet').inner_text()
    run("HTMLDialogElement.prototype.showModal=undefined; go('222',false)")
    read(223)
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    hit_hare(art, HARE[5])
    discovered(find('#animalpop'))
    press('#animalpop button')
    choose(2, 246)
    assert find('#undo').is_hidden()
    assert 'Letters from Boston' in find('#sheet').inner_text()
    assert not errors, errors
    print(width, 'three exits and no-dialog view passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
