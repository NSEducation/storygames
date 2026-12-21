"""Play Kirsty’s three choices in passage 8 offline. Run from the repository root
with python3 review-tests/milling_choices.py. Also run milling_motion.py for
the preceding scenes and kirsty_shipyard.py for the optional model.
"""
from io import BytesIO
import shutil

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from milling_motion import SITE, local


# Every original caption must still work, even those formerly only in Look closer.
OLD = {
    9: {'On deck', 'Coat and breeches', 'Brogues', 'Bonnet', 'Gown and apron', 'Linen cap', 'Snood'},
    10: {'Bunks', 'Snood', 'Mouldy oatcakes'},
    11: {'Bunks', 'Snood', 'Drop spindle', 'Gown and apron', 'Brogues', 'Linen cap'},
}
# Sample objects in the first two seconds, independently of blinks or camera motion.
REGIONS = {
    9: {'sea': (.59, .225, .66, .33), 'older dancer': (.47, .64, .52, .75),
        'Donald': (.565, .69, .62, .79), 'chanter': (.747, .665, .79, .745)},
    10: {'lantern': (.486, .11, .56, .355), 'finger': (.61, .73, .675, .85)},
    11: {'lantern': (.52, .055, .595, .255), 'spindle': (.493, .77, .57, .945)},
}


def frame(art):
    return Image.open(BytesIO(art.screenshot())).convert('L')


def changes(a, b):
    return sum(ImageChops.difference(a, b).histogram()[10:])


def check(browser, width, height):
    phone = width == 390
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, service_workers='block',
                            reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda msg: errors.append(msg.text[:120]) if msg.type == 'error' else None)
    find = page.locator

    def press(button):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("b => b.scrollIntoView({block:'center', behavior:'instant'})")
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def choose(n):
        if page.evaluate('STORY[current].next') == n:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            index = page.evaluate('n => STORY[current].c.findIndex(c => c[1] === n)', n)
            assert index >= 0
            press(find('#sheet button.choice').nth(index))
        assert page.evaluate('Number(current)') == n

    def still(element):
        a = frame(element)
        page.wait_for_timeout(330)
        assert not changes(a, frame(element)), (width, n, 'unexpected movement')

    def display_motion(enabled):
        page.emulate_media(reduced_motion='no-preference' if enabled else 'reduce')
        page.wait_for_function('x => motionBtn.disabled !== x', arg=enabled)

    def details():
        art.scroll_into_view_if_needed()
        labels = art.locator('[data-tip]').evaluate_all('all => all.map(node => node.dataset.tip)')
        assert OLD[n] <= {note.split('|')[0] for note in labels}
        assert not art.locator('[data-tip-off]').count()
        # Find a point inside each irregular outline. A bounding box centre
        # may be outside the outline, for example on a loop of cloth.
        points = art.evaluate("""svg => [...svg.querySelectorAll('[data-tip]')].map(node => {
            const b = node.getBoundingClientRect();
            let best = null, score = -1;
            const hit = (x,y) => document.elementFromPoint(x,y)?.closest('[data-tip]') === node;
            for (let i=0; i<11; i++) for (let j=0; j<11; j++) {
                const x = Math.round(b.x + (i+.5)*b.width/11);
                const y = Math.round(b.y + (j+.5)*b.height/11);
                if (!hit(x,y)) continue;
                const margin = hit(x-2,y)+hit(x+2,y)+hit(x,y-2)+hit(x,y+2);
                const value = margin - Math.hypot(i-5,j-5)/10;
                if (value > score) { best = [x,y]; score = value; }
            }
            return best;
        })""")
        for point, note in zip(points, labels):
            assert point, (n, width, note)
            if phone:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(*point)
            tip = find('#looktip')
            assert tip.is_visible() and tip.locator('strong').inner_text() == note.split('|')[0]
            assert tip.locator('span').inner_text() == note.split('|')[1]
            if phone:
                page.touchscreen.tap(*point)
            else:
                page.mouse.move(5, 85)
            assert not tip.is_visible()
        press('.folio-open')
        assert find('.folio-text p').inner_text() == art.get_attribute('aria-label')
        buttons = find('.folio-tip')
        unique = list(dict.fromkeys(labels))
        assert buttons.count() == len(unique)
        for i, label in enumerate(unique):
            press(buttons.nth(i))
            assert find('.folio-text p').inner_text() == label.replace('|', ' — ', 1)
        press('.folio-fit')
        assert find('.folio-level').inner_text() == '100%'
        assert not find('.folio-motion').is_visible()
        press('.folio-close')
        assert page.evaluate("document.activeElement.matches('.folio-open')")

    def animate():
        display_motion(True)
        page.wait_for_timeout(600)
        names = set(art.evaluate('e => e.getAnimations({subtree:true}).map(a=>a.animationName)'))
        assert {'story-blink', 'a-breathe'} <= names
        if n == 9:
            assert {'evening-flight', 'evening-wing', 'hector-swell'} <= names
        else:
            assert {'a-flick', 'a-glow'} <= names
        assert 'a-drift' not in names
        a = frame(art)
        page.wait_for_timeout(630)
        assert changes(a, frame(art)) > 0
        press('.folio-open')
        board = find('.folio-canvas')
        b = frame(board)
        page.wait_for_timeout(530)
        assert changes(b, frame(board)) > 0
        press('.folio-motion')
        still(board)
        press('.folio-close')
        # Sample at fixed animation times so a slow test machine cannot skip
        # the first movement. Only the active illustration is paused.
        frames = []
        for ms in (0, 450, 740, 1180, 1580, 1960):
            art.evaluate("""(el,ms) => el.getAnimations({subtree:true}).forEach(a => {
                a.pause(); a.currentTime = ms;
            })""", ms)
            frames.append(frame(art))
        w, h = frames[0].size
        for name, (x, y, r, b) in REGIONS[n].items():
            crops = [im.crop((int(w*x), int(h*y), int(w*r), int(h*b))) for im in frames]
            moved = max(changes(crops[0], f) for f in crops[1:])
            ratio = moved / (crops[0].width * crops[0].height)
            print(width, n, name, f'{ratio:.1%} changed', flush=True)
            assert ratio > .03, (width, n, name, moved)
        display_motion(False)
        still(art)

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=90000)
    press('.class-start')
    choose(4)
    choose(8)
    for n in (9, 10, 11):
        choose(n)
        art = find(f'#sheet svg.art[data-clachan="{n}"]')
        find('#toast').wait_for(state='hidden')
        assert art.get_attribute('role') == 'img'
        assert art.get_attribute('aria-label')
        key = 'kirstyQuiet' if n == 11 else 'kirsty'
        assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == key
        still(art)
        details()
        animate()
        choose(12)
        press('#undo')
        assert page.evaluate('Number(current)') == n
        press('#undo')
        assert page.evaluate('Number(current)') == 8
        assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
