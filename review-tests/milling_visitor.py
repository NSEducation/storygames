"""Visit the cousins and hear the ending of Donald’s tale.

Run python3 review-tests/milling_visitor.py and milling_gallery.py.
"""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


def check_hearth(art):
    names = art.evaluate('svg => svg.getAnimations({subtree:true}).map(a=>a.animationName)')
    assert 'truro-ember' in names and 'peat-flame' in names
    assert not set(names) & {'a-drift', 'story-blink', 'a-breathe'}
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

    for name, bounds in [('light on stone', (139, 414, 228, 595)),
                         ('flame', (12, 422, 120, 599)),
                         ('embers', (4, 628, 144, 695))]:
        change = max(sum(d.crop(box(*bounds)).convert('L').histogram()[8:]) for d in delta[:6])
        print(w, name, change, 'pixels changed', flush=True)
        assert change, (w, name)
    # Everyone, including Donald at the door, stays entirely still.
    for d in delta:
        for protected in [(288, 0, 1942, 809), (0, 0, 286, 310), (0, 769, 286, 809)]:
            assert not d.crop(box(*protected)).getbbox(), (w, protected)


def check(browser, width, height):
    touch = width < 600
    p = browser.new_page(viewport={'width': width, 'height': height},
                         is_mobile=touch, has_touch=touch, service_workers='block',
                         reduced_motion='reduce')
    p.route('**/*', local)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:170]) if m.type == 'error' else None)
    find, run = p.locator, p.evaluate
    art = find('#sheet svg.art[data-clachan="208"]')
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
    press(find('#sheet button.choice').nth(2))
    at(204)
    press('#sheet button.primary:has-text("Keep reading")')
    at(205)
    press(find('#sheet button.choice').nth(int(touch)))
    at(206)
    press('#sheet button.primary:has-text("Keep reading")')
    at(207)
    assert find('#sheet .shore-seal').count() == 1
    press(find('#sheet button.choice').nth(1))
    at(209)
    assert find('#sheet [data-animal="fox"]').count() == 1
    press('#undo')
    at(207)
    press(find('#sheet button.choice').first)
    at(208)
    assert art.get_attribute('role') == 'img'
    assert art.get_attribute('aria-label')
    assert not art.locator('[data-tip-off]').count()
    playback(art, False)
    regions = art.evaluate(POINTS)
    notes = list(dict.fromkeys(note for note, _ in regions))
    assert {note.split('|')[0] for note in notes} == {
        'Angus', 'Effie', 'Donald', 'A cousin', 'Hearth', 'Door', 'Log walls', 'Wool blanket',
        'Mother', 'Father', 'Wool coat', 'Brogues', 'Linen cap', 'Snood', 'Bonnet'}
    tip = find('#looktip')
    spots = {'Snood': [(1774, 207), (1822, 311)], 'Wool blanket': [(1380, 711)],
             'Linen cap': [(1185, 149), (1089, 81)], 'Bonnet': [(1518, 145), (394, 516)],
             'Donald': [(485, 92), (385, 445), (650, 360)], 'Wool coat': [(1307, 491), (416, 268), (578, 124)],
             'A cousin': [(1035, 127)], 'Mother': [(1196, 237)], 'Father': [(808, 239), (1026, 531), (957, 526)],
             'Angus': [(1503, 302)], 'Effie': [(1680, 267)], 'Door': [(675, 288)],
             'Brogues': [(485, 720), (559, 677)], 'Hearth': [(90, 607)], 'Log walls': [(1252, 93)]}

    def targets(svg):
        r = svg.bounding_box()
        for label, points in spots.items():
            for x, y in points:
                yield label, (round(r['x'] + x*r['width']/1942),
                              round(r['y'] + y*r['height']/809))

    for label, xy in targets(art):
        regions.append((next(n for n in notes if n.startswith(label+'|')), xy))
    for note, point in regions:
        assert point, (width, note)
        if touch:
            p.touchscreen.tap(*point)
        else:
            p.mouse.move(*point)
        assert tip.is_visible() and tip.locator('strong').inner_text() == note.split('|')[0], (width, note, point, tip.inner_text())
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
        for label, point in targets(board.locator('svg.art')):
            p.touchscreen.tap(*point)
            assert find('.folio-text strong').inner_text() == label, (label, point)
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
    inventory = run('[...PACK]')
    for i in (0, 1):
        press(find('#sheet button.choice').nth(i))
        at(210)
        press('#undo')
        at(208)
        assert run('[...PACK]') == inventory
    p.reload(timeout=120000)
    press('.class-start')
    press('.placebox button.primary')
    at(208)
    assert run('[...PACK]') == inventory
    assert not errors, errors
    print(width, '208', len(notes), 'notes, hearth, 207, 209, both choices, Undo and reload passed')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
