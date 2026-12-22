"""Catch old drawings left in the character gallery after a story is repainted."""
import base64
import shutil

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local
from milling_winter import ENVIRONMENT, STILL


KIRSTY_RECORDINGS = (30, 35, 33, 34, 40, 53, 50, 58, 51, 52, 54)


def check_recording(passage):
    # Check that the surroundings move while people and the things they hold stay still.
    def crop(image, region):
        return image.crop(tuple(int(x * size) for x, size in zip(region, image.size * 2)))

    with Image.open(ROOT / f'docs/review-pictures/hector/{passage}-motion.webp') as clip:
        assert clip.size == (1056, 440) and clip.n_frames == 160 and clip.info['loop'] == 0
        first = clip.convert('RGB')
        phone = first.resize((340, 142))
        opening = Image.new('L', phone.size)
        for frame in range(clip.n_frames):
            clip.seek(frame)
            image = clip.convert('RGB')
            assert clip.info['duration'] == 50
            delta = ImageChops.difference(image, first)
            # Resampling can shift a few levels at the edge of a snowy patch.
            for name, region in STILL[passage].items():
                assert max(high for _, high in crop(delta, region).getextrema()) < 8, (passage, frame, name)
            if frame < 40:
                change = ImageChops.difference(image.resize(phone.size), phone)
                opening = ImageChops.lighter(opening, change.convert('L'))
        for name, region in ENVIRONMENT[passage].items():
            assert sum(crop(opening, region).histogram()[8:]) >= 5, (passage, name)


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    page.goto(SITE + 'milling-table/#character=angus', timeout=90000)
    pictures = {}
    for passage in (23, *KIRSTY_RECORDINGS, 207, 221, 520):
        page.evaluate('id => render(String(id))', passage)
        urls = page.locator('#sheet svg.art image').evaluate_all(
            'images => images.map(image => image.href.baseVal)')
        # The game can add an animal separately. Compare the main painting itself.
        pictures[passage] = {base64.b64decode(url.split(',', 1)[1]) for url in urls
                             if url.startswith('data:image/webp;base64,')}
    page.goto(SITE + 'docs/character-art.html#croft')
    for key, passage, folder, interview in [
        ('croft', 207, 'angus', 201),
        ('winter', 23, 'hector', 24),
        ('kirsty-door', 23, 'hector', None),
        ('kirsty-road', 30, 'hector', None),
        ('kirsty-turn', 35, 'hector', None),
        ('kirsty-snowshoes', 33, 'hector', None),
        ('kirsty-potatoes', 34, 'hector', None),
        ('kirsty-words', 40, 'hector', None),
        ('kirsty-children', 53, 'hector', None),
        ('kirsty-doorstep', 50, 'hector', None),
        ('kirsty-welcome', 58, 'hector', None),
        ('kirsty-riverfarm', 51, 'hector', None),
        ('kirsty-gaelic', 52, 'hector', None),
        ('kirsty-winter-words', 54, 'hector', None),
        ('schoolhouse', 221, 'road-train', 224),
        ('ward', 520, 'road-train', 522),
    ]:
        page.locator('#who').select_option(key)
        page.wait_for_function('key => location.hash === "#" + key', arg=key)
        section = page.locator('#plates section').first
        section.locator('.sub').get_by_text('Passage ' + str(passage)).wait_for()
        directory = f'docs/review-pictures/{folder}/'
        base = directory + str(passage)
        assert (ROOT / (base + '.webp')).read_bytes() in pictures[passage], key
        earlier, updated = section.locator('img').all()
        page.evaluate('Promise.all(Array.from(document.images, image => image.decode()))')
        assert page.evaluate('Array.from(document.images).every(i => i.alt && i.src === i.parentNode.href)')
        assert earlier.evaluate('i => i.src') == SITE + directory + f'earlier-{passage}.webp'
        assert updated.evaluate('i => i.src') == SITE + base + '.webp'
        before = earlier.get_attribute('alt').removeprefix('Earlier illustration. ')
        after = updated.get_attribute('alt').removeprefix('Updated illustration. ')
        assert before and after and before != after, key
        button = section.locator('.motion-switch')
        if phone:
            button.tap()
        else:
            button.press('Enter')
        link = updated.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert link == SITE + base + '-motion.webp'
        assert updated.get_attribute('alt').removeprefix('Updated illustration. ').startswith(after + ' ')
        if passage in (33, 50, 58):
            animal = 'moose' if passage == 33 else 'gull'
            assert animal not in after.lower()
            assert animal in updated.get_attribute('alt').lower()
        if passage in (58, 51):
            animal = 'lobster' if passage == 58 else 'beaver'
            assert animal in after.lower()
        if passage == 54:
            assert 'hare' in before.lower() and 'hare' in after.lower()
            assert 'wrist' in after.lower() and 'snowshoes' in after.lower()
        if passage in KIRSTY_RECORDINGS:
            # Start with autoplay and then change the system setting mid-loop.
            page.emulate_media(reduced_motion='no-preference')
            page.reload()
            section.locator('.motion-switch[data-playing]').wait_for()
            page.emulate_media(reduced_motion='reduce')
            section.locator('.motion-switch:not([data-playing])').wait_for()
            assert updated.evaluate('i => i.src === i.parentNode.href && i.src') == SITE + base + '.webp'
            assert updated.get_attribute('alt') == 'Updated illustration. ' + after
            # A failed animation must leave a working full-size still.
            page.route(link, lambda route: route.fulfill(content_type='image/webp', body=b''))
            page.reload()
            button.click()
            button.wait_for(state='detached')
            restored = updated.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
            assert restored == SITE + base + '.webp'
            page.unroute(link)
        if interview:
            last = page.locator('#plates section').last
            assert last.locator('h2').inner_text() == '3D interview'
            assert last.locator('.sub p').inner_text().endswith(f'Passage {interview}')
            assert last.locator('img').last.get_attribute('src') == f'plates/talk-{key}.webp'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        print(width, key, passage, 'painting, motion and full-size links passed', flush=True)
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    for number in KIRSTY_RECORDINGS:
        check_recording(number)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
