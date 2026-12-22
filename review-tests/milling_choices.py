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
# Sample the surroundings separately from people, clothing and held objects.
# The rectangles are in source pixels on the 1942 × 809 plates.
REGIONS = {
    9: {'birds': (855, 12, 1470, 124), 'sea': (1135, 185, 1290, 265),
        'reflection': (1412, 185, 1496, 221), 'foam': (1500, 209, 1595, 295)},
    10: {'beam': (897, 0, 1216, 42), 'glass': (964, 144, 1055, 231),
         'flame': (1001, 161, 1020, 200), 'drip': (1130, 45, 1156, 106)},
    11: {'beam': (856, 0, 1289, 22), 'glass': (1047, 107, 1121, 182),
         'flame': (1076, 117, 1095, 156)},
}
STILL = {
    9: [(0, 0, 840, 809), (0, 310, 1942, 809), (842, 132, 1126, 310),
        (1299, 132, 1402, 310), (1480, 0, 1942, 173), (1613, 172, 1942, 310)],
    10: [(0, 0, 885, 809), (1230, 0, 1942, 809), (0, 245, 1942, 809),
         (887, 57, 951, 245), (1070, 119, 1230, 244)],
    11: [(0, 0, 841, 809), (1303, 0, 1942, 809), (0, 196, 1942, 809),
         (841, 35, 1034, 196), (1133, 35, 1302, 196)],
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
        assert buttons.count() == len(unique) == {9: 11, 10: 8, 11: 11}[n]
        assert find('.folio-level').inner_text() == '100%'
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
        assert not {'story-blink', 'a-breathe', 'a-drift', 'dance-step', 'chanter-note',
                    'spindle-turn', 'donald-poke', 'lesson-roll'} & names, names
        assert not art.locator('.anim-breathe,.story-lid').count()
        if n == 9:
            assert {'evening-flight', 'evening-wing', 'sea-crest'} <= names
        else:
            assert {'hold-flame', 'hold-light'} <= names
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
        for expected in (False, True):
            if not find('#motionBtn').is_visible():
                press('#menuBtn')
            press('#motionBtn')
            assert art.evaluate("e => e.getAnimations({subtree:true}).some(a => a.playState === 'running')") == expected
        page.mouse.move(5, 85)
        art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        # Sample at fixed animation times so a slow test machine cannot skip
        # the first movement. Only the active illustration is paused.
        frames = []
        for ms in (0, 360, 740, 1080, 1580, 1960, 8000):
            art.evaluate("""(el,ms) => el.getAnimations({subtree:true}).forEach(a => {
                a.pause(); a.currentTime = ms;
            })""", ms)
            frames.append(frame(art))
        w, h = frames[0].size
        assert changes(frames[0], frames[-1]) < 8, (width, n, 'loop seam')

        def samples(box):
            x, y, r, b = box
            scaled = (round(w*x/1942), round(h*y/809), round(w*r/1942), round(h*b/809))
            return [im.crop(scaled) for im in frames]

        for region in STILL[n]:
            first, *rest = samples(region)
            assert all(not ImageChops.difference(first, f).getbbox() for f in rest), (width, n, region)
        for name, region in REGIONS[n].items():
            first, *rest = samples(region)
            moved = max(changes(first, f) for f in rest[:-1])
            print(width, n, name, moved, 'pixels changed', flush=True)
            assert moved > 0, (width, n, name, moved)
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
        for care in (13, 14):
            choose(care)
            press('#undo')
            assert page.evaluate('Number(current)') == 12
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
