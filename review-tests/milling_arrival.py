"""Play Kirsty's two ration choices and the hidden piper ending offline.

Run python3 review-tests/milling_arrival.py in the repository root.
milling_sea.py covers the routes to Hugh's sack, kirsty_shipyard.py the
optional Shipyard visits on the way to the piper ending.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


# Include notes that previously appeared only in Look closer.
NOTES = {
    16: {'Bunks', 'Coat and breeches', 'Brogues', 'Bonnet', 'Gown and apron',
         'Linen cap', 'Snood', 'Hugh McLeod', 'Hugh’s sack', 'Oatcake crumbs', 'Lantern'},
    17: {'The Hector', 'Birchbark canoe', 'Paddle', 'Piktuk', 'Houses', 'Reflections', 'At the water’s edge'},
    56: {'On deck', 'Coat and breeches', 'Brogues', 'Bonnet', 'Snood',
         'Bagpipes', 'The piper', 'Piktuk'},
}
# Fractions of the reading view. Measure each movement separately so the
# passing eagle alone cannot satisfy the checks on the water and shore.
ANIMATIONS = {
    16: {'hold-light', 'hold-flame'},
    17: {'harbour-gull', 'gull-beat', 'harbour-gleam', 'kinloch-bank', 'kinloch-stroke'},
    56: {'harbour-gull', 'gull-beat', 'harbour-gleam'},
}
ENVIRONMENT = {
    16: {'lantern': (.45, .12, .53, .30), 'beam': (.40, .01, .57, .06)},
    17: {'eagle': (.37, .01, .53, .24), 'gull': (.17, .16, .31, .30),
         'water': (.58, .55, .99, .93)},
    56: {'water': (.01, .56, .25, .74), 'gull': (.17, .16, .31, .30)},
}
STILL = {
    16: {'Hugh': (.01, .01, .31, .98), 'Mother': (.31, .07, .44, .98),
         'hands, sack and crumbs': (.1, .53, .52, .98),
         'Kirsty and Donald': (.55, .07, .99, .99)},
    17: {'people and canoe': (.01, .31, .40, .88), 'canoe and paddle': (.40, .61, .54, .79),
         'passengers': (.63, .39, .88, .46)},
    56: {'Kirsty, piper and pipes': (.38, .01, .97, .99), 'hand and shoes': (.13, .78, .44, .92)},
}


def sample(art, n):
    # First two seconds for visibility. Continue through the full loop
    # to check for motion across hair, hands, clothing and held objects.
    times = [0, 320, 670, 1060, 1430, 1920, *range(2200, 4000 if n == 16 else 8000, 400)]
    frames = []
    for ms in times:
        art.evaluate("""(el, t) => el.getAnimations({subtree:true}).forEach(a => {
            a.pause(); a.currentTime = t;
        })""", ms)
        frames.append(frame(art))
    w, h = frames[0].size
    for moving, regions in [(True, ENVIRONMENT[n]), (False, STILL[n])]:
        for name, (left, top, right, bottom) in regions.items():
            box = int(left*w), int(top*h), int(right*w), int(bottom*h)
            first = frames[0].crop(box)
            others = frames[1:6] if moving else frames[1:]
            delta = max(changes(first, f.crop(box)) for f in others)
            print(w, n, name, delta, 'pixels changed', flush=True)
            assert (delta >= 5 if moving else delta == 0), (w, n, name, delta)


def check_eagle_view(board):
    # The longer bilingual card must not push the bird behind the sticky
    # toolbar when the keyboard moves focus to the discovery button.
    assert board.evaluate("""el => {
        const bird = el.querySelector('[data-animal="eagle"] .flybody').getBoundingClientRect();
        const bar = el.closest('dialog').querySelector('.folio-tools').getBoundingClientRect();
        const area = el.getBoundingClientRect();
        return bird.top >= Math.max(bar.bottom, area.top) && bird.bottom <= area.bottom
            && bird.left >= area.left && bird.right <= area.right;
    }""")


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
        if n == 56:
            assert run("placeAll().h.kirsty.done && !placeLive('kirsty')")
            assert run("PROG.doors.includes('16') && JSON.parse(localStorage[KEY_FOUND]).includes(STORY[56].end)")
            assert not find('#undo').is_visible()
            assert 'The Piper’s Passage' in find('.end-name').inner_text()
        else:
            assert run("Number(placeLive('kirsty').at)") == n
        if n in NOTES:
            assert art.get_attribute('data-clachan') == str(n)
            assert art.get_attribute('role') == 'img' and art.get_attribute('aria-label')
            assert run('document.documentElement.scrollWidth <= innerWidth + 1')

    def choose(n, ration=None):
        if n == 56:
            press('button.door')
        elif run('STORY[current].next') == n:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            # Both ration choices lead to 17. Check what the student actually chose.
            choices = run('STORY[current].c')
            i = ration if n == 17 else next(j for j, c in enumerate(choices) if c[1] == n)
            press(find('#sheet button.choice').nth(i))
            assert run('RUNPATH.at(-1).label') == choices[i][0]
        at(n)

    def undo(*steps):
        for n in steps:
            press('#undo')
            at(n)

    def discovery(card):
        assert all(word in card.inner_text() for word in ['iolaire', 'YUL-er-uh', 'Kitpu'])
        assert run("PROG.chicks.filter(k => k === 'eagle').length") == 1
        assert run("JSON.parse(localStorage['milling-table-game']).chicks.includes('eagle')")

    def eagle():
        target = art.locator('[data-animal="eagle"]')
        assert target.get_attribute('role') == 'button' and target.get_attribute('tabindex') == '0'
        press(target)
        assert target.get_attribute('aria-label') == 'Eagle'
        discovery(find('#animalpop'))
        press('#animalpop button')
        find('#toast').wait_for(state='hidden')

    def details(n):
        run("scrollTo({top:0,behavior:'instant'})")
        art.scroll_into_view_if_needed()
        # One coat or instrument can have several disjoint outlines. Find a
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
        if n == 17 and phone:
            eagle()
        press('.folio-open')
        assert label.inner_text() == art.get_attribute('aria-label')
        assert not find('.folio-motion').is_visible()
        level = find('.folio-level')
        assert level.inner_text() == '100%'
        assert find('.folio-tip').count() == len(notes) + (n == 17)
        for text in notes:
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert label.inner_text() == text.replace('|', ' — ', 1)
        if n == 17:
            animal = 'Eagle' if phone else 'An animal is hiding here'
            press(find('.folio-picks').get_by_text(animal, exact=True))
            discovery(label)
            check_eagle_view(board)
            assert 'Eagle' in find('.folio-tip').all_inner_texts()
        press('.folio-fit')
        assert level.inner_text() == '100%'
        press('.folio-zoom-in')
        assert level.inner_text() == '150%'
        press('.folio-zoom-out')
        assert level.inner_text() == '100%'
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")
        if n == 17:
            eagle()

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
        names = set(art.evaluate('e => e.getAnimations({subtree:true}).map(a => a.animationName)'))
        assert names == ANIMATIONS[n], (n, names)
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
        sample(art, n)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        motion(art, False)
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') is True

    def inspect(n):
        find('#toast').wait_for(state='hidden')
        details(n)
        playback(n)
        sitting = 'kirstyQuiet' if n == 16 else 'kirsty'
        assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == sitting
        press('.cast-zoom')
        assert find('.cast-view').is_visible()
        press('.cast-close')
        press('#myJourney')
        assert find('.jr-entry').count() == run('trail.length + 1')
        assert run('RUNPATH.at(-1).label') in find('.jr-sub').first.inner_text()
        press('.jr-close')
        if n != 56:
            saved = run('[current, trail, RUNPATH]')
            page.goto(SITE + 'milling-table/?continue=kirsty', timeout=90000)
            assert run('[current, trail, RUNPATH]') == saved
            at(n)
            if n == 17:
                assert run("PROG.chicks.includes('eagle')")

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=90000)
    press('.class-start')
    choose(4)
    choose(8)
    # Discoveries persist after Undo. Test both locked routes before sharing.
    for bunk, care in [(10, 14), (11, 13), (9, 13)]:
        for target in (bunk, 12, care, 15, 16):
            choose(target)
        assert find('.door.locked').is_visible() == (bunk != 9)
        assert find('button.door').is_visible() == (bunk == 9)
        if bunk == 10:
            inspect(16)
            for ration in (0, 1):
                choose(17, ration)
                if ration == 0:
                    inspect(17)
                for ashore in (18, 19):
                    choose(ashore)
                    choose(20)
                    undo(ashore, 17)
                undo(16)
        if bunk != 9:
            undo(15, care, 12, bunk, 8)
        else:
            choose(56)
            inspect(56)
        assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
