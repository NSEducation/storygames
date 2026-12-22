"""Play the visit to Grandfather, from Kinloch to the choice of two ships.

Run python3 review-tests/milling_names.py with the gallery checks.
"""
import shutil
from io import BytesIO

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local


def frame(art):
    return Image.open(BytesIO(art.screenshot())).convert('RGB')


def check_hearth(art):
    names = art.evaluate('svg => svg.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert names and not set(names) & {'a-drift', 'story-blink', 'a-breathe'}
    frames = []
    for ms in (0, 260, 520, 840, 1170, 1560, 1970, 3670, 6540, 8000):
        art.evaluate("""(el,t) => el.getAnimations({subtree:true}).forEach(a=>{
            a.pause(); a.currentTime=t;
        })""", ms)
        frames.append(frame(art))
    w, h = frames[0].size
    delta = [ImageChops.difference(frames[0], f) for f in frames[1:]]
    assert delta[-1].getbbox() is None, (w, 'visible join')

    def box(x, y, r, b):
        return round(w*x/1942), round(h*y/809), round(w*r/1942), round(h*b/809)

    for name, bounds in [('smoke', (749, 318, 886, 555)),
                         ('flame', (705, 592, 840, 712)),
                         ('embers', (695, 713, 910, 773))]:
        change = max(sum(d.crop(box(*bounds)).convert('L').histogram()[8:]) for d in delta[:6])
        print(w, name, change, 'pixels changed', flush=True)
        assert change, (w, name)
    # The bed, people, net, tool and even the shoes beside the fire stay still.
    for d in delta:
        for protected in [(0, 0, 681, 550), (0, 550, 597, 809),
                          (1030, 0, 1942, 809), (0, 0, 1942, 65)]:
            assert not d.crop(box(*protected)).getbbox(), (w, protected)


def check(browser, width, height):
    touch = width < 600
    p = browser.new_page(viewport={'width': width, 'height': height},
                         is_mobile=touch, has_touch=touch, service_workers='block',
                         reduced_motion='reduce')
    p.route('**/*', local)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    find, run = p.locator, p.evaluate
    art = find('#sheet svg.art[data-clachan="202"]')
    board = find('.folio-canvas')

    def press(button):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        if touch:
            button.tap()
        else:
            button.press('Enter')

    def at(n):
        assert run('Number(current)') == n
        if n != 201:
            assert run("Number(placeLive('angus').at)") == n
        find('#toast').wait_for(state='hidden')
        assert run('document.documentElement.scrollWidth <= innerWidth+1')

    def playback(picture, on):
        picture.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        first = frame(picture)
        for delay in (330, 540, 280):
            p.wait_for_timeout(delay)
            if ImageChops.difference(first, frame(picture)).getbbox():
                assert on, (width, 'unexpected movement')
                return
        assert not on, (width, 'no playback')

    p.goto(SITE + 'milling-table/#character=angus', timeout=120000)
    press('.class-start')
    at(201)
    press(find('#sheet button.choice').first)
    at(202)
    assert art.get_attribute('role') == 'img'
    assert art.get_attribute('aria-label')
    assert not art.locator('[data-tip-off]').count()
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(note for note, _ in regions))
    assert {note.split('|')[0] for note in notes} == {
        'Angus', 'Grandfather', 'Fishing net', 'Netting needle', 'Thatch',
        'Peat fire', 'Coat and trousers', 'Brogues', 'Bonnet'}
    tip = find('#looktip')
    # Check the actual wool near each face as well as the centres of the hit areas.
    bonnet = next(label for label in notes if label.startswith("Bonnet|"))
    rect = art.bounding_box()
    for x, y in ((1497, 43), (304, 64)):
        regions.append((bonnet, (round(rect['x'] + x*rect['width']/1942),
                                 round(rect['y'] + y*rect['height']/809))))
    for note, point in regions:
        assert point, (width, note)
        if touch:
            p.touchscreen.tap(*point)
        else:
            p.mouse.move(*point)
        assert tip.is_visible() and tip.locator('strong').inner_text() == note.split('|')[0]
        assert tip.locator('span').inner_text() == note.split('|')[1]
        if touch:
            p.touchscreen.tap(*point)
        else:
            p.mouse.move(4, 80)
        assert not tip.is_visible()
    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    if touch:
        for x, y in ((1497, 43), (304, 64)):
            area = board.locator('svg.art').bounding_box()
            p.touchscreen.tap(round(area['x'] + x*area['width']/1942),
                              round(area['y'] + y*area['height']/809))
            assert find('.folio-text strong').inner_text() == 'Bonnet'
            press('.folio-fit')
    buttons = find('.folio-tip')
    assert buttons.count() == len(notes)
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert find('.folio-text p').inner_text() == note.replace('|', ' — ', 1)
    press('.folio-zoom-in')
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    p.wait_for_function("document.activeElement.matches('.folio-open')")
    p.emulate_media(reduced_motion='no-preference')
    p.wait_for_function('!motionBtn.disabled')
    playback(art, True)
    press('.folio-open')
    playback(board, True)
    press('.folio-motion')
    playback(board, False)
    press('.folio-motion')
    playback(board, True)
    press('.folio-close')
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        playback(art, on)
    check_hearth(art)
    p.emulate_media(reduced_motion='reduce')
    p.wait_for_function('motionBtn.disabled')
    assert run("!PACK.has('knife')")
    press('.carry-search')
    assert run("PACK.has('knife')")
    press('#sheet button.primary:has-text("Keep reading")')
    at(205)
    assert run("PACK.has('knife')")
    for i in (0, 1):
        press(find('#sheet button.choice').nth(i))
        at(206)
        press('#undo')
        at(205)
    press('#undo')
    at(202)
    press('#home')
    press('.place-go')
    at(202)
    assert run("PACK.has('knife')")
    assert not errors, errors
    print(width, 'Kinloch 202', len(notes), 'notes, knife, both ships, Undo and Continue passed')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
