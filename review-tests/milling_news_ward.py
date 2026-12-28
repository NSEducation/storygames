"""Check the news on the road and the improvised ward in Mary’s story.

Run python3 review-tests/milling_news_ward.py with offline Chromium.
"""
import base64
import shutil
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


ALT = {'532': 'Mary and her mother look at each other in silence by the road. Mother braces a hand on the '
        'step. Mary holds her case and touches her scarf. She is a civilian district nurse. Officer and '
        'Veil compare her coat and hat with an army nurse’s uniform.',
 '533': 'A sleeping boy grips a fold of Mary’s sleeve. Three adults rest, read or drink near a stove. '
        'Mary is a civilian nurse. Officer and Veil compare her work clothes and cap with an army '
        'nurse’s uniform. The chart on an adult’s bed invites comparison with a label that travelled '
        'with a wounded soldier.'}
SPOTS = {'532': {'Officer': [(1137, 348), (1217, 369), (1003, 394), (1239, 662), (1046, 752), (1157, 188)],
         'Veil': [(1086, 52), (1028, 66), (1140, 59)],
         'Blouse and skirt': [(503, 383),
                              (425, 581),
                              (599, 453),
                              (285, 578),
                              (649, 569),
                              (503, 609),
                              (426, 727),
                              (551, 713),
                              (670, 677)],
         'Button boots': [(498, 718),
                          (607, 728),
                          (671, 769),
                          (535, 785),
                          (487, 692),
                          (484, 740),
                          (602, 713),
                          (606, 747),
                          (509, 658),
                          (506, 670),
                          (503, 682),
                          (499, 700),
                          (496, 718),
                          (497, 733),
                          (503, 746),
                          (509, 758),
                          (514, 766)],
         'Wide hat': [(477, 151), (427, 166), (583, 140)]},
 '533': {'Wounded soldier': [(1797, 418), (1837, 475), (1753, 363)],
         'Officer': [(245, 647), (93, 752), (391, 575), (585, 686), (510, 489), (46, 553)],
         'Veil': [(261, 130), (174, 157), (337, 102), (379, 121)]}}
CLEAR = {'532': [(555, 204),
         (1024, 136),
         (549, 506),
         (304, 660),
         (1119, 658),
         (1119, 526),
         (1078, 252),
         (518, 183),
         (1075, 111),
         (410, 770),
         (403, 788),
         (411, 801),
         (884, 563),
         (368, 775),
         (315, 790),
         (552, 758),
         (1785, 387),
         (1540, 130)],
 '533': [(963, 495),
         (753, 680),
         (873, 717),
         (662, 434),
         (506, 325),
         (1808, 204),
         (1840, 104),
         (1669, 127),
         (1583, 63),
         (603, 573),
         (699, 101),
         (1402, 254)]}

MOTION = {
    '532': {'cloud': (1355, 8, 1934, 89), 'near gull': (1355, 90, 1649, 232),
            'far gull': (1650, 90, 1934, 232), 'water': (1355, 335, 1934, 428)},
    '533': {'lamp': (619, 0, 783, 188), 'coals': (1318, 163, 1431, 272),
            'reflection': (1318, 365, 1513, 488)},
}
STILL = {
    '532': {'Mother, sleeves, hands and boots': (176, 66, 732, 809),
            'Mary, hat, gloves and case': (892, 0, 1345, 809)},
    '533': {'Mary, cap and apron': (0, 0, 606, 809),
            'Both hands, sleeping boy, fist, cuff and pinstripes': (500, 276, 1298, 809),
            'Three patients, cup, page and hands': (1439, 0, 1942, 271),
            'Chart, beds and pillows': (1540, 271, 1942, 600),
            'Bedclothes': (1298, 496, 1942, 809)},
}
ANIMATIONS = {'532': ['strait-wisp'] + ['strait-glide']*2 + ['armistice-wing']*2 + ['port-crest']*14,
              '533': ['ward-lamp'] + ['ward-coals']*2}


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
    phases = range(0, 8350, 50)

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
                await painted()
            }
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
        return picture, state

    def still_geometry():
        return svg.evaluate("""s=>[s,s.querySelector('image'),...s.querySelectorAll('.painted-outline')].map(p=>{
            const m=p.getScreenCTM()
            return [m.a,m.b,m.c,m.d,m.e,m.f,p.getAttribute('d')]
        })""")

    def report(kind, t, delta):
        print(key, clip['width'], kind, t, delta.getbbox(), delta.getextrema(),
              sum(px != (0, 0, 0) for px in delta.getdata()), flush=True)

    # First use ordinary incremental paints, including consecutive
    # frames straddling the join. Log any RGB discrepancy, check the
    # exact states, picture and note geometry, stationary areas and targets. Check the whole frame outside the weather.
    # Include every person, all eyes, hair, hands, clothes, gloves, case, paper, cup and sleeve.
    for t in (*phases, 15900, 15950, 16000, 16050):
        current, state = capture(t)
        if initial is None:
            initial, start, outline = current, state, still_geometry()
            continue
        if t == 50:
            following, second, next_outline = current, state, still_geometry()
        width = current.width
        diff = ImageChops.difference(initial, current)
        if t in (8000, 16000):
            assert state == start and still_geometry() == outline, (key, t, 'loop phase')
            report('incremental', t, diff)
        else:
            if t in (8050, 16050):
                assert state == second and still_geometry() == next_outline, (key, t, 'following frame')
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
            page.keyboard.press('Space' if touch else 'Enter')
            assert tip.is_visible() and tip.locator('strong').inner_text() == name
            assert tip.locator('span').inner_text() == text
            if i == 0:
                page.keyboard.press('Escape')
            page.keyboard.press('Tab')
            assert not tip.is_visible()

    def carry_item(target, item, origin):
        key, stop, hint, reply, source = run('id=>CARRY.uses[current].find(a=>a[0]===id)', item)
        assert (key, stop, source) == (item, 0 if item in ('mkbasket', 'parcelString') else 1, origin)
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
        assert run("STORY[current].place") == ('Port Hood' if key == '532' else 'Halifax') + ', December 1917'
        assert not run("STORY[current].snd || SCENE_RECORDINGS[current]")
        press('.pop-fact .popchip')
        fact = find('#sheet .pop-fact .poppanel:visible')
        assert run('STORY[current].fact') in fact.inner_text()
        press(fact.locator('.popclose'))
        sound(True)
        # The audio engine tracks this page even with no recording assigned.
        assert run("!quietPassage(current) && SND.playing===current")
        sound(False)

        ready()
        def check_spacing():
            # Keep both items clear of Search, including after
            # using them on the quilt errand.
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
        assert art.get_attribute('data-sky') == ('grey' if key == '532' else 'room')
        assert art.get_attribute('aria-label') == ALT[key]
        assert run("k=>ART.SET[k==='532'?'telegraphNews':'halifaxWard']('test')"
                   ".includes('data-clachan='+JSON.stringify(k))", key)
        assert art.locator('image').count() == 1
        assert not art.locator('[data-animal]').count()
        assert art.locator('.strait-gull').count() == (2 if key == '532' else 0)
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
        assert notes == run('[MTX.officer,MTX.veil,MTX.blouse,MTX.wboots,MTX.wide]'
                            if key == '532' else '[MTX.patient,MTX.officer,MTX.veil]')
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

        if touch:
            for target in art.locator('[data-tip],[data-animal]').all():
                box = target.bounding_box()
                assert min(box['width'], box['height']) >= (27 if key == '532' else 44), box
        if fallback:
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
        assert buttons.count() == len(notes)
        for i, note in enumerate(notes):
            press(buttons.nth(i))
            assert words.inner_text() == note.replace('|', ' — ', 1)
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
        assert run('[...PACK]') == inventory
        print(width, 'enlargement, zoom and inventory passed', flush=True)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        playback(art, True)
        check_motion(art)
        press('.folio-open')
        playback(board, True)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '150%'
        board.evaluate('''e=>{
            const image=e.querySelector('svg.art')
            const x=image.dataset.clachan==='532' ? .82 : .68
            e.scrollTo(image.getBoundingClientRect().width*x-e.clientWidth/2,0)
        }''')
        playback(board, True)
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '200%'
        board.evaluate('''e=>{
            const image=e.querySelector('svg.art')
            const x=image.dataset.clachan==='532' ? .82 : .68
            e.scrollTo(image.getBoundingClientRect().width*x-e.clientWidth/2,0)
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

    def quiz(wrong):
        question = run("quizData()['530f']")
        assert question == ['m', 'What did Captain Angus J. MacNeil collect all his life?',
                            'Pipe music', 'Old coins', 'Ship models']
        assert run("quizPool(current).filter(x=>x.page==='530' && x.kind==='f' && x.saw).length") == 1
        assert run("!quizPool(current).some(x=>+x.page>=503 && +x.page<=529)")
        press('.quizbody .primary')
        count = int(find('.quizcount').inner_text().split(' of ')[1].split()[0])
        seen = False
        for _ in range(count):
            if find('.quizq').inner_text() == question[1]:
                seen = True
                press(find('.quizopt').filter(has_text=question[3 if wrong else 2]))
                assert question[2] in find('.quizopt.is-right').inner_text()
                assert bool(find('.quizopt.is-wrong').count()) == wrong
                assert find('.quizsaid').inner_text() == run('STORY[530].fact')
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
        assert ending in (529, 531, 542)
        if ending == 531:
            # Port Hood is both start and finish. The original has a single
            # marker. Journey replay belongs to the other two endings.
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
                if view == 'local' and ending != 531:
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
                    if step == 1 and view == 'local' and ending != 531:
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

    def home_route():
        nonlocal notes
        press('.class-start')
        at(501)
        glossary('gaidhlig')
        press(search)
        assert run("PACK.has('nursePencil')")
        choose(1, 502)
        glossary('beinnbhreagh')
        press('.pop-doc .popchip')
        panel = find('#sheet .pop-doc .poppanel:visible')
        assert run('SOURCES.d10.quote') in panel.inner_text()
        press(panel.locator('.popclose'))
        read(532)
        press(search)
        assert run("PACK.has('parcelString')")
        resume(532)
        inspect('532')
        choose(1, 534)
        resume(534)
        assert art.get_attribute('data-clachan') == '534'
        carry_item(534, 'nursePencil', '501')
        carry_item(534, 'parcelString', '532')
        read(530)
        resume(530)
        assert run("trail.at(-1)==='534' && carrySolved.has('534.parcelString')")
        assert art.get_attribute('data-clachan') == '530'
        press('.pop-fact .popchip')
        panel = find('#sheet .pop-fact .poppanel:visible')
        assert run('STORY[530].fact') in panel.inner_text()
        press(panel.locator('.popclose'))
        read(531)
        assert run("!seenAny(503,525,526,527,528,542) && !placeLive('mary')")
        assert find('.end-name').inner_text() == 'Ending: Port Hood'
        assert run("!PACK.has('mkbasket') && PACK.has('parcelString') && PACK.has('nursePencil')")
        assert not run("PROG.chicks.includes('gull')")
        notes = art.locator('[data-tip]').evaluate_all("nodes=>nodes.map(n=>n.dataset.tip)")
        assert len(notes) == 10
        detail_keys()
        gull = art.locator('[data-animal=gull]')
        assert gull.evaluate("e=>document.activeElement===e && e.matches(':focus-visible')")
        page.keyboard.press('Space')
        assert run("ANIMALS.gull[4]") in find('#animalpop').inner_text()
        assert run("PROG.chicks.filter(k=>k==='gull').length") == 1
        page.keyboard.press('Escape')
        maps(531)
        press(find('.ffbtns button').nth(1))
        assert run("PROG.ff['Port Hood']")
        quiz(False)
        press('.mattered button')
        at(532)
        choose(0, 533)
        inspect('533')
        glossary('gaidhlig')
        choose(0, 530)
        assert run("trail.at(-1)==='533' && !trail.includes('534')")
        assert art.get_attribute('data-clachan') == '530'
        read(531)
        assert art.get_attribute('data-clachan') == '531'
        notes = art.locator('[data-tip]').evaluate_all("nodes=>nodes.map(n=>n.dataset.tip)")
        assert len(notes) == 10
        detail_keys()
        assert art.locator('[data-animal=gull]').get_attribute('aria-label') == run('ANIMALS.gull[0]')
        press('.folio-open')
        assert find('.folio-tip').count() == 11
        press(find('.folio-tip').last)
        assert run('ANIMALS.gull[4]') in find('.folio-text').inner_text()
        press('.folio-close')
        maps(531)
        assert run("PROG.ff['Port Hood'] && PROG.docs.includes('d10')")
        assert not find('.ffbtns button').count()
        press('.mattered button')
        at(533)
        resume(533)
        choose(1, 535)
        assert find('.end-name').inner_text() == 'Ending: The Health Caravan'
        assert art.get_attribute('data-clachan') == '535'
        assert not run("quizPool(current).some(x=>['530','534','529'].includes(x.page))")
        glossary('gaidhlig')
        press('.mattered button')
        at(533)
        undo(532)
        run('HTMLDialogElement.prototype.showModal=undefined')
        undo(502)
        read(532)
        inspect('532', True)
        choose(0, 533)
        inspect('533', True)
        undo(532)
        undo(502)
        print(width, 'Port Hood, both routes to 531, quiz, clinic, fallback and return passed', flush=True)
        page.close()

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

    home_route()
    select_page()
    reach_armistice(False)
    select_page()
    reach_armistice(True)

    # The third choice belongs to a different ending. No Armistice
    # picture or quiz question should appear on this path.
    select_page()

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
    maps(542)
    press('.mattered button')
    at(522)
    assert not run('seenAny(523,524,525,526,527)')
    choose(1, 524)
    read(525)
    choose(1, 527)
    assert not run('seenAny(526) || PACK.has("mkbasket")')
    choose(1, 529)
    assert art.get_attribute('data-clachan') == '529'
    page.close()
    assert not errors, errors


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
