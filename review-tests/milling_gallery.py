"""Catch old drawings left in the character gallery after a story is repainted."""
import base64
import shutil

from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(SITE + 'milling-table/#character=angus', timeout=90000)
    pictures = {}
    for passage in (23, 207, 221, 520):
        page.evaluate('id => render(String(id))', passage)
        urls = page.locator('#sheet svg.art image').evaluate_all(
            'images => images.map(image => image.href.baseVal)')
        # A separate image can supply the seal. Compare the main painting itself.
        pictures[passage] = {base64.b64decode(url.split(',', 1)[1]) for url in urls
                             if url.startswith('data:image/webp;base64,')}
    page.goto(SITE + 'docs/character-art.html#croft')
    for key, passage, folder, interview in [
        ('croft', 207, 'angus', 201),
        ('winter', 23, 'hector', 24),
        ('kirsty-door', 23, 'hector', None),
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
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
