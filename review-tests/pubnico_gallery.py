"""Compare Émile's gallery pictures with passages 701 and 703 in the game.

Run offline with python3 review-tests/pubnico_gallery.py.
"""
from io import BytesIO
import shutil

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

from milling_motion import SITE, local


def thumbnail(element):
    # Compare the scene, allowing for different scales, compression and birds.
    return Image.open(BytesIO(element.screenshot())).convert('RGB').resize((80, 38))


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce',
                            service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    find = page.locator

    def press(selector):
        button = find(selector)
        if phone:
            button.tap()
        else:
            button.press('Enter')

    game = SITE + 'day-the-soldiers-came/#character=emile'
    page.goto(game, timeout=90000)
    pictures = {}
    for number in (701, 703):
        page.evaluate('n => render(String(n))', number)
        pictures[number] = thumbnail(find('#sheet svg.art').first)

    def compare(number, images):
        assert images.count() == 2
        earlier, updated = images.all()
        for image in (earlier, updated):
            image.evaluate('i => i.decode()')
            assert image.is_visible()
        expected = 'story-1366-before.png' if number == 701 else 'yard-illustration-old.webp'
        assert earlier.get_attribute('src') == 'review-pictures/pubnico/' + expected
        assert earlier.get_attribute('alt') != updated.get_attribute('alt')
        difference = ImageChops.difference(thumbnail(updated), pictures[number])
        assert max(ImageStat.Stat(difference).mean) < 10, (number, width)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    page.goto(SITE + 'docs/opening-art.html#emile')
    assert find('#play').evaluate('a => a.href') == game
    compare(701, find('#gallery img'))
    for side in ('before', 'after'):
        press(f'[data-mode="{side}"]')
        assert find('#gallery img:visible').count() == 1
        assert find('#note').inner_text() == find(f'#{side} img').get_attribute('alt')
    press('[data-mode="both"]')
    press('#prev')
    assert page.url.endswith('#qalipu')
    press('#next')
    compare(701, find('#gallery img'))

    page.goto(SITE + 'docs/character-art.html#fishing')
    assert find('#start').evaluate('a => a.href') == game
    sections = find('#plates section')
    story = sections.filter(has_text='Passage 703')
    compare(703, story.locator('img'))
    # The eagle crosses the upper left of the painting at phone size.
    assert story.locator('figure').evaluate_all("""figures => figures.every(f =>
        f.querySelector('figcaption').getBoundingClientRect().top >=
        f.querySelector('img').getBoundingClientRect().bottom)""")
    assert '701' in sections.filter(has_text='3D interview').inner_text()
    assert sections.filter(has_text='Game cover').locator('img').count() == 2
    for image in find('#plates img').all():
        assert image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href}')
    press('#next')
    find('#plates').get_by_text('Passage 753').wait_for()
    find('#who').select_option('fishing')
    story.wait_for()
    compare(703, story.locator('img'))
    assert not errors, errors
    page.close()
    print(width, 'Émile 701 and 703, navigation, interview and cover passed')


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 1366, 768)
        check(chromium, 390, 844)
        chromium.close()
