"""Check the Springhill street and pithead against the two Somme galleries.

Run python3 review-tests/springhill_gallery.py offline from the repository root.
"""
import base64
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


GAME = SITE + 'world-war-one/'
OPENING = SITE + 'docs/opening-art.html'
GALLERY = SITE + 'docs/character-art.html'
DIRECTORY = 'docs/review-pictures/springhill/'


def check_recording(scene):
    # Only the birds and chimney smoke can move. Keep the whole crowd,
    # instruments, paper, thrown cap, cane, clothes and pie basket still.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    if scene == 201:
        draw.rectangle((221, 0, 287, 52), 'black')   # Sparrow
        draw.rectangle((596, 4, 698, 75), 'black')   # Crow
        draw.rectangle((413, 0, 517, 99), 'black')  # Smoke
        effects = {'sparrow': (68, 0, 95, 21), 'crow': (189, 0, 226, 30), 'smoke': (130, 0, 162, 36)}
    else:
        draw.rectangle((688, 0, 762, 50), 'black')   # Sparrow
        draw.rectangle((644, 0, 723, 99), 'black')  # Smoke
        effects = {'sparrow': (222, 0, 248, 16), 'smoke': (209, 16, 231, 33)}
    base = ROOT / DIRECTORY
    size = (340, 142)  # Reading size in the book on a 390 px phone
    with Image.open(base / f'{scene}.webp') as painting, Image.open(base / f'{scene}-motion.webp') as clip:
        assert clip.size == fixed.size and clip.info['loop'] == 0 and clip.n_frames == 160
        first = clip.convert('RGB')
        reference = first.resize(size)
        diff = ImageChops.difference(reference, painting.convert('RGB').resize(size))
        assert sum(diff.convert('L').histogram()[40:]) < .03 * size[0] * size[1]
        opening = Image.new('L', size)
        for frame in range(clip.n_frames):
            clip.seek(frame)
            rgb = clip.convert('RGB')
            assert clip.info['duration'] == 50
            overlap = ImageChops.multiply(ImageChops.difference(first, rgb), fixed).getbbox()
            assert not overlap, (scene, frame, overlap)
            if frame < 40:
                diff = ImageChops.difference(reference, rgb.resize(size))
                opening = ImageChops.lighter(opening, diff.convert('L'))
        for effect, box in effects.items():
            assert sum(opening.crop(box).histogram()[8:]) >= 10, (scene, effect)


def check(browser, width, height):
    phone = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height}, has_touch=phone,
                            is_mobile=phone, reduced_motion='reduce', service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    find = page.locator
    story = GAME + '#character=somme'
    labels = {}

    def press(control):
        if phone:
            control.evaluate("e => e.scrollIntoView({block:'center',behavior:'instant'})")
            control.tap()
        else:
            control.press('Enter')

    def embedded(scene, container):
        art = find(f'{container} svg.art[data-spring="{scene}"]')
        assert art.is_visible() and art.get_attribute('aria-label')
        assert not art.evaluate('e => e.getAnimations({subtree:true}).some(a => a.playState === "running")')
        sources = art.locator('image').evaluate_all('nodes => nodes.map(i => i.href.baseVal)')
        assert (ROOT / DIRECTORY / f'{scene}.webp').read_bytes() in [
            base64.b64decode(src.split(',', 1)[1]) for src in sources if src.startswith('data:image/webp;base64,')]
        if container == '#sheet':
            tips = art.locator('[data-tip]').evaluate_all('els => els.map(e => e.dataset.tip.split("|")[0])')
            common = {'Pithead', 'Wool cloth', 'Work boots', 'Felt hat', 'Flat cap', 'Blouse and skirt',
                      'Button boots', 'Wide hat', 'House sparrow'}
            assert common <= set(tips)
            if scene == 201:
                assert {'Wagon', 'Schoolchildren'} <= set(tips)
                assert art.locator('[data-animal="crow"]').is_visible()
            else:
                assert {'Mr. Jenkins', 'Mr. MacPherson', 'Mrs. Doucette'} <= set(tips)
                assert not art.locator('[data-animal]').count()
        return art.get_attribute('aria-label')

    page.goto(OPENING + '#somme')
    press(find('#play'))
    page.wait_for_url(story, timeout=90000)
    chapter = embedded(201, '.chapter-view')
    press(find('.class-start'))
    labels[201] = embedded(201, '#sheet')
    assert labels[201] == chapter
    press(find('#sheet button.choice').filter(has_text='Listen to the old miners'))
    assert page.evaluate('[...trail, current].map(Number)') == [201, 203]
    labels[203] = 'Updated illustration. ' + embedded(203, '#sheet')

    def picture(image, name):
        url = image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert url == SITE + DIRECTORY + name + '.webp' and image.is_visible(), url
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        return image.get_attribute('alt')

    def compare(scene, url, selector):
        page.goto(url)
        page.evaluate('document.fonts.ready')
        version = find('meta[name="VERSION"]').get_attribute('content')
        minimum = (1, 15, 0) if scene == 201 else (1, 29, 0)
        assert tuple(map(int, version.split('.'))) >= minimum
        panel = find(selector)
        earlier, updated = panel.locator('img').all()
        button = panel.locator('.motion-switch')
        before = picture(earlier, f'earlier-{scene}')
        assert ('wagon' if scene == 201 else 'row of houses') in before

        def preview(playing, fallback=False):
            if fallback:
                button.wait_for(state='hidden')
            else:
                button.filter(has_text='Show still' if playing else 'Play animation').wait_for()
                assert button.bounding_box()['height'] >= 44
            alt = picture(updated, str(scene) + ('-motion' if playing else ''))
            if playing:
                assert alt.startswith(labels[scene] + ' ') and 'sparrow' in alt and 'Smoke' in alt
            else:
                assert alt == labels[scene] and alt != before
            if scene == 201:
                assert find('#note').inner_text() == alt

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

        # A failed animation should restore the painting, its direct link and its description.
        page.emulate_media(reduced_motion='no-preference')
        broken = SITE + DIRECTORY + f'{scene}-motion.webp'
        page.route(broken, lambda r: r.fulfill(content_type='image/webp', body=b''))
        page.reload()
        preview(False, fallback=True)
        page.unroute(broken)
        page.emulate_media(reduced_motion='reduce')
        page.reload()
        preview(False)

    compare(201, OPENING + '#somme', '#gallery')
    assert find('#role option').count() == 19
    for side in ['before', 'after', 'both']:
        press(find(f'[data-mode="{side}"]'))
        assert find('#gallery img:visible').count() == (2 if side == 'both' else 1)
        assert find('#motion').is_visible() == (side != 'before')
        assert find('#note').inner_text() == find('#gallery img:visible').last.get_attribute('alt')
    for step, key in [('prev', 'vimy'), ('next', 'somme'), ('next', 'nurse'), ('prev', 'somme')]:
        press(find('#' + step))
        assert page.url == OPENING + '#' + key
        assert find('#play').evaluate('a => a.href') == GAME + '#character=' + key
        page.evaluate('Promise.all(Array.from(document.images, i => i.decode()))')

    compare(203, GALLERY + '#office1915', '#plates section:first-of-type')
    assert find('#start').evaluate('a => a.href') == story
    scene, talk, cover = find('#plates section').all()
    assert scene.locator('.sub p').inner_text() == 'Springhill · August 5, 1914 · Passage 203'
    assert scene.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
    assert talk.locator('h2').inner_text() == '3D interview'
    assert talk.locator('.sub p').inner_text() == 'Amherst recruiting office · November 1914 · Passage 205'
    assert talk.locator('img').last.get_attribute('src') == 'plates/talk-office1915.webp'
    assert cover.locator('h2').inner_text() == 'Game cover'
    for step, key in [('prev', 'hall1914'), ('next', 'office1915'), ('next', 'ward1917'), ('prev', 'office1915')]:
        press(find('#' + step))
        page.wait_for_function('key => document.querySelector("#who").value === key', arg=key)
        page.evaluate('Promise.all(Array.from(document.images, i => i.decode()))')
        assert page.evaluate('Array.from(document.images).every(i => i.alt && i.src === i.parentNode.href)')
    assert not errors, errors
    page.close()
    print(width, 'Somme 201 and 203, labels, links, playback, reduced motion, fallback and navigation passed')


if __name__ == '__main__':
    for number in (201, 203):
        check_recording(number)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
