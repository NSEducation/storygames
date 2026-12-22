"""Play both landings and all three choices at the storehouse in Chromium.

Run python3 review-tests/milling_shore.py from the repository root.
milling_arrival.py covers the two routes to the harbour and the hidden ending.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


# Include clothing notes that once appeared only in Look closer.
CAMP = {'Stumps', 'Shelter', 'Coat and breeches', 'Brogues', 'Bonnet', 'Gown and apron', 'Linen cap'}
NOTES = {
    18: CAMP | {'Snood', 'Spruce boughs', 'Axe', 'Cut poles', 'Campfire'},
    19: {'The Hector', 'Snood', 'Shell heap', 'Clam shell', 'Drying posts', 'Fire sites', 'Path', 'Kirsty'},
    20: CAMP | {'The list', 'Quill and ink', 'Food stores', 'Sack', 'A difficult choice'},
}

# Every effect must return to its starting point in the gallery loop.
DURATIONS = {
    18: {'camp-smoke': 4000, 'camp-flame': 1000, 'camp-glow': 1000, 'camp-spark': 2000},
    19: {'camp-smoke': 4000, 'harbour-gleam': 2000, 'otter-swim': 8000, 'otter-ring': 2000},
    20: {'autumn-leaf': 8000, 'camp-smoke': 4000},
}
# Fractions of the reading view. Check each movement independently so
# a moving otter alone cannot satisfy a check on the water or smoke.
ENVIRONMENT = {
    18: {'fire': (.94, .46, .99, .57), 'smoke': (.95, .02, .99, .38)},
    19: {'otter': (.86, .62, .955, .68), 'water': (.69, .48, .83, .65),
         'smoke': (.33, .17, .43, .33)},
    20: {'smoke': (.875, .25, .955, .52), 'leaves': (.70, .01, .83, .20)},
}
STILL = {
    18: {'family and boughs': (.01, .01, .90, .98), 'axe and hands': (.74, .40, .91, .68)},
    19: {'Kirsty': (.01, .01, .32, .98), 'shell in hand': (.32, .62, .46, .80),
         'Hector': (.75, .03, .99, .37)},
    20: {'writer, younger man and list': (.01, .01, .60, .99), 'hand and sack': (.41, .38, .75, .94),
         'woman': (.59, .15, .72, .55), 'skirt': (.65, .70, .84, .99)},
}


def sample(art, n):
    # First two seconds for visibility. Continue through the full loop
    # to check for motion across hair, hands, clothing and held objects.
    loop = max(DURATIONS[n].values())
    times = [0, 320, 670, 1060, 1430, 1920, *range(2200, loop, 400), loop]
    # Let the browser finish pausing before seeking to the first frame.
    art.evaluate("""async el => {
        const animations = el.getAnimations({subtree:true});
        animations.forEach(a => a.pause());
        await Promise.all(animations.map(a => a.ready));
    }""")
    frames = []
    for ms in times:
        art.evaluate("""(el, t) => el.getAnimations({subtree:true}).forEach(a => {
            a.currentTime = t;
        })""", ms)
        frames.append(frame(art))
    seam = changes(frames[0], frames[-1])
    assert not seam, (n, 'loop did not close', seam)
    w, h = frames[0].size
    for moving, regions in [(True, ENVIRONMENT[n]), (False, STILL[n])]:
        for name, (left, top, right, bottom) in regions.items():
            box = int(left*w), int(top*h), int(right*w), int(bottom*h)
            first = frames[0].crop(box)
            others = frames[1:6] if moving else frames[1:]
            delta = max(changes(first, f.crop(box)) for f in others)
            print(w, n, name, delta, 'pixels changed', flush=True)
            assert (delta >= 5 if moving else delta == 0), (w, n, name, delta)


def check(browser, width, height):
    phone = width == 390
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce',
                            service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    find = page.locator
    run = page.evaluate
    art = find('#sheet svg.art')
    board = find('.folio-canvas')
    label = find('.folio-text > [aria-live]')

    def press(button):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("b => b.scrollIntoView({block:'center', behavior:'instant'})")
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def at(n):
        assert run('Number(current)') == n, (width, n, run('current'), errors)
        assert run("Number(placeLive('kirsty').at)") == n
        if n in NOTES:
            assert art.get_attribute('data-clachan') == str(n)
            assert art.get_attribute('role') == 'img' and art.get_attribute('aria-label')
            assert run('document.documentElement.scrollWidth <= innerWidth + 1')

    def choose(n):
        if run('STORY[current].next') == n:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            choices = run('STORY[current].c')
            i = next(j for j, c in enumerate(choices) if c[1] == n)
            press(find('#sheet button.choice').nth(i))
            assert run('RUNPATH.at(-1).label') == choices[i][0]
        at(n)

    def undo(n):
        press('#undo')
        at(n)

    def discovery(card):
        assert all(word in card.inner_text() for word in ['Otter', 'dòbhran', 'DAW-run'])
        assert card.locator('a').get_attribute('href') == 'https://www.cainntmomhathar.com/'
        assert run("PROG.chicks.filter(k => k === 'otter').length") == 1
        assert run("JSON.parse(localStorage['milling-table-game']).chicks.includes('otter')")

    def otter():
        target = art.locator('[data-animal="otter"]')
        assert target.get_attribute('role') == 'button' and target.get_attribute('tabindex') == '0'
        # Its ripples change the group bounds. The hit area stays put.
        if phone:
            box = target.locator('.otter-target').bounding_box()
            page.touchscreen.tap(box['x'] + box['width']/2, box['y'] + box['height']/2)
        else:
            press(target)
        assert target.get_attribute('aria-label') == 'Otter'
        discovery(find('#animalpop'))
        press('#animalpop button')
        find('#toast').wait_for(state='hidden')

    def details(n):
        run("scrollTo({top:0,behavior:'instant'})")
        art.scroll_into_view_if_needed()
        # One coat or shelter can have several disjoint outlines. Find a
        # tappable point on each shape rather than trusting the box centre.
        tips = art.evaluate("""el => [...el.querySelectorAll('[data-tip]')].map(node => {
            const b = node.getBoundingClientRect();
            const hit = (x,y) => document.elementFromPoint(x,y)?.closest('[data-tip]') === node;
            let point = null, score = -1;
            for (let i=-5; i<=5; i++) for (let j=-5; j<=5; j++) {
                const x = Math.round(b.x+b.width*(.5+i/11));
                const y = Math.round(b.y+b.height*(.5+j/11));
                if (!hit(x,y)) continue;
                const quality = hit(x-2,y)+hit(x+2,y)+hit(x,y-2)+hit(x,y+2)-Math.hypot(i,j)/10;
                if (quality > score) {score = quality; point = [x,y];}
            }
            return [node.dataset.tip, point];
        })""")
        notes = dict.fromkeys(text for text, point in tips)
        assert NOTES[n] <= {text.split('|')[0] for text in notes}, (width, n, notes)
        assert not art.locator('[data-tip-off]').count()
        for text, point in tips:
            assert point, (width, n, text)
            if phone:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(*point)
            tip = find('#looktip')
            assert tip.is_visible() and tip.locator('strong').inner_text() == text.split('|')[0], text
            assert tip.locator('span').inner_text() == text.split('|')[1], text
            if phone:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(4, 80)
            assert not tip.is_visible()
        print(width, n, len(tips), 'regions,', len(notes), 'notes', flush=True)
        if n == 19 and phone:
            otter()
        press('.folio-open')
        assert label.inner_text() == art.get_attribute('aria-label')
        assert not find('.folio-motion').is_visible()
        level = find('.folio-level')
        assert level.inner_text() == '100%'
        assert board.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        assert find('.folio-tip').count() == len(notes) + (n == 19)
        for text in notes:
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert find('.folio-hit').count() > 0
            assert label.inner_text() == text.replace('|', ' — ', 1)
        if n == 19:
            animal = 'Otter' if phone else 'An animal is hiding here'
            press(find('.folio-picks').get_by_text(animal, exact=True))
            discovery(label)
            # The keyboard and touch controls must both keep the otter in view.
            assert board.evaluate("""el => {
                const otter = el.querySelector('.otter-target').getBoundingClientRect();
                const bar = el.closest('dialog').querySelector('.folio-tools').getBoundingClientRect();
                const area = el.getBoundingClientRect();
                return otter.top >= Math.max(bar.bottom, area.top) && otter.bottom <= area.bottom
                    && otter.left >= area.left && otter.right <= area.right;
            }""")
            assert 'Otter' in find('.folio-tip').all_inner_texts()
        press('.folio-fit')
        assert level.inner_text() == '100%'
        press('.folio-zoom-in')
        assert level.inner_text() == '150%'
        press('.folio-zoom-out')
        assert level.inner_text() == '100%'
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")
        if n == 19:
            otter()

    def motion(element, expected):
        if element is art:
            run("scrollTo({top:0,behavior:'instant'})")
        element.scroll_into_view_if_needed()
        first = frame(element)
        for delay in (220, 310, 430) if expected else (540,):
            page.wait_for_timeout(delay)
            delta = changes(first, frame(element))
            if delta:
                break
        assert (delta > 0) == expected, (width, run('current'), element, expected, delta)

    def playback(n):
        motion(art, False)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        motion(art, True)
        if n == 19:
            otter()
        timings = art.evaluate("""el => el.getAnimations({subtree:true}).map(a =>
            [a.animationName, a.effect.getTiming().duration])""")
        assert set(map(tuple, timings)) == set(DURATIONS[n].items()), (n, timings)
        press('.folio-open')
        motion(board, True)
        press('.folio-motion')
        motion(board, False)
        press('.folio-motion')
        motion(board, True)
        press('.folio-close')
        for enabled in (False, True):
            if not find('#motionBtn').is_visible():
                press('#menuBtn')
            press('#motionBtn')
            assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == enabled
            motion(art, enabled)
            if not enabled:
                press('.folio-open')
                assert not find('.folio-motion').is_visible()
                motion(board, False)
                press('.folio-close')
        sample(art, n)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        motion(art, False)
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') is True

    def quiet_portrait(selector):
        assert find(selector).evaluate('img => img.src === castPlates.kirstyQuiet && img.naturalWidth > 0')

    def inspect(n):
        find('#toast').wait_for(state='hidden')
        details(n)
        playback(n)
        if n == 19:
            press('.popchip:has-text("No settlement at Piktuk")')
            assert run("PROG.docs.includes('d1')")
            press('.popwrap.open .popclose')
        if n in (19, 20):
            item = 'shell' if n == 19 else 'foodlist'
            press('.carry-search')
            assert run('key => PACK.has(key)', item)
        quiet_portrait('.cast-zoom .cast-print')
        press('.cast-zoom')
        quiet_portrait('.cast-view .cast-print')
        press('.cast-close')
        press('#myJourney')
        quiet_portrait('.jr-portrait')
        assert find('.jr-entry').count() == run('trail.length + 1')
        assert run('RUNPATH.at(-1).label') in find('.jr-sub').first.inner_text()
        press('.jr-close')
        state = '[current, trail, RUNPATH, [...PACK], PROG.chicks]'
        saved = run(state)
        page.goto(SITE + 'milling-table/?continue=kirsty', timeout=90000)
        assert run(state) == saved
        at(n)

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=90000)
    press('.class-start')
    for n in (4, 8, 9, 12, 13, 15, 16, 17):
        choose(n)
    for shore in (18, 19):
        choose(shore)
        inspect(shore)
        choose(20)
        if shore == 19:
            inspect(20)
        for destination in (21, 30, 40):
            choose(destination)
            undo(20)
        undo(shore)
        undo(17)
        assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
