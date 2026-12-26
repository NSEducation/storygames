"""Check the 1855 schoolhouse with python3 review-tests/milling_unsigned_petition.py."""
import shutil

from PIL import ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


# Original image coordinates. Include both hands of each principal, the
# space between nib and paper, the cap's brim and contact with the bench.
SPOTS = {
    'The neighbour': [(531, 59), (641, 145), (627, 205), (551, 326),
                      (338, 242), (343, 557), (615, 443), (662, 486)],
    'Angus': [(1461, 267), (1506, 298), (1573, 259), (1496, 414),
              (1269, 724), (1268, 790), (1611, 596), (1582, 669), (1432, 758)],
    'Wool coat': [(1633, 349), (1862, 461), (1799, 410), (1427, 393),
                  (1378, 557), (1257, 624), (1648, 739)],
    'Bonnet': [(1525, 103), (1570, 169), (1666, 141)],
    'Linen cap': [(719, 159), (741, 133), (774, 121), (805, 125)],
    'Listeners': [(782, 204), (806, 232), (856, 345), (913, 160), (1049, 36),
                  (1093, 246), (1154, 441), (1189, 481), (1017, 625)],
    'Brogues': [(992, 726), (1018, 693), (1023, 735), (1044, 720)],
    'Settler petition': [(646, 573), (700, 591), (745, 634), (814, 583),
                         (753, 723), (860, 684), (914, 703)],
    'The offer': [(759, 421), (817, 405), (829, 450), (799, 476), (747, 550), (754, 565)],
    'Dip pen': [(803, 429), (885, 413), (919, 407), (979, 399), (1010, 393)],
    'Ink': [(234, 688), (212, 715), (264, 749)],
    'Candle': [(97, 566), (112, 627), (113, 705), (39, 697)],
    'Window': [(1407, 49), (1512, 28), (1379, 187)]}
STILL = {'left bench': (0, 0, 395, 392), 'neighbour': (153, 0, 689, 738),
         'offer': (601, 355, 1037, 753), 'listeners': (687, 0, 1332, 791),
         'right bench and Angus': (1406, 0, 1942, 809),
         'sleeve and hand': (1109, 490, 1532, 809)}
MOTION = {'desk flame': (85, 414, 137, 501), 'reflection': (37, 753, 189, 809),
          'sill flame': (1373, 133, 1395, 158)}


def check_motion(svg):
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == ['petition-gleam', 'petition-wick', 'petition-wick'], names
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
    fresh.evaluate("go('224',false)")
    fresh.locator('#toast').wait_for(state='hidden')
    scene = fresh.locator('#sheet svg.art[data-clachan="224"]')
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
    art = find('#sheet svg.art[data-clachan="224"]')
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
    if width == 390:
        choose(0, 211)
    else:
        choose(1, 212)
        choose(1, 214)
        if width == 1366:
            press(search)
            assert run("PACK.has('basket')")
    read(213)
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
        assert 'Kate looks at you' in find('#sheet .story').inner_text()
        choose(0, 224)
        ready()
        assert 'Mi’kmaq have sent a petition' in find('#sheet .story').inner_text()
        assert run('STORY[224].c.map(c=>c[1])') == [225, 226, 227]
        assert art.count() == 1
        assert not art.locator('.story-lid, .anim-breathe, [data-tip-off], [data-animal]').count()
        assert run('[...PACK]') == inventory
        if not i:
            direct = frame(art)
            for back in [223, 221, 220, 218, 217, 216, 215]:
                undo(back)
        else:
            assert not ImageChops.difference(direct, frame(art)).getbbox()
    assert run('STORY[224].snd') == [['crowd', 0.5], ['roomtone', 0.3]]
    assert run('SCENE_RECORDINGS[224]') == {'clue0': 'bsb-0164'}
    assert not run('GAME.search[224] || CARRY.finds[224] || RECIPE_AT[224] || crossOf(224) || SCENE_IMG[224]')
    alt = art.get_attribute('aria-label')
    assert all(word in alt for word in ['Angus', 'schoolhouse', 'neighbour', 'pen', 'petition'])
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angusAdult'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'Whycocomagh, 1855' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    press('.ha-launch')
    assert find('dialog.history-atlas svg').first.is_visible()
    press('dialog.history-atlas button:has-text("Close")')

    for i, word in enumerate(['ree-ZURV', 'puh-TISH-un']):
        press(find('.story .term').nth(i))
        assert find('#wordpop').is_visible() and word in find('#wordpop').inner_text()
        assert not search.is_disabled() and not run("SEARCHED.has('224')")
        page.keyboard.press('Escape')
        assert not find('#wordpop').is_visible()
    assert run('sourcesAt(224).map(s=>s[0])') == ['d2']
    for i, excerpt in enumerate([run('STORY[224].hnote'), 'free liberty of hunting and fishing as usual']):
        press(find('#sheet .popchip').nth(i))
        popup = find('#sheet .poppanel:visible')
        assert excerpt in popup.inner_text()
        press(popup.locator('.popclose'))
        assert not popup.count()
    ready()
    playback(art, False)
    print(width, 'both ways to 218 and 224, portrait, journey, map and glossary passed', flush=True)

    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    picture = art.locator('image').first.get_attribute('href')
    assert {s.split('|')[0] for s in notes} == set(SPOTS)
    assert any(note.startswith('Linen cap|') and 'married' in note for note in notes)
    for key in ['coatCB', 'brogue', 'bonnet']:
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
    print(width, 'enlargement, zoom and inventory passed', flush=True)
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
    press('.folio-close')
    ready()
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


    assert 'The petition of 1920' in find('.fknow').inner_text()
    assert run("PROG.forest.includes('school') && SEARCHED.has('224')")
    assert find('.pq-vista img').evaluate('e=>e.complete && e.naturalWidth===640')
    assert 'Whose voice is missing?' in find('.pq-card').inner_text()
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert run("SND.on && SND.playing === '224'")
    press('.pq-launch')
    body = find('.pq-body')
    assert 'Using text view' in body.inner_text()
    press('.fq-hint')
    clues = find('.pq-clues button')
    labels = ['Mi’kmaw petition', 'Settler petition', 'The neighbour’s claim']
    assert clues.all_inner_texts() == labels
    recipes = run('CARRY.uses[224]')
    assert [(v[0], v[1], v[4]) for v in recipes] == [('basket', 2, '214'), ('netTwine', 1, '201')]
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
        assert run("key=>carrySolved.has('224.'+key)", item)
    assert '0 of 3 viewpoints' in body.inner_text() and run('[...PACK]') == inventory
    with page.expect_response(SITE + 'audio/bsb-0164.ogg') as recording:
        press(clues.first)
    assert recording.value.ok
    actions = ['Recall the Mi’kmaw petition', 'Compare the two requests', 'Ask why he wants Angus to sign']
    for i, name in enumerate(actions):
        if i:
            press(clues.nth(i))
        press(body.get_by_role('button', name=name, exact=True))
    assert '3 of 3 viewpoints explored' in body.inner_text()
    assert 'The petition calls for protection' in body.inner_text()
    assert 'Settler neighbour' in body.inner_text()
    evidence = find('.pq-evidence')
    for i, text in enumerate(['who has the authority', 'Need does not create entitlement']):
        press(evidence.nth(i))
        press(find('.pq-answer .choice:visible').nth(i))
        assert text in body.inner_text()
        assert labels[i] in find('.pq-evidence-line').inner_text()
        assert 'What evidence or voice is missing' in body.inner_text()
    press('.fq-return')
    at(224)
    assert find('.pq-launch').is_visible()
    ready()
    assert art.locator('image').first.get_attribute('href') == picture
    if not find('#soundBtn').is_visible():
        press('#menuBtn')
    press('#soundBtn')
    assert not run('SND.on')
    state = '[current, trail, [...PACK], [...SEARCHED], [...carrySolved], PROG.words, PROG.forest]'
    saved = run(state)
    page.goto(SITE + 'milling-table/?continue=angus', timeout=120000)
    at(224)
    ready()
    assert run(state) == saved and search.is_disabled()
    print(width, 'motion, Search, clues, evidence, recording and saved progress passed', inventory, flush=True)
    for i, n in enumerate([225, 226, 227]):
        choose(i, n)
        if n == 226:
            assert 'He is asking you to be a witness' in find('#sheet .story').inner_text()
        undo(224)
    run("HTMLDialogElement.prototype.showModal=undefined; go('224',false)")
    ready()
    assert not find('.folio-open').count()
    assert [note for note, point in art.evaluate(POINTS) if point] == contours
    choose(2, 227)
    read(242)
    assert find('#undo').is_hidden()
    assert not errors, errors
    print(width, 'three replies, no-dialog view and ending passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
