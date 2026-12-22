"""Check the shared title and Ruth’s first catch in What the Box Remembers.

Run python3 review-tests/first_catch_gallery.py from the repository root.
"""
import base64
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


GALLERY = SITE + 'docs/character-art.html'
GAME = SITE + 'what-the-box-remembers/'
DIRECTORY = 'docs/review-pictures/first-catch/'
ROWS = [('meetinghouse', 'sam'), ('office', 'isaac'), ('hall', 'ruth')]


def check_recording(scene):
    # Keep everyone, their clothes, hands, box, fishing gear and fish still through the loop.
    # Mark only the parts of the recording where the surroundings move.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    if scene == 'cover':
        size = (348, 145)
        draw.rectangle((881, 12, 1055, 80), 'black')    # Gull
        draw.rectangle((870, 152, 1055, 290), 'black')  # Water
        draw.rectangle((910, 291, 1055, 349), 'black')
        draw.rectangle((833, 382, 884, 434), 'black')   # Glint on the stone
        effects = {'gull': (284, 0, 348, 32), 'water': (286, 47, 348, 118),
                   'glint': (273, 124, 294, 145)}
    else:
        size = (340, 142)
        draw.rectangle((858, 34, 995, 133), 'black')   # Heron
        draw.rectangle((835, 242, 1055, 284), 'black')  # Water
        draw.rectangle((865, 285, 1055, 345), 'black')
        draw.rectangle((913, 346, 1055, 439), 'black')
        draw.rectangle((460, 412, 597, 439), 'black')   # Rings below the catch
        effects = {'heron': (268, 7, 325, 50), 'water': (270, 75, 340, 142),
                   'rings': (144, 132, 194, 142)}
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
              for scene, title in [('cover', 'Game cover'), ('519', 'Passage 519')]}
    labels = {}

    def press(control):
        if phone:
            control.evaluate("e => e.scrollIntoView({block:'center',behavior:'instant'})")
            control.tap()
        else:
            control.press('Enter')

    def row(key):
        page.wait_for_function('key => document.querySelector("#who").value === key', arg=key)
        assert page.url == GALLERY + '#' + key

    def game_image(scene):
        art = find(f'#sheet svg.art[data-catch="{scene}"]')
        labels[scene] = 'Updated illustration. ' + art.get_attribute('aria-label')
        tips = art.locator('[data-tip]').evaluate_all(
            'nodes => nodes.map(node => node.dataset.tip.split("|")[0])')
        assert not art.locator('[data-tip-off]').count()
        assert not art.evaluate('e => e.getAnimations({subtree:true}).some(a => a.playState === "running")')
        sources = art.locator('image').evaluate_all('nodes => nodes.map(i => i.href.baseVal)')
        assert (ROOT / DIRECTORY / f'{scene}.webp').read_bytes() in [
            base64.b64decode(src.split(',', 1)[1]) for src in sources if src.startswith('data:image/webp;base64,')]
        if scene == 'cover':
            assert art.locator('[data-glint="g1"]').is_visible()
            assert {'Hannah', 'Isaac', 'Ruth', 'Pine box', 'Seaview'} <= set(tips)
        else:
            assert {'Fishing', 'Ruth’s hand line', 'Grandpa’s hand line'} <= set(tips)
            assert art.locator('[data-animal="heron"]').is_visible()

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
        if playing:
            assert alt.startswith(labels[scene] + ' ')
            assert ('stone' if scene == 'cover' else 'heron') in alt
        else:
            # The game adds the interactive heron over the still painting.
            assert alt == labels[scene].split(' A heron')[0]
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    page.goto(GALLERY + '#hall')
    row('hall')
    press(panels['cover'].locator('.cover-link'))
    page.wait_for_url(GAME, timeout=90000)
    game_image('cover')
    page.goto(GALLERY + '#hall')
    press(find('#start'))
    page.wait_for_url(GAME + '#character=ruth', timeout=90000)
    press(find('.class-start').first)
    press(find('#sheet button.choice').filter(has_text='Reel it in slowly'))
    assert page.evaluate('[...trail, current].map(Number)') == [501, 519]
    game_image('519')

    for key, who in ROWS:
        page.goto(GALLERY + '#' + key)
        row(key)
        assert find('#start').evaluate('a => a.href') == GAME + '#character=' + who
        assert panels['cover'].locator('.cover-link').evaluate('a => a.href') == GAME
        if key == 'hall':
            talk = find('#plates section').filter(has_text='3D interview')
            assert 'August 1964 · Passage 509' in talk.inner_text()
            assert talk.locator('img').last.get_attribute('src') == 'plates/talk-hall.webp'
            assert 'July 1964 · Passage 519' in panels['519'].inner_text()
        for scene in (panels if key == 'hall' else ['cover']):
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
    page.reload()
    row('hall')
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
    print(width, 'three covers, Ruth 519, links, playback, reduced motion and fallback passed')


if __name__ == '__main__':
    for scene in ['cover', '519']:
        check_recording(scene)
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
