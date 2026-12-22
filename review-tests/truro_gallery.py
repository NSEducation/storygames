"""Check the Truro kitchen and window against both Home Front galleries.

Run python3 review-tests/truro_gallery.py offline from the repository root.
"""
import base64
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


GAME = SITE + 'world-war-one/'
OPENING = SITE + 'docs/opening-art.html'
GALLERY = SITE + 'docs/character-art.html'
DIRECTORY = 'docs/review-pictures/truro/'


MOTION = {401: ('steam', 'smoke', 'flicker'), 419: ('sparrow', 'smoke')}


def check_recording(scene):
    # Only the named effects may change. Keep people, clothes, tools, the
    # bicycle, the palm and its reflection pixel-still throughout the loop.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    if scene == 401:
        draw.rectangle((42, 75, 109, 180), 'black')   # Steam from the kettle
        draw.rectangle((148, 23, 197, 112), 'black')  # Train smoke
        draw.ellipse((716, 255, 768, 321), 'black')   # Light inside the lamp
        effects = {'steam': (13, 24, 35, 59), 'smoke': (46, 5, 65, 37), 'lamp': (228, 78, 250, 108)}
    else:
        draw.rectangle((752, 20, 824, 71), 'black')  # Sparrow
        draw.rectangle((794, 21, 847, 99), 'black')  # Chimney smoke
        effects = {'sparrow': (241, 6, 257, 21), 'smoke': (257, 23, 270, 33)}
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
    story = GAME + '#character=home'
    labels = {}

    def press(control):
        if phone:
            control.evaluate("e => e.scrollIntoView({block:'center',behavior:'instant'})")
            control.tap()
        else:
            control.press('Enter')

    def embedded(scene, container):
        art = find(f'{container} svg.art[data-truro="{scene}"]')
        assert art.is_visible() and art.get_attribute('aria-label')
        assert not art.evaluate('e => e.getAnimations({subtree:true}).some(a => a.playState === "running")')
        sources = art.locator('image').evaluate_all('nodes => nodes.map(i => i.href.baseVal)')
        assert (ROOT / DIRECTORY / f'{scene}.webp').read_bytes() in [
            base64.b64decode(src.split(',', 1)[1]) for src in sources if src.startswith('data:image/webp;base64,')]
        if container == '#sheet':
            tips = art.locator('[data-tip]').evaluate_all('els => els.map(e => e.dataset.tip.split("|")[0])')
            expected = ({'Railway yard', 'Kitchen stove', 'Oil lamp', 'Wool cloth', 'Work boots',
                         'Blouse and skirt', 'Button boots', 'Schoolchildren', 'Counting', 'Tea towel'} if scene == 401 else
                        {'Picket fence', 'Telegraph boy’s bicycle', 'Schoolchildren', 'Blouse and skirt',
                         'Button boots', 'Wide hat', 'House sparrow', 'Mayflower', 'Dandelion',
                         'Gate number', 'Telegraph boy', 'Window'})
            assert expected <= set(tips), (scene, expected - set(tips))
        return art.get_attribute('aria-label')

    page.goto(OPENING + '#home')
    press(find('#play'))
    page.wait_for_url(story, timeout=90000)
    chapter = embedded(401, '.chapter-view')
    press(find('.class-start'))
    labels[401] = embedded(401, '#sheet')
    assert labels[401] == chapter
    route = [401, 403, 404, 405, 407, 409, 410, 412, 413, 414, 415, 417, 419]
    for number in route[1:]:
        if page.evaluate('STORY[current].next') == number:
            press(find('#sheet button.primary').filter(has_text='Keep reading'))
        else:
            index = page.evaluate('n => STORY[current].c.findIndex(([, id]) => id === n)', number)
            assert index >= 0
            choice = find('#sheet button.choice').nth(index)
            if number == 419:
                assert 'Wait at home for word' in choice.inner_text()
            press(choice)
    assert page.evaluate('[...trail, current].map(Number)') == route
    labels[419] = 'Updated illustration. ' + embedded(419, '#sheet')

    def picture(image, name):
        url = image.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert url == SITE + DIRECTORY + name + '.webp' and image.is_visible(), url
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        return image.get_attribute('alt')

    def compare(scene, url, selector):
        page.goto(url)
        page.evaluate('document.fonts.ready')
        version = find('meta[name="VERSION"]').get_attribute('content')
        minimum = (1, 16, 0) if scene == 401 else (1, 30, 0)
        assert tuple(map(int, version.split('.'))) >= minimum
        panel = find(selector)
        earlier, updated = panel.locator('img').all()
        button = panel.locator('.motion-switch')
        before = picture(earlier, f'earlier-{scene}')
        assert ('Tom' if scene == 401 else 'fence') in before

        def preview(playing, fallback=False):
            if fallback:
                button.wait_for(state='hidden')
            else:
                button.filter(has_text='Show still' if playing else 'Play animation').wait_for()
                assert button.bounding_box()['height'] >= 44
            alt = picture(updated, str(scene) + ('-motion' if playing else ''))
            if playing:
                assert alt.startswith(labels[scene] + ' ') and all(word in alt.lower() for word in MOTION[scene])
            else:
                assert alt == labels[scene] and alt != before
            if scene == 401:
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

    compare(401, OPENING + '#home', '#gallery')
    assert find('#role option').count() == 19
    for side in ['before', 'after', 'both']:
        press(find(f'[data-mode="{side}"]'))
        assert find('#gallery img:visible').count() == (2 if side == 'both' else 1)
        assert find('#motion').is_visible() == (side != 'before')
        assert find('#note').inner_text() == find('#gallery img:visible').last.get_attribute('alt')
    for step, key in [('prev', 'nurse'), ('next', 'home'), ('next', 'lizzie'), ('prev', 'home')]:
        press(find('#' + step))
        assert page.url == OPENING + '#' + key
        book = SITE + 'words-we-carry/' if key == 'lizzie' else GAME
        assert find('#play').evaluate('a => a.href') == book + '#character=' + key
        page.evaluate('Promise.all(Array.from(document.images, i => i.decode()))')

    compare(419, GALLERY + '#kitchen', '#plates section:nth-of-type(2)')
    assert find('#who option').count() == 60
    assert find('#start').evaluate('a => a.href') == story
    talk, scene, cover = find('#plates section').all()
    assert scene.locator('.sub p').inner_text() == 'Truro · spring 1917 · Passage 419'
    assert scene.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
    assert talk.locator('h2').inner_text() == '3D interview'
    assert talk.locator('.sub p').inner_text() == 'Front room · spring 1916 · Passage 407'
    assert talk.locator('img').last.get_attribute('src') == 'plates/talk-kitchen.webp'
    assert cover.locator('h2').inner_text() == 'Game cover'
    for step, key in [('prev', 'ward1917'), ('next', 'kitchen'), ('next', 'council'), ('prev', 'kitchen')]:
        press(find('#' + step))
        page.wait_for_function('key => document.querySelector("#who").value === key', arg=key)
        page.evaluate('Promise.all(Array.from(document.images, i => i.decode()))')
        assert page.evaluate('Array.from(document.images).every(i => i.alt && i.src === i.parentNode.href)')
    assert not errors, errors
    page.close()
    print(width, 'Home Front 401 and 419, labels, links, playback, reduced motion, fallback and navigation passed')


if __name__ == '__main__':
    for number in (401, 419):
        check_recording(number)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
