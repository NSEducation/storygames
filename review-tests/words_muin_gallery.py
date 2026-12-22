"""Check Muin's rink and classroom comparisons offline in Chromium.

Run with python3 review-tests/words_muin_gallery.py.
"""
import base64
import shutil

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


DIRECTORY = 'docs/review-pictures/muin/'
STORY = SITE + 'words-we-carry/#character=muin'
# Check each effect at 340 × 142 in the first two seconds. Test the whole
# loop at 1056 × 440 for any movement on people, clothing and equipment.
REGIONS = {
    501: (
        {'windows': (0, 0, 74, 40), 'ice': (0, 84, 74, 116)},
        [(0, 129, 264, 246), (287, 0, 1056, 440)],
    ),
    532: (
        {'leaves': (291, 14, 340, 68), 'desk': (273, 111, 340, 133)},
        [(0, 0, 839, 440), (839, 0, 902, 156)],
    ),
}


def check_recording(number):
    base = ROOT / DIRECTORY / str(number)
    effects, people = REGIONS[number]
    size = (340, 142)
    with Image.open(base.with_suffix('.webp')) as painting, Image.open(str(base) + '-motion.webp') as clip:
        assert clip.size == (1056, 440) and clip.info['loop'] == 0 and clip.n_frames == 160
        fixed = {box: clip.crop(box).tobytes() for box in people}
        first = clip.convert('RGB').resize(size)
        difference = ImageChops.difference(first, painting.convert('RGB').resize(size))
        assert sum(difference.convert('L').histogram()[40:]) < .03 * size[0] * size[1], number
        changes = Image.new('L', size)
        for frame in range(clip.n_frames):
            clip.seek(frame)
            clip.load()
            assert clip.info['duration'] == 50
            for box, pixels in fixed.items():
                assert clip.crop(box).tobytes() == pixels, (number, frame, box)
            if frame < 40:
                difference = ImageChops.difference(first, clip.convert('RGB').resize(size))
                changes = ImageChops.lighter(changes, difference.convert('L'))
        for effect, box in effects.items():
            assert sum(changes.crop(box).histogram()[8:]) >= 10, (number, effect)


def check(browser, width, height):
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

    def embedded(selector, number):
        images = find(selector + ' svg.art image').evaluate_all('list => list.map(i => i.href.baseVal)')
        pictures = [base64.b64decode(src.split(',', 1)[1]) for src in images
                    if src.startswith('data:image/webp;base64,')]
        assert (ROOT / DIRECTORY / f'{number}.webp').read_bytes() in pictures, (number, selector)

    page.goto(STORY, timeout=90000)
    embedded('.chapter-view', 501)
    press('.class-start')
    embedded('#sheet', 501)
    for destination in (502, 532):
        index = page.evaluate('n => STORY[current].c.findIndex(c => c[1] === n)', destination)
        assert index >= 0
        press(f'#sheet button.choice >> nth={index}')
        assert page.evaluate('Number(current)') == destination
    embedded('#sheet', 532)

    def compare(number, gallery, version):
        release = find('meta[name="VERSION"]').get_attribute('content')
        assert tuple(map(int, release.split('.'))) >= version
        if release == '.'.join(map(str, version)):
            assert 'Muin' in find('meta[name="VERSION_LABEL"]').get_attribute('content')
        earlier, updated = find(gallery + ' img').all()
        button = find(gallery + ' .motion-switch')

        def check_image(image, name):
            url = image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
            assert url == SITE + DIRECTORY + name + '.webp', url
            assert image.is_visible() and image.get_attribute('alt')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

        def preview(playing):
            button.filter(has_text='Show still' if playing else 'Play animation').wait_for()
            assert button.bounding_box()['height'] >= 44
            check_image(updated, str(number) + ('-motion' if playing else ''))
            alt = updated.get_attribute('alt')
            assert 'Muin' in alt and ('skate' if number == 501 else 'orange') in alt
            if number == 501:
                assert find('#note').inner_text() == alt
            return alt

        check_image(earlier, f'earlier-{number}')
        assert ('benches' if number == 501 else 'chalkboard') in earlier.get_attribute('alt')
        still = preview(False)
        press(gallery + ' .motion-switch')
        moving = preview(True)
        assert moving.startswith(still + ' ')
        press(gallery + ' .motion-switch')
        assert preview(False) == still
        page.emulate_media(reduced_motion='no-preference')
        page.reload()
        assert preview(True) == moving
        page.emulate_media(reduced_motion='reduce')
        assert preview(False) == still

    page.goto(SITE + 'docs/opening-art.html#muin')
    assert find('#play').evaluate('a => a.href') == STORY
    assert find('#role option').count() == 19
    compare(501, '#gallery', (1, 13, 0))
    for side in ('before', 'after', 'both'):
        press(f'[data-mode="{side}"]')
        assert find('#gallery img:visible').count() == (2 if side == 'both' else 1)
        assert find('#motion').is_visible() == (side != 'before')
        assert find('#note').inner_text() == find('#gallery img:visible').last.get_attribute('alt')
    for step, key in [('prev', 'theresa'), ('next', 'muin'), ('next', 'chickadee'), ('prev', 'muin')]:
        press('#' + step)
        assert page.url.endswith('#' + key)
        assert find('#motion').is_visible() == (key in ('theresa', 'muin', 'frank'))
        assert find('#play').get_attribute('href') == '../words-we-carry/#character=' + key
        page.evaluate('Promise.all(Array.from(document.images, i => i.decode()))')

    page.goto(SITE + 'docs/character-art.html#modern')
    assert find('#start').evaluate('a => a.href') == STORY
    assert find('#who').input_value() == 'modern'
    compare(532, '#plates section:first-of-type', (1, 23, 0))
    story, talk, cover = find('#plates section').all()
    assert story.locator('.sub p').inner_text() == 'At school · September 2026 · Passage 532'
    assert story.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
    assert talk.locator('h2').inner_text() == '3D interview'
    assert talk.locator('.sub p').inner_text() == 'At school · Mi’kmaq History Month · Passage 513'
    assert cover.locator('h2').inner_text() == 'Game cover'
    assert find('#plates img').evaluate_all('items => items.slice(2).map(i => i.getAttribute("src"))') == [
        'review-pictures/character-talk-modern.webp', 'plates/talk-modern.webp',
        'review-pictures/character-words-we-carry-cover-before.jpg',
        'review-pictures/character-words-we-carry-cover-after.jpg']
    page.evaluate('Promise.all(Array.from(document.images, i => i.decode()))')
    assert page.evaluate('Array.from(document.images).every(i => i.alt && i.src === i.parentNode.href)')
    for step, key in [('prev', 'classroom'), ('next', 'modern'), ('next', 'shore'), ('prev', 'modern')]:
        press('#' + step)
        page.wait_for_function('key => document.querySelector("#who").value === key', arg=key)
        page.evaluate('Promise.all(Array.from(document.images, i => i.decode()))')
    assert not errors, errors
    page.close()
    print(width, 'Muin 501 and 532, stills, playback, reduced motion, navigation, interview and cover passed')


if __name__ == '__main__':
    for passage in REGIONS:
        check_recording(passage)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
