"""Exercise both stations from their chapter links and return to the choices.

Run python3 -B review-tests/stations.py from the repository root.
"""
import shutil
from playwright.sync_api import sync_playwright
from war_pictures import picture_controls
from milling_motion import SITE, local


def check(browser, width, height):
    phone = width == 390
    page = browser.new_page(viewport={'width': width, 'height': height},
                            is_mobile=phone, has_touch=phone, reduced_motion='reduce',
                            service_workers='block')
    page.route('**/*', local)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda e: errors.append(e.text[:140]) if e.type == 'error' else None)
    page.set_default_timeout(12000)
    find, run = page.locator, page.evaluate
    url = SITE + 'world-war-one/'

    press, choose, undo, motion, toggle, check_notes, zoom_and_motion = picture_controls(page, phone)
    uniform = {'Canadian soldier', 'Uniform', 'Puttees and boots'}
    labels = {
        57: uniform | {'Apple tree', 'Steam locomotive', 'Service cap', 'Blouse and skirt',
                       'Button boots', 'Wide hat', 'Wool cloth', 'Work boots', 'Flat cap',
                       'Mother', 'Father', 'Grandmother', 'Grandmother’s map',
                       'Middleton station', 'Pack', 'Rails', 'House sparrow'},
        321: uniform | {'Hospital tent', 'Red Cross flag', 'Stretcher', 'Steel helmet',
                        'Nursing sister', 'Lieutenant', 'Veil', 'Casualty clearing station',
                        'Wounded soldier', 'Stretcher-bearers', 'Duckboards', 'Railway siding',
                        'Blanket', 'Oil lamp', 'Mud and rain', 'Rook'}
    }

    def start(key, route):
        page.goto(url + '#character=' + key, timeout=120000)
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        if not run("document.documentElement.classList.contains('still')"):
            toggle()
        press('.class-start')
        assert run('Number(current)') == route[0]
        for step in route[1:]:
            choose(step)
        assert run('[...trail,current].map(Number)') == route
        find('#toast').wait_for(state='hidden')

    def inspect(n, key):
        art = find(f'#sheet svg[data-station="{n}"]')
        assert art.is_visible() and run('document.documentElement.scrollWidth <= innerWidth + 1')
        motion(art, False)
        notes = check_notes(art, labels[n])
        zoom_and_motion(art, notes)
        press('.folio-open')
        press('.folio-zoom-in')
        press('.folio-fit')
        assert find('.folio-canvas').evaluate("""b=>{
            const s=b.querySelector('svg.art').getBoundingClientRect(), r=b.getBoundingClientRect();
            return s.top >= r.top-1 && s.bottom <= r.bottom+1 && s.width <= r.width+1;
        }""")
        press('.folio-close')
        state = '[current, trail, RUNPATH, [...PACK]]'
        saved = run(state)
        page.goto(url + '?continue=' + key, timeout=120000)
        assert art.is_visible() and run(state) == saved
        motion(art, False)
        print(width, n, len(notes), 'targets, zoom, motion settings and resume passed', flush=True)

    journey = [7, 8, 9, 10, 13, 14, 16, 17, 18, 20, 21, 22, 25, 26, 28, 29, 32, 34,
               35, 37, 38, 39, 41, 42, 44, 45, 48, 50, 54, 61, 57]
    start('vimy', [1, 4, *journey])
    inspect(57, 'vimy')
    choose(58)
    # An ending closes the path. Replay via the kitchen map for the other ending.
    assert not find('#undo').is_visible()
    start('vimy', [1, 2, 3, *journey])
    assert find('#sheet svg[data-station="57"]').is_visible()
    choose(59)
    start('nurse', [301, 303, 304, 305, 307, 308, 310, 311, 313, 314, 316, 317, 318, 320])
    for other in (326, 330):
        choose(other)
        assert not find('#sheet svg[data-station]').count()
        undo(320)
    choose(321)
    inspect(321, 'nurse')
    undo(320)
    undo(318)
    undo(317)
    for step in (319, 320, 321, 322, 323, 325):
        choose(step)
    undo(323)
    undo(322)
    choose(324)
    choose(325)
    assert not errors, errors
    print(width, 'Middleton endings, both ward routes and alternative postings passed')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for size in ((390, 844), (1366, 768)):
            check(chromium, *size)
        chromium.close()
