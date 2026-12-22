"""Check The Milling Table cover and Angus's first frolic in offline Chromium.

Run python3 review-tests/milling_cover.py from the repository root. Play from a
fresh visit through a saved Kirsty page, then take both of Angus's choices.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_choices import changes, frame
from milling_motion import SITE, local


# Find a point inside each painted outline, preferring enough room for a tap.
# An outline can be concave, partly behind another, or narrower than a finger.
POINTS = """svg => [...svg.querySelectorAll('[data-tip]')].map(node => {
    const r = node.getBoundingClientRect();
    const hit = (x,y) => document.elementFromPoint(x,y)?.closest('[data-tip]') === node;
    let best = null, margin = -1;
    for (let i=0; i<9; i++) for (let j=0; j<9; j++) {
        const x = Math.round(r.x + (i+.5)*r.width/9);
        const y = Math.round(r.y + (j+.5)*r.height/9);
        if (!hit(x,y)) continue;
        let d = 0;
        while (d<6 && hit(x-d,y) && hit(x+d,y) && hit(x,y-d) && hit(x,y+d)) d+=2;
        if (d>margin) { margin=d; best=[x,y]; }
        if (margin===6) return [node.dataset.tip,best];
    }
    return [node.dataset.tip,best];
})"""


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, service_workers='block',
                            reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
    find = page.locator
    art = find('#sheet svg.art[data-clachan="215"]')
    cover = '.hp-pic [role="button"][aria-haspopup="dialog"]'
    start = '.hp-play:not(.place-go)'

    def press(button):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def choose(*pages):
        for n in pages:
            if page.evaluate('STORY[current].next') == n:
                press('#sheet button.primary:has-text("Keep reading")')
            else:
                i = page.evaluate('n => STORY[current].c.findIndex(c => c[1] === n)', n)
                assert i >= 0
                press(find('#sheet button.choice').nth(i))
            assert page.evaluate('Number(current)') == n

    def open_view(title):
        if title and phone:
            # Tap a free patch of wall. Tapping a labelled object pins its note.
            r = art.bounding_box()
            page.touchscreen.tap(r['x']+.31*r['width'], r['y']+.06*r['height'])
        else:
            press(cover if title else '.folio-open')
        assert find('dialog.folio').is_visible()
        assert find('.folio-text p').inner_text() == art.get_attribute('aria-label')
        # A reference back to the underlying page may appear to work but
        # can break when the original illustration scrolls out of view.
        missing = find('.folio-canvas svg.art').evaluate(r"""svg => {
            const ids = new Set([...svg.querySelectorAll('[id]')].map(e => e.id));
            const refs = new Set();
            for (const el of [svg, ...svg.querySelectorAll('*')]) {
                for (const attr of el.attributes) {
                    const v = attr.value;
                    if (attr.localName === 'href' && v.startsWith('#')) refs.add(v.slice(1));
                    for (const m of v.matchAll(/url\(\s*['"]?#([^)'"]+)['"]?\s*\)/g)) refs.add(m[1]);
                }
            }
            return [...refs].filter(id => !ids.has(id));
        }""")
        assert not missing, (width, 'unresolved magnifier references', missing)

    def close_view(title):
        press('.folio-close')
        page.wait_for_function('s => document.activeElement.matches(s)',
                               arg=cover if title else '.folio-open')

    def still(element):
        first = frame(element)
        page.wait_for_timeout(370)
        assert not changes(first, frame(element)), (width, 'unexpected movement')

    def notes(title):
        assert art.get_attribute('role') == 'img'
        assert art.get_attribute('aria-label')
        assert not art.locator('[data-tip-off]').count()
        points = art.evaluate(POINTS)
        unique = list(dict.fromkeys(note for note, _ in points))
        expected = {'Bonnet', 'Linen cap', 'Brogues', 'Wool coat' if title else 'Milling board'}
        assert expected <= {note.split('|')[0] for note in unique}
        assert any('whose cow' in note for note in unique) == (not title)
        for note, point in points:
            assert point, (width, note)
            if phone:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(*point)
            tip = find('#looktip')
            assert tip.is_visible(), (width, note, point)
            assert tip.locator('strong').inner_text() == note.split('|')[0]
            assert tip.locator('span').inner_text() == note.split('|')[1]
            box = tip.bounding_box()
            assert box['x'] >= 0 and box['x'] + box['width'] <= width
            assert box['y'] >= 0 and box['y'] + box['height'] <= height
            if phone:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(5, 85)
            assert not tip.is_visible()
        open_view(title)
        assert not find('.folio-motion').is_visible()
        buttons = find('.folio-tip')
        assert buttons.count() == len(unique)
        for i, note in enumerate(unique):
            press(buttons.nth(i))
            assert find('.folio-text p').inner_text() == note.replace('|', ' — ', 1)
            assert buttons.nth(i).get_attribute('aria-pressed') == 'true'
        press('.folio-fit')
        assert find('.folio-level').inner_text() == '100%'
        press('.folio-zoom-in')
        assert find('.folio-level').inner_text() == '150%'
        close_view(title)
        print(width, 'cover' if title else '215', len(unique), 'notes', flush=True)

    def moving(element):
        # The lantern can return to the same brightness between two samples.
        first = frame(element)
        for delay in (310, 170, 410, 270):
            page.wait_for_timeout(delay)
            if changes(first, frame(element)):
                return
        raise AssertionError((width, 'no movement in the running view'))

    def motion(title):
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        moving(art)
        open_view(title)
        board = find('.folio-canvas')
        moving(board)
        press('.folio-motion')
        still(board)
        close_view(title)
        page.mouse.move(5, 85)
        art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        # Check the lantern against the wall and the two reflections on bare pine.
        # Keep every person, including both rows of hands and the wet wool, still.
        names = set(art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)'))
        assert not names & {'story-blink', 'mill-song', 'mill-reach', 'mill-phrase',
                            'wool-arm', 'wool-contact', 'wool-pass', 'wool-pound', 'wool-turn'}
        frames = []
        for ms in (0, 360, 580, 1080, 1310, 1920, 8000):
            art.evaluate("""(svg,ms) => svg.getAnimations({subtree:true}).forEach(a => {
                a.pause(); a.currentTime = ms;
            })""", ms)
            frames.append(frame(art))
        w, h = frames[0].size

        def samples(x, y, right, bottom):
            bounds = (round(x*w/1942), round(y*h/809), round(right*w/1942), round(bottom*h/809))
            return [f.crop(bounds) for f in frames]

        assert not changes(frames[0], frames[-1]), (width, 'eight second loop')
        regions = {
            'glass': (918, 44, 978, 94),
            'wall': (846, 24, 902, 80),
            'left reflection': (484, 503, 638, 520),
            'right reflection': (1019, 505, 1176, 528),
        }
        for name, box in regions.items():
            first, *later = samples(*box)
            count = max(changes(first, f) for f in later)
            print(width, name, count, 'pixels changed', flush=True)
            assert count > 0, (width, name)
        for box in ((0, 0, 687, 489), (1220, 0, 1942, 489), (0, 194, 1942, 486),
                    (0, 486, 466, 809), (661, 486, 1000, 809), (1202, 486, 1942, 809),
                    (0, 545, 1942, 809), (708, 107, 833, 208), (1038, 126, 1160, 207)):
            first, *later = samples(*box)
            assert all(not ImageChops.difference(first, f).getbbox() for f in later), (width, box)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        still(art)

    page.goto(SITE + 'milling-table/', timeout=90000)
    page.evaluate('document.fonts.ready')
    assert not find('.place-go').count()
    assert not errors, errors
    still(art)
    notes(True)
    motion(True)
    press(start)
    press('.cast-card:has-text("Kirsty")')
    choose(4, 7)
    press('#home')
    assert 'Kirsty' in find('.place-go').inner_text()
    assert 'deck of the Hector' in find('.place-note').inner_text()
    press('.place-go')
    assert page.evaluate('Number(current)') == 7
    press('#home')
    press(start)
    press('.cast-card:has-text("Angus")')
    choose(202, 205, 206, 207, 208, 210, 211, 213, 215)
    find('#toast').wait_for(state='hidden')
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'angus'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('#myJourney')
    assert 'November 1830' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    page.evaluate("window.scrollTo({top:0, behavior:'instant'})")
    still(art)
    notes(False)
    motion(False)
    for i in (0, 1):
        press(find('#sheet button.choice').nth(i))
        assert page.evaluate('Number(current)') == 216
        press('#undo')
        assert page.evaluate('Number(current)') == 215
    press('#home')
    assert 'Angus' in find('.place-go').inner_text()
    press('.place-go')
    assert page.evaluate('Number(current)') == 215
    assert page.evaluate("placeLive('kirsty').at") == '7'
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
