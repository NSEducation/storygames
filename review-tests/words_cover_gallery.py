"""Check the five Words We Carry title comparisons in offline Chromium.

Run python3 review-tests/words_cover_gallery.py from the repository root.
"""
import base64
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


GALLERY = SITE + 'docs/character-art.html'
GAME = SITE + 'words-we-carry/'
DIRECTORY = 'docs/review-pictures/narrows/'
ROWS = [('council', 'chickadee'), ('market', 'lizzie'), ('farm', 'frank'),
        ('classroom', 'theresa'), ('modern', 'muin')]


def check_recording():
    # Only the narrow gaps of open water, the fire and the sky may move.
    # At 1056 × 440, check all five people, their belongings and the two
    # distant occupants of the canoe throughout the entire loop.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    draw.rectangle((66, 14, 159, 146), 'black')    # Fire and smoke
    draw.rectangle((652, 16, 877, 79), 'black')    # Gull
    draw.rectangle((398, 132, 433, 170), 'black')  # Water left of the canoe
    draw.rectangle((398, 164, 473, 211), 'black')  # Water below the canoe
    # The white area from (434, 137) to (513, 162) includes the entire
    # canoe and both occupants, including the two raised ends of the hull.
    size = (348, 145)
    effects = {'smoke': (27, 9, 51, 35), 'fire': (37, 37, 51, 46),
               'water': (133, 56, 156, 70), 'gull': (214, 4, 289, 26)}
    base = ROOT / DIRECTORY
    with Image.open(base / 'cover.webp') as painting, Image.open(base / 'cover-motion.webp') as clip:
        assert clip.size == fixed.size and clip.info['loop'] == 0 and clip.n_frames == 160
        first = clip.convert('RGB')
        reference = first.resize(size)
        diff = ImageChops.difference(reference, painting.convert('RGB').resize(size))
        assert sum(diff.convert('L').histogram()[40:]) < .03 * size[0] * size[1]
        changes = Image.new('L', size)
        for frame in range(clip.n_frames):
            clip.seek(frame)
            rgb = clip.convert('RGB')
            assert clip.info['duration'] == 50
            difference = ImageChops.difference(first, rgb)
            overlap = ImageChops.multiply(difference, fixed).getbbox()
            assert not overlap, (frame, overlap)
            if frame < 40:
                diff = ImageChops.difference(reference, rgb.resize(size))
                changes = ImageChops.lighter(changes, diff.convert('L'))
        for effect, box in effects.items():
            assert sum(changes.crop(box).histogram()[8:]) >= 30, effect


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, has_touch=phone,
                            is_mobile=phone, reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    find = page.locator
    cover = find('#plates section').filter(has_text='Game cover')
    button = cover.locator('.motion-switch')
    image = cover.locator('img').last
    story = find('#plates section').first

    def press(control):
        control.tap() if phone else control.press('Enter')

    def picture(element, file):
        url = element.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert url == SITE + DIRECTORY + file and element.is_visible(), url
        return element.get_attribute('alt')

    def preview(playing):
        label = 'Show still' if playing else 'Play animation'
        button.filter(has_text=label).wait_for()
        assert button.bounding_box()['height'] >= 44
        assert label in button.get_attribute('aria-label')
        alt = picture(image, 'cover-motion.webp' if playing else 'cover.webp')
        if playing:
            assert alt.startswith(still + ' ') and alt.strip() != still
        else:
            assert alt == still
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    def wait_row(key):
        page.wait_for_function('k => document.querySelector("#who").value === k', arg=key)
        assert page.url == GALLERY + '#' + key

    page.goto(GALLERY + '#council')
    release = find('meta[name="VERSION"]').get_attribute('content')
    assert tuple(map(int, release.split('.'))) >= (1, 24, 0)
    assert find('#who option').evaluate_all('opts => opts.slice(0,5).map(o => o.value)') == [
        key for key, _ in ROWS]
    press(cover.locator('.cover-link'))
    page.wait_for_url(GAME, timeout=90000)
    art = find('.hp-pic svg.art')
    label = art.get_attribute('aria-label')
    assert all(name.capitalize() in label for _, name in ROWS)
    assert 'Narrows of Kjipuktuk' in label
    still = 'Updated illustration. ' + label
    sources = art.locator('image').evaluate_all('list => list.map(i => i.href.baseVal)')
    assert (ROOT / DIRECTORY / 'cover.webp').read_bytes() in [
        base64.b64decode(src.split(',', 1)[1]) for src in sources if src.startswith('data:image/webp;base64,')]

    page.goto(GALLERY + '#council')
    for key, who in ROWS:
        if key != 'council':
            press(find('#next'))
        wait_row(key)
        assert find('#start').evaluate('a => a.href') == GAME + '#character=' + who
        assert cover.locator('.cover-link').evaluate('a => a.href') == GAME
        assert 'Five moments from different times' in cover.locator('.sub p').inner_text()
        assert cover.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
        earlier = picture(cover.locator('img').first, 'earlier-cover.webp')
        assert earlier.startswith('Earlier illustration. Chickadee, Lizzie, Frank, Theresa and Muin')
        preview(False)
        press(button)
        preview(True)
        assert story.locator('.motion-switch').inner_text() == 'Play animation'
        press(button)
        preview(False)
    press(find('#next'))
    wait_row('shore')
    assert cover.locator('.cover-link').evaluate('a => a.href') == SITE + 'day-the-soldiers-came/'
    press(find('#prev'))
    wait_row('modern')

    page.emulate_media(reduced_motion='no-preference')
    page.reload()
    preview(True)
    a = image.screenshot()
    page.wait_for_timeout(720)
    assert image.screenshot() != a, 'The gallery should play the cover recording'
    page.emulate_media(reduced_motion='reduce')
    preview(False)
    a = image.screenshot()
    page.wait_for_timeout(720)
    assert image.screenshot() == a, 'Reduced motion should keep the cover still'

    # Return an undecodable body to exercise the image error handler without
    # changing the story animation or suppressing unexpected network errors.
    page.route(SITE + DIRECTORY + 'cover-motion.webp',
               lambda r: r.fulfill(content_type='image/webp', body=b''))
    page.emulate_media(reduced_motion='no-preference')
    page.reload()
    button.wait_for(state='detached')
    assert picture(image, 'cover.webp') == still
    assert story.locator('.motion-switch').inner_text() == 'Show still'
    assert not errors, errors
    page.close()
    print(width, 'five cover panels, game links, playback, reduced motion and fallback passed')


if __name__ == '__main__':
    check_recording()
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
