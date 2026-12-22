"""Offline Chromium regression test for Kirsty's deck and hold illustrations.

Run with python3 review-tests/milling_motion.py. Check the sea and lantern
separately so that the gull or a blink alone cannot pass the motion checks.
"""
from io import BytesIO
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://story.test/'


def local(route):
    request = route.request
    if request.method != 'GET' or not request.url.startswith(SITE):
        return route.abort()
    path = (ROOT / unquote(urlsplit(request.url).path[1:])).resolve()
    if path.is_dir():
        path /= 'index.html'
    if path.is_relative_to(ROOT) and path.is_file():
        return route.fulfill(path=path)
    route.abort()


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone,
                            reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    find = page.locator

    def press(button):
        if phone:
            button.tap()
        else:
            button.press('Enter')

    def moving(art, expected):
        art.scroll_into_view_if_needed()
        if art.evaluate("el => el.tagName !== 'IMG'"):
            running = art.evaluate("""el => el.getAnimations({subtree: true})
                                      .some(effect => effect.playState === 'running')""")
            assert running == expected, (width, art, expected)
        a = Image.open(BytesIO(art.screenshot())).convert('L')
        page.wait_for_timeout(640)
        b = Image.open(BytesIO(art.screenshot())).convert('L')
        # Some compositors round fractional pixels differently between still frames.
        changed = sum(ImageChops.difference(a, b).histogram()[8:])
        assert (changed > 0) == expected, (width, art, expected, changed)

    def check_scene(number, regions, steady):
        art = find(f'#sheet .plate svg[data-clachan="{number}"]')
        find('#toast').wait_for(state='hidden')
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('document.getElementById("motionBtn").disabled')
        moving(art, False)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!document.getElementById("motionBtn").disabled')
        moving(art, True)

        def frame(ms):
            art.evaluate("""(el,t) => el.getAnimations({subtree:true}).forEach(a => {
                a.pause()
                a.currentTime = t
            })""", ms)
            return Image.open(BytesIO(art.screenshot())).convert('RGB')

        # Regions use coordinates in the two 1942 × 809 paintings.
        def crop(image, box):
            x, y, right, bottom = box
            return image.crop((round(x * image.width / 1942), round(y * image.height / 809),
                               round(right * image.width / 1942), round(bottom * image.height / 809)))

        assert not art.locator('.story-lid,.anim-breathe').count()
        page.mouse.move(5, 82)
        start = frame(0)
        changes = dict.fromkeys(regions, 0)
        for ms in (400, 920, 1620, 8000):
            diff = ImageChops.difference(start, frame(ms))
            if ms == 8000:
                assert not diff.getbbox(), (width, number, 'loop seam')
            for region in steady:
                assert not crop(diff, region).getbbox(), (width, number, 'movement over people', ms, region)
            for name, region in regions.items():
                changes[name] += sum(crop(diff, region).convert('L').histogram()[6:])
        assert min(changes.values()) > 4, (width, number, changes)
        print(width, number, changes, flush=True)
        art.evaluate("el => el.getAnimations({subtree:true}).forEach(a => a.play())")
        labels = art.evaluate("""el => [...new Set([...el.querySelectorAll('[data-tip],[data-tip-off]')]
            .map(t => (t.dataset.tip || t.dataset.tipOff).split('|')[0]))]""")
        assert len(labels) == {7: 8, 8: 12}[number]

        press(find('.folio-open'))
        enlarged = find('.folio-canvas')
        play = find('.folio-motion')
        moving(enlarged, True)
        press(play)
        moving(enlarged, False)
        press(play)
        moving(enlarged, True)
        assert find('.folio-level').inner_text() == '100%'
        tips = find('.folio-tip')
        assert tips.all_inner_texts() == labels
        for i, label in enumerate(labels):
            press(tips.nth(i))
            assert find('.folio-text [aria-live]').inner_text().startswith(label + ' — ')
        press(find('.folio-fit'))
        assert find('.folio-level').inner_text() == '100%'
        press(find('.folio-close'))
        assert find('.folio-open').evaluate('e => e === document.activeElement')
        for expected in (False, True):
            if not find('#motionBtn').is_visible():
                press(find('#menuBtn'))
            press(find('#motionBtn'))
            page.wait_for_timeout(250)
            moving(art, expected)
            assert page.evaluate('JSON.parse(localStorage.getItem(KEY_MOTION))') == expected

    def check_gallery(slug, number):
        page.emulate_media(reduced_motion='no-preference')
        page.goto(SITE + 'docs/character-art.html#kirsty-' + slug)

        def preview(playing):
            name = f'{number}-motion.webp?v=20261222-hector' if playing else f'{number}.webp'
            image = find(f'#plates figure:last-child img[src$="/{name}"]')
            image.evaluate('img => img.decode()')
            moving(image, playing)

        preview(True)
        page.emulate_media(reduced_motion='reduce')
        preview(False)
        press(find('.motion-switch'))
        preview(True)

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=90000)
    press(find('.class-start').first)
    page.evaluate('PLACE.skip = true')
    for number in (4, 7):
        index = page.evaluate('n => STORY[current].c.findIndex(c => c[1] === n)', number)
        assert index >= 0
        press(find('#sheet .choice').nth(index))
        page.wait_for_function('n => Number(current) === n', arg=number)
    page.evaluate('document.fonts.ready')
    assert page.evaluate('localStorage.getItem(KEY_MOTION)') is None
    check_scene(7, {'foam': (1230, 480, 1938, 665), 'gull': (1480, 90, 1820, 290),
                    'sail': (295, 0, 670, 110)},
                [(0, 170, 1020, 809), (260, 102, 454, 170), (741, 65, 1002, 170),
                 (945, 533, 1116, 653)])  # singer, shoes, ribbon, Kirsty’s hair and hand
    press(find('#sheet [data-animal=gull]').first)
    assert 'Herring gull' in find('#animalpop').inner_text()
    press(find('#animalpop button'))
    press(find('#sheet button.primary:has-text("Keep reading")'))
    page.wait_for_function('Number(current) === 8')
    check_scene(8, {'glass': (1186, 117, 1266, 198), 'beam': (965, 0, 1470, 58)},
                [(0, 0, 952, 809), (0, 210, 1942, 809),
                 (950, 68, 1176, 210), (1278, 69, 1942, 210)])  # include people beside the lamp
    for n in (9, 10, 11):
        index = page.evaluate('n => STORY[current].c.findIndex(c => c[1] === n)', n)
        assert index >= 0
        press(find('#sheet .choice').nth(index))
        page.wait_for_function('n => Number(current) === n', arg=n)
        press(find('#undo'))
        page.wait_for_function('Number(current) === 8')
    for previous in (7, 4):
        press(find('#undo'))
        page.wait_for_function('n => Number(current) === n', arg=previous)
    index = page.evaluate('STORY[current].c.findIndex(c => c[1] === 8)')
    assert index >= 0
    press(find('#sheet .choice').nth(index))
    page.wait_for_function('Number(current) === 8')
    assert page.evaluate("PROG.chicks.includes('gull')")
    check_gallery('hector', 7)
    check_gallery('hold', 8)
    assert not errors, errors
    print(width, 'sea, lantern, zoom, controls, reduced motion and gallery passed', flush=True)
    page.close()
    check_shipyard_fallback(browser, width, height)


def check_shipyard_fallback(browser, width, height):
    # Block the recordings before the first request, including any cache version.
    page = browser.new_page(viewport={'width': width, 'height': height},
                            has_touch=width < 600, reduced_motion='no-preference')
    page.route('**/*', local)
    failed = []

    def unavailable(route):
        failed.append(Path(urlsplit(route.request.url).path).name)
        route.abort()

    page.route('**/hector/*-motion.webp*', unavailable)
    page.goto(SITE + 'docs/shipyard.html')
    for target in (3, 4, 7, 8):
        page.locator(f'[data-choice="{target}"]').click()
        skip = page.locator('[data-action=skip]')
        if skip.count():
            skip.click()
        page.wait_for_function("""n => {
            const img = document.querySelector('.painting')
            return img && img.naturalWidth > 0 && img.src.endsWith('/' + n + '.webp')
        }""", arg=target)
    assert failed == ['7-motion.webp', '8-motion.webp'], failed
    print(width, 'Shipyard stills restored after both recordings failed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for viewport in [(390, 844), (1366, 768)]:
            check(chromium, *viewport)
        chromium.close()
