"""Catch old drawings left in the character gallery after a story is repainted."""
import base64
import shutil

from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


def check(browser):
    page = browser.new_page(viewport={'width': 390, 'height': 844},
                            is_mobile=True, has_touch=True, reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(SITE + 'milling-table/#character=angus', timeout=90000)
    pictures = {}
    for passage in (23, 207):
        page.evaluate('id => render(String(id))', passage)
        urls = page.locator('#sheet svg.art image').evaluate_all(
            'images => images.map(image => image.href.baseVal)')
        # A separate image can supply the seal. Compare the main painting itself.
        pictures[passage] = {base64.b64decode(url.split(',', 1)[1]) for url in urls
                             if url.startswith('data:image/webp;base64,')}
    page.goto(SITE + 'docs/character-art.html#croft')
    for key, passage, folder in [('croft', 207, 'angus'), ('winter', 23, 'hector'),
                                 ('kirsty-door', 23, 'hector')]:
        page.locator('#who').select_option(key)
        page.wait_for_function('key => location.hash === "#" + key', arg=key)
        section = page.locator('#plates section').first
        section.locator('.sub').get_by_text('Passage ' + str(passage)).wait_for()
        base = f'docs/review-pictures/{folder}/{passage}'
        assert (ROOT / (base + '.webp')).read_bytes() in pictures[passage], key
        for suffix in ('.webp', '-motion.webp'):
            if suffix == '-motion.webp':
                section.locator('.motion-switch').tap()
            image = section.locator('figure').last.locator('img')
            assert image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}') == SITE + base + suffix
        if key != 'kirsty-door':
            assert page.locator('#plates section').last.locator('h2').inner_text() == '3D interview'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        print(key, passage, 'painting, motion and full-size links passed', flush=True)
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium)
        chromium.close()
