"""Compare the World War One title page with all four character galleries.

Run python3 review-tests/chalk_gallery.py from the repository root.
"""
from io import BytesIO
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


GAME = SITE + 'world-war-one/'
GALLERY = SITE + 'docs/character-art.html'
FOLDER = 'review-pictures/chalk/'
ROWS = [
    ('hall1914', 'vimy', 3, 57, 'return'),
    ('office1915', 'somme', 205, 203, 'springhill'),
    ('ward1917', 'nurse', 313, 321, 'return'),
    ('kitchen', 'home', 407, 419, 'truro'),
]


def compare_still(image):
    # Compare the gallery still with the rendered cover, including the lark.
    with Image.open(ROOT / 'docs' / FOLDER / 'cover.webp') as still:
        assert still.size == (1942, 809)
        size = (348, 145)
        diff = ImageChops.difference(still.convert('RGB').resize(size), image.convert('RGB').resize(size))
        assert sum(diff.convert('L').histogram()[40:]) < .03 * size[0] * size[1]


def check_recording():
    # Every pixel outside the sky and water must stay fixed, including the
    # pointing hand, the soldier farther down the trench, and all the gear.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    draw.polygon([(460, 0), (675, 0), (675, 23), (606, 39), (573, 49),
                  (555, 58), (496, 58), (460, 43)], 'black')
    draw.rectangle((450, 420, 497, 437), 'black')
    draw.rectangle((482, 378, 514, 392), 'black')
    draw.rectangle((466, 402, 493, 415), 'black')
    effects = {'skylark': (162, 0, 197, 19), 'clouds': (197, 0, 219, 16),
               'water': (149, 122, 173, 145)}
    with Image.open(ROOT / 'docs' / FOLDER / 'cover-motion.webp') as clip:
        assert clip.size == fixed.size and clip.info['loop'] == 0 and clip.n_frames == 160
        first = clip.convert('RGB')
        compare_still(first)
        reference = first.resize((348, 145))
        opening = Image.new('L', reference.size)
        for frame in range(clip.n_frames):
            clip.seek(frame)
            rgb = clip.convert('RGB')
            assert clip.info['duration'] == 50
            overlap = ImageChops.multiply(ImageChops.difference(first, rgb), fixed).getbbox()
            assert not overlap, (frame, overlap)
            if frame < 40:
                diff = ImageChops.difference(reference, rgb.resize(reference.size))
                opening = ImageChops.lighter(opening, diff.convert('L'))
        for effect, box in effects.items():
            threshold = 40 if effect == 'skylark' else 8
            assert sum(opening.crop(box).histogram()[threshold:]) >= 10, effect


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, has_touch=phone,
                            is_mobile=phone, reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    find = page.locator
    cover = find('#plates section').filter(has_text='Game cover')
    button = cover.locator('.motion-switch')
    updated = cover.locator('img').last

    def press(control):
        if phone:
            control.evaluate("e => e.scrollIntoView({block:'center',behavior:'instant'})")
            control.tap()
        else:
            control.press('Enter')

    def picture(image, file):
        url = image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert url == SITE + 'docs/' + file and image.is_visible(), url
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        alt = image.get_attribute('alt')
        assert alt
        return alt

    page.goto(GALLERY + '#hall1914')
    version = find('meta[name="VERSION"]').get_attribute('content')
    assert tuple(map(int, version.split('.'))) >= (1, 32, 0)
    press(cover.locator('.cover-link'))
    page.wait_for_url(GAME, timeout=90000)
    page.evaluate('document.fonts.ready')
    art = find('.hp-pic svg.art[data-chalk]')
    assert find('#motionBtn').is_disabled()
    assert not art.evaluate('e => e.getAnimations({subtree:true}).some(a => a.playState === "running")')
    page.mouse.move(1, 1)
    label = 'Updated illustration. ' + art.get_attribute('aria-label')
    compare_still(Image.open(BytesIO(art.screenshot())))

    def preview(playing, fallback=False):
        if fallback:
            button.wait_for(state='detached')
        else:
            action = 'Show still' if playing else 'Play animation'
            button.filter(has_text=action).wait_for()
            assert button.bounding_box()['height'] >= 44
            assert button.get_attribute('aria-label') == action + ' for the game cover'
        alt = picture(updated, FOLDER + ('cover-motion.webp' if playing else 'cover.webp'))
        if playing:
            assert alt.startswith(label + ' ') and 'wings' in alt and 'ripples' in alt
        else:
            assert alt == label

    for index, (key, who, interview, passage, folder) in enumerate(ROWS):
        if index:
            press(find('#next'))
        else:
            page.goto(GALLERY + '#' + key)
        page.wait_for_function('k => document.querySelector("#who").value === k', arg=key)
        assert page.url == GALLERY + '#' + key
        assert find('#who option').count() == 54
        assert find('#start').evaluate('a => a.href') == GAME + '#character=' + who
        assert cover.locator('.cover-link').evaluate('a => a.href') == GAME
        talk = find('#plates section').filter(has_text='3D interview')
        assert talk.locator('.sub p').inner_text().endswith(' · Passage ' + str(interview))
        picture(talk.locator('img').first, f'review-pictures/character-talk-{key}.webp')
        picture(talk.locator('img').last, f'plates/talk-{key}.webp')
        story = find('#plates section').filter(has_text='Passage ' + str(passage))
        picture(story.locator('img').first, f'review-pictures/{folder}/earlier-{passage}.webp')
        picture(story.locator('img').last, f'review-pictures/{folder}/{passage}.webp')
        assert cover.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
        earlier = picture(cover.locator('img').first, FOLDER + 'earlier-cover.webp')
        assert 'One soldier points across the duckboards' in earlier
        preview(False)
        press(button)
        preview(True)
        assert find('#plates .motion-switch[data-playing]').count() == 1
        press(button)
        preview(False)

    page.emulate_media(reduced_motion='no-preference')
    page.reload()
    for playing in (True, False):
        if not playing:
            page.emulate_media(reduced_motion='reduce')
        preview(playing)
        assert find('#plates .motion-switch[data-playing]').count() == (2 if playing else 0)
        first = updated.screenshot()
        page.wait_for_timeout(720)
        assert (updated.screenshot() != first) == playing, (width, playing)

    # A broken title clip should revert to the still and leave the story running.
    page.emulate_media(reduced_motion='no-preference')
    broken = SITE + 'docs/' + FOLDER + 'cover-motion.webp'
    page.route(broken, lambda route: route.fulfill(content_type='image/webp', body=b''))
    page.reload()
    preview(False, fallback=True)
    picture(story.locator('img').last, 'review-pictures/truro/419-motion.webp')
    page.unroute(broken)
    assert not errors, errors
    page.close()
    print(width, 'four shared covers, links, interviews, passages, motion and fallback passed')


if __name__ == '__main__':
    check_recording()
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
