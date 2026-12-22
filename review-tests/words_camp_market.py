"""Play Chickadee’s winter camp and Lizzie’s market on a phone and a Chromebook.

Run python3 review-tests/words_camp_market.py at the repository root.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local

ROUTES = {
    'chickadee': [702, 705, 706, 707, 709, 710, 711, 712, 713, 714, 718, 720],
    'lizzie': [6, 7],
}
NOTES = {
    720: {'Wikuom', 'Toboggan', 'Moccasins', 'Long hair, and no hats', 'Fur and hide',
          'Chickadee', 'Nukumi', 'Thin ice'},
    7: {'Basket makers', 'Ash-splint baskets', 'Work boots', 'Wool cloth', 'Felt hat',
        'Coats', 'No feathered headdress', 'Button boots', 'Blouse and skirt', 'Wide hat',
        'Mrs. Ward', 'Mama', 'Lizzie'},
}
ANIMATIONS = {
    720: {'lake-crossing', 'visit-beat', 'lake-light', 'lake-smoke'},
    7: {'market-crossing', 'visit-beat', 'market-shade', 'market-leaves'},
}

# Source image coordinates. Check each movement in isolation so a flying
# bird cannot hide a missing reflection or a moving hand.
ENVIRONMENT = {
    720: {'smoke': (235, 0, 417, 150), 'birds': (500, 18, 970, 145),
          'reflections': (645, 322, 779, 400)},
    7: {'leaves': (0, 0, 145, 128), 'birds': (168, 0, 260, 102),
        'shade on cobbles': (0, 565, 282, 685)},
}
STILL = {
    720: {'Chickadee and bundle': (785, 158, 1390, 809), 'hair': (983, 0, 1350, 190),
          'Nukumi and bundle': (1390, 0, 1942, 809), 'toboggan': (0, 515, 700, 809)},
    7: {'shoppers and people down the street': (0, 133, 405, 550),
        'Mrs. Ward and baskets': (333, 0, 930, 809), 'Mama and basket': (930, 0, 1540, 809),
        'Lizzie': (1450, 45, 1780, 745), 'customer': (1610, 0, 1944, 809)},
}


def sample(art, n):
    # First two seconds for visibility. Continue through the full loop
    # to check for motion across hair, hands, clothing and held objects.
    times = [0, 320, 670, 1060, 1430, 1920, *range(2200, 8000, 400)]
    frames = []
    for ms in times:
        art.evaluate("""(el, t) => el.getAnimations({subtree:true}).forEach(a => {
            a.pause(); a.currentTime = t;
        })""", ms)
        frames.append(frame(art))
    # Let the game handle the next change to reduced motion on its own.
    art.evaluate("el => el.getAnimations({subtree:true}).forEach(a => a.play())")
    w, h = frames[0].size
    source_width = 1942 if n == 720 else 1944
    for moving, regions in [(True, ENVIRONMENT[n]), (False, STILL[n])]:
        for name, (left, top, right, bottom) in regions.items():
            box = (round(left*w/source_width), round(top*h/809),
                   round(right*w/source_width), round(bottom*h/809))
            first = frames[0].crop(box)
            others = frames[1:6] if moving else frames[1:]
            delta = max(changes(first, f.crop(box)) for f in others)
            print(w, n, name, delta, 'pixels changed', flush=True)
            assert (delta >= 5 if moving else delta == 0), (w, n, name, delta)


def check(browser, width, height, hero):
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

    def choose(n, destination=None):
        if run('STORY[current].next') == n:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            choices = run('STORY[current].c')
            press(find('#sheet button.choice').nth([c[1] for c in choices].index(n)))
        assert run('Number(current)') == (destination or n), (width, n, run('current'), errors)

    def undo(n):
        press('#undo')
        assert run('Number(current)') == n, (width, n, run('current'))

    def details(n):
        run("scrollTo({top:0,behavior:'instant'})")
        art.scroll_into_view_if_needed()
        # One note can have several disjoint outlines. Find a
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
        press('.folio-open')
        assert label.inner_text() == art.get_attribute('aria-label')
        level = find('.folio-level')
        assert level.inner_text() == ('150%' if phone else '100%')
        if phone:
            # The enlarged opening keeps both generations at the lake
            # or both makers and Lizzie in view.
            centre = board.evaluate('b => (b.scrollLeft + b.clientWidth/2) / b.scrollWidth')
            assert abs(centre - (.64 if n == 720 else .56)) < .01, (n, centre)
        assert find('.folio-tip').count() == len(notes)
        for text in notes:
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert label.inner_text() == text.replace('|', ' — ', 1)
            assert level.inner_text() == ('250%' if phone else '150%')
            assert board.locator('.folio-hit').count() == sum(name == text for name, _ in tips)
            # The first outline for the selected note should be within
            # the enlarged view, clear of the sticky controls.
            assert board.evaluate("""b => {
                const r = b.querySelector('.folio-hit').getBoundingClientRect();
                const x = r.left + r.width/2, y = r.top + r.height/2;
                return b.contains(document.elementFromPoint(x,y));
            }"""), (width, n, text)
        press('.folio-fit')
        assert level.inner_text() == '100%'
        press('.folio-zoom-in')
        assert level.inner_text() == '150%'
        press('.folio-zoom-out')
        assert level.inner_text() == '100%'
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")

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
        assert find('#motionBtn').is_disabled()
        motion(art, False)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        motion(art, True)
        names = set(art.evaluate('e => e.getAnimations({subtree:true}).map(a => a.animationName)'))
        assert names == ANIMATIONS[n], (n, names)
        press('.folio-open')
        motion(board, False)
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

    page.goto(SITE + 'words-we-carry/#character=' + hero, timeout=90000)
    press('.class-start')
    for n in ROUTES[hero]:
        choose(n)
    n = ROUTES[hero][-1]
    find('#toast').wait_for(state='hidden')
    assert art.get_attribute('data-visit') == str(n)
    assert art.get_attribute('aria-label')
    assert run('document.documentElement.scrollWidth <= innerWidth + 1')
    details(n)
    playback(n)
    saved = run('[current, trail, RUNPATH, [...PACK]]')
    page.goto(SITE + 'words-we-carry/?continue=' + hero, timeout=90000)
    assert run('[current, trail, RUNPATH, [...PACK]]') == saved
    assert art.get_attribute('data-visit') == str(n)
    if hero == 'lizzie':
        choose(46)
        choose(8)
        undo(46)
        undo(7)
        choose(47)
        choose(8)
    else:
        choose(719)
        undo(720)
        choose(811)
        # Replay with the dried berries. The same button at 718 now
        # leads to the close call in 744, bypassing the painting in 720.
        press('#sheet button.primary:has-text("Try a different path")')
        for target in ROUTES[hero][:-1]:
            choose(target)
            if target == 710:
                press('#sheet .carry-search')
                assert run("PACK.has('berries')")
        choose(720, destination=744)
        assert not run("PACK.has('berries')")
        assert not find('#sheet svg.art[data-visit="720"]').count()
    assert not errors, errors
    page.close()
    print('Passed', hero, width, flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for width, height in [(390, 844), (1366, 768)]:
            for hero in ROUTES:
                check(b, width, height, hero)
        b.close()
