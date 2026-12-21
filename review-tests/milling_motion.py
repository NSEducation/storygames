"""Offline Chromium regression test for Kirsty's painting and preview.

Run with python3 review-tests/milling_motion.py. Verify actual sea movement,
not just the presence of a CSS animation or the gull crossing the sky.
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

    page.goto(SITE + 'milling-table/#character=kirsty')
    press(find('.class-start').first)
    page.evaluate('PLACE.skip = true')
    for number in (4, 7):
        index = page.evaluate('n => STORY[current].c.findIndex(c => c[1] === n)', number)
        assert index >= 0
        press(find('#sheet .choice').nth(index))
        page.wait_for_function('n => Number(current) === n', arg=number)
    art = find('#sheet .plate svg[data-clachan="7"]')
    page.evaluate('document.fonts.ready')
    find('#toast').wait_for(state='hidden')
    moving(art, False)
    assert page.evaluate('localStorage.getItem(KEY_MOTION)') is None
    page.emulate_media(reduced_motion='no-preference')
    moving(art, True)

    def sea():
        frame = Image.open(BytesIO(art.screenshot())).convert('L')
        w, h = frame.size
        return frame.crop((int(.64*w), int(.61*h), int(.98*w), int(.76*h)))

    samples = [sea()]
    for _ in range(3):
        page.wait_for_timeout(420)
        samples.append(sea())
    changes = [sum(ImageChops.difference(samples[0], s).histogram()[12:]) for s in samples[1:]]
    assert max(changes) > .03 * samples[0].width * samples[0].height, changes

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

    page.goto(SITE + 'docs/character-art.html#kirsty-hector')
    preview = find('#plates figure:last-child img')
    preview.evaluate('img => img.decode()')
    moving(preview, True)
    page.emulate_media(reduced_motion='reduce')
    find(".motion-switch:not([data-playing])").wait_for()
    preview.evaluate('img => img.decode()')
    moving(preview, False)
    press(find('.motion-switch'))
    preview.evaluate('img => img.decode()')
    moving(preview, True)
    assert not errors, errors
    print(width, 'sea, zoom, controls, reduced motion and gallery passed', flush=True)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for viewport in [(390, 844), (1366, 768)]:
            check(chromium, *viewport)
        chromium.close()
