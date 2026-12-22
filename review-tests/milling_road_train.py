"""Play the coastal road and the hospital transfer on a phone and a Chromebook.

Run python3 review-tests/milling_road_train.py at the repository root.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local

ROUTES = {
    'angus': [202, 205, 206, 207, 209, 210, 211, 213, 215, 216, 217, 218, 220, 221],
    'mary': [503, 504, 505, 506, 508, 509, 510, 511, 512, 514, 515, 517, 518, 519, 520],
}
NOTES = {
    221: {'Wool coat', 'Brogues', 'Bonnet', 'Linen cap', 'Angus', 'A neighbour',
          'Walking stick', 'The road', 'The coast'},
    520: {'Stationary hospital', 'Train', 'Officer', 'Veil', 'Uniform',
          'Puttees and boots', 'Service cap', 'Mary', 'The patient', 'The stretcher', 'The wet platform'},
}

# Compare the sky and ground separately. A flying bird must not mask a
# missing ripple or a moving hand. Coordinates are fractions of the painting.
ANIMATIONS = {
    221: {'road-gull', 'gull-beat', 'harbour-gleam', 'bubble-rings', 'spruce-drop'},
    520: {'siding-bird', 'gull-beat', 'engine-steam', 'bubble-rings'},
}
ENVIRONMENT = {
    221: {'gull': (.80, 0, .96, .20), 'drips': (0, .10, .13, .39),
          'meltwater': (.71, .75, .91, .98)},
    520: {'steam': (.596, .11, .64, .193), 'bird': (.53, 0, .59, .11),
          'rainwater': (.45, .66, .57, .83)},
}
STILL = {
    221: {'Angus': (.13, 0, .33, 1), 'coat, hand and sack': (0, .44, .29, 1),
          'neighbour and stick': (.33, .12, .56, 1), 'man stepping': (.56, .22, .69, .94),
          'two walkers ahead': (.72, .31, .91, .70), 'head by the water': (.87, .25, .899, .34)},
    520: {'Mary': (0, 0, .31, .63), 'apron': (0, .63, .23, 1),
          'rear bearer': (.314, .12, .44, .95),
          'rear boot': (.29, .76, .35, .93), 'stretcher and patient': (.38, .38, .78, .645),
          'nursing sister and notes': (.60, .205, .72, .86), 'front bearer': (.71, .12, .90, 1),
          'front boot': (.68, .70, .77, 1)},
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
    w, h = frames[0].size
    for moving, regions in [(True, ENVIRONMENT[n]), (False, STILL[n])]:
        for name, (left, top, right, bottom) in regions.items():
            box = int(left*w), int(top*h), int(right*w), int(bottom*h)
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

    def choose(n):
        if run('STORY[current].next') == n:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            choices = run('STORY[current].c')
            press(find('#sheet button.choice').nth([c[1] for c in choices].index(n)))
        assert run('Number(current)') == n, (width, n, errors)

    def details(n):
        run("scrollTo({top:0,behavior:'instant'})")
        art.scroll_into_view_if_needed()
        # One cap or coat can have several disjoint outlines. Find a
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
        assert not find('.folio-motion').is_visible()
        level = find('.folio-level')
        assert level.inner_text() == '100%'
        assert find('.folio-tip').count() == len(notes)
        for text in notes:
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert label.inner_text() == text.replace('|', ' — ', 1)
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

    page.goto(SITE + 'milling-table/#character=' + hero, timeout=90000)
    press('.class-start')
    for n in ROUTES[hero]:
        choose(n)
    n = ROUTES[hero][-1]
    find('#toast').wait_for(state='hidden')
    assert art.get_attribute('data-clachan') == str(n)
    assert art.get_attribute('aria-label')
    assert run('document.documentElement.scrollWidth <= innerWidth + 1')
    details(n)
    playback(n)
    saved = run('[current, trail, RUNPATH, [...PACK]]')
    page.goto(SITE + 'milling-table/?continue=' + hero, timeout=90000)
    assert run('[current, trail, RUNPATH, [...PACK]]') == saved
    assert art.get_attribute('data-clachan') == str(n)
    choose(223 if n == 221 else 521)
    press('#undo')
    assert run('Number(current)') == n
    if n == 221:
        press('#undo')
        choose(222)
        choose(223)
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
