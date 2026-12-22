"""Play all four approaches to Clachan and both departures, including the secret."""
from io import BytesIO
import shutil

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

from milling_motion import SITE, local

# Fractional bounds in the game frame. Check actual pixels as well as the
# animation list so ripples across a passenger cannot slip through unnoticed.
AREAS = {
    '3': {
        'steady': [(0, 0, .802, 1), (.884, .695, 1, 1)],
        'motion': [(.85, .33, .96, .54)],
    },
    '4': {
        'steady': [(.17, .045, .554, .965), (.049, .25, .19, .455),
                   (.542, .36, .625, .94), (.68, .475, .838, .568)],
        'motion': [(.69, 0, 1, .155), (.672, .657, .89, .724)],
    },
    'sK1': {
        'steady': [(0, .18, .47, 1), (.79, .535, .842, .91), (.62, .682, .70, .90)],
        'motion': [(.5, 0, .995, .18), (.54, .45, .70, .51)],
    },
}


def pixels(screenshot, area):
    a, b, c, d = area
    return screenshot.crop((round(a * screenshot.width), round(b * screenshot.height),
                            round(c * screenshot.width), round(d * screenshot.height)))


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
        art = find(f'#sheet svg[data-clachan="{number}"]')
        find('#toast').wait_for(state='hidden')
        page.mouse.move(5, 82)
        art.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})")
        labels = art.evaluate("""e => [...new Set([...e.querySelectorAll('[data-tip],[data-tip-off]')]
            .map(t => (t.dataset.tip || t.dataset.tipOff).split('|')[0]))]""")
        assert len(labels) == {'3': 9, '4': 8, 'sK1': 3}[number]
        assert not art.locator('.story-lid, .anim-breathe, .anim-oar, .boat-motion').count()
        running = "e => e.getAnimations({subtree:true}).some(a => a.playState === 'running')"
        assert not art.evaluate(running)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        assert art.evaluate(running)
        assert not art.evaluate("e => e.getAnimations().length")
        def frame(ms):
            art.evaluate("""(e,t) => e.getAnimations({subtree:true}).forEach(a => {
                a.pause()
                a.currentTime = t
            })""", ms)
            return Image.open(BytesIO(art.screenshot())).convert('RGB')

        start = frame(0)
        counts = [0] * len(AREAS[number]['motion'])
        for when in (390, 900, 1500, 8000):
            diff = ImageChops.difference(start, frame(when))
            if when == 8000:
                assert max(ImageStat.Stat(diff).rms) < .1, (number, 'visible loop seam')
            for area in AREAS[number]['steady']:
                assert not pixels(diff, area).getbbox(), (number, area, 'unexpected movement', when)
            for i, area in enumerate(AREAS[number]['motion']):
                counts[i] += sum(pixels(diff, area).convert('L').histogram()[6:])
        assert min(counts) > 4, (number, 'weak environmental motion', counts)
        art.evaluate('e => e.getAnimations({subtree:true}).forEach(a => a.play())')

        press(find('.folio-open'))
        modal = find('dialog.folio[open]')
        assert modal.locator('.folio-level').inner_text() == '100%'
        tips = modal.locator('.folio-tip')
        expected = labels + (['An animal is hiding here'] if number == '4' else [])
        assert tips.all_inner_texts() == expected, tips.all_inner_texts()
        zoomed = modal.locator('svg.art')
        assert zoomed.evaluate(running)
        for expected in (False, True):
            press(modal.locator('.folio-motion'))
            assert zoomed.evaluate(running) == expected
        for index, label in enumerate(labels):
            press(modal.locator('.folio-tip').nth(index))
            assert modal.locator('.folio-text [aria-live]').inner_text().startswith(label + ' — ')
        if number == '4':
            press(tips.last)
            assert tips.last.inner_text() == 'Grey seal'
            assert 'ròn' in modal.locator('.folio-text').inner_text()
        press(modal.locator('.folio-fit'))
        assert modal.locator('.folio-level').inner_text() == '100%'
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
        print(width, number, counts, 'visible motion, steady people and scenery, notes and controls passed')

    def go(n):
        choices = page.evaluate('(STORY[current].c || []).map(c => c[1])')
        if n < 0:
            press(find('#undo'))
        elif choices:
            press(find('#sheet button.choice').nth(choices.index(n)))
        else:
            press(find('#sheet button.primary:has-text("Keep reading")'))
        assert page.evaluate('Number(current)') == abs(n)
        assert not errors, errors

    page.goto(SITE + 'milling-table/#character=kirsty', timeout=120000)
    press(find('.class-start'))
    go(4)
    inspect('4')
    seal = find('#sheet [data-animal=seal]').first
    assert seal.get_attribute('aria-label') == 'Grey seal'
    press(seal)
    assert 'ròn' in find('#animalpop').inner_text()
    press(find('#animalpop button'))
    assert page.evaluate("load(KEY_GAME, {}).chicks.filter(x => x==='seal').length") == 1
    press(find('#sheet [data-glint=g1]'))
    press(find('button.secret'))
    inspect('sK1')
    press(find('.ffbtns button').nth(1 if touch else 0))
    assert 'FICTION' in find('.ffres').inner_text()
    press(find('button.primary:has-text("Return to the story")'))
    page.reload(timeout=120000)
    press(find('.class-start'))
    press(find('.placebox button.primary'))
    assert page.evaluate("current == 4 && trail.join() == '1'")
    assert not find('#sheet [data-glint=g1]').count()
    assert page.evaluate("PROG.chicks.includes('seal')")
    assert seal.get_attribute("aria-label") == "Grey seal" and seal.evaluate("s => s.classList.contains('found')")
    press(find('button.secret'))
    assert find('.ffres').is_visible() and not find('.ffbtns').count()
    press(find('button.primary:has-text("Return to the story")'))
    for n in (7, -4, 8, -4, -1, 3):
        go(n)
    inspect('3')
    for n in (4, 7, -4, 8, -4, -3, -1, 2, 5, 4, 8, -4, 7, -4, -5, -2, 6, 4, 7, -4, 8, -4):
        go(n)
        if abs(n) == 4:
            assert find('button.secret').is_visible()
    assert page.evaluate("trail.join() === '1,2,6'")
    assert not errors, errors
    page.close()
    print(width, 'all approaches and departures, Undo, seal, churchyard, quiz and save passed')


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in [(390, 844), (1366, 768)]:
            check(chromium, *size)
        chromium.close()
