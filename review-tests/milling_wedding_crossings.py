"""Check Two crossings at a wedding in offline Chromium with python3 review-tests/milling_wedding_crossings.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Coordinates in the 1942 by 809 painting, including small details near hands.
SPOTS = {
    'Wool coat': [(431, 396), (586, 582), (845, 676), (476, 760), (815, 357), (942, 337), (1011, 307)],
    'Brogues': [(192, 743), (159, 754), (267, 706), (316, 733)],
    'Bonnet': [(549, 81), (657, 38), (731, 41), (865, 163), (911, 146)],
    'Snood': [(1838, 349), (1873, 345), (1876, 396)],
    'Linen cap': [(1251, 80), (1366, 141), (1363, 235)],
    'Wedding': [(128, 48), (395, 73), (930, 78), (1151, 63), (1315, 25)],
    'Fiddler': [(141, 223), (102, 412), (192, 402), (353, 328), (330, 516), (177, 673)],
    'Fiddle': [(182, 315), (233, 305), (292, 321), (280, 244), (275, 246), (244, 333), (206, 445)],
    'Window': [(245, 115), (338, 210)],
    'Guest': [(886, 206), (883, 461), (925, 525)],
    'Listening': [(1741, 316), (1795, 312), (1845, 450), (1783, 529), (1665, 728), (1752, 751)],
    'Angus': [(690, 159), (555, 159), (636, 226), (728, 504)],
    'Kate': [(1162, 230), (1235, 187), (1273, 482), (1471, 470), (1104, 562), (1049, 651), (1225, 715)],
    'Greeting': [(908, 620), (934, 679), (921, 722), (995, 656)],
    'Thread': [(1424, 656), (1357, 689), (1331, 710), (1390, 764), (1279, 774)],
    'Hearth': [(1569, 416), (1668, 476), (1591, 564), (1559, 724)],
    'Kettle': [(1576, 159), (1570, 269), (1601, 320)]}
MOVEMENT = {'fire': (1510, 309, 1701, 448), 'coals': (1523, 448, 1716, 491),
            'reflection': (1498, 634, 1622, 809)}


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert set(names) == {'beam-light', 'camp-glow',
                          'camp-flame', 'camp-spark'}, names
    assert not svg.evaluate('e=>e.getAnimations().length')
    svg.evaluate("""async e=>{
        const effects=e.getAnimations({subtree:true})
        effects.forEach(a=>a.pause())
        await Promise.all(effects.map(a=>a.ready))
    }""")
    initial = None
    changes = {name: 0 for name in MOVEMENT}
    for t in (0, 300, 560, 1000, 1540, 1930, 2240, 3100, 4090, 5300, 6690, 7350, 8000, 16000):
        # Seek every effect together and let Chromium finish painting before sampling.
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
            svg.page.wait_for_timeout(160)
        current = frame(svg)
        if initial is None:
            initial, start = current, state
            continue
        w, h = current.size
        diff = ImageChops.difference(initial, current)
        if t in (8000, 16000):
            assert state == start, (w, t, 'loop phase', start, state)
            if diff.getbbox():
                area = diff.crop(diff.getbbox())
                count = sum(any(pixel) for pixel in area.getdata())
                raise AssertionError((w, t, 'loop seam', diff.getbbox(), count, area.getextrema()))
        # All pixels outside the setting details, including the people, their
        # clothes and hands, the fiddle, bow, fleece and thread, must stay still.
        for name, (x, y, right, bottom) in MOVEMENT.items():
            if t < 2000:
                box = (round(w*x/1942), round(h*y/809), round(w*right/1942), round(h*bottom/809))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)
        # Protect Kate’s sleeve, her skirt and the other guest’s face and shoes.
        for x, y in [(1503, 434), (1517, 536), (1525, 798), (1718, 308), (1646, 732)]:
            point = (round(w*x/1942), round(h*y/809))
            assert not any(diff.getpixel(point)), (w, t, 'person', point)
        light = ImageDraw.Draw(diff)
        for polygon in [
            [(1512, 362), (1618, 362), (1637, 348), (1642, 309), (1703, 309),
             (1703, 404), (1674, 416), (1520, 462), (1512, 462)],
            [(1527, 491), (1527, 420), (1658, 420), (1716, 444), (1716, 491)],
            [(1511, 635), (1621, 635), (1621, 809), (1537, 809), (1511, 754)]
        ]:
            points = [(round(w*x/1942), round(h*y/809)) for x, y in polygon]
            light.polygon(points, fill='black')
            # A clipped SVG edge can straddle neighbouring pixels.
            light.line(points + points[:1], fill='black', width=3, joint='curve')
        assert not diff.getbbox(), (w, t, 'unexpected movement', diff.getbbox())
    print(w, 'first two seconds', changes, flush=True)
    assert min(changes.values()) >= 5


def check(browser, width, height):
    touch = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=touch,
                            has_touch=touch, service_workers='block', reduced_motion='reduce')
    errors = []

    def offline(route):
        request = route.request
        if request.method != 'GET' or not request.url.startswith(SITE):
            errors.append((request.method, request.url[:90]))
            return route.abort()
        return local(route)

    page.route('**/*', offline)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="217"]')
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

    page.goto(SITE + 'milling-table/#character=angus', timeout=120000)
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
    choose(0, 211)
    read(213)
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
        ready()
        assert art.count() == 1 and not art.locator('.story-lid, .anim-breathe, [data-tip-off]').count()
        assert run('[...PACK]') == inventory
        if not i:
            verse = frame(art)
            choose(0, 218)
            assert 'Kate says yes' in find('#sheet .story').inner_text()
            undo(217)
            undo(216)
            undo(215)
        else:
            assert not ImageChops.difference(verse, frame(art)).getbbox()
    assert run('STORY[217].snd') == [['crowd', 0.5], ['fire', 0.4]]
    assert not run('SCENE_RECORDINGS[217] || RECIPE_AT[217]')
    assert run('STORY[217].c.map(c=>c[1])') == [218, 219]
    assert 'Kate and Angus' in art.get_attribute('aria-label')
    assert 'the Hector in 1773' in find('#sheet .story').inner_text()
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'A neighbour’s wedding, 1838' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    ready()
    playback(art, False)
    print(width, 'verse, chorus, proposal, portrait and journey passed', flush=True)

    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(note for note, _ in regions))
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert any(note.startswith('Linen cap|') and 'married' in note for note in notes)
    assert any(note.startswith('Snood|') and 'ribbon' in note for note in notes)
    for key in ['coatCB', 'brogue', 'bonnet', 'wedding']:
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
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    ready()
    assert run('[...PACK]') == inventory
    print(width, 'lens, zoom and inventory passed', flush=True)

    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    press('.folio-open')
    board = modal.locator('.folio-canvas')
    playback(board, True)
    for on in (False, True):
        press('.folio-motion')
        playback(board, on)
    check_motion(lens)
    press('.folio-close')
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == on
        playback(art, on)
    check_motion(art)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    playback(art, False)

    assert not search.is_disabled()
    press(search)
    assert search.is_disabled() and run('[...PACK]') == inventory
    # Use the accessible clue list so inventory also works without WebGL.
    launch = find('.pq-launch')
    assert 'Two crossings at a wedding' in find('.pq-card h2').inner_text()
    press(launch)
    clues = find('.pq-clues button')
    if not clues.first.is_visible():
        press('.fq-settings')
        press('.pq-text-toggle')
    assert clues.all_inner_texts() == ['Knotted line', 'Place beside Kate', 'Fleece for spinning']
    solutions = run('CARRY.uses[217]')
    assert [(key, target, source) for key, target, _, _, source in solutions] == [
        ('netTwine', 0, '201'), ('board', 2, '213')]
    for key, target, question, answer, _ in solutions:
        item = find(f'.carry-quest button[data-item="{key}"]')
        if width == 320:
            assert key not in inventory and not item.count()
            continue
        press(item)
        assert question in find('.fq-line').inner_text()
        press(clues.nth(target))
        assert answer in find('.fq-line').inner_text()
        assert ('thirty-seven knots' if key == 'netTwine' else 'curl of pine') in answer
        assert 'Used here' in item.get_attribute('aria-label')
        assert run('key=>carrySolved.has("217."+key)', key)
    press('.fq-return')
    at(217)
    assert launch.get_attribute('aria-expanded') == 'false'
    assert run('[...PACK]') == inventory
    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved]]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(217)
    assert run(state) == saved and search.is_disabled()
    choose(1, 219)
    assert 'Who helped.' in find('#sheet .story').inner_text()
    read(218)
    assert 'you both sing' in find('#sheet .story').inner_text()
    read(220)
    choose(0, 221)
    assert 'forty miles' in find('#sheet .story').inner_text()
    for target in [220, 218, 219, 217, 216]:
        undo(target)
    choose(1, 247)
    assert 'Money in Your Boot' in find('.end-name').inner_text()
    assert run("load(KEY_FOUND, []).includes('Money in Your Boot')")
    assert find('#undo').is_hidden()
    assert not errors, errors
    print(width, 'motion, search, optional uses, save, family account, coast and forest ending passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
