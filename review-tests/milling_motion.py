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

    def check_scene(number, region):
        art = find(f'#sheet .plate svg[data-clachan="{number}"]')
        find('#toast').wait_for(state='hidden')
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('document.getElementById("motionBtn").disabled')
        moving(art, False)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!document.getElementById("motionBtn").disabled')
        moving(art, True)

        x, y, right, bottom = region
        samples = []
        for _ in range(5):
            if samples:
                page.wait_for_timeout(420)
            frame = Image.open(BytesIO(art.screenshot())).convert('L')
            w, h = frame.size
            samples.append(frame.crop((int(x*w), int(y*h), int(right*w), int(bottom*h))))
        first = samples[0]
        changes = [sum(ImageChops.difference(first, s).histogram()[12:]) for s in samples[1:]]
        assert max(changes) > .03 * first.width * first.height, (width, number, changes)
        if number == 8:
            # The bright centre of the lamp must travel across the beam.
            # A flicker in place would also change the pixels above.
            positions = []
            for frame in samples:
                flame = frame.point(lambda level: 255 if level >= 200 else 0).getbbox()
                assert flame, (width, 'missing flame')
                positions.append((flame[0] + flame[2]) / 2)
            assert max(positions) - min(positions) >= 2, (width, positions)

        press(find('.folio-open'))
        enlarged = find('.folio-canvas')
        play = find('.folio-motion')
        moving(enlarged, True)
        press(play)
        moving(enlarged, False)
        press(play)
        moving(enlarged, True)
        press(find('.folio-close'))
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
            name = f'{number}-motion.webp' if playing else f'{number}.webp'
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
    check_scene(7, (.64, .61, .98, .76))  # Breaking water below the hills
    press(find('#sheet button.primary:has-text("Keep reading")'))
    page.wait_for_function('Number(current) === 8')
    check_scene(8, (.59, .06, .67, .28))  # Lantern hanging from the beam
    check_gallery('hector', 7)
    check_gallery('hold', 8)
    assert not errors, errors
    print(width, 'sea, lantern, zoom, controls, reduced motion and gallery passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for viewport in [(390, 844), (1366, 768)]:
            check(chromium, *viewport)
        chromium.close()
