"""Offline checks for the Milling Table opening galleries, chapters and shipyard still."""
import shutil

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


PICTURES = 'docs/review-pictures/'
STILL = PICTURES + 'opening-milling-table-1-after.jpg'
OPENINGS = {
    1: ('kirsty', 'loch-broom', 'Spinning above Loch Broom', ('gull', 'water')),
    201: ('angus', 'kinloch', 'Watching the cattle on Rum', ('eagle', 'tails')),
    501: ('mary', 'port-hood', 'A winter walk in Port Hood', ('smoke', 'waves')),
}
# Fractions of the painting width and height, measured from the top left.
OPENING_STILL = {
    1: {
        'hair and face': (.105, 0, .367, .49),
        'hands and wool': (.1, .278, .465, .82),
        'clothing': (.08, .58, .39, 1),
        'thread and spindle': (.411, .39, .46, .967),
        'grazing sheep': (.66, .68, .747, .806),
        'other sheep': (.846, .64, .93, .806),
        'hull': (.67, .455, .792, .507),
        'foremast and mainmast': (.70, .211, .785, .455),
        'mizzen and rigging': (.658, .285, .70, .447),
    },
    201: {
        'Angus, bonnet, both hands and herding stick': (.033, 0, .243, .985),
        'sleeves, knee and brogues': (.034, .294, .355, .988),
        'thatched homes': (.317, .444, .529, .552),
        'grazing cow and hooves': (.609, .521, .791, .786),
        'far cow and hooves': (.86, .49, .958, .646),
    },
    501: {
        'hat, face and scarf': (.2, 0, .323, .429),
        'coat, sleeves and gloved hands': (.166, .389, .329, .779),
        'hem and rear boot': (.135, .784, .324, .97),
        'forward boot': (.264, .856, .349, .98),
    },
}
OPENING_MOVEMENT = {
    201: {
        'eagle': (.699, 0, .825, .14),
        'gulls': (.434, .193, .791, .284),
        'sea': (.572, .39, .825, .468),
        'near tail': (.795, .567, .84, .778),
        'far tail': (.961, .55, .997, .646),
    },
    501: {
        'flurries': (.373, .531, .986, .98),
        'smoke': (.416, .127, .49, .269),
        'waves': (.674, .328, .741, .421),
    },
}


def check_recording(passage=1):
    # Kirsty's JPG is a game screenshot. The underlying landscape lacks both
    # the near gull and the short third mast drawn by the game.
    def mizzen(image):
        patch = image.convert('L').crop((718, 150, 726, 194))
        assert sum(patch.histogram()[:68]) >= 32, 'missing short mizzen'

    folder = OPENINGS[passage][1]
    protected = OPENING_STILL[passage]
    recording = ROOT / f'{PICTURES}{folder}/{passage}-motion.webp'
    painting = ROOT / f'{PICTURES}opening-milling-table-{passage}-after.jpg'
    with Image.open(recording) as clip, Image.open(painting) as still:
        assert clip.size == (1056, 440) and clip.n_frames == 160 and clip.info['loop'] == 0
        assert still.size == (1942, 809)
        first = clip.convert('RGB')
        if passage == 1:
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
        if passage == 1:
            regions = {'gull': (153, 1, 186, 21), 'flock': (204, 17, 267, 28), 'water': (174, 65, 218, 91)}
        else:
            regions = {name: tuple(int(x * size) for x, size in zip(region, phone.size * 2))
                       for name, region in OPENING_MOVEMENT[passage].items()}
        for name, box in regions.items():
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

    for index, passage in enumerate(OPENINGS, 10):
        role, folder, title, movement = OPENINGS[passage]
        gallery = SITE + 'docs/opening-art.html#' + role
        base = f'{PICTURES}opening-milling-table-{passage}'
        recording = f'{PICTURES}{folder}/{passage}-motion.webp'
        page.goto(gallery)
        assert find('#number').inner_text() == f'{index} / 19'
        assert find('#title').inner_text() == title
        before = picture('#before img', base + '-before.jpg?v=20261221')
        still = picture('#after img', base + '-after.jpg?v=20261221')
        assert before != still and before and still
        if passage == 1:
            assert 'three masts' in still and 'spindle' in still
        assert find('#note').inner_text() == still
        press('[data-mode=before]')
        assert find('#motion').is_hidden() and find('#after').is_hidden()
        assert find('#note').inner_text() == before
        press('[data-mode=after]')
        assert find('#before').is_hidden() and find('#motion').inner_text() == 'Play animation'
        press('#motion')
        playing = picture('#after img', recording)
        assert playing.startswith(still + ' ')
        assert all(word in playing.removeprefix(still).lower() for word in movement)
        assert find('#note').inner_text() == playing and find('#motion').inner_text() == 'Show still'
        press('[data-mode=both]')
        assert picture('#before img', base + '-before.jpg?v=20261221') == before
        assert picture('#after img', recording) == playing
        press('#motion')
        assert picture('#after img', base + '-after.jpg?v=20261221') == still
        page.emulate_media(reduced_motion='no-preference')
        page.reload()
        assert picture('#after img', recording) == playing
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function("document.getElementById('motion').textContent === 'Play animation'")
        assert picture('#after img', base + '-after.jpg?v=20261221') == still
        page.route(SITE + recording, lambda route: route.fulfill(content_type='image/webp', body=b''))
        page.reload()  # Force a new request instead of reusing the decoded animation.
        press('#motion')
        find('#motion').wait_for(state='hidden')
        assert picture('#after img', base + '-after.jpg?v=20261221') == still
        page.unroute(SITE + recording)

        press('#play')
        page.wait_for_url(SITE + 'milling-table/#character=' + role, timeout=90000)
        chapter = find('.chapter-view svg.' + folder)
        assert chapter.is_visible()
        if passage == 1:
            assert chapter.locator('.anim-flap').count() == 3
        assert not chapter.locator('[data-animal]').count()
        press('.class-start')
        scene = find('#sheet svg.' + folder)
        scene.wait_for()
        animal = {1: 'gull', 201: 'eagle'}.get(passage)
        if animal:
            assert scene.locator(f'[data-animal={animal}]').is_visible()
        assert not scene.locator('.story-lid, .spindle-turn, .anim-breathe').count()
        press('.folio-open')
        if animal:
            assert find(f'.folio-canvas svg.{folder} [data-animal={animal}]').is_visible()
        press('.folio-close')
        if passage == 201:
            press('#sheet [data-animal=eagle]')
            assert 'Eagle' in find('#animalpop').inner_text()
            press('#animalpop button')
            assert page.evaluate("PROG.chicks.includes('eagle')")

    page.goto(SITE + 'docs/shipyard.html')
    for preference in ('reduce', 'no-preference'):
        page.emulate_media(reduced_motion=preference)
        painting = find('#page .painting')
        assert painting.is_visible()
        assert painting.evaluate('async i => { await i.decode(); return i.src }') == SITE + STILL
    assert not errors, errors
    print(width, 'Milling Table opening galleries, chapters and shipyard passed', flush=True)
    page.close()


if __name__ == '__main__':
    for passage in OPENINGS:
        check_recording(passage)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(browser, 390, 844)
        check(browser, 1366, 768)
        browser.close()
