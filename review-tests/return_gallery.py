"""Offline gallery check for the Middleton platform and the receiving tent.

Run python3 review-tests/return_gallery.py from the repository root.
"""
from io import BytesIO
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local
from war_playback import recording_frames


GAME = SITE + 'world-war-one/'
GALLERY = SITE + 'docs/character-art.html'
DIRECTORY = 'docs/review-pictures/return/'
ROUTES = {
    57: [1, 4, 7, 8, 9, 10, 13, 14, 16, 17, 18, 20, 21, 22, 25, 26, 28, 29,
         32, 34, 35, 37, 38, 39, 41, 42, 44, 45, 48, 50, 54, 61, 57],
    321: [301, 303, 304, 305, 307, 308, 310, 311, 313, 314, 316, 317, 318, 320, 321]
}
MOTION = {57: ('steam', 'smoke', 'sparrow'), 321: ('rain', 'rook', 'flag', 'ripples')}


def check_gallery_options(page):
    # The gallery appends one option per entry, grouped by game in reading order.
    ids = page.evaluate('art.map(row => row.id)')
    values = page.locator('#who option').evaluate_all('options => options.map(o => o.value)')
    assert len(ids) >= 135 and len(set(ids)) == len(ids), ids
    assert values == ids, (values, ids)


def compare_still(scene, image):
    # The gallery still includes the details drawn over the painting in the book.
    with Image.open(ROOT / DIRECTORY / f'{scene}.webp') as still:
        assert still.size == (1942, 809)
        size = (340, 142)
        diff = ImageChops.difference(still.convert('RGB').resize(size), image.convert('RGB').resize(size))
        assert sum(diff.convert('L').histogram()[40:]) < .03 * size[0] * size[1], scene


def check_recording(scene):
    # Only the sky, rain, flag, puddle and steam can change. Keep the people,
    # stretcher, clothes, map, and every other pixel fixed throughout the loop.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    if scene == 57:
        draw.rectangle((136, 22, 240, 107), 'black')
        draw.rectangle((180, 216, 232, 272), 'black')
        draw.rectangle((241, 12, 305, 60), 'black')
        effects = {'steam': (58, 72, 83, 88), 'smoke': (41, 7, 77, 34), 'sparrow': (79, 3, 99, 21)}
    else:
        draw.polygon([(748, 0), (1056, 0), (1056, 300), (890, 265), (811, 225)], 'black')
        draw.rectangle((881, 341, 1055, 424), 'black')
        effects = {'flag': (264, 11, 288, 32), 'rain': (261, 50, 340, 73),
                   'rook': (298, 0, 338, 23), 'ripples': (282, 110, 340, 138)}
    with Image.open(ROOT / DIRECTORY / f'{scene}-motion.webp') as clip:
        assert clip.size == fixed.size
        first = clip.convert('RGB')
        compare_still(scene, first)
        reference = first.resize((340, 142))
        opening = Image.new('L', reference.size)
        for frame, rgb in recording_frames(scene, clip):
            overlap = ImageChops.multiply(ImageChops.difference(first, rgb), fixed).getbbox()
            assert not overlap, (scene, frame, overlap)
            if frame < 40:
                diff = ImageChops.difference(reference, rgb.resize(reference.size))
                opening = ImageChops.lighter(opening, diff.convert('L'))
        for effect, box in effects.items():
            # In the sky, rain alone must not pass the flag or bird checks.
            threshold = 50 if effect in ('rook', 'flag') else 8
            assert sum(opening.crop(box).histogram()[threshold:]) >= 10, (scene, effect)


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
        if phone:
            control.evaluate("e => e.scrollIntoView({block:'center',behavior:'instant'})")
            control.tap()
        else:
            control.press('Enter')

    def play(scene, key):
        press(find('#start'))
        page.wait_for_url(GAME + '#character=' + key, timeout=90000)
        press(find('.class-start'))
        for number in ROUTES[scene][1:]:
            if page.evaluate('STORY[current].next') == number:
                press(find('#sheet button.primary').filter(has_text='Keep reading'))
            else:
                index = page.evaluate('n => STORY[current].c.findIndex(([, id]) => id === n)', number)
                assert index >= 0
                press(find('#sheet button.choice').nth(index))
        assert page.evaluate('[...trail, current].map(Number)') == ROUTES[scene]
        art = find(f'#sheet svg.art[data-station="{scene}"]')
        assert art.is_visible()
        assert not art.evaluate('e => e.getAnimations({subtree:true}).some(a => a.playState === "running")')
        page.mouse.move(1, 1)
        find('#toast').wait_for(state='hidden')
        art.evaluate("e => e.scrollIntoView({block:'center',behavior:'instant'})")
        compare_still(scene, Image.open(BytesIO(art.screenshot())))
        return 'Updated illustration. ' + art.get_attribute('aria-label')

    def picture(image, file):
        url = image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert url == SITE + 'docs/' + file and image.is_visible(), url
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        return image.get_attribute('alt')

    def compare(scene, section, key, interview, place):
        url = GALLERY + '#' + section
        page.goto(url)
        label = play(scene, key)
        page.goto(url)
        page.evaluate('document.fonts.ready')
        version = find('meta[name="VERSION"]').get_attribute('content')
        assert tuple(map(int, version.split('.'))) >= (1, 31, 0)
        check_gallery_options(page)
        assert find('#start').evaluate('a => a.href') == GAME + '#character=' + key
        talk, panel, cover = find('#plates section').all()
        assert talk.locator('h2').inner_text() == '3D interview'
        assert talk.locator('.sub p').inner_text() == interview
        picture(talk.locator('img').first, f'review-pictures/character-talk-{section}.webp')
        picture(talk.locator('img').last, f'plates/talk-{section}.webp')
        assert cover.locator('h2').inner_text() == 'Game cover'
        picture(cover.locator('img').first, 'review-pictures/chalk/earlier-cover.webp')
        picture(cover.locator('img').last, 'review-pictures/chalk/cover.webp')
        assert panel.locator('.sub p').inner_text() == f'{place} · Passage {scene}'
        assert panel.locator('.note').inner_text().endswith('?')
        assert panel.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
        earlier, updated = panel.locator('img').all()
        button = panel.locator('.motion-switch')
        before = picture(earlier, f'review-pictures/return/earlier-{scene}.webp')
        assert ('platform' if scene == 57 else 'stretcher') in before

        def preview(playing, fallback=False):
            if fallback:
                button.wait_for(state='hidden')
            else:
                button.filter(has_text='Show still' if playing else 'Play animation').wait_for()
                assert button.bounding_box()['height'] >= 44
            file = str(scene) + ('-motion' if playing else '')
            alt = picture(updated, f'review-pictures/return/{file}.webp')
            if playing:
                assert alt.startswith(label + ' ') and all(word in alt.lower() for word in MOTION[scene])
            else:
                assert alt == label and alt != before

        preview(False)
        press(button)
        preview(True)
        press(button)
        preview(False)
        page.emulate_media(reduced_motion='no-preference')
        page.reload()
        for playing in [True, False]:
            if not playing:
                page.emulate_media(reduced_motion='reduce')
            preview(playing)
            first = updated.screenshot()
            page.wait_for_timeout(720)
            assert (updated.screenshot() != first) == playing, (width, scene, playing)

        # A broken animation restores the still with its own link and description.
        page.emulate_media(reduced_motion='no-preference')
        broken = SITE + DIRECTORY + f'{scene}-motion.webp'
        page.route(broken, lambda r: r.fulfill(content_type='image/webp', body=b''))
        page.reload()
        preview(False, fallback=True)
        page.unroute(broken)
        page.emulate_media(reduced_motion='reduce')
        page.reload()
        preview(False)

    compare(57, 'hall1914', 'vimy', 'Middleton · March 1916 · Passage 3', 'Middleton · spring 1919')
    compare(321, 'ward1917', 'nurse', 'Surgical ward · fall 1916 · Passage 313', 'Behind Ypres · fall 1917')
    for step, key in [('prev', 'office1915'), ('prev', 'hall1914'), ('next', 'office1915'),
                      ('next', 'ward1917'), ('next', 'kitchen')]:
        press(find('#' + step))
        page.wait_for_function('key => document.querySelector("#who").value === key', arg=key)
        page.evaluate('Promise.all(Array.from(document.images, i => i.decode()))')
        assert page.evaluate('Array.from(document.images).every(i => i.alt && i.src === i.parentNode.href)')
    assert not errors, errors
    page.close()
    print(width, 'Middleton and Ypres routes, galleries, playback, reduced motion, fallback and navigation passed')


if __name__ == '__main__':
    for number in ROUTES:
        check_recording(number)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
