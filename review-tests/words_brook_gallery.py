"""Check Theresa and Frank's opening comparisons in offline Chromium.

Run with python3 review-tests/words_brook_gallery.py.
"""
import base64
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


DIRECTORY = 'docs/review-pictures/brook-shore/'
OPENINGS = {201: 'theresa', 900: 'frank'}
# Motion at phone width in the first two seconds.
EFFECTS = {
    201: {'bird': (0, 30, 80, 59), 'ripples': (0, 75, 100, 142), 'glints': (260, 122, 305, 137)},
    900: {'smoke': (0, 0, 27, 27), 'snow': (124, 45, 160, 90), 'cloud': (130, 11, 179, 23)},
}


def still_areas(number):
    """Outline the people and everything they hold at 1056 × 440."""
    mask = Image.new('RGB', (1056, 440))
    draw = ImageDraw.Draw(mask)
    if number == 201:
        draw.rectangle((270, 0, 1055, 296), 'white')
        draw.rectangle((341, 296, 443, 340), 'white')  # Pointing hand
        draw.rectangle((400, 359, 771, 415), 'white')  # Eel
    else:
        # Papa, the handle and the axe head
        draw.polygon([(213, 41), (322, 41), (322, 225), (371, 225), (371, 317),
                      (76, 317), (76, 249), (112, 185), (151, 100), (207, 87)], 'white')
        # Frank, the raised hand and the splint
        draw.polygon([(692, 4), (865, 4), (875, 75), (994, 100), (1026, 192),
                      (1055, 197), (1055, 439), (528, 439), (528, 211),
                      (508, 183), (508, 140), (526, 115), (573, 124), (616, 190),
                      (659, 194), (695, 143)], 'white')
        draw.rectangle((76, 304, 1055, 439), 'white')  # Log, supports, loose splints
    return mask


def check_recording(number):
    base = ROOT / DIRECTORY / str(number)
    mask = still_areas(number)
    size = (340, 142)
    with Image.open(base.with_suffix('.webp')) as painting, Image.open(str(base) + '-motion.webp') as clip:
        assert clip.size == (1056, 440) and clip.info['loop'] == 0 and clip.n_frames == 160
        first = clip.convert('RGB')
        reference = first.resize(size)
        difference = ImageChops.difference(reference, painting.convert('RGB').resize(size))
        assert sum(difference.convert('L').histogram()[40:]) < .03 * size[0] * size[1], number
        changes = Image.new('L', size)
        for frame in range(clip.n_frames):
            clip.seek(frame)
            rgb = clip.convert('RGB')
            assert clip.info['duration'] == 50
            full_difference = ImageChops.difference(first, rgb)
            overlap = ImageChops.multiply(full_difference, mask).getbbox()
            assert not overlap, (number, frame, overlap)
            if frame < 40:
                difference = ImageChops.difference(reference, rgb.resize(size))
                changes = ImageChops.lighter(changes, difference.convert('L'))
        for effect, box in EFFECTS[number].items():
            # Snow crosses the smoke and the clouds. A few passing flakes
            # should not be enough to pass either check on their own.
            minimum = {'smoke': 120, 'cloud': 300}.get(effect, 10)
            assert sum(changes.crop(box).histogram()[8:]) >= minimum, (number, effect)


def check(browser, width, height, number, key):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=phone,
                            has_touch=phone, reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    find = page.locator

    def press(selector):
        control = find(selector)
        control.tap() if phone else control.press('Enter')

    def check_image(side, name):
        image = find('#' + side + ' img')
        link = image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert link == SITE + DIRECTORY + name + '.webp', link
        assert image.is_visible() and image.get_attribute('alt')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        return image.get_attribute('alt')

    def preview(playing):
        button = find('#motion')
        button.filter(has_text='Show still' if playing else 'Play animation').wait_for()
        assert button.bounding_box()['height'] >= 44
        alt = check_image('after', str(number) + ('-motion' if playing else ''))
        assert find('#note').inner_text() == alt
        return alt

    gallery = SITE + 'docs/opening-art.html#' + key
    story = SITE + 'words-we-carry/#character=' + key
    page.goto(gallery)
    version = find('meta[name="VERSION"]').get_attribute('content')
    assert tuple(map(int, version.split('.'))) >= (1, 14, 0)
    assert find('#play').evaluate('a => a.href') == story
    assert find('#role option').count() == 19
    earlier = check_image('before', f'earlier-{number}')
    still = preview(False)
    for word in (('Theresa', 'Mary-Lou', 'eel') if number == 201 else ('Frank', 'ash', 'splint')):
        assert word in still and word in earlier
    press('#motion')
    moving = preview(True)
    assert moving.startswith(still + ' ')
    press('#motion')
    assert preview(False) == still
    for side in ('before', 'after', 'both'):
        press(f'[data-mode="{side}"]')
        assert find('#gallery img:visible').count() == (2 if side == 'both' else 1)
        assert find('#motion').is_visible() == (side != 'before')
        assert find('#note').inner_text() == (earlier if side == 'before' else still)
    page.emulate_media(reduced_motion='no-preference')
    page.reload()
    assert preview(True) == moving
    page.emulate_media(reduced_motion='reduce')
    assert preview(False) == still
    press('#prev')
    assert page.url.endswith('#lizzie' if number == 201 else '#chickadee')
    press('#next')
    assert page.url == gallery and preview(False) == still

    def embedded(selector):
        images = find(selector + ' svg.art image').evaluate_all('list => list.map(i => i.href.baseVal)')
        pictures = [base64.b64decode(src.split(',', 1)[1]) for src in images
                    if src.startswith('data:image/webp;base64,')]
        assert (ROOT / DIRECTORY / f'{number}.webp').read_bytes() in pictures, (number, selector)

    press('#play')
    page.wait_for_url(story)
    embedded('.chapter-view')
    press('.class-start')
    assert page.evaluate('Number(current)') == number
    embedded('#sheet')
    assert not errors, errors
    page.close()
    print(width, key, 'comparison, playback, reduced motion, navigation, chapter and story passed')


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for passage, role in OPENINGS.items():
            check_recording(passage)
            check(chromium, 390, 844, passage, role)
            check(chromium, 1366, 768, passage, role)
        chromium.close()
