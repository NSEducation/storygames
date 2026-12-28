"""Compare the camp and market gallery entries with The Words We Carry offline."""
import base64
import hashlib
import shutil

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


SCENES = [('council', 'chickadee', 720, 721), ('market', 'lizzie', 7, 7)]
DIRECTORY = 'docs/review-pictures/camp-market/'
# SHA-256 of all 160 composited RGBA frames from the original eight-second recording.
MARKET_PLAYBACK = 'a304ada78710eca01f193435fe59eb8e8cf1110121a2c1ebd1b2641306877232'


def check_recording(passage):
    base = ROOT / DIRECTORY / str(passage)
    with Image.open(base.with_suffix('.webp')) as painting, Image.open(str(base) + '-motion.webp') as clip:
        assert painting.size == (1944 if passage == 7 else 1942, 809)
        assert clip.info['loop'] == 0 and clip.n_frames == (80 if passage == 7 else 160)
        if passage == 7:
            assert clip.size == (1056, 440) and clip.info['background'] == (0, 0, 0, 0)
            playback = hashlib.sha256()
        first = clip.convert('L')
        # At phone size the recording should show the same scene as the still.
        size = (340, 142)
        delta = ImageChops.difference(first.resize(size), painting.convert('L').resize(size))
        assert sum(delta.histogram()[40:]) < .03 * size[0] * size[1]
        # Check each effect separately. Also check both foreground and background
        # figures, including their hands and the things they carry, over the full loop.
        if passage == 720:
            effects = {'smoke': (39, 0, 77, 27), 'birds': (83, 0, 169, 30),
                       'reflections': (108, 52, 141, 78)}
            people = [(177, 0, 340, 142), (142, 42, 177, 142)]
        else:
            effects = {'leaves': (0, 0, 25, 23), 'bird': (28, 0, 53, 15),
                       'shade': (0, 98, 58, 122)}
            people = [(61, 0, 340, 142), (0, 26, 61, 95), (32, 125, 61, 142)]
        first = first.resize(size)
        opening = Image.new('L', size)
        # Replay the market's four-second cycle twice, including the return to frame zero.
        for frame in range(160):
            index = frame % clip.n_frames
            clip.seek(index)
            clip.load()
            assert clip.info['duration'] == 50, (passage, frame)
            if passage == 7:
                assert clip.info['timestamp'] == 50 * index, (passage, frame)
                playback.update(clip.convert('RGBA').tobytes())
            change = ImageChops.difference(clip.convert('L').resize(size), first)
            for box in people:
                assert not change.crop(box).getbbox(), (passage, frame, box)
            if frame < 40:
                opening = ImageChops.lighter(opening, change)
        if passage == 7:
            assert playback.hexdigest() == MARKET_PLAYBACK, passage
        for detail, box in effects.items():
            assert sum(opening.crop(box).histogram()[8:]) >= 10, (passage, detail)


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=phone,
                            has_touch=phone, reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)

    def activate(control):
        if phone:
            control.tap()
        else:
            control.press('Enter')

    page.goto(SITE + 'words-we-carry/#character=chickadee', timeout=90000)
    for key, character, passage, interview in SCENES:
        page.evaluate('id => render(String(id))', passage)
        urls = page.locator('#sheet svg.art image').evaluate_all(
            'images => images.map(image => image.href.baseVal)')
        embedded = [base64.b64decode(url.split(',', 1)[1]) for url in urls
                    if url.startswith('data:image/webp;base64,')]
        assert (ROOT / DIRECTORY / f'{passage}.webp').read_bytes() in embedded, key

    page.goto(SITE + 'docs/character-art.html#council')
    assert page.locator('#who option').evaluate_all(
        'options => options.slice(0,3).map(o => o.value)') == ['council', 'market', 'farm']
    for key, character, passage, interview in SCENES:
        if key == 'market':
            activate(page.locator('#next'))
        page.wait_for_function('key => location.hash === "#" + key', arg=key)
        page.locator('#heading').filter(has_text=character.capitalize()).wait_for()
        assert page.locator('#who').input_value() == key
        assert page.locator('#start').get_attribute('href') == '../words-we-carry/#character=' + character
        story, talk, cover = page.locator('#plates section').all()
        assert story.locator('.sub p').inner_text().endswith(f'Passage {passage}')
        assert talk.locator('h2').inner_text() == '3D interview'
        assert talk.locator('.sub p').inner_text().endswith(f'Passage {interview}')
        assert talk.locator('img').last.get_attribute('src') == f'plates/talk-{key}.webp'
        assert cover.locator('h2').inner_text() == 'Game cover'
        assert cover.locator('img').last.evaluate('i => i.src') == SITE + 'docs/review-pictures/narrows/cover.webp'
        page.evaluate('Promise.all(Array.from(document.images, img => img.decode()))')
        assert page.evaluate('Array.from(document.images).every(i => i.alt && i.src === i.parentNode.href)')
        assert story.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
        earlier, updated = story.locator('img').all()
        assert earlier.evaluate('i => i.src') == SITE + DIRECTORY + f'earlier-{passage}.webp'
        assert earlier.get_attribute('alt').split('. ', 1)[1] != updated.get_attribute('alt').split('. ', 1)[1]
        button = story.locator('.motion-switch')
        assert button.bounding_box()['height'] >= 44
        still_alt = updated.get_attribute('alt')

        def preview(playing):
            button.filter(has_text='Show still' if playing else 'Play animation').wait_for()
            link = updated.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
            suffix = '-motion.webp' if playing else '.webp'
            assert link == SITE + DIRECTORY + str(passage) + suffix
            assert (updated.get_attribute('alt') != still_alt) == playing
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

        preview(False)
        activate(button)
        preview(True)
        activate(button)
        preview(False)
        page.emulate_media(reduced_motion='no-preference')
        page.reload()
        preview(True)
        page.emulate_media(reduced_motion='reduce')
        preview(False)
        print(width, key, passage, 'art, links, playback and reduced motion passed', flush=True)
    activate(page.locator('#prev'))
    page.wait_for_function('location.hash === "#council"')
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    for _, _, number, _ in SCENES:
        check_recording(number)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
