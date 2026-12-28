"""Check the petition, meeting and school in Mary’s story.

Run python3 review-tests/milling_gaelic_schools.py with offline Chromium.
"""
import base64
import shutil
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


ALT = {'540': 'On a snowy Port Hood doorstep, Mary holds the petition and pauses with her pencil above the '
        'page. An older neighbour looks down at it as he speaks, one hand on his walking stick. A '
        'church stands above the shore. The Veil note at Mary’s hat recalls her wartime service.',
 '543': 'Over Mary’s shoulder, the woman from Mabou stands facing her, one palm open and her other hand '
        'on a walking stick. Some listeners look up, others down. Two hold pages. The Veil note at '
        'Mary’s blue hat recalls her wartime service.',
 '541': 'Mary pauses between the desks, her nursing bag still in her hand. She looks at the single word '
        'fàilte in white chalk on the blackboard. One of the four children turns towards her. The Veil '
        'note at her white cap recalls her wartime service.'}
SPOTS = {'540': {'Church': [(183, 282), (173, 140), (176, 174), (104, 250), (112, 313), (210, 324)],
         'Veil': [(830, 68), (726, 185), (764, 78), (803, 107), (917, 76), (987, 68)],
         'Wool cloth': [(1617, 239),
                        (1387, 272),
                        (1364, 344),
                        (1586, 198),
                        (1604, 323),
                        (1730, 340),
                        (1793, 307),
                        (1741, 437)],
         'Work boots': [(1357, 709), (1311, 728), (1398, 691), (1564, 703), (1556, 764), (1588, 780)],
         'Flat cap': [(1466, 51), (1409, 80), (1430, 69), (1517, 40), (1541, 49)]},
 '543': {'Veil': [(1656, 63), (1550, 44), (1600, 45), (1715, 105), (1802, 148), (1760, 37)],
         'Blouse and skirt': [(740, 238),
                              (748, 172),
                              (773, 264),
                              (607, 296),
                              (744, 291),
                              (717, 444),
                              (787, 638),
                              (601, 626),
                              (835, 302),
                              (716, 657)],
         'Button boots': [(694, 726),
                          (696, 691),
                          (697, 741),
                          (671, 758),
                          (742, 779),
                          (750, 695),
                          (762, 728),
                          (810, 742)],
         'Wide hat': [(711, 42), (649, 109), (680, 54), (717, 27), (749, 37), (782, 45)]},
 '541': {'Blackboard': [(1460, 196),
                        (658, 145),
                        (692, 236),
                        (1020, 48),
                        (1456, 48),
                        (1576, 353),
                        (1413, 388),
                        (1110, 383),
                        (907, 397),
                        (803, 296),
                        (993, 416)],
         'Fàilte (FAHL-chuh)': [(1058, 192),
                                (879, 182),
                                (890, 255),
                                (985, 138),
                                (985, 189),
                                (1058, 137),
                                (1116, 122),
                                (1177, 163),
                                (1271, 190),
                                (1298, 232)],
         'Nurse at home': [(415, 363),
                           (372, 269),
                           (431, 259),
                           (328, 330),
                           (324, 501),
                           (416, 421),
                           (441, 536),
                           (271, 619),
                           (411, 660),
                           (341, 756),
                           (405, 770)],
         'Veil': [(368, 89), (328, 98), (367, 65), (391, 53), (399, 90), (356, 127)]}}
CLEAR = {'540': [(967, 192),
         (953, 221),
         (1472, 126),
         (1509, 153),
         (1541, 114),
         (1481, 179),
         (1206, 392),
         (1131, 419),
         (1056, 423),
         (1107, 524),
         (1695, 229),
         (1721, 579),
         (1489, 437),
         (1472, 740),
         (485, 121),
         (436, 278),
         (563, 354)],
 '543': [(1539, 142),
         (1527, 183),
         (1574, 190),
         (1710, 445),
         (724, 86),
         (743, 75),
         (745, 115),
         (724, 110),
         (862, 277),
         (661, 401),
         (649, 548),
         (622, 778),
         (224, 306),
         (303, 298),
         (380, 268),
         (454, 430),
         (455, 220),
         (1056, 193),
         (1169, 253),
         (1170, 491),
         (1354, 304),
         (1256, 208),
         (206, 735),
         (967, 422),
         (1397, 109),
         (1177, 88)],
 '541': [(487, 133),
         (472, 161),
         (496, 174),
         (429, 172),
         (488, 194),
         (433, 83),
         (112, 374),
         (203, 751),
         (220, 708),
         (673, 367),
         (622, 446),
         (794, 563),
         (1261, 374),
         (1264, 487),
         (1257, 462),
         (1190, 549),
         (1187, 569),
         (1147, 607),
         (1633, 366),
         (1606, 389),
         (1672, 426),
         (1595, 493),
         (1799, 662),
         (1573, 757),
         (1821, 135),
         (907, 590),
         (547, 161),
         (1065, 503)]}
PADDED = {'540': [(86, 127), (663, 62), (1797, 170), (1327, 560), (1269, 97)],
 '543': [(1877, 75), (651, 234), (897, 750), (575, 66)],
 '541': [(1460, 196), (1075, 323), (500, 411), (227, 135)]}

MOTION = {
    # The lane clip from (558,382) to (555,466) crosses y=450 at x=555.57.
    # Keep its lower bound separate from the stricter people mask below.
    '540': {'cloud': (282, 6, 648, 193), 'water': (321, 256, 633, 308),
            'snow': (0, 0, 648, 450), 'near powder': (15, 704, 362, 796),
            'far powder': (381, 462, 541, 556), 'lower snow': (0, 450, 556, 809)},
    '543': {}, '541': {},
}
STILL = {
    '540': {'faces, clothes, hands, paper, stick and boots': (664, 0, 1942, 809),
            'coat': (585, 397, 664, 809), 'hem': (397, 750, 585, 809)},
    '543': {'whole hall': (0, 0, 1942, 809)},
    '541': {'whole classroom': (0, 0, 1942, 809)},
}
EXCLUDED = [(663, 0), (1942, 0), (1942, 809), (369, 809), (389, 749), (431, 681),
            (500, 608), (550, 565), (573, 449), (576, 390), (616, 310), (663, 256)]
ANIMATIONS = {
    '540': ['petition-near']*2 + ['petition-far']*2 + ['petition-powder']*2 +
           ['petition-cloud']*2 + ['port-crest']*10,
    '543': [], '541': [],
}


def check_motion(svg):
    key = svg.get_attribute('data-clachan')
    moving = MOTION[key]
    expected = ANIMATIONS[key]
    names = svg.evaluate('e=>e.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert sorted(names) == sorted(expected), names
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

    # Keep the viewport fixed throughout. Locator screenshots can
    # scroll a fractionally positioned dialog and capture the scrollbar.
    page = svg.page
    session = page.context.new_cdp_session(page)
    offset = page.evaluate('[scrollX, scrollY]')
    document_clip = dict(clip, x=clip['x']+offset[0], y=clip['y']+offset[1], scale=1)

    def pixel(x, y):
        return int(x0 + dx*x), int(y0 + dy*y)

    initial = None
    changes = {name: 0 for name in moving}
    phases = range(0, 8350, 50) if moving else (0, 50, 900, 1950, 7950, 8000, 8050)

    def capture(t, redraw=False, hold_flakes=False):
        state = svg.evaluate("""async (e,[t,redraw,hold])=>{
            const effects=e.getAnimations({subtree:true})
            for (const a of effects) {
                const flake=['petition-near','petition-far'].includes(a.animationName)
                a.currentTime=hold && flake ? 0 : t
            }
            await Promise.all(effects.map(a=>a.ready))
            const painted=()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
            if(redraw){
                // Standalone diagnostic only. Request a full raster of the
                // same paused scene, then restore the exact style attribute.
                const old=e.getAttribute('style')
                e.style.visibility='hidden'
                await painted()
                if(old===null)e.removeAttribute('style')
                else e.setAttribute('style',old)
                await painted()
            }
            await painted()
            return effects.map(a=>{
                const s=getComputedStyle(a.effect.target)
                return [a.animationName,a.playState,a.effect.getComputedTiming().progress.toFixed(12),
                        s.opacity,s.transform]
            })
        }""", [t, redraw, hold_flakes])
        if t % 8000 == 0:
            svg.page.wait_for_timeout(140)
        assert offset == page.evaluate('[scrollX, scrollY]')
        pixels = session.send('Page.captureScreenshot', dict(format='png', clip=document_clip,
                                                             optimizeForSpeed=True))
        picture = Image.open(BytesIO(base64.b64decode(pixels['data']))).convert('RGB')
        assert picture.size == (clip['width'], clip['height'])
        return picture, state

    def still_geometry():
        return svg.evaluate("""s=>[s,s.querySelector('image'),...s.querySelectorAll('.painted-outline')].map(p=>{
            const m=p.getScreenCTM()
            return [m.a,m.b,m.c,m.d,m.e,m.f,p.getAttribute('d')]
        })""")

    def report(kind, t, delta):
        print(key, clip['width'], kind, t, delta.getbbox(), delta.getextrema(),
              sum(px != (0, 0, 0) for px in delta.getdata()), flush=True)

    deltas = []
    # First use ordinary incremental paints, including consecutive
    # frames straddling the join. Log any RGB discrepancy, check the
    # exact states, picture and note geometry, stationary areas and targets. Check the whole frame outside the weather.
    # Include every person, all eyes, hair, hands, clothes, pencil, case, stick, paper and sleeves.
    for t in (*phases, 15900, 15950, 16000, 16050):
        current, state = capture(t)
        if initial is None:
            previous = initial = current
            start, outline = state, still_geometry()
            continue
        if t == 50:
            following, second, next_outline = current, state, still_geometry()
        width = current.width
        if moving and t <= 8000:
            red, green, blue = ImageChops.difference(previous, current).split()
            changed = ImageChops.lighter(red, ImageChops.lighter(green, blue))
            deltas.append(sum(changed.histogram()[1:]))
            previous = current
        diff = ImageChops.difference(initial, current)
        if t in (8000, 16000):
            assert state == start and still_geometry() == outline, (key, t, 'loop phase')
            report('incremental', t, diff)
        else:
            if t in (8050, 16050):
                assert state == second and still_geometry() == next_outline, (key, t, 'following frame')
                report('incremental', t, ImageChops.difference(following, current))
            if moving:
                assert diff.getbbox(), (width, t, 'expected movement')
        if not moving:
            assert not diff.getbbox(), (key, width, t, diff.getbbox())
        else:
            protected = Image.new('L', initial.size)
            ImageDraw.Draw(protected).polygon([pixel(*p) for p in EXCLUDED], fill=255)
            people = Image.new('RGB', initial.size)
            people.paste(diff, mask=protected)
            assert not people.getbbox(), (width, t, 'movement on people', people.getbbox())
        if t < 2000:
            for name, (x, y, right, bottom) in moving.items():
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)

        for name, (x, y, right, bottom) in STILL[key].items():
            box = (*pixel(x, y), *pixel(right, bottom))
            assert not diff.crop(box).getbbox(), (width, t, 'movement on', name, diff.crop(box).getbbox())
        for label, points in SPOTS[key].items():
            if label == 'Church':  # The snow falls across the steeple.
                continue
            for pt in points:
                assert not any(diff.getpixel(pixel(*pt))), (width, t, 'unexpected movement', pt)
        mask = ImageDraw.Draw(diff)
        for x, y, right, bottom in moving.values():
            left, top = pixel(x, y)
            r, b = pixel(right, bottom)
            mask.rectangle((left-1, top-1, r+1, b+1), fill='black')
        assert not diff.getbbox(), (width, t, 'unexpected movement', diff.getbbox())

    # Chromium can reuse subpixel coverage when only parts of a layer
    # change. Independently compare full repaints at both phases. The
    # gallery and the measurements above never use this procedure.
    warm, state = capture(0, redraw=True)
    assert state == start and still_geometry() == outline
    for t in (3500, 1950, 2650, 7950):
        capture(t)
    for t in (0, 50, 7950, 8000, 8050, 15950, 16000, 16050):
        boundary = t % 8000 == 0
        picture, state = capture(t, redraw=boundary or t % 8000 == 50)
        if t % 8000 == 7950:
            continue
        assert state == (start if boundary else second), (key, t, 'repaint phase')
        assert still_geometry() == (outline if boundary else next_outline), (key, t, 'repaint geometry')
        if t == 0:
            zero = picture
            report('initial repaint vs warm', t, ImageChops.difference(warm, zero))
        elif t == 50:
            after = picture
        else:
            delta = ImageChops.difference(zero if boundary else after, picture)
            report('full repaint', t, delta)
            assert not delta.getbbox(), (key, width, t, 'full repaint seam', delta.getbbox())
    if moving:
        assert len(deltas) == 160
        print(width, 'pixels changing per step, min/mean/max', min(deltas), sum(deltas)/160, max(deltas))
        # Snow can cross the water. In a separate diagnostic, hold the falling
        # flakes at their initial position so they cannot satisfy the sea,
        # cloud or blowing powder checks on their own.
        isolated = {name: 0 for name in moving if 'snow' not in name}
        for t in (850, 1750):
            different = ImageChops.difference(initial, capture(t, hold_flakes=True)[0])
            for name in isolated:
                x, y, r, b = moving[name]
                patch = different.crop((*pixel(x, y), *pixel(r, b)))
                isolated[name] = max(isolated[name], sum(patch.convert('L').histogram()[8:]))
        print(width, 'first two seconds with falling flakes held', isolated)
        assert min(isolated.values()) >= 2, isolated
        capture(0)
    session.detach()
    print(width, '0/8/16 phases exact. First two seconds', changes, flush=True)
    assert min(changes.values(), default=2) >= 2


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
        assert run('Number(current)') == target, (target, run('current'), errors)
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
            'PROG.visited,PROG.ff,PROG.riddles,PROG.games,PROG.chicks,PROG.docs,PROG.words]'

    def paragraphs(target):
        return run(r"n=>STORY[n].p.map(p=>p.replace(/\[\[[^|]+\|([^\]]+)\]\]/g,'$1'))", target)

    def resume(target):
        state = run(saved)
        page.goto(SITE + 'milling-table/?continue=mary', timeout=180000)
        at(target)
        assert run(saved) == state
        assert find('#sheet .story p').all_inner_texts() == paragraphs(target)

    def caption(note):
        label, text = note.split('|')
        key = art.get_attribute('data-clachan')
        if label == 'Veil' and key in ALT:
            headwear = 'nursing cap' if key == '541' else 'hat'
            return f'Compare Mary’s {headwear} with her wartime veil. '+text
        return text

    def expanded(note):
        return note.split('|')[0]+' — '+caption(note)

    def tip_fits():
        box = tip.bounding_box()
        assert 5 <= box['x'] <= width-5-box['width'], box
        assert 4 <= box['y'] <= height-4-box['height'], box
        assert tip.evaluate('e=>e.scrollWidth<=e.clientWidth+1')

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
            name, text = note.split('|')[0], caption(note)
            assert target.get_attribute('aria-label') == name
            assert target.get_attribute('aria-description') == text
            page.keyboard.press('Space' if touch else 'Enter')
            assert tip.is_visible() and tip.locator('strong').inner_text() == name
            assert tip.locator('span').inner_text() == text
            if art.get_attribute('data-clachan') in ALT:
                tip_fits()
            if i == 0:
                page.keyboard.press('Escape')
            page.keyboard.press('Tab')
            assert not tip.is_visible()

    def carry_item(target, item, origin):
        key, stop, hint, reply, source = run('id=>CARRY.uses[current].find(a=>a[0]===id)', item)
        expected = {'nursePencil': 0, 'mkbasket': 0, 'songbook': 1, 'letter': 1, 'petition': 2}
        assert (key, stop, source) == (item, expected[item], origin)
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
        nonlocal notes, tip
        assert find('#sheet .story p').all_inner_texts() == paragraphs(int(key))
        if not fallback:
            assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryQuiet'
            press('.cast-zoom')
            assert find('.cast-view').is_visible()
            press('.cast-close')
        assert run('STORY[current].place') == {
            '540': 'Port Hood, the winter of 1920', '543': 'A hall in Antigonish, the spring of 1920',
            '541': 'Port Hood, 1921'}[key]
        assert run('STORY[current].snd') == {
            '540': [['wind', .5]], '543': [['crowd', .4], ['roomtone', .3]], '541': [['roomtone', .3]]}[key]
        if key != '543':
            section = 'note' if key == '541' else 'fact'
            press(f'.pop-{section} .popchip')
            panel = find(f'#sheet .pop-{section} .poppanel:visible')
            assert run('STORY[current].'+section) in panel.inner_text()
            press(panel.locator('.popclose'))
        sound(True)
        assert not run('SCENE_RECORDINGS[current]')
        assert run('!!quietPassage(current)') == (key == '541')
        assert run('SND.playing') == ('' if key == '541' else key)
        sound(False)

        ready()
        def check_spacing():
            # Keep the inventory clear of Search on both paths.
            gap, slot_gap, font = run("""() => {
                const bottom=q=>document.querySelector('#sheet '+q).getBoundingClientRect().bottom
                const top=document.querySelector('#sheet .carry-search').getBoundingClientRect().top
                return [top-bottom('.carry-story'),top-bottom('.carry-story button.carry-slot'),
                        parseFloat(getComputedStyle(document.documentElement).fontSize)]
            }""")
            print(width, key, 'inventory to Search', gap, 'slot', slot_gap,
                  'font', font, 'fallback', fallback, flush=True)
            assert gap >= .8*font - .1 and slot_gap >= gap, (key, gap, slot_gap, font)

        check_spacing()
        spots = SPOTS[key]
        assert art.get_attribute('data-clachan') == key
        assert art.get_attribute('role') == 'group'
        assert art.get_attribute('data-sky') == ('winter' if key == '540' else 'room')
        assert art.get_attribute('aria-label') == ALT[key]
        assert run("k=>ART.SET[k==='540'?'winterPetition':k==='543'?'antigonishMeeting':'schoolWord']('test')"
                   ".includes('data-clachan='+JSON.stringify(k))", key)
        assert art.locator('image').count() == 1
        assert not art.locator('[data-animal]').count()
        assert not art.locator('animate,animateTransform,.story-lid,.anim-breathe,'
                               '[data-tip-off]').count()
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
        assert len(regions) == len(spots)
        notes = list(dict.fromkeys(note for note, point in regions))
        assert notes == run({
            '540': '[MTX.gaelchurch,MTX.veil,MTX.jacket,MTX.mboots,MTX.flatcap]',
            '543': '[MTX.veil,MTX.blouse,MTX.wboots,MTX.wide]',
            '541': '[MTX.blackboard,MTX.failte,MTX.homenurse,MTX.veil]'}[key])
        points = art.locator('[data-point]').evaluate_all("a=>a.map(n=>n.dataset.point)")
        assert points == [f'{pts[0][0]},{pts[0][1]}' for pts in spots.values()]
        assert list(spots) == [s.split('|')[0] for s in notes]

        def unlabelled(svg):
            for x, y in CLEAR[key]:
                assert not svg.evaluate("""(s,[x,y])=>{
                    const rect=s.getBoundingClientRect()
                    return !!document.elementFromPoint(rect.x+rect.width*x/1942,rect.y+rect.height*y/809)
                        ?.closest('[data-tip],.folio-mark,[data-animal]')
                }""", [x, y]), (x, y)

            if touch:
                for x, y in CLEAR[key]:
                    r = svg.bounding_box()
                    page.touchscreen.tap(r['x']+r['width']*x/1942, r['y']+r['height']*y/809)
                    assert not tip.is_visible(), (width, key, x, y, tip.text_content())
                    if svg is art and modal.count():
                        press('.folio-close')
                        ready()
                    elif svg is lens:
                        assert not lens.locator('.folio-hit').count(), (width, key, x, y)
            print(width, key, len(CLEAR[key]), 'clear points', 'page' if svg is art else 'enlargement')

        unlabelled(art)

        def positions(svg):
            x0, y0, sx, sy = svg.evaluate('''s=>{
                const m=s.querySelector('image').getScreenCTM()
                return [m.e,m.f,m.a,m.d]
            }''')
            for index, (label, points) in enumerate(spots.items()):
                if touch:
                    # The guard must allow deliberate taps on the extra finger
                    # paths even where these extend past the painted outlines.
                    x, y = PADDED[key][index]
                    assert svg.evaluate('''(svg,[i,x,y])=>{
                        const r=svg.getBoundingClientRect()
                        const hit=document.elementFromPoint(r.x+r.width*x/1942,r.y+r.height*y/809)
                        return hit===svg.querySelectorAll('.district-tap')[i]
                    }''', [index,x,y]), (width, key, label, 'coarse target')
                    points = [*points, (x,y)]
                for x, y in points:
                    # The board just below the word has a two-source-pixel
                    # margin at (1110,383). Keep the physical contact exact.
                    point = (x0+sx*x, y0+sy*y)
                    if touch and key == '541' and (x,y) == (1110,383):
                        print(width, key, 'board contact', (x,y), point, flush=True)
                    yield label, point

        for label, xy in positions(art):
            regions.append((next(n for n in notes if n.startswith(label+'|')), xy))
        for note, point in regions:
            assert point, (width, note)
            if touch:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(*point)
            assert tip.is_visible(), (width, point, note)
            assert tip.locator('strong').inner_text() == note.split('|')[0], (point, note, tip.inner_text())
            assert tip.locator('span').inner_text() == caption(note)
            tip_fits()
            if touch:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(4, 80)
            assert not tip.is_visible()
        detail_keys()
        print(width, len(regions), 'page targets passed', flush=True)

        if touch:
            for target in art.locator('[data-tip],[data-animal]').all():
                box = target.bounding_box()
                minimum = {'Button boots': 18, 'Wide hat': 35}.get(target.get_attribute('aria-label'), 43.5)
                assert min(box['width'], box['height']) >= minimum, box
        if fallback:
            assert not find('.folio-open').count()
            opener = find('.petition-notes > summary')
            press(opener)
            entries = find('.petition-notes details summary')
            assert entries.all_inner_texts() == list(spots)
            for control in [opener, *entries.all()]:
                box = control.bounding_box()
                assert min(box['width'], box['height']) >= 44, box
            for i, note in enumerate(notes):
                press(entries.nth(i))
                assert find('.petition-notes p').nth(i).inner_text() == caption(note)
            press(opener)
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
        for control in buttons.all():
            box = control.bounding_box()
            assert min(box['width'], box['height']) >= 44, box
        for i, note in enumerate(notes):
            press(buttons.nth(i))
            assert words.inner_text() == expanded(note)
        press('.folio-fit')

        assert lens.evaluate('''e=>[...e.querySelectorAll('[id]')].every(n=>n.id.startsWith('study-')) &&
            [...e.querySelectorAll('[clip-path]')].every(n=>e.querySelector(n.getAttribute('clip-path').slice(4,-1))) &&
            [...e.querySelectorAll('[fill^="url("]')].every(n=>e.querySelector(n.getAttribute('fill').slice(4,-1)))''')
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '150%'
        before = board.evaluate('e=>e.scrollLeft')
        board.press('ArrowRight')
        page.wait_for_function("x=>document.querySelector('.folio-canvas').scrollLeft>x", arg=before)

        for _ in range(5):
            press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '400%'
        for i, note in enumerate(notes):
            buttons.nth(i).press('Space')
            assert words.inner_text() == expanded(note)
            assert board.evaluate('''(e,i)=>{
                const p=e.querySelectorAll('[data-point]')[i]
                const [x,y]=p.dataset.point.split(',').map(Number)
                const q=new DOMPoint(x,y).matrixTransform(p.getScreenCTM())
                const b=e.getBoundingClientRect()
                return b.left<=q.x && q.x<=b.right && b.top<=q.y && q.y<=b.bottom
            }''', i), (key, i, 'detail outside viewing area')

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
        active = key == '540'
        playback(art, active)
        check_motion(art)
        press('.folio-open')
        playback(board, active)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '150%'
        board.evaluate('''e=>{
            const image=e.querySelector('svg.art')
            const x=.21
            e.scrollTo(image.getBoundingClientRect().width*x-e.clientWidth/2,0)
        }''')
        playback(board, active)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '200%'
        board.evaluate('''e=>{
            const image=e.querySelector('svg.art')
            const x=.21
            e.scrollTo(image.getBoundingClientRect().width*x-e.clientWidth/2,0)
        }''')
        playback(board, False)
        if active:
            for on in (True, False):
                press('.folio-motion')
                playback(board, on)
        else:
            assert not find('.folio-motion').is_visible()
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
            playback(art, active and on)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        playback(art, False)

        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        ready()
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
                ready()
                check_spacing()
                detail_keys()
                press('.folio-open')
                assert buttons.all_inner_texts() == list(spots)
                wrapped = []
                for i, note in enumerate(notes):
                    press(buttons.nth(i))
                    assert words.inner_text() == expanded(note)
                    words.evaluate("""e=>{
                        const dlg=e.closest('dialog')
                        const top=dlg.querySelector('.folio-tools').getBoundingClientRect().bottom
                        dlg.scrollTop+=e.getBoundingClientRect().top-top-4
                    }""")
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
            assert run("PACK.has('songbook') && PROG.riddles.includes('r4')")
        read(514)
        choose(int(market), 515 + int(market))
        if market:
            press(art.locator('[data-glint=g5]'), 'Space')
            press('#sheet button.secret:has-text("The songbook")')
            assert run("PROG.visited.includes('sM2') && !PACK.has('songbook')")
            press(back)
            at(516)
            press(search)
            assert run("PACK.has('letter')")
        for n in (517, 518):
            read(n)
            assert art.get_attribute('data-clachan') == str(n)

    def sound(on):
        if not find('#soundBtn').is_visible():
            press('#menuBtn')
        press('#soundBtn')
        assert run("SND.on") == on
        if touch:
            # This menu folds on a timer after activating a tool.
            find('#soundBtn').wait_for(state='hidden')

    def glossary(key):
        name, say, meaning = run("k=>GLOSSARY[k]", key)
        term = find('#sheet .story .term').filter(has_text='Gaelic' if key == 'gaidhlig' else name.rstrip('?')).first
        # Finish any earlier riddle or inventory notice and the entry
        # transition before the one real tap or key press on this word.
        find('#toast').wait_for(state='hidden', timeout=45000)
        centre(term)
        hit = term.evaluate("""async e=>{
            await document.fonts.ready
            await Promise.all(document.querySelector('#sheet').getAnimations()
                .filter(a=>a.effect.getTiming().iterations!==Infinity)
                .map(a=>a.finished))
            await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
            const r=e.getBoundingClientRect()
            return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
        }""")
        if touch:
            assert hit, (width, key, 'covered glossary term')
            # The preceding Keep reading and this term can both be
            # centred at the same point. Give them separate gestures.
            page.wait_for_timeout(550)
            term.tap()
        else:
            term.press('Enter')
        pop = find('#wordpop')
        pop.wait_for(state='visible', timeout=2500)
        assert pop.locator('.wp-word').inner_text() == name
        assert say in pop.inner_text() and say in term.get_attribute('aria-label')
        assert meaning.lower() in pop.inner_text().lower()
        assert run("k=>knowsWords(k)", key)
        if key == 'ciamar':
            assert name == 'Ciamar a tha thu?' and 'Tha mi gu math' in meaning
            assert pop.locator('a.wp-src').get_attribute('href') == 'https://www.cainntmomhathar.com/'
        if key == 'welalin':
            link = pop.locator('a.wp-src')
            assert link.get_attribute('href') == run("HEAR.welalin[1]")
            assert link.get_attribute('target') == '_blank'
            assert run('HEAR.welalin[0]') in pop.inner_text()
        page.keyboard.press('Escape')
        assert not pop.is_visible()

    def journal(n, word):
        state = run(saved)
        press('#myJourney')
        press('.jr-now summary')
        assert find('.jr-now .jr-prose').all_inner_texts() == paragraphs(n)
        press('.jr-menu button:has-text("People")')
        # The book indexes the matron but leaves Frank in the prose.
        assert 'Sadie MacIsaac' in find('#journeyEntries').inner_text()
        press('.jr-menu button:has-text("Words")')
        assert run('k=>GLOSSARY[k][2]', word) in find('#journeyEntries').inner_text()
        press('.jr-close')
        at(n)
        assert run(saved) == state

    def petition_quiz(wrong):
        assert run("quizPool(current).filter(x=>['540f','541n'].includes(x.page+x.kind) && x.saw).length") == 2
        senate, school = run("[quizData()['540f'],quizData()['541n']]")
        assert senate == ['t', 'In 1890, the Senate of Canada passed a law to allow Gaelic in official proceedings.',
                          False]
        assert school[1:3] == ['What did 5,468 people ask for in a petition in 1920?',
                               'That Gaelic be taught in Nova Scotia’s public schools']
        press('.quizbody .primary')
        count = int(find('.quizcount').inner_text().split(' of ')[1].split()[0])
        seen = set()
        for _ in range(count):
            q = find('.quizq').inner_text()
            if q in (senate[1], school[1]):
                seen.add(q)
                correct, incorrect, source = (('False', 'True', 'STORY[540].fact') if q == senate[1] else
                                              (school[2], school[3], 'STORY[541].note'))
                press(find('.quizopt').filter(has_text=incorrect if wrong else correct))
                assert correct in find('.quizopt.is-right').inner_text()
                assert bool(find('.quizopt.is-wrong').count()) == wrong
                assert find('.quizsaid').inner_text() == run(source)
            else:
                press('.quizopt')
            press('.quizout button.primary')
        assert seen == {senate[1], school[1]}

    def reach_armistice(market):
        approach(market)
        for n in (519, 520, 521, 522):
            read(n)
        assert not run("DOORS[522].need()")
        if market:
            choose(1, 524)
            assert run("!trail.includes('523') && !seenAny(523)")
            assert run("RUNPATH.at(-1).label") == 'Ask Frank what he will do when he goes home'
        else:
            carry_item(522, 'songbook', '512')
            choose(0, 523)
            glossary('welalin')
            glossary('tapadhleat')
            read(524)
            assert run("trail.at(-1)==='523' && knowsWords('welalin','tapadhleat')")
        glossary('indianagent')
        read(525)
        assert run('STORY[525].place') == 'Étaples, November 11, 1918'
        assert run('STORY[525].snd') == [['churchbell', .6], ['crowd', .5], ['snare', .3]]
        assert find('#sheet .story p').all_inner_texts() == paragraphs(525)
        assert find('#sheet .choices button.choice').all_inner_texts() == run('STORY[525].c.map(c=>c[0])')
        sound(True)
        assert run("!quietPassage('525') && SND.playing==='525'")
        sound(False)
        press('.pop-fact .popchip')
        panel = find('#sheet .pop-fact .poppanel:visible')
        assert run('STORY[525].fact') in panel.inner_text()
        press(panel.locator('.popclose'))
        if not market:
            resume(525)
            journal(525, 'indianagent')
        undo(524)
        read(525)
        choose(int(market), 526 + int(market))
        if not market:
            read(527)
        assert run("PACK.has('mkbasket')") == market
        assert run("trail.includes('526')") != market
        assert 'basket from the Halifax market' in find('#sheet .story').inner_text()
        assert run("GAME_AT[527]") == ['kitchen']
        assert find('#sheet .choices button.choice').all_inner_texts() == run('STORY[527].c.map(c=>c[0])')
        if market:
            carry_item(527, 'mkbasket', '507')
        resume(527)
        journal(527, 'indianagent')
        assert run("carrySolved.has('527.mkbasket')") == market
        choose(0, 528)
        assert find('.end-name').inner_text() == 'Ending: Bluebird'
        assert art.get_attribute('data-clachan') == '528'
        assert art.locator('[data-tip]').count() == 3
        press('.mattered button')
        at(527)
        gull = art.locator('[data-animal=gull]')
        assert not run("PROG.chicks.includes('gull')")
        if market:
            press(gull, 'Space')
            assert run('ANIMALS.gull[4]') in find('#animalpop').inner_text()
            page.keyboard.press('Escape')
        choose(2, 540)
        assert run("trail.includes('507') && trail.includes('513')") == market
        assert run("trail.includes('506') && trail.includes('512')") != market
        glossary('petition')
        press(search)
        assert run("PACK.has('petition')")
        resume(540)
        journal(540, 'petition')
        if not market:
            inspect('540')
        read(543)
        options = run('STORY[543].c.map(c=>c[0])')
        assert find('#sheet .choices button.choice').all_inner_texts() == options
        carry_item(543, 'petition', '540')
        carry_item(543, 'nursePencil', '501')
        if market:
            carry_item(543, 'letter', '516')
        resume(543)
        if not market:
            inspect('543')
        # Reload clears the in-memory set of opened notes. Read the fact
        # again before entering the school and dealing a quiz.
        undo(540)
        press('.pop-fact .popchip')
        panel = find('#sheet .pop-fact .poppanel:visible')
        assert run('STORY[540].fact') in panel.inner_text()
        press(panel.locator('.popclose'))
        read(543)
        for option in (0, 1):
            choose(option, 541)
            assert find('.end-name').inner_text() == 'Ending: The Petition of 1920'
            assert run('RUNPATH.at(-1).label') == options[option]
            assert run("!placeLive('mary') && load(KEY_FOUND,[]).includes(STORY[current].end)")
            if option == 0:
                glossary('failte')
                if not market:
                    inspect('541')
                else:
                    press('.pop-note .popchip')
                    panel = find('#sheet .pop-note .poppanel:visible')
                    assert run('STORY[541].note') in panel.inner_text()
                    press(panel.locator('.popclose'))
                item = run('LEARN.ff[STORY[current].end]')
                assert find('.ffq').inner_text() == item[0] == 'After 1921, Gaelic was taught in every school in Nova Scotia.'
                assert not item[1]
                press(find('.ffbtns button').nth(int(not market)))
                assert item[2] in find('.ffres').inner_text()
                maps(541)
            else:
                assert not find('.ffbtns button').count()
                petition_quiz(market)
            assert run('PROG.ff[STORY[current].end]') != market
            press('.mattered button')
            at(543)
        undo(540)
        undo(527)
        if market:
            run('window.dialogFn=HTMLDialogElement.prototype.showModal; HTMLDialogElement.prototype.showModal=undefined')
            choose(2, 540)
            inspect('540', True)
            read(543)
            inspect('543', True)
            choose(0, 541)
            inspect('541', True)
            press('.mattered button')
            at(543)
            undo(540)
            undo(527)
            run('HTMLDialogElement.prototype.showModal=window.dialogFn;true')
        assert run("PROG.chicks.filter(k=>k==='gull').length") == int(market)
        assert gull.get_attribute('aria-label') == (run('ANIMALS.gull[0]') if market else 'An animal is hiding here')
        choose(1, 529)
        assert find('.end-name').inner_text() == 'Ending: The Boston States'
        assert run("RUNPATH.at(-1).label") == 'Go to Boston, where nurses are paid much better'
        glossary('ciamar')
        press('.pop-note .popchip')
        panel = find('#sheet .pop-note .poppanel:visible')
        assert run('STORY[529].note') in panel.inner_text()
        press(panel.locator('.popclose'))
        ending_fact(market)
        # The quiz deals from the pool made on entry. Re-enter after
        # opening the note so that the Boston question is included.
        press('.mattered button')
        at(527)
        if market:
            run('HTMLDialogElement.prototype.showModal=undefined')
        choose(1, 529)
        assert run('PROG.ff[STORY[current].end]') != market
        assert not find('.ffbtns button').count()
        assert art.get_attribute('data-clachan') == '529'
        maps(529)
        press('.mattered button')
        at(527)
        undo(525 if market else 526)
        if not market:
            undo(525)
        print(width, 'Armistice, return and three choices passed', market, flush=True)
        page.close()

    def maps(ending):
        state = run('[current,trail,RUNPATH,PROG.ff,PROG.words]')
        block = find('#sheet .mapbox').first
        assert ending in (529, 541)
        if ending == 541:
            # Port Hood is both start and finish. The original has a single
            # marker. Boston has a journey to replay.
            assert 'Port Hood' in block.locator('.zdest').text_content()
            assert not block.locator('.zroute,.ztraveller,.vtaphint').count()
        else:
            block.locator('.vtaphint').wait_for()
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        for view in ('local', 'atlas'):
            if view == 'atlas':
                press('#sheet button:has-text("Show me on the big map")')
            btn = block.locator('.mapbigbtn')
            wrap = block.locator('.mapwrap')
            assert block.locator('.placeinfo').inner_text()
            for on in (True, False):
                if not on:
                    if not find('#motionBtn').is_visible():
                        press('#menuBtn')
                    press('#motionBtn')
                assert run('!motionOff()') == on
                if view == 'local' and ending != 541:
                    assert wrap.get_attribute('aria-label') == 'Tap the map to watch the journey again'
                    assert wrap.evaluate("e=>e.nextElementSibling.classList.contains('vtaphint')")
                    wrap.press('Enter' if on else 'Space')
                    assert wrap.locator('.ztraveller').get_attribute('opacity') == str(int(on))
                for step, label in enumerate(('Bigger map', 'Smaller map', 'Bigger map')):
                    if step:
                        press(btn, 'Space' if step == 1 else 'Enter')
                    assert btn.inner_text() == '🔍 '+label
                    assert page.get_by_role('button', name=label).and_(btn).count() == 1
                    zoomed, flag, client, scroll = wrap.evaluate(
                        "w=>[w.classList.contains('zoomed'), MAP_BIG, w.clientWidth, w.scrollWidth]")
                    assert flag == zoomed == (step == 1) == (scroll > client+1)
                    if step == 1 and view == 'local' and ending != 541:
                        wrap.press('Space' if on else 'Enter')
                        assert wrap.locator('.ztraveller').get_attribute('opacity') == str(int(on))
                        assert page.get_by_role('button', name=label).and_(btn).count() == 1
                print(width, ending, view, 'motion', on, 'map names and dimensions passed', flush=True)
            if not find('#motionBtn').is_visible():
                press('#menuBtn')
            press('#motionBtn')
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        assert run('[current,trail,RUNPATH,PROG.ff,PROG.words]') == state

    def ending_fact(wrong):
        assert run("!placeLive('mary') && load(KEY_FOUND,[]).includes(STORY[current].end)")
        item = run('LEARN.ff[STORY[current].end]')
        assert find('.ffq').inner_text() == item[0] == 'Nobody spoke Gaelic in Boston.' and not item[1]
        press(find('.ffbtns button').nth(int(not wrong)))
        assert run('PROG.ff[STORY[current].end]') != wrong
        assert item[2] in find('.ffres').inner_text()

    def select_page():
        nonlocal page, find, run, art, tip, search, ward, glint, modal, lens
        page = new_page('reduce')
        find, run = page.locator, page.evaluate
        art = find('#sheet svg.art').first
        tip = find('#looktip')
        search = find('#sheet .carry-search')
        ward = find('#sheet svg.art[data-clachan="511"]')
        glint = ward.locator('[data-glint=g4]')
        modal = find('dialog.folio[open]')
        lens = modal.locator('svg.art')

    reach_armistice(False)
    select_page()
    reach_armistice(True)

    assert not errors, errors


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
