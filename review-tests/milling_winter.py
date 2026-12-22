"""Play Kirsty’s first winter by touch and keyboard in Chromium.

Run python3 review-tests/milling_winter.py from the repository root.
milling_shore.py covers the other routes out of the storehouse.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


# Keys in MTX for all 19 notes, including the seven previously in Look closer only.
FAMILY = {'shelter', 'gown73', 'brogue', 'kertch', 'snood'}
NOTES = {21: FAMILY, 22: {'snood', 'snowshoes', 'moose'}, 23: FAMILY | {'snowshoes'}, 24: FAMILY}
ANIMALS = {
    21: ('chickadee', 'Chickadee', 'Jiji’kes'),
    22: ('hare', 'Snowshoe hare', 'Apli’kmuj', 'geàrr', 'GYAHR'),
}

# Points on the painting itself (1942 × 809). A misplaced outline can
# still open the right note when tested only at the outline's centre.
TRACKS = [
    ('Snowshoes', 1198, 693), ('Snowshoes', 1400, 581), ('Snood', 737, 379),
    ('Moose', 1664, 228), ('Kirsty', 842, 224), ('A deep trail', 508, 750),
    ('Spruce', 142, 200), ('Birch', 1142, 183), ('Birch', 1244, 174),
    ('hare', 272, 612),
]

# The snow, wildlife and light must loop together at eight seconds.
SNOW = {'winterFallFar': 8000, 'winterFallNear': 8000}
DURATIONS = {
    21: {**SNOW, 'chickadee-look': 8000, 'camp-smoke': 4000, 'camp-glow': 1000},
    22: {**SNOW, 'hare-ear': 8000},
    23: {**SNOW, 'camp-glow': 1000},
    24: {**SNOW, 'camp-glow': 1000},
}

# Fractions of the reading view. Check different areas independently
# so moving snow cannot hide a stationary animal or a moving face.
ENVIRONMENT = {
    21: {'snow': (.69, .02, .91, .35), 'smoke': (.61, .12, .66, .24),
         'chickadee': (.88, .38, .96, .50), 'fire': (.06, .18, .09, .29)},
    22: {'snow': (.50, .02, .76, .35), 'hare': (.157, .64, .19, .715)},
    23: {'snow': (.81, .02, .99, .39), 'fire': (.08, .21, .12, .31)},
    24: {'snow': (.70, .01, .86, .08), 'fire': (.01, .19, .03, .31)},
}
STILL = {
    21: {'Mother': (.095, .01, .26, .37), 'blanket and hand': (.01, .35, .06, .55), 'Donald': (.11, .48, .27, .98),
         'Kirsty': (.32, .20, .49, .74), 'mitten': (.45, .66, .54, .85)},
    22: {'Kirsty': (.38, .20, .46, .80), 'snood': (.34, .42, .41, .57),
         'wrap and apron': (.26, .48, .42, .86), 'hand in snow': (.47, .65, .56, .75)},
    23: {'blanket and hand': (.13, .12, .21, .32), 'Mother': (.27, .12, .37, .39),
         'Kirsty': (.11, .46, .31, .96), 'grandmother': (.47, .15, .55, .82),
         'girl': (.64, .21, .705, .76), 'toboggan': (.60, .85, .75, .94)},
    24: {'Kirsty and her ribbon': (.04, .17, .29, .94), 'Mother': (.33, .13, .43, .42),
         'hand on heart': (.33, .51, .40, .68), 'grandmother': (.57, .16, .67, .63),
         'girl': (.75, .28, .97, .96), 'hands and meat': (.35, .70, .65, .89)},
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

    def discovery(n, card):
        key, *words = ANIMALS[n]
        assert all(word in card.inner_text() for word in words), (n, card.inner_text())
        links = card.locator('a').evaluate_all('all => all.map(a => a.href)')
        assert 'https://mikmaqonline.org/' in links
        if key == 'hare':
            assert 'https://www.cainntmomhathar.com/' in links
        assert run('k => PROG.chicks.filter(item => item === k).length', key) == 1
        assert run("k => JSON.parse(localStorage['milling-table-game']).chicks.includes(k)", key)

    def animal(n):
        key, name, *_ = ANIMALS[n]
        target = art.locator(f'[data-animal="{key}"]')
        assert target.get_attribute('role') == 'button' and target.get_attribute('tabindex') == '0'
        if phone:
            target.scroll_into_view_if_needed()
            box = target.locator('.winter-target').bounding_box()
            page.touchscreen.tap(box['x'] + box['width']/2, box['y'] + box['height']/2)
        else:
            press(target)
        assert target.get_attribute('aria-label') == name
        discovery(n, find('#animalpop'))
        press('#animalpop button')
        find('#toast').wait_for(state='hidden')

    def details(n):
        run("scrollTo({top:0,behavior:'instant'})")
        art.scroll_into_view_if_needed()
        if n == 22:
            targets = art.evaluate("""(el, points) => {
                const matrix = el.querySelector('image').getScreenCTM();
                return points.map(([name,x,y]) => {
                    const p = new DOMPoint(x,y).matrixTransform(matrix);
                    const hit = document.elementFromPoint(p.x,p.y)?.closest('[data-tip],[data-animal]');
                    return hit?.dataset.animal || hit?.dataset.tip.split('|')[0];
                });
            }""", TRACKS)
            assert targets == [name for name, x, y in TRACKS], (width, targets)
        # One detail can have several disjoint outlines. Find a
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
        for key in NOTES[n]:
            original = run('key => MTX[key]', key)
            assert any(text.startswith(original) for text in notes), (width, n, original, notes)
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
        if n in ANIMALS and phone:
            animal(n)
        press('.folio-open')
        assert label.inner_text() == art.get_attribute('aria-label')
        assert not find('.folio-motion').is_visible()
        level = find('.folio-level')
        assert level.inner_text() == '100%'
        assert board.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        assert find('.folio-tip').count() == len(notes) + (n in ANIMALS)
        assert find('.folio-tip').evaluate_all('all => all.every(b => b.offsetHeight >= 44)')
        for text in notes:
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert find('.folio-hit').count() > 0
            assert label.inner_text() == text.replace('|', ' — ', 1)
        if n in ANIMALS:
            name = ANIMALS[n][1]
            button = name if phone else art.locator('[data-animal]').get_attribute('aria-label')
            press(find('.folio-picks').get_by_text(button, exact=True))
            discovery(n, label)
            # On a small screen the card must leave the animal in view.
            assert board.evaluate("""el => {
                const target = el.querySelector('.winter-target').getBoundingClientRect();
                const bar = el.closest('dialog').querySelector('.folio-tools').getBoundingClientRect();
                const area = el.getBoundingClientRect();
                return target.top >= Math.max(bar.bottom, area.top) && target.bottom <= area.bottom
                    && target.left >= area.left && target.right <= area.right;
            }"""), (width, n)
            assert name in find('.folio-tip').all_inner_texts()
        press('.folio-fit')
        assert level.inner_text() == '100%'
        press('.folio-zoom-in')
        assert level.inner_text() == '150%'
        if not phone:
            board.press('+')
            assert level.inner_text() == '200%'
            board.press('-')
        press('.folio-zoom-out')
        assert level.inner_text() == '100%'
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")
        if n in ANIMALS:
            animal(n)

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
        if n in ANIMALS:
            animal(n)
        timings = art.evaluate("""el => el.getAnimations({subtree:true}).map(a =>
            [a.animationName, a.effect.getTiming().duration])""")
        assert set(map(tuple, timings)) == set(DURATIONS[n].items()), (n, timings)
        press('.folio-open')
        motion(board, True)
        assert find('.folio-motion').get_attribute('aria-label') == 'Pause animation'
        press('.folio-motion')
        motion(board, False)
        assert find('.folio-motion').get_attribute('aria-label') == 'Play animation'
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

    def greetings():
        for word, say in [('kwe’', 'GWEH'), ('Fàilte', 'FAHL-chuh')]:
            term = find('.story button.term').filter(has_text=word).first
            assert say in term.get_attribute('aria-label')
            press(term)
            assert say in find('#wordpop').inner_text()
            page.keyboard.press('Escape')
            assert not find('#wordpop').is_visible()
        assert run("['kwe', 'failte'].every(key => PROG.words.includes(key))")
        history = '.popchip:has-text("History Note")'
        press(history)
        assert 'not always been reciprocated' in find('.popwrap.open').inner_text()
        # The translucent heading used to intercept the centre of Close.
        close = find('.popwrap.open .popclose')
        if phone:
            close.tap()
        else:
            close.click()
        assert not find('.popwrap.open').count()

        size = run('sizeIx')
        if not find('#bigger').is_visible():
            press('#menuBtn')
        press('#bigger')
        assert run('sizeIx') > size
        assert run('document.documentElement.scrollWidth <= innerWidth + 1')
        press('#smaller')
        assert run('sizeIx') == size
        if find('#menuBtn').get_attribute('aria-expanded') == 'true':
            press('#menuBtn')

    def portrait(n, selector):
        key = 'kirsty' if n == 24 else 'kirstyQuiet'
        assert find(selector).evaluate('(img,k) => img.src === castPlates[k] && img.naturalWidth > 0', key)

    def inspect(n):
        find('#toast').wait_for(state='hidden')
        details(n)
        playback(n)
        if n == 24:
            greetings()
        portrait(n, '.cast-zoom .cast-print')
        press('.cast-zoom')
        portrait(n, '.cast-view .cast-print')
        press('.cast-close')
        press('#myJourney')
        portrait(n, '.jr-portrait')
        assert find('.jr-entry').count() == run('trail.length + 1')
        assert run('RUNPATH.at(-1).label') in find('.jr-sub').first.inner_text()
        press('.jr-close')
        state = '[current, trail, RUNPATH, [...PACK], PROG.chicks, PROG.words]'
        saved = run(state)
        page.goto(SITE + 'milling-table/?continue=kirsty', timeout=90000)
        assert run(state) == saved
        at(n)

    def collect(n, item):
        choose(n)
        press('.carry-search')
        assert run('item => PACK.has(item)', item)

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=90000)
    press('.class-start')
    for n in (4, 8, 9, 12, 13, 15, 16, 17):
        choose(n)
    collect(19, 'shell')
    collect(20, 'foodlist')
    choose(21)
    inspect(21)
    for branch in (22, 23):
        choose(branch)
        inspect(branch)
        choose(24)
        if branch == 22:
            inspect(24)
        for item in ('shell', 'foodlist'):
            press(f'.carry-story button[data-item="{item}"]')
            assert find('.carry-story .carry-description').inner_text().startswith(run('k => carryItem(k).name', item))
        for choice in (25, 26, 27):
            if choice == 25 and branch == 22:
                collect(25, 'snowshoes')
            else:
                choose(choice)
            if choice == 25:
                assert find('.carry-search').is_disabled() and run("PACK.has('snowshoes')")
            choose(28)
            undo(choice)
            undo(24)
        undo(branch)
        undo(21)
        assert not errors, errors
    undo(20)
    print(width, 'both branches, all six routes to 28 and back passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
