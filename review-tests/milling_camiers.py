"""Check Camiers and both routes to Port Hood in Mary’s story.

Run python3 review-tests/milling_camiers.py with offline Chromium.
"""
import base64
import shutil
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


ALT = {
    '526': 'Mary reads a folded paper as she walks between hospital huts at Camiers. Another nurse carries folded sheets. Past the tents and sandy grass, the sea shows beyond the dunes.',
    '527': 'At the Port Hood door, Mother holds Mary’s face in both hands. Mary rests a hand under Mother’s elbow. John stands on the lane with his cane. A basket sits on a shelf inside.'}
TARGETS = {'526': 9, '527': 8}
SPOTS = {
    '526': {
        'Stationary hospital': [(149, 429), (314, 334), (229, 664), (411, 347), (524, 356),
                                (731, 351), (838, 361), (982, 300), (1365, 343), (1816, 354)],
        'Officer': [(1302, 355), (1021, 361), (1144, 570), (1199, 436), (1369, 625), (1464, 365),
                    (1604, 408), (1557, 618), (1524, 461)],
        'Veil': [(1268, 221), (1176, 113), (1633, 222), (1564, 128)]},
    '527': {
        'Veil': [(748, 42), (866, 282), (730, 32)],
        'Blouse and skirt': [(566, 191), (633, 237), (523, 478), (605, 535), (471, 625)],
        'Button boots': [(541, 751), (527, 718), (577, 746), (569, 779)],
        'Wide hat': [(570, 60), (538, 41), (616, 51)],
        'Uniform': [(1380, 243), (1284, 225), (1326, 346), (1444, 278), (1401, 495)],
        'Puttees and boots': [(1321, 618), (1372, 627), (1332, 733), (1382, 706)],
        'Service cap': [(1410, 70), (1384, 64), (1438, 91)]}}
CLEAR = {
    '526': [(352, 781), (462, 556), (603, 334), (807, 636), (1008, 211), (1185, 61), (1148, 205),
            (1347, 692), (1409, 581), (1536, 189), (1857, 605), (1395, 123)],
    '527': [(189, 110), (291, 334), (393, 433), (600, 111), (690, 90), (706, 129),
            (629, 281), (730, 253), (807, 445), (846, 528), (806, 761), (1111, 496), (1261, 388),
            (1254, 509), (1388, 121), (1562, 457), (1734, 475)]}
MOTION = {
    '526': {'gull': (385, 12, 755, 294), 'flock': (781, 43, 1033, 139), 'cloud': (759, 142, 1047, 250)},
    '527': {'gull': (1489, 4, 1767, 254), 'flock': (1770, 143, 1939, 213),
            'cloud': (1773, 14, 1937, 126), 'water': (1515, 302, 1858, 350)}}
STILL = {
    '526': {'both nurses, faces, veils, duties and clothing': (1055, 0, 1942, 809),
            'paper, fingers, linen and huts': (0, 300, 1942, 809),
            'open door and beds': (0, 0, 366, 809)},
    '527': {'Mother, Mary, John, all hands, clothing, bag, basket and cane': (0, 0, 1482, 809),
            'fence and lower foreground': (0, 358, 1942, 809),
            'distant shoreline': (1482, 261, 1942, 293)}}


# The painted bird is fitted inside the SVG image with xMidYMid meet.
# Test actual opaque pixels of the painted body and both wing ends.
def bird_points(svg):
    src = svg.locator('.coast-bank image').get_attribute('href')
    assert src.startswith('data:image/webp;base64,')
    img = Image.open(BytesIO(base64.b64decode(src.split(',')[1])))
    assert img.mode == 'RGBA' and img.width >= 700
    alpha = img.getchannel('A')
    assert alpha.getextrema() == (0, 254)
    width, height = img.size
    points = [(x+.5, y+.5) for y in range(0, height, 3) for x in range(0, width, 3)
              if alpha.getpixel((x, y)) >= 252]
    scale = min(266/width, 180/height)
    positions = []
    for fraction in (.5, .05, .95):
        strip = (p for p in points if abs(p[0]/width-fraction) < .035)
        x, y = min(strip, key=lambda p: (p[0]-width*fraction)**2+(p[1]-height/2)**2)
        positions.append([(x-width/2)*scale, (y-height/2)*scale])
    return positions


def bird_centre(svg):
    return svg.evaluate("""(s,[x,y])=>{
        const m=s.querySelector('.coast-bank image').getScreenCTM()
        const p=new DOMPoint(x,y).matrixTransform(m)
        return [p.x,p.y]
    }""", bird_points(svg)[0])


def check_motion(svg):
    key = svg.get_attribute('data-clachan')
    moving = MOTION[key]
    probes = bird_points(svg)
    expected = (['coast-bank', 'coast-cloud'] +
                ['coast-flight']*5 + ['armistice-wing']*10)
    if key == '527':
        expected += ['port-crest']*2 + ['port-glint']*3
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
    phases = (220, 430, 660, 820, 1150, 1350, 1680, 2250, 2750, 3100, 3690, 3950, 4900, 5300, 6120, 7250)

    def capture(t, redraw=False):
        state = svg.evaluate("""async (e,[t,redraw])=>{
            const effects=e.getAnimations({subtree:true})
            effects.forEach(a=>a.currentTime=t)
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
            }
            await painted()
            await painted()
            return effects.map(a=>{
                const s=getComputedStyle(a.effect.target)
                return [a.animationName,a.playState,a.effect.getComputedTiming().progress.toFixed(12),
                        s.opacity,s.transform]
            })
        }""", [t, redraw])
        if t % 8000 == 0:
            svg.page.wait_for_timeout(140)
        assert offset == page.evaluate('[scrollX, scrollY]')
        pixels = session.send('Page.captureScreenshot', dict(format='png', clip=document_clip,
                                                             optimizeForSpeed=True))
        picture = Image.open(BytesIO(base64.b64decode(pixels['data']))).convert('RGB')
        assert picture.size == (clip['width'], clip['height'])
        # The visible bird stays entirely inside its own stationary target.
        assert svg.evaluate("""(s,points)=>{
            const bird=s.querySelector('[data-animal=gull]')
            const r=bird.querySelector('rect').getBoundingClientRect()
            const image=bird.querySelector('.coast-bank image')
            const box=image.getBoundingClientRect(), m=image.getScreenCTM()
            return box.width>0 && box.height>0 && box.left>=r.left && box.right<=r.right &&
                box.top>=r.top && box.bottom<=r.bottom && points.every(([x,y])=>{
                    const p=new DOMPoint(x,y).matrixTransform(m)
                    return document.elementFromPoint(p.x,p.y)?.closest('[data-animal=gull]')===bird
                })
        }""", probes), (key, t, 'painted bird outside tap area')
        return picture, state

    def wings():
        return svg.evaluate("""s=>[...s.querySelectorAll('.armistice-wing')].map(p=>{
            const m=p.getScreenCTM(), n=p.getTotalLength()
            const count=Math.ceil(n*4)
            return Array.from({length:count+1},(_,i)=>{
                const q=p.getPointAtLength(n*i/count).matrixTransform(m)
                return [q.x,q.y]
            })
        })""")

    def report(kind, t, delta):
        print(key, clip['width'], kind, t, delta.getbbox(), delta.getextrema(),
              sum(px != (0, 0, 0) for px in delta.getdata()), flush=True)

    # First use ordinary incremental paints, including consecutive
    # frames straddling the join. Log any RGB discrepancy, check the
    # exact states, wing outlines, stationary areas and targets.
    for t in (0, 50, 3500, 1950, 275, *phases, *range(7700, 8350, 50),
              15900, 15950, 16000, 16050):
        current, state = capture(t)
        if initial is None:
            initial, start, outline = current, state, wings()
            continue
        if t == 50:
            following, second, next_outline = current, state, wings()
        width = current.width
        diff = ImageChops.difference(initial, current)
        if t in (8000, 16000):
            assert state == start and wings() == outline, (key, t, 'loop phase')
            report('incremental', t, diff)
        else:
            if t in (8050, 16050):
                assert state == second and wings() == next_outline, (key, t, 'following frame')
                report('incremental', t, ImageChops.difference(following, current))
            assert diff.getbbox(), (width, t, 'expected movement')
        if t < 2000:
            for name, (x, y, right, bottom) in moving.items():
                box = (*pixel(x, y), *pixel(right, bottom))
                changed = sum(diff.crop(box).convert('L').histogram()[8:])
                changes[name] = max(changes[name], changed)

        for name, (x, y, right, bottom) in STILL[key].items():
            box = (*pixel(x, y), *pixel(right, bottom))
            assert not diff.crop(box).getbbox(), (width, t, 'movement on', name, diff.crop(box).getbbox())
        for points in SPOTS[key].values():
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
    assert state == start and wings() == outline
    for t in (3500, 1950, 2650, 7950):
        capture(t)
    for t in (0, 50, 7950, 8000, 8050, 15950, 16000, 16050):
        boundary = t % 8000 == 0
        picture, state = capture(t, redraw=boundary or t % 8000 == 50)
        if t % 8000 == 7950:
            continue
        assert state == (start if boundary else second), (key, t, 'repaint phase')
        assert wings() == (outline if boundary else next_outline), (key, t, 'repaint geometry')
        if t == 0:
            zero = picture
            report('initial repaint vs warm', t, ImageChops.difference(warm, zero))
        elif t == 50:
            after = picture
        else:
            delta = ImageChops.difference(zero if boundary else after, picture)
            report('full repaint', t, delta)
            assert not delta.getbbox(), (key, width, t, 'full repaint seam', delta.getbbox())
    session.detach()
    print(width, '0/8/16 phases exact. First two seconds', changes, flush=True)
    assert min(changes.values()) >= 2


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
        assert (key, stop, source) == (item, 0 if item == 'mkbasket' else 1, origin)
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
        bird = art.locator('[data-animal=gull]')

        def discovery(card):
            text = card.inner_text()
            assert all(s in text for s in ['Herring gull', 'faoileag', 'FOO-lak', 'fishing boats']), text
            assert card.locator('a').get_attribute('href') == 'https://www.cainntmomhathar.com/'
            assert run("load(KEY_GAME, {}).chicks.filter(k=>k==='gull').length") == 1
            assert bird.get_attribute('aria-label') == 'Herring gull'

        def find_bird():
            ready()
            bird.focus()
            page.keyboard.press('Space')
            discovery(find('#animalpop'))
            page.keyboard.press('Escape')
            ready()
            point = bird_centre(art)
            if touch:
                page.touchscreen.tap(*point)
            else:
                page.mouse.click(*point)
            discovery(find('#animalpop'))
            press('#animalpop button')
            ready()

        assert bird.count() == 1
        animal_label = 'Herring gull' if run("PROG.chicks.includes('gull')") else 'An animal is hiding here'
        assert bird.get_attribute('aria-label') == animal_label
        assert bird.get_attribute('role') == 'button' and bird.get_attribute('tabindex') == '0'
        assert find('#sheet .story p').all_inner_texts() == paragraphs(int(key))
        if not fallback:
            assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == ('maryNurse' if key == '526' else 'mary')
            press('.cast-zoom')
            assert find('.cast-view').is_visible()
            press('.cast-close')
        assert run("STORY[current].place") == ('Camiers, France, spring 1919' if key == '526'
                                              else 'Port Hood, summer 1919')
        sounds = [['wind', .4], ['gulls', .3]] if key == '526' else [['waves', .4], ['gulls', .3], ['birds', .4]]
        assert run("STORY[current].snd") == sounds
        sound(True)
        assert run("SND.playing") == key
        sound(False)

        ready()
        spots = SPOTS[key]
        assert art.get_attribute('data-clachan') == key
        assert art.get_attribute('role') == 'group'
        assert art.get_attribute('data-sky') == 'morning'
        assert art.get_attribute('aria-label') == ALT[key]
        assert run("k=>ART.SET[k==='526'?'camiers':'portHoodDoor']('test').includes('data-clachan')", key)
        assert art.locator('image').count() == 2
        assert bird.locator('.coast-bank image').count() == 1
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
        assert len(regions) == TARGETS[key]
        notes = list(dict.fromkeys(note for note, point in regions))
        assert notes == run("k=>k==='526' ? [MTX.stationary,MTX.officer,MTX.veil] : "
                            "[MTX.veil,MTX.blouse,MTX.wboots,MTX.wide,MTX.tunic,MTX.puttees,MTX.peaked]", key)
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
            find_bird()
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
        assert buttons.count() == len(notes)+1
        for i, note in enumerate(notes):
            press(buttons.nth(i))
            assert words.inner_text() == note.replace('|', ' — ', 1)
        press('.folio-fit')

        assert buttons.last.inner_text() == animal_label
        point = bird_centre(lens)
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.click(*point)
        discovery(words)
        assert buttons.last.inner_text() == 'Herring gull'
        press('.folio-fit')
        buttons.last.press('Enter')
        discovery(words)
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
        find_bird()
        assert run('[...PACK]') == inventory
        print(width, 'enlargement, zoom and inventory passed', flush=True)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        playback(art, True)
        find_bird()
        check_motion(art)
        press('.folio-open')
        playback(board, True)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '150%'
        board.evaluate('''e=>{
            const bird=e.querySelector("[data-animal=gull]").getBoundingClientRect()
            e.scrollTo(e.scrollLeft+bird.x+bird.width/2-e.getBoundingClientRect().x-e.clientWidth/2,0)
        }''')
        playback(board, True)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '200%'
        board.evaluate('''e=>{
            const bird=e.querySelector("[data-animal=gull]").getBoundingClientRect()
            e.scrollTo(e.scrollLeft+bird.x+bird.width/2-e.getBoundingClientRect().x-e.clientWidth/2,0)
        }''')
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
                assert buttons.all_inner_texts() == list(spots)+['Herring gull']
                wrapped = []
                for i, note in enumerate(notes):
                    press(buttons.nth(i))
                    assert words.inner_text() == note.replace('|', ' — ', 1)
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
        term = find('#sheet .story .term').filter(has_text=name).first
        press(term)
        pop = find('#wordpop')
        assert pop.is_visible() and pop.locator('.wp-word').inner_text() == name
        assert say in pop.inner_text() and say in term.get_attribute('aria-label')
        assert meaning.lower() in pop.inner_text().lower()
        assert run("k=>knowsWords(k)", key)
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

    def quiz(wrong):
        question = run("quizData()['525f']")
        assert question[:3] == ['m', 'Where are the nursing sisters of the Llandovery Castle remembered?',
                                'On the Halifax Memorial in Point Pleasant Park']
        assert run("quizPool(current).filter(x=>x.page==='525' && x.kind==='f' && x.saw).length") == 1
        assert run("!quizPool(current).some(x=>x.page==='542')")
        press('.quizbody .primary')
        count = int(find('.quizcount').inner_text().split(' of ')[1].split()[0])
        seen = False
        for _ in range(count):
            if find('.quizq').inner_text() == question[1]:
                seen = True
                press(find('.quizopt').filter(has_text=question[3 if wrong else 2]))
                assert question[2] in find('.quizopt.is-right').inner_text()
                assert bool(find('.quizopt.is-wrong').count()) == wrong
                assert find('.quizsaid').inner_text() == run('STORY[525].fact')
            else:
                press('.quizopt')
            press('.quizout button.primary')
        assert seen and f'of {count}.' in find('.quizq').inner_text()
        assert not errors, errors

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
            inspect('526')
            resume(526)
            assert art.locator('[data-animal=gull]').get_attribute('aria-label') == 'Herring gull'
            journal(526, 'indianagent')
            read(527)
        else:
            # Check the direct path without native dialogs or a previous gull.
            run('HTMLDialogElement.prototype.showModal=undefined')
            undo(525)
            choose(1, 527)
        assert run("PACK.has('mkbasket')") == market
        assert run("trail.includes('526')") != market
        assert 'basket from the Halifax market' in find('#sheet .story').inner_text()
        assert run("GAME_AT[527]") == ['kitchen']
        assert find('#sheet .choices button.choice').all_inner_texts() == run('STORY[527].c.map(c=>c[0])')
        inspect('527', market)
        if market:
            carry_item(527, 'mkbasket', '507')
        resume(527)
        journal(527, 'indianagent')
        assert run("carrySolved.has('527.mkbasket')") == market
        assert art.locator('[data-animal=gull]').get_attribute('aria-label') == 'Herring gull'
        if not market:
            choose(0, 528)
            assert find('.end-name').inner_text() == 'Ending: Bluebird'
            press('.mattered button')
            at(527)
            choose(2, 540)
            glossary('petition')
            read(543)
            for option in (0, 1):
                choose(option, 541)
                assert find('.end-name').inner_text() == 'Ending: The Petition of 1920'
                press('.mattered button')
                at(543)
            undo(540)
            undo(527)
        choose(1, 529)
        quiz(market)
        press('.mattered button')
        at(527)
        undo(525 if market else 526)
        if not market:
            undo(525)
            run('HTMLDialogElement.prototype.showModal=undefined')
            undo(524)
            read(525)
            choose(0, 526)
            inspect('526', True)
        print(width, 'Armistice, departure, return and quiz passed', market, flush=True)
        page.close()

    reach_armistice(False)
    page = new_page('reduce')
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art').first
    tip = find('#looktip')
    search = find('#sheet .carry-search')
    ward = find('#sheet svg.art[data-clachan="511"]')
    glint = ward.locator('[data-glint=g4]')
    reach_armistice(True)

    # The third choice belongs to a different ending. No Armistice
    # picture or quiz question should appear on this path.
    page = new_page('reduce')
    find, run = page.locator, page.evaluate

    def begin(hero, target, route):
        page.goto(SITE + 'milling-table/?check=' + hero + '#character=' + hero, timeout=180000)
        press('.class-start')
        at(target)
        for n in route:
            if run('STORY[current].next') == n:
                read(n)
            else:
                index = run('n=>STORY[current].c.findIndex(c=>c[1]===n)', n)
                assert index >= 0
                choose(index, n)

    begin('kirsty', 1, [4, 8, 9, 12, 13, 15, 16, 17, 19, 20, 21, 22, 24])
    assert run('seenAny(24) && !seenAny(25) && DOORS[522].need()')
    begin('mary', 501, [503, 504, 505, 506, 508, 509, 510, 511, 512, 514, 515,
                        517, 518, 519, 520, 521, 522])
    press('#sheet button.choice.door')
    at(542)
    assert run("PROG.doors.includes('522') && trail.at(-1)==='522'")
    assert run("!seenAny(523,524,525) && !quizPool(current).some(x=>x.page==='525')")
    assert find('#sheet .art').first.get_attribute('data-clachan') == '542'
    assert find('.end-name').inner_text() == 'Ending: Who Helped'
    press('.mattered button')
    at(522)
    assert not run('seenAny(523,524,525,526,527)')
    choose(1, 524)
    read(525)
    choose(1, 527)
    assert not run('seenAny(526) || PACK.has("mkbasket")')
    assert find('#sheet svg.art').first.get_attribute('aria-label') == ALT['527']
    page.close()
    assert not errors, errors


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
