"""Check the ticket and the conscription order in What the Box Remembers.

Run python3 review-tests/ticket_order_gallery.py from the repository root.
"""
import base64
import hashlib
import shutil

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from milling_motion import ROOT, SITE, local


GALLERY = SITE + 'docs/character-art.html'
GAME = SITE + 'what-the-box-remembers/'
DIRECTORY = 'docs/review-pictures/ticket-order/'
# SHA-256 of all 160 composited RGBA frames from the original eight-second recording.
TICKET_PLAYBACK = '73af4312d284cdd81bc139d6e72c896a968fd0d43b917b082c20dfe6f1b98f96'
ROWS = {
    'meetinghouse': ('sam', [1, 2, 4, 7, 12, 20, 26, 27, 29, 31, 34, 35]),
    'office': ('isaac', [201, 205, 227]),
}


def check_recording(scene):
    # Exclude only the parts of the landscape where there is motion.
    # Clothes, faces, hands and the two papers should stay pixel-identical.
    fixed = Image.new('RGB', (1056, 440), 'white')
    draw = ImageDraw.Draw(fixed)
    size = (340, 142)
    if scene == 35:
        draw.rectangle((0, 19, 270, 224), 'black')       # Snow
        draw.rectangle((274, 0, 322, 26), 'black')      # Chimney smoke
        draw.rectangle((878, 175, 1002, 235), 'black')  # Water
        effects = {'snow': (1, 5, 82, 82), 'smoke': (86, 0, 110, 10),
                   'ripples': (285, 53, 324, 78)}
    else:
        draw.rectangle((126, 64, 370, 105), 'black')    # Gull
        draw.rectangle((164, 112, 259, 192), 'black')   # Chimney smoke
        draw.rectangle((231, 260, 306, 291), 'black')   # Water, clear of the letter
        effects = {'gull': (42, 15, 120, 35), 'smoke': (48, 36, 84, 63),
                   'ripples': (71, 83, 103, 93)}
    base = ROOT / DIRECTORY
    with Image.open(base / f'{scene}.webp') as painting, Image.open(base / f'{scene}-motion.webp') as clip:
        assert clip.size == fixed.size and clip.info['loop'] == 0
        assert clip.n_frames == (80 if scene == 35 else 160)
        if scene == 35:
            assert clip.info['background'] == (0, 0, 0, 0)
            playback = hashlib.sha256()
        first = clip.convert('RGB')
        reference = first.resize(size)
        diff = ImageChops.difference(reference, painting.convert('RGB').resize(size))
        assert sum(diff.convert('L').histogram()[40:]) < .03 * size[0] * size[1]
        opening = Image.new('L', size)
        # Play the ticket’s four-second cycle twice to cover the original eight seconds.
        for frame in range(160):
            index = frame % clip.n_frames
            clip.seek(index)
            rgb = clip.convert('RGB')
            assert clip.info['duration'] == 50
            if scene == 35:
                assert clip.info['timestamp'] == index * 50, (scene, frame)
                playback.update(clip.convert('RGBA').tobytes())
            difference = ImageChops.difference(first, rgb)
            overlap = ImageChops.multiply(difference, fixed).getbbox()
            assert not overlap, (scene, frame, overlap)
            if frame < 40:
                diff = ImageChops.difference(reference, rgb.resize(size))
                opening = ImageChops.lighter(opening, diff.convert('L'))
        if scene == 35:
            assert playback.hexdigest() == TICKET_PLAYBACK, scene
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

    def press(control):
        if phone:
            control.evaluate("e => e.scrollIntoView({block:'center',behavior:'instant'})")
            control.tap()
        else:
            control.press('Enter')

    def row(key):
        page.wait_for_function('key => document.querySelector("#who").value === key', arg=key)
        assert page.url == GALLERY + '#' + key

    def play(who, path):
        link = GAME + '#character=' + who
        assert find('#start').evaluate('a => a.href') == link
        press(find('#start'))
        page.wait_for_url(link, timeout=90000)
        press(find('.class-start').first)
        for target in path[1:]:
            if page.evaluate('STORY[current].next') == target:
                press(find('#sheet button.primary').filter(has_text='Keep reading'))
            else:
                index = page.evaluate('t => STORY[current].c.findIndex(([, n]) => +n === t)', target)
                assert index >= 0, target
                press(find('#sheet .choices button.choice').nth(index))
        assert page.evaluate('[...trail, current].map(Number)') == path
        scene = path[-1]
        art = find(f'#sheet svg.art[data-paper="{scene}"]')
        assert art.is_visible()
        assert not art.evaluate('e => e.getAnimations({subtree:true}).some(a => a.playState === "running")')
        tips = art.locator('[data-tip]').evaluate_all(
            'nodes => nodes.map(node => node.dataset.tip.split("|")[0])')
        assert len(set(tips)) == (8 if scene == 35 else 3)
        assert ('Ticket for Sierra Leone' if scene == 35 else 'Order to report') in tips
        assert not art.locator('[data-tip-off]').count()
        files = art.locator('image').evaluate_all('nodes => nodes.map(i => i.href.baseVal)')
        assert (ROOT / DIRECTORY / f'{scene}.webp').read_bytes() in [
            base64.b64decode(src.split(',', 1)[1]) for src in files if src.startswith('data:image/webp;base64,')]
        return 'Updated illustration. ' + art.get_attribute('aria-label')

    def picture(img, file):
        url = img.evaluate('async i => {await i.decode(); return i.src === i.parentNode.href && i.src}')
        assert url == SITE + DIRECTORY + file and img.is_visible(), url
        return img.get_attribute('alt')

    def preview(playing, fallback=False):
        if fallback:
            button.wait_for(state='detached')
        else:
            label = 'Show still' if playing else 'Play animation'
            button.filter(has_text=label).wait_for()
            assert button.bounding_box()['height'] >= 44
        alt = picture(image, f'{scene}-motion.webp' if playing else f'{scene}.webp')
        if playing:
            assert alt.startswith(description + ' ') and 'smoke' in alt.lower()
        else:
            assert alt == description
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    page.goto(GALLERY + '#meetinghouse')
    for key, (who, path) in ROWS.items():
        if key == 'office':
            press(find('#next'))
        row(key)
        scene = path[-1]
        description = play(who, path)
        page.goto(GALLERY + '#' + key)
        row(key)
        panel = find('#plates section').filter(has_text=f'Passage {scene}')
        talk = find('#plates section').filter(has_text='3D interview')
        cover = find('#plates section').filter(has_text='Game cover')
        assert talk.locator('img').last.get_attribute('src') == f'plates/talk-{key}.webp'
        assert cover.locator('img').count() == 2
        assert panel.locator('figcaption').all_text_contents() == ['Earlier', 'Updated']
        earlier = picture(panel.locator('img').first, f'earlier-{scene}.webp')
        assert earlier.startswith('Earlier illustration. ')
        if scene == 35:
            assert 'fall 1791 · Passage 34' in talk.inner_text()
            assert 'December 1791' in panel.inner_text()
            assert 'Mercy' in description and 'ticket' in description and 'Hannah' not in description
        else:
            assert 'August 1915 · Passage 201' in talk.inner_text()
            assert '1917' in panel.inner_text()
            assert 'sergeant' in earlier and 'sergeant' not in description
            assert 'Isaac' in description and 'door' in description and 'letter' in description
        button = panel.locator('.motion-switch')
        image = panel.locator('img').last
        preview(False)
        press(button)
        preview(True)
        assert find('#plates .motion-switch[data-playing]').count() == 1
        press(button)
        preview(False)

        page.emulate_media(reduced_motion='no-preference')
        page.reload()
        for playing in [True, False]:
            if not playing:
                page.emulate_media(reduced_motion='reduce')
            preview(playing)
            first = image.screenshot()
            page.wait_for_timeout(720)
            assert (image.screenshot() != first) == playing, (width, scene, playing)

        # With an unreadable animation, restore the full-size still and link.
        url = SITE + DIRECTORY + f'{scene}-motion.webp'
        page.route(url, lambda r: r.fulfill(content_type='image/webp', body=b''))
        page.emulate_media(reduced_motion='no-preference')
        page.reload()
        preview(False, fallback=True)
        page.unroute(url)
        page.emulate_media(reduced_motion='reduce')

    press(find('#prev'))
    row('meetinghouse')
    assert not errors, errors
    page.close()
    print(width, 'ticket and order, story links, playback, reduced motion and fallback passed')


if __name__ == '__main__':
    for _, path in ROWS.values():
        check_recording(path[-1])
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(chromium, 390, 844)
        check(chromium, 1366, 768)
        chromium.close()
