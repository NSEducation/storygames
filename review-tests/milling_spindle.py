"""Kirsty’s spindle, decisions and ending. Run python3 review-tests/milling_spindle.py."""
from io import BytesIO
import shutil

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

from milling_motion import SITE, local

# Bounds of each hearth in the original 1942 × 809 picture.
# No pixel outside these bounds should move, even at the top of the smoke.
HEARTH = {
    2: (0, 0, 385, 670),
    5: (1428, 0, 1864, 615),
    6: (786, 0, 1254, 610),
    55: (1604, 197, 1942, 532),
}


def check(browser, width, height):
    touch = width < 600
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=touch, has_touch=touch,
                            service_workers='block', reduced_motion='reduce')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    find = page.locator

    def press(button):
        if touch:
            button.tap()
        else:
            button.press('Enter')

    def inspect(number):
        art = find(f'#sheet svg[data-spindle="{number}"]')
        find('#toast').wait_for(state='hidden')
        page.mouse.move(5, 82)
        art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        labels = art.evaluate("""e => [...new Set([...e.querySelectorAll('[data-tip],[data-tip-off]')]
            .map(t => (t.dataset.tip || t.dataset.tipOff).split('|')[0]))]""")
        assert len(labels) == {2: 8, 5: 6, 6: 6, 55: 5}[number]
        assert not art.locator('.story-lid, .anim-breathe').count()
        running = "e => e.getAnimations({subtree:true}).some(a => a.playState === 'running')"
        assert not art.evaluate(running)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        assert art.evaluate(running)
        names = set(art.evaluate("e => e.getAnimations({subtree:true}).map(a => a.animationName)"))
        assert names == {'peat-flame', 'peat-light'} | (
            {'a-spark'} if number == 55 else {'a-rise', 'a-smoke'}), names

        def frame(ms):
            art.evaluate("""(e,t) => e.getAnimations({subtree:true}).forEach(a => {
                a.pause()
                a.currentTime = t
            })""", ms)
            return Image.open(BytesIO(art.screenshot())).convert('RGB')

        start = frame(0)
        x, y, right, bottom = HEARTH[number]
        area = (int(x*start.width/1942), int(y*start.height/809),
                round(right*start.width/1942), round(bottom*start.height/809))
        total = 0
        for when in (390, 900, 1500, 8000):
            diff = ImageChops.difference(start, frame(when))
            if when == 8000:
                # A few flame pixels round differently on small screens.
                # Still require an exact match everywhere outside the hearth.
                assert max(ImageStat.Stat(diff).rms) < 0.1, (number, 'visible loop seam')
            else:
                total += sum(diff.convert('L').histogram()[8:])
            diff.paste((0, 0, 0), area)
            assert not diff.getbbox(), (number, 'outside hearth', diff.getbbox())
        assert total > 20, (number, 'fire too faint', total)
        art.evaluate('e => e.getAnimations({subtree:true}).forEach(a => a.play())')

        press(find('.folio-open'))
        modal = find('dialog.folio[open]')
        assert modal.locator('.folio-level').inner_text() == '100%'
        assert modal.locator('.folio-tip').all_inner_texts() == labels
        zoomed = modal.locator('svg.art')
        assert zoomed.evaluate(running)
        for expected in (False, True):
            press(modal.locator('.folio-motion'))
            assert zoomed.evaluate(running) == expected
        for index, label in enumerate(labels):
            press(modal.locator('.folio-tip').nth(index))
            assert modal.locator('.folio-text p').inner_text().startswith(label + ' — ')
        press(modal.locator('.folio-close'))
        assert find('.folio-open').evaluate('e => e === document.activeElement')
        for expected in (False, True):
            if not find('#motionBtn').is_visible():
                press(find('#menuBtn'))
            press(find('#motionBtn'))
            assert art.evaluate(running) == expected
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        assert not art.evaluate(running)
        print(width, number, total, 'hearth changes, still people, notes and controls passed')

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=120000)
    press(find('.class-start'))
    for n in (2, 5, 4, -5, -2, 6, 4, 8, 11, 12, 13, 15, 16, 17, 18, 20, 40, 32, 50, 55):
        choices = page.evaluate('(STORY[current].c || []).map(c => c[1])')
        if n < 0:
            press(find('#undo'))
        elif choices:
            press(find('#sheet button.choice').nth(choices.index(n)))
        else:
            press(find('#sheet button.primary:has-text("Keep reading")'))
        assert page.evaluate('Number(current)') == abs(n)
        if n in HEARTH:
            inspect(n)
    assert page.evaluate('load(KEY_FOUND, []).includes(STORY[55].end)')
    press(find('button.primary:has-text("Try a different path as Kirsty")'))
    assert page.evaluate('Number(current) === 1 && !trail.length')
    assert not errors, errors
    page.close()
    print(width, 'both replies, Undo, ending and restart passed')


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
