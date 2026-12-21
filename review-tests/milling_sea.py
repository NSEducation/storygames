"""Play all six routes from the family bunk to Hugh's crumbs in Chromium.

Run python3 review-tests/milling_sea.py in the repository root. See also
milling_choices.py for the first three branches and their illustrations.
"""
import shutil

from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


# Include the old Brogues note, previously available only in Look closer.
ORIGINAL = {
    12: {'On deck', 'The Hector', 'Snood'},
    13: {'Bunks', 'Gown and apron', 'Brogues', 'Linen cap'},
    14: {'Bunks', 'Snood'},
    15: {'The Hector'},
}

# Sample the art itself, excluding the reader controls. Fractions of the frame
# let us check the very same details at both sizes.
LOOP = {12: 8000, 13: 4000, 15: 6000}
ANIMATIONS = {
    12: {'seabird', 'gull-beat', 'whale-breath', 'whale-mist', 'sea-crest'},
    13: {'hold-flame', 'hold-light'},
    14: set(),
    15: {'gale-rain', 'gale-spray', 'sea-crest'},
}
MOVING = {
    12: {'seabird': (.34, .15, .48, .31), 'breath': (.06, .20, .22, .54), 'waves': (.02, .61, .46, .78)},
    13: {'lamp': (.326, .125, .376, .24)},
    15: {'rain': (.06, .05, .22, .28), 'spray': (.72, .54, .85, .73)},
}
FIXED = {
    12: {'Kirsty at the rail': (.53, .01, .98, .99)},
    13: {'Kirsty and child': (.46, .01, .99, .99), 'Mother': (.01, .01, .23, .91),
         'other woman and cup': (.2, .3, .44, .95)},
    15: {},
}


def sample(art, n, width):
    # Check what a student sees in the first two seconds, then sample
    # the rest of the loop to catch slower motion such as a blink.
    times = [0, 350, 710, 1210, 1580, 1980, *range(2300, LOOP[n], 500)]
    frames = []
    for ms in times:
        art.evaluate("""(el, t) => el.getAnimations({subtree: true}).forEach(a => {
            a.pause(); a.currentTime = t;
        })""", ms)
        frames.append(frame(art))
    w, h = frames[0].size
    for moving, regions in [(True, MOVING[n]), (False, FIXED[n])]:
        for name, (x, y, r, b) in regions.items():
            box = int(x*w), int(y*h), int(r*w), int(b*h)
            first = frames[0].crop(box)
            others = frames[1:6] if moving else frames[1:]
            maximum = max(changes(first, im.crop(box)) for im in others)
            print(width, n, name, maximum, 'pixels changed', flush=True)
            assert (maximum >= 5 if moving else maximum == 0), (width, n, name, maximum)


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
        if n in ORIGINAL:
            assert art.get_attribute('data-clachan') == str(n), (width, n)

    def choose(n):
        if run('STORY[current].next') == n:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            i = run('n => STORY[current].c.findIndex(c => c[1] === n)', n)
            assert i >= 0, (run('current'), n)
            press(find('#sheet button.choice').nth(i))
        at(n)

    def motion(element, expected):
        if element is art:
            run("scrollTo({top:0,behavior:'instant'})")
        element.scroll_into_view_if_needed()
        a = frame(element)
        # Two readings of the same brightness can straddle a candle flicker.
        for wait in (220, 310, 430) if expected else (540,):
            page.wait_for_timeout(wait)
            delta = changes(a, frame(element))
            if delta:
                break
        assert (delta > 0) == expected, (width, n, element, expected, delta)

    def whale_found():
        assert run("PROG.chicks.filter(k => k === 'whale').length") == 1
        assert run("JSON.parse(localStorage.getItem('milling-table-game')).chicks.includes('whale')")

    def whale():
        target = art.locator('[data-animal="whale"]')
        assert target.get_attribute('role') == 'button'
        assert target.get_attribute('tabindex') == '0'
        press(target)
        assert target.get_attribute('aria-label') == 'Whale'
        card = find('#animalpop')
        assert 'muc-mhara' in card.inner_text() and 'MOOK-var-uh' in card.inner_text()
        whale_found()
        press('#animalpop button')
        assert not card.is_visible()
        find('#toast').wait_for(state='hidden')

    def details():
        run("scrollTo({top:0,behavior:'instant'})")
        art.scroll_into_view_if_needed()
        # Irregular outlines need a point within the actual clickable area.
        notes = art.evaluate("""el => [...el.querySelectorAll('[data-tip]')].map(node => {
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
        labels = list(dict.fromkeys(text for text, point in notes))
        assert ORIGINAL[n] <= {text.split('|')[0] for text in labels}, labels
        assert not art.locator('[data-tip-off]').count()
        for text, point in notes:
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
        print(width, n, len(notes), 'regions,', len(labels), 'notes', flush=True)
        if n == 12 and phone:
            whale()
        press('.folio-open')
        assert label.inner_text() == art.get_attribute('aria-label')
        assert not find('.folio-motion').is_visible()
        buttons = find('.folio-tip')
        assert buttons.count() == len(labels) + (n == 12), buttons.all_inner_texts()
        for text in labels:
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert label.inner_text() == text.replace('|', ' — ', 1)
        if n == 12:
            animal = 'Whale' if phone else 'An animal is hiding here'
            press(find('.folio-picks').get_by_text(animal, exact=True))
            assert 'muc-mhara' in label.inner_text()
            assert 'Whale' in buttons.all_inner_texts()
            whale_found()
        press('.folio-fit')
        assert find('.folio-level').inner_text() == '100%'
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '150%'
        press('.folio-zoom-out')
        assert find('.folio-level').inner_text() == '100%'
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")
        if n == 12:
            whale()

    def playback():
        motion(art, False)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        motion(art, n in LOOP)
        names = set(art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)'))
        assert names == ANIMATIONS[n], (n, names)
        press('.folio-open')
        if n == 12:
            # The default phone enlargement should include the blow and face.
            assert board.evaluate('''el => {
                const b = el.getBoundingClientRect();
                const s = el.querySelector('svg.art').getBoundingClientRect();
                return s.x + s.width*.144 > b.left && s.x + s.width*.74 < b.right;
            }''')
        if n in LOOP:
            motion(board, True)
            press('.folio-motion')
            motion(board, False)
            press('.folio-motion')
            motion(board, True)
        else:
            assert not find('.folio-motion').is_visible()
            motion(board, False)
        press('.folio-close')
        for enabled in (False, True):
            if not find('#motionBtn').is_visible():
                press('#menuBtn')
            press('#motionBtn')
            assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == enabled
            motion(art, enabled and n in LOOP)
        if n in LOOP:
            sample(art, n, width)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        motion(art, False)
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') is True

    def resume():
        press('.cast-zoom')
        assert find('.cast-view').is_visible()
        press('.cast-close')
        press('#myJourney')
        assert find('dialog.journey .jr-entry').count() == run('trail.length + 1')
        press('.jr-close')
        saved = run('[current, trail]')
        page.goto(SITE + 'milling-table/?continue=kirsty', timeout=90000)
        assert run('[current, trail]') == saved
        at(n)
        whale_found()

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=90000)
    press('.class-start')
    choose(4)
    choose(8)
    checked = set()
    for bunk in (9, 10, 11):
        choose(bunk)
        choose(12)
        for response in (13, 14):
            for n in (12, response, 15):
                if n != 12:
                    choose(n)
                if n not in checked:
                    find('#toast').wait_for(state='hidden')
                    assert art.get_attribute('role') == 'img' and art.get_attribute('aria-label')
                    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'kirstyQuiet'
                    details()
                    playback()
                    resume()
                    checked.add(n)
            choose(16)
            for previous in (15, response, 12):
                press('#undo')
                at(previous)
        for previous in (bunk, 8):
            press('#undo')
            at(previous)
        assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
