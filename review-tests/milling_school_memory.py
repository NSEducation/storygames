"""Check Mary’s school memory with python3 review-tests/milling_school_memory.py."""
import shutil

from PIL import ImageChops
from playwright.sync_api import sync_playwright

from milling_cover import POINTS
from milling_motion import SITE, local
from milling_names import frame


SPOTS = {
    'Blackboard': [(902, 169), (1312, 206), (1828, 323)],
    'Schoolchildren': [(1092, 303), (1125, 555), (155, 284), (457, 326), (635, 279)],
    'Blouse and skirt': [(1646, 205), (1631, 451), (1574, 616)],
    'Button boots': [(1550, 702), (1515, 743), (1661, 739)],
    'Slate': [(1111, 445), (429, 619), (598, 506)]}


def still(svg, delays=(380,)):
    assert not svg.evaluate("e=>e.getAnimations({subtree:true}).length")
    assert not svg.locator('animate, animateTransform, .story-lid, .anim-breathe').count()
    first = frame(svg)
    for delay in delays:
        svg.page.wait_for_timeout(delay)
        diff = ImageChops.difference(first, frame(svg))
        assert not diff.getbbox(), (first.size, delay, diff.getbbox())


def check(browser, width, height):
    touch = width < 600
    errors = []

    def offline(route):
        request = route.request
        if request.method != 'GET' or not request.url.startswith(SITE):
            errors.append((request.method, request.url[:90]))
            return route.abort()
        return local(route)

    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=touch,
                            has_touch=touch, service_workers='block', reduced_motion='reduce')
    page.route('**/*', offline)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    page.goto(SITE + 'milling-table/#character=mary', timeout=120000)
    find, run = page.locator, page.evaluate
    art = find('#sheet svg.art[data-clachan="504"]')
    modal = find('dialog.folio[open]')
    lens = modal.locator('svg.art')
    search = find('#sheet .carry-search')

    def centre(node):
        node.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")

    def press(button, key='Enter'):
        if isinstance(button, str):
            button = find(button).first
        centre(button)
        if touch:
            button.tap()
        else:
            button.press(key)

    def at(target):
        assert run('Number(current)') == target, (target, errors)
        assert run('document.documentElement.scrollWidth <= innerWidth+1')
        assert not errors, errors

    def choose(i, target):
        press(find('#sheet button.choice:not(.pq-card *):visible').nth(i))
        at(target)

    def read(target):
        press('#sheet button.primary:has-text("Keep reading")')
        at(target)

    def undo(target):
        press('#undo')
        at(target)

    def ready():
        find('#toast').wait_for(state='hidden')
        centre(art)
        page.mouse.move(2, 2)

    def sound(on, target):
        if not find('#soundBtn').is_visible():
            press('#menuBtn')
        press('#soundBtn')
        if touch:
            find('#soundBtn').wait_for(state='hidden')
        assert run('SND.on') == on
        if on:
            assert run('SND.playing') == ('' if run('quietPassage(current)') else str(target))

    press('.class-start')
    at(501)
    assert find('#sheet svg.port-hood').count() == 1 and not art.count()
    press(search)
    assert run("PACK.has('nursePencil')")
    inventory = run('[...PACK]')
    choose(0, 503)
    sound(True, 503)
    read(504)
    ready()
    assert run("SND.on && !SND.playing && quietPassage(current) && STORY[504].snd.length===0")
    sound(False, 504)
    sound(True, 504)
    assert not run('storyActivity(504) || GAME_AT[504] || CARRY.finds[504] || CARRY.uses[504]')
    assert not run('sourcesAt(504).length') and not search.count()
    assert not find('#sheet .cross, #sheet [data-animal], #sheet [data-tip-off]').count()
    assert find('#sheet .story p').all_inner_texts() == run('STORY[504].p')
    assert find('.cast-zoom .cast-print').get_attribute('data-sitting') == 'maryNurse'
    press('.cast-zoom')
    assert find('.cast-view').is_visible()
    press('.cast-close')
    press('.carry-story [data-item=nursePencil]')
    assert 'Mary’s pencil' in find('.carry-story .carry-description').inner_text()
    ready()
    assert art.get_attribute('data-sky') == 'memory'
    assert art.get_attribute('aria-label') == (
        'Seven-year-old Mary holds her slate at the front of the class. '
        'The teacher addresses the children as Mary looks towards the desks.')
    assert art.locator('image').count() == 1
    assert find('#sheet .folio-bar > span').last.text_content() == '5 details'
    still(art)
    regions = art.evaluate(POINTS)
    contours = [note for note, _ in regions]
    notes = list(dict.fromkeys(contours))
    assert [s.split('|')[0] for s in notes] == list(SPOTS)
    assert notes[0] == run("MTX.blackboard")
    assert 'Gaelic' in notes[1] and 'fear' in notes[1]
    assert '1900' in notes[2] and 'shirt waists' in notes[2]
    assert 'boot pointing towards the desks' in notes[3] and 'Mary’s boots' in notes[3]
    assert 'wooden frame' in notes[4] and 'sums' in notes[4]
    assert not any(word in note for note in notes for word in ('1915', 'soldiers', 'During the war'))

    def positions(svg):
        rect = svg.bounding_box()
        for label, points in SPOTS.items():
            for x, y in points:
                yield label, (round(rect['x'] + rect['width']*x/1942),
                              round(rect['y'] + rect['height']*y/809))

    for label, xy in positions(art):
        regions.append((next(n for n in notes if n.startswith(label+'|')), xy))
    tip = find('#looktip')
    for note, point in regions:
        assert point, (width, note)
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.move(*point)
        assert tip.is_visible(), (width, point, note)
        assert tip.evaluate('''e=>{const r=e.getBoundingClientRect()
            return r.left>=0 && r.top>=0 && r.right<=innerWidth+1 && r.bottom<=innerHeight+1}''')
        assert tip.locator('strong').inner_text() == note.split('|')[0], (point, note, tip.inner_text())
        assert tip.locator('span').inner_text() == note.split('|')[1]
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.move(4, 80)
        assert not tip.is_visible()
    print(width, len(regions), 'page targets passed', flush=True)

    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    assert find('.folio-level').inner_text() == '100%'
    still(lens)
    assert lens.get_attribute('aria-label') == art.get_attribute('aria-label')
    board = modal.locator('.folio-canvas')
    words = modal.locator('.folio-text [aria-live]')
    for label, point in positions(lens):
        if touch:
            page.touchscreen.tap(*point)
        else:
            page.mouse.click(*point)
        assert words.inner_text().startswith(label+' — '), (width, point, label, words.inner_text())
        press('.folio-fit')
    buttons = modal.locator('.folio-tip')
    assert buttons.count() == len(notes)
    for i, note in enumerate(notes):
        press(buttons.nth(i))
        assert words.inner_text() == note.replace('|', ' — ', 1)
    press('.folio-fit')

    assert lens.evaluate('''e=>[...e.querySelectorAll('[id]')].every(n=>n.id.startsWith('study-')) &&
        [...e.querySelectorAll('use')].every(n=>e.querySelector(n.getAttribute('href')))''')
    press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '150%'
    before = board.evaluate('e=>e.scrollLeft')
    board.press('ArrowRight')
    page.wait_for_function("x=>document.querySelector('.folio-canvas').scrollLeft>x", arg=before)

    for _ in range(5):
        press('.folio-zoom-in')
    assert find('.folio-level').inner_text() == '400%'
    if touch:
        # Pan with an actual touch gesture.
        press('.folio-fit')
        press('.folio-zoom-in')
        box = board.bounding_box()
        before = board.evaluate('e=>e.scrollLeft')
        cdp = page.context.new_cdp_session(page)
        for i in range(10):
            point = {'x': box['x'] + box['width']*(.81-.065*i), 'y': box['y'] + box['height']*.55}
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove' if i else 'touchStart', 'touchPoints': [point]})
            page.wait_for_timeout(25)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        page.wait_for_function('x=>document.querySelector(".folio-canvas").scrollLeft>x', arg=before)
        cdp.detach()
    press('.folio-fit')
    assert find('.folio-level').inner_text() == '100%'
    press('.folio-close')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    ready()
    assert run('[...PACK]') == inventory
    print(width, 'enlargement, zoom and inventory passed', flush=True)
    page.emulate_media(reduced_motion='no-preference')
    page.wait_for_function('!motionBtn.disabled')
    for on in (False, True):
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') == on
        ready()
        still(art, (160, 360, 680, 830))
    press('.folio-open')
    assert not find('.folio-motion').is_visible()
    still(lens, (230, 400, 650, 800))
    press('.folio-zoom-in')
    still(board)
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('motionBtn.disabled')
    still(board)
    page.keyboard.press('Escape')
    page.wait_for_function("document.activeElement.matches('.folio-open')")
    assert run('SND.on && !SND.playing')
    print(width, 'no moving pixels in the classroom or enlargement', flush=True)

    press('.pop-note .popchip')
    panel = find('#sheet .pop-note .poppanel:visible')
    assert 'Gaelic in the schools' in panel.inner_text()
    assert 'the free school law of 1864' in panel.inner_text().lower()
    press(panel.locator('.popclose'))
    assert run("quizData()['504h'][2]") == 'They were mocked, and some were punished'
    assert run("quizPool(504).some(x=>x.page==='504' && x.kind==='h' && x.saw)")
    assert run("LEARN.timeline.filter(t=>t[2].includes(504)).map(t=>t[0])") == ['1864', 'Late 1800s']
    assert 'orderlies' in run('PROMPTS[504]')
    press('#myJourney')
    assert 'the school at Port Hood' in find('.jr-entry').first.inner_text()
    press('.jr-close')
    saved = '[current,trail,[...PACK],PROG.docs,PROG.chicks,PROG.forest]'
    state = run(saved)
    page.goto(SITE + 'milling-table/?continue=mary', timeout=120000)
    at(504)
    assert run(saved) == state
    ready()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    if not run('SND.on'):
        press('.cast-zoom')
        press('.cast-close')
    if not run('SND.on'):
        sound(True, 504)
    assert not run('SND.playing')
    print(width, 'history, quiz, journal and saved page passed', flush=True)
    read(505)
    assert run("SND.playing") == '505'
    assert 'Your mother' in find('.story').inner_text()
    sound(False, 505)
    choose(0, 506)
    read(508)
    undo(506)
    undo(505)
    choose(1, 507)
    read(508)
    for n in (507, 505, 504, 503, 501):
        undo(n)
    choose(1, 502)
    assert find('#sheet [data-animal=gull]').count()
    assert 'You set up as the district nurse' in find('#sheet .story').inner_text()
    press('.pop-doc .popchip')
    panel = find('#sheet .pop-doc .poppanel:visible')
    assert run('SOURCES.d10.quote') in panel.inner_text()
    press(panel.locator('.popclose'))
    assert run("PROG.docs.filter(k=>k==='d10').length") == 1
    read(532)
    winter = find('#sheet svg.art').first
    assert not art.count() and not winter.locator('image').count()
    assert winter.get_attribute('aria-label') == (
        'Mary and her mother look at each other in silence on the road by their house.')
    assert 'Halifax is asking' in find('#sheet .story').inner_text()
    assert run('CARRY.uses[532][0][0]') == 'nursePencil'
    press(search)
    assert run("PACK.has('parcelString')")
    choose(1, 534)
    assert 'best quilt' in find('.story').inner_text()
    read(530)
    undo(534)
    undo(532)
    choose(0, 533)
    assert 'Boston' in find('.story').inner_text()
    choose(0, 530)
    undo(533)
    choose(1, 535)
    press('.quizbody .primary')
    total = int(find('.quizcount').text_content().split(' of ')[1].split()[0])
    assert 1 <= total <= 6
    for i in range(total):
        assert find('.quizcount').text_content().startswith(f'Question {i+1} of {total}')
        press(find('.quizopt').first)
        assert find('.quizsaid').inner_text()
        press('.quizout button.primary')
    assert f'of {total}.' in find('.quizq').inner_text()
    press('.mattered button')
    at(533)
    undo(532)
    undo(502)
    undo(501)
    choose(0, 503)
    read(504)
    read(505)
    choose(0, 506)
    for target in (508, 509, 510, 511):
        read(target)
    choose(1, 513)
    read(514)
    choose(1, 516)
    for target in (517, 518, 519, 520, 521, 522):
        read(target)
    choose(0, 523)
    read(524)
    read(525)
    choose(1, 527)
    choose(2, 540)
    read(543)
    for i in (0, 1):
        choose(i, 541)
        assert not art.count()
        assert find('#sheet svg.art text').first.text_content() == 'fàilte'
        assert 'extra subject' in find('#sheet .story').inner_text()
        assert run("sourcesAt(541).length") == 2
        press('.mattered button')
        at(543)
    print(width, 'station, district, quiz, petition and 1921 school passed', flush=True)

    # The preview is not mounted on the reading page. 24 matches Who helped
    # first, so call the real language preview directly for that return.
    for source, who, key in [(24, 'Kirsty', 'helped'), (214, 'Angus', 'language')]:
        run('src=>go(String(src),false)', source)
        at(source)
        assert run('src=>crossOf(src)[0]', source) == key
        assert run("src=>CROSS.language.m.some(([ids])=>ids.includes(src))", source)
        assert not find('#sheet .cross').count()
        before = find('#sheet .story').inner_text()
        state = run(saved)
        if source == 24:
            run("glimpse(504,24,'language','Mary')")
        else:
            run("Array.from(crossBox(214).querySelectorAll('button')).find(b=>b.textContent.includes('Mary')).click()")
        ready()
        assert not run('SND.playing')
        assert find('#sheet .story p').all_inner_texts() == run('STORY[504].p')
        assert find('#sheet > .place + .art-wrap').evaluate("""wrap=>
            wrap.getBoundingClientRect().top > wrap.previousElementSibling.getBoundingClientRect().bottom""")
        assert [n for n, point in art.evaluate(POINTS) if point] == contours
        still(art)
        press('.folio-open')
        assert buttons.all_inner_texts() == list(SPOTS)
        still(lens)
        for i, note in enumerate(notes):
            press(buttons.nth(i))
            assert words.inner_text() == note.replace('|', ' — ', 1)
        press('.folio-close')
        press(f'#sheet button.primary:has-text("Back to {who}")')
        at(source)
        assert before == find('#sheet .story').inner_text()
        assert state == run(saved)

    run('HTMLDialogElement.prototype.showModal=undefined')
    run("go('504',false)")
    ready()
    assert not find('.folio-open').count()
    assert [n for n, point in art.evaluate(POINTS) if point] == contours
    still(art)
    assert not errors, errors
    page.close()
    print(width, 'language preview, both returns and dialog fallback passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-webgl'])
        for size in [(390, 844), (1366, 768), (320, 700)]:
            check(chromium, *size)
        chromium.close()
