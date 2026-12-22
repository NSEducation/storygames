"""Check Anne’s list and Pierre’s notice in the character gallery and the game."""
import base64
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


GALLERY = SITE + 'docs/character-art.html'
GAME = SITE + 'day-the-soldiers-came/'
DIRECTORY = 'docs/review-pictures/shore-notice/'
ROWS = [('shore', 'anne', 100, 5), ('harvest', 'pierre', 203, 201)]


def check_recording(number):
    # Mark the parts of the 1056 × 440 recording where movement is allowed.
    # Everything else, including faces, clothes, the list and the spyglass,
    # must stay exactly the same for all eight seconds.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    if number == 100:
        draw.rectangle((0, 0, 321, 92), 'black')      # Clouds and gull
        draw.rectangle((0, 124, 203, 213), 'black')   # Sea on Anne’s left
        draw.rectangle((488, 124, 641, 176), 'black')  # Sea between them
        effects = {'gull': (0, 4, 62, 22), 'clouds': (12, 0, 42, 8),
                   'waves': (0, 39, 63, 67), 'distant waves': (161, 39, 206, 57)}
    else:
        draw.rectangle((385, 0, 685, 82), 'black')    # Flight behind the tower
        draw.rectangle((322, 83, 480, 146), 'black')  # Clouds
        draw.rectangle((254, 309, 399, 439), 'black')  # Grass beside the lane
        effects = {'goose': (169, 2, 220, 25), 'clouds': (104, 27, 153, 48),
                   'grass': (82, 98, 128, 142)}
    base = ROOT / DIRECTORY
    with Image.open(base / f'{number}.webp') as painting, Image.open(base / f'{number}-motion.webp') as clip:
        assert clip.size == fixed.size and clip.info['loop'] == 0 and clip.n_frames == 160
        first = clip.convert('RGB')
        size = (340, 142)
        reference = first.resize(size)
        diff = ImageChops.difference(reference, painting.convert('RGB').resize(size))
        assert sum(diff.convert('L').histogram()[40:]) < .03 * size[0] * size[1]
        opening = Image.new('L', size)
        for frame in range(clip.n_frames):
            clip.seek(frame)
            rgb = clip.convert('RGB')
            assert clip.info['duration'] == 50
            difference = ImageChops.difference(first, rgb)
            overlap = ImageChops.multiply(difference, fixed).getbbox()
            assert not overlap, (number, frame, overlap)
            if frame < 40:
                diff = ImageChops.difference(reference, rgb.resize(size))
                opening = ImageChops.lighter(opening, diff.convert('L'))
        for effect, box in effects.items():
            contrast = 50 if effect in ('gull', 'goose') else 8
            assert sum(opening.crop(box).histogram()[contrast:]) >= 10, (number, effect)


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, has_touch=phone,
                            is_mobile=phone, reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    find = page.locator

    def press(control):
        control.tap() if phone else control.press('Enter')

    def row(key):
        page.wait_for_function('key => document.querySelector("#who").value === key', arg=key)
        assert page.url == GALLERY + '#' + key

    # Compare both the embedded still and its description with the gallery.
    labels = {}
    page.goto(GAME + '#character=anne', timeout=90000)
    for key, character, number, interview in ROWS:
        page.evaluate('id => render(String(id))', number)
        art = find(f'#sheet svg.art[data-letter="{number}"]')
        labels[number] = art.get_attribute('aria-label')
        # The full notes are explored in shore_notice.py. Here check that
        # the artwork still exposes each one with reduced motion enabled.
        tips = art.locator('[data-tip]').evaluate_all(
            'nodes => nodes.map(node => node.dataset.tip.split("|")[0])')
        assert len(set(tips)) == (6 if number == 100 else 9)
        assert not art.locator('[data-tip-off]').count()
        assert art.locator('[data-animal="goose"]').count() == (1 if number == 203 else 0)
        images = art.locator('image').evaluate_all('nodes => nodes.map(i => i.href.baseVal)')
        assert (ROOT / DIRECTORY / f'{number}.webp').read_bytes() in [
            base64.b64decode(src.split(',', 1)[1]) for src in images if src.startswith('data:image/webp;base64,')]

    page.goto(GALLERY + '#shore')
    assert find('#who option').evaluate_all('opts => opts.slice(4,9).map(o => o.value)') == [
        'modern', 'shore', 'harvest', 'river', 'fishing']
    for key, character, number, interview in ROWS:
        if key == 'harvest':
            press(find('#next'))
        row(key)
        assert find('#start').evaluate('a => a.href') == GAME + '#character=' + character
        story, talk, cover = find('#plates section').all()
        assert story.locator('.sub p').inner_text().endswith(f'Passage {number}')
        assert talk.locator('.sub p').inner_text().endswith(f'Passage {interview}')
        assert talk.locator('img').last.get_attribute('src') == f'plates/talk-{key}.webp'
        assert cover.locator('h2').inner_text() == 'Game cover'
        assert cover.locator('img').count() == 2
        page.evaluate('Promise.all(Array.from(document.images, img => img.decode()))')
        assert page.evaluate('Array.from(document.images).every(i => i.alt && i.src === i.parentNode.href)')
        assert story.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
        earlier, image = story.locator('img').all()
        assert earlier.evaluate('i => i.src') == SITE + DIRECTORY + f'earlier-{number}.webp'
        assert earlier.get_attribute('alt').split('. ', 1)[1] != labels[number]
        button = story.locator('.motion-switch')
        still = 'Updated illustration. ' + labels[number]

        def preview(playing):
            button.filter(has_text='Show still' if playing else 'Play animation').wait_for()
            assert button.bounding_box()['height'] >= 44
            link = image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
            suffix = '-motion.webp' if playing else '.webp'
            assert link == SITE + DIRECTORY + str(number) + suffix
            alt = image.get_attribute('alt')
            assert (alt.startswith(still + ' ') if playing else alt == still)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            a = image.screenshot()
            page.wait_for_timeout(720)
            assert (image.screenshot() != a) == playing, (width, number, playing)

        preview(False)
        press(button)
        preview(True)
        press(button)
        preview(False)
        page.emulate_media(reduced_motion='no-preference')
        page.reload()
        preview(True)
        page.emulate_media(reduced_motion='reduce')
        preview(False)

        # A broken recording must leave the still and its full-size link intact.
        page.route(SITE + DIRECTORY + f'{number}-motion.webp',
                   lambda r: r.fulfill(content_type='image/webp', body=b''))
        # Reload so Chromium cannot reuse the previously decoded image.
        page.emulate_media(reduced_motion='no-preference')
        page.reload()
        button.wait_for(state='detached')
        page.emulate_media(reduced_motion='reduce')
        assert image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}') == (
            SITE + DIRECTORY + f'{number}.webp')
        assert image.get_attribute('alt') == still
        print(width, number, 'art, links, playback, reduced motion and fallback passed', flush=True)
    press(find('#next'))
    row('river')
    press(find('#prev'))
    row('harvest')
    find('#who').select_option('shore')
    row('shore')
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    for _, _, number, _ in ROWS:
        check_recording(number)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
