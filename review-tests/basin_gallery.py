"""Check the shared title and Muin's packing scene in The Day the Soldiers Came.

Run python3 review-tests/basin_gallery.py from the repository root.
"""
import base64
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


GALLERY = SITE + 'docs/character-art.html'
GAME = SITE + 'day-the-soldiers-came/'
DIRECTORY = 'docs/review-pictures/basin/'
ROWS = [('shore', 'anne'), ('harvest', 'pierre'), ('river', 'qalipu'), ('fishing', 'emile')]


def check_recording(scene):
    # Keep everyone, their clothes, hands and the bark still through the loop.
    # Mark only the parts of the recording where the surroundings move.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    if scene == 'cover':
        size = (348, 145)
        draw.rectangle((408, 0, 1055, 85), 'black')    # Gull
        draw.rectangle((760, 307, 1055, 399), 'black')  # Water, bottle and glint
        effects = {'gull': (149, 4, 227, 25), 'ripples': (252, 106, 292, 121),
                   'bottle': (295, 108, 309, 122), 'glint': (300, 111, 304, 119)}
    else:
        size = (340, 142)
        draw.rectangle((820, 0, 1055, 85), 'black')      # Birds in the distance
        draw.rectangle((919, 201, 1055, 257), 'black')   # Water
        draw.rectangle((951, 243, 1006, 339), 'black')   # Rushes by the bank
        effects = {'birds': (265, 4, 338, 26), 'ripples': (298, 65, 340, 79),
                   'rushes': (306, 84, 324, 107)}
    base = ROOT / DIRECTORY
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
            difference = ImageChops.difference(first, rgb)
            overlap = ImageChops.multiply(difference, fixed).getbbox()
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
    panels = {scene: find('#plates section').filter(has_text=title)
              for scene, title in [('cover', 'Game cover'), ('503', 'Passage 503')]}
    labels = {}

    def press(control):
        control.tap() if phone else control.press('Enter')

    def row(key):
        page.wait_for_function('key => document.querySelector("#who").value === key', arg=key)
        assert page.url == GALLERY + '#' + key

    def game_image(scene):
        art = find(f'#sheet svg.art[data-basin="{scene}"]')
        labels[scene] = 'Updated illustration. ' + art.get_attribute('aria-label')
        tips = art.locator('[data-tip]').evaluate_all(
            'nodes => nodes.map(node => node.dataset.tip.split("|")[0])')
        assert len(set(tips)) == (4 if scene == 'cover' else 5)
        assert not art.locator('[data-tip-off]').count()
        assert not art.evaluate('e => e.getAnimations({subtree:true}).some(a => a.playState === "running")')
        sources = art.locator('image').evaluate_all('nodes => nodes.map(i => i.href.baseVal)')
        assert (ROOT / DIRECTORY / f'{scene}.webp').read_bytes() in [
            base64.b64decode(src.split(',', 1)[1]) for src in sources if src.startswith('data:image/webp;base64,')]
        if scene == 'cover':
            assert art.locator('[data-glint="g9"]').is_visible()
            assert art.locator('.basin-bottle').is_visible()

    def picture(img, file):
        url = img.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert url == SITE + DIRECTORY + file and img.is_visible(), url
        return img.get_attribute('alt')

    def preview(scene, playing, fallback=False):
        panel = panels[scene]
        button = panel.locator('.motion-switch')
        if fallback:
            button.wait_for(state='detached')
        else:
            label = 'Show still' if playing else 'Play animation'
            button.filter(has_text=label).wait_for()
            assert button.bounding_box()['height'] >= 44
            if scene == 'cover':
                assert button.get_attribute('aria-label') == label + ' for the game cover'
        img = panel.locator('img').last
        alt = picture(img, scene + ('-motion.webp' if playing else '.webp'))
        assert (alt.startswith(labels[scene] + ' ') if playing else alt == labels[scene])
        if scene == 'cover' and playing:
            assert 'bottle' in alt
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    page.goto(GALLERY + '#river')
    assert find('#who option').evaluate_all('opts => opts.slice(5,9).map(o => o.value)') == [
        key for key, _ in ROWS]
    press(panels['cover'].locator('.cover-link'))
    page.wait_for_url(GAME, timeout=90000)
    game_image('cover')
    press(find('.hp-play:not(.place-go)').first)
    press(find('button.primary').filter(has_text='Play as Muin'))
    press(find('#sheet button.choice').filter(has_text='Help Nukumi'))
    game_image('503')

    page.goto(GALLERY + '#shore')
    for key, who in ROWS:
        if key != 'shore':
            press(find('#next'))
        row(key)
        assert find('#start').evaluate('a => a.href') == GAME + '#character=' + who
        assert panels['cover'].locator('.cover-link').evaluate('a => a.href') == GAME
        if key == 'river':
            talk = find('#plates section').filter(has_text='3D interview')
            assert 'a September night, 1755 · Passage 501' in talk.inner_text()
            assert talk.locator('img').last.get_attribute('src') == 'plates/talk-river.webp'
            assert 'night' not in panels['503'].inner_text()
        for scene in (panels if key == 'river' else ['cover']):
            panel = panels[scene]
            assert panel.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
            earlier = picture(panel.locator('img').first, f'earlier-{scene}.webp')
            assert earlier.startswith('Earlier illustration. ')
            assert earlier.split('. ', 1)[1] != labels[scene].split('. ', 1)[1]
            preview(scene, False)
            press(panel.locator('.motion-switch'))
            preview(scene, True)
            assert find('#plates .motion-switch[data-playing]').count() == 1
            press(panel.locator('.motion-switch'))
            preview(scene, False)

    page.emulate_media(reduced_motion='no-preference')
    press(find('#prev'))
    row('river')
    for playing in [True, False]:
        if not playing:
            page.emulate_media(reduced_motion='reduce')
        for scene, panel in panels.items():
            preview(scene, playing)
            img = panel.locator('img').last
            first = img.screenshot()
            page.wait_for_timeout(720)
            assert (img.screenshot() != first) == playing, (width, scene, playing)

    # A broken animation should restore its own still and leave the other
    # recording playing. Reload to avoid reusing a decoded image.
    page.emulate_media(reduced_motion='no-preference')
    for broken in panels:
        url = SITE + DIRECTORY + broken + '-motion.webp'
        page.route(url, lambda r: r.fulfill(content_type='image/webp', body=b''))
        page.reload()
        for scene in panels:
            preview(scene, scene != broken, fallback=scene == broken)
        page.unroute(url)
    assert not errors, errors
    page.close()
    print(width, 'four covers, Muin 503, links, playback, reduced motion and fallback passed')


if __name__ == '__main__':
    for scene in ['cover', '503']:
        check_recording(scene)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
