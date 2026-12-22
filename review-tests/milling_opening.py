"""Offline checks for Kirsty's opening gallery, the chapter and the shipyard still."""
import shutil

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


PICTURES = 'docs/review-pictures/'
STILL = PICTURES + 'opening-milling-table-1-after.jpg'
BEFORE = PICTURES + 'opening-milling-table-1-before.jpg'
RECORDING = PICTURES + 'loch-broom/1-motion.webp'


def check_recording():
    # The JPG is a game screenshot. The underlying landscape lacks both
    # the near gull and the short third mast drawn by the game.
    def mizzen(image):
        patch = image.convert('L').crop((718, 150, 726, 194))
        assert sum(patch.histogram()[:68]) >= 32, 'missing short mizzen'

    protected = {
        'hair and face': (.105, 0, .367, .49),
        'hands and wool': (.1, .278, .465, .82),
        'clothing': (.08, .58, .39, 1),
        'thread and spindle': (.411, .39, .46, .967),
        'grazing sheep': (.66, .68, .747, .806),
        'other sheep': (.846, .64, .93, .806),
        'hull': (.67, .455, .792, .507),
        'foremast and mainmast': (.70, .211, .785, .455),
        'mizzen and rigging': (.658, .285, .70, .447),
    }
    with Image.open(ROOT / RECORDING) as clip, Image.open(ROOT / STILL) as still:
        assert clip.size == (1056, 440) and clip.n_frames == 160 and clip.info['loop'] == 0
        assert still.size == (1942, 809)
        first = clip.convert('RGB')
        mizzen(still.resize(first.size))
        mizzen(first)
        phone = first.resize((340, 142))
        different = ImageChops.difference(phone, still.convert('RGB').resize(phone.size)).convert('L')
        assert sum(different.histogram()[40:]) < .03 * phone.width * phone.height
        opening = Image.new('L', phone.size)
        for frame in range(clip.n_frames):
            clip.seek(frame)
            image = clip.convert('RGB')
            assert clip.info['duration'] == 50
            delta = ImageChops.difference(first, image)
            for name, region in protected.items():
                box = tuple(int(x * size) for x, size in zip(region, clip.size * 2))
                assert not delta.crop(box).getbbox(), (frame, name)
            if frame < 40:
                change = ImageChops.difference(phone, image.resize(phone.size)).convert('L')
                opening = ImageChops.lighter(opening, change)
        for name, box in [('gull', (153, 1, 186, 21)), ('flock', (204, 17, 267, 28)),
                          ('water', (174, 65, 218, 91))]:
            levels = 30 if name == 'gull' else 8
            assert sum(opening.crop(box).histogram()[levels:]) >= 10, name


def check(browser, width, height):
    touch = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, has_touch=touch,
                            is_mobile=touch, reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    find = page.locator

    def press(selector):
        control = find(selector)
        if touch:
            control.tap()
        else:
            control.press('Enter')

    def picture(selector, name):
        image = find(selector)
        assert image.is_visible()
        url = image.evaluate('async i => { await i.decode(); return i.src === i.parentNode.href && i.src }')
        assert url == SITE + name, url
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        return image.get_attribute('alt')

    gallery = SITE + 'docs/opening-art.html#kirsty'
    page.goto(gallery)
    assert find('#number').inner_text() == '10 / 19'
    assert find('#title').inner_text() == 'Spinning above Loch Broom'
    before = picture('#before img', BEFORE + '?v=20261221')
    still = picture('#after img', STILL + '?v=20261221')
    assert before != still and 'three masts' in still and 'spindle' in still
    assert find('#note').inner_text() == still
    press('[data-mode=before]')
    assert find('#motion').is_hidden() and find('#after').is_hidden()
    assert find('#note').inner_text() == before
    press('[data-mode=after]')
    assert find('#before').is_hidden() and find('#motion').inner_text() == 'Play animation'
    press('#motion')
    playing = picture('#after img', RECORDING)
    assert playing.startswith(still + ' ') and 'gull' in playing and 'water' in playing
    assert find('#note').inner_text() == playing and find('#motion').inner_text() == 'Show still'
    press('[data-mode=both]')
    assert picture('#before img', BEFORE + '?v=20261221') == before
    assert picture('#after img', RECORDING) == playing
    press('#motion')
    assert picture('#after img', STILL + '?v=20261221') == still
    page.emulate_media(reduced_motion='no-preference')
    page.reload()
    assert picture('#after img', RECORDING) == playing
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function("document.getElementById('motion').textContent === 'Play animation'")
    assert picture('#after img', STILL + '?v=20261221') == still
    page.route(SITE + RECORDING, lambda route: route.fulfill(content_type='image/webp', body=b''))
    page.reload()  # Force a new request instead of reusing the decoded animation.
    press('#motion')
    find('#motion').wait_for(state='hidden')
    assert picture('#after img', STILL + '?v=20261221') == still
    page.unroute(SITE + RECORDING)

    press('#play')
    page.wait_for_url(SITE + 'milling-table/#character=kirsty', timeout=90000)
    chapter = find('.chapter-view svg.loch-broom')
    assert chapter.is_visible() and chapter.locator('.anim-flap').count() == 3
    assert not chapter.locator('[data-animal]').count()
    press('.class-start')
    scene = find('#sheet svg.loch-broom')
    assert scene.locator('[data-animal=gull]').is_visible()
    assert not scene.locator('.story-lid, .spindle-turn, .anim-breathe').count()
    press('.folio-open')
    assert find('.folio-canvas svg.loch-broom [data-animal=gull]').is_visible()
    press('.folio-close')

    page.goto(SITE + 'docs/shipyard.html')
    for preference in ('reduce', 'no-preference'):
        page.emulate_media(reduced_motion=preference)
        painting = find('#page .painting')
        assert painting.is_visible()
        assert painting.evaluate('async i => { await i.decode(); return i.src }') == SITE + STILL
    assert not errors, errors
    print(width, 'Kirsty gallery, story and shipyard passed', flush=True)
    page.close()


if __name__ == '__main__':
    check_recording()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(browser, 390, 844)
        check(browser, 1366, 768)
        browser.close()
