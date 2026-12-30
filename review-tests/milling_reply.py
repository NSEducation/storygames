"""From the site root, test both replies and returning to the conversation in Chromium."""
import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
for name in ('angus', 'mary'):
    parser.add_argument('--' + name, type=Path, default=f'milling-table/{name}-adventure/index.html')
parser.add_argument('--pictures', type=Path)
args = parser.parse_args()


def check(browser, child, phone):
    angus = child == 'angus'
    n, person = ('212', 'boy') if angus else ('522', 'frank')
    talk = 'talk ' + person
    scene = 'p' + n
    width, height = (390, 844) if phone else (1366, 768)
    source = getattr(args, child)
    story = json.JSONDecoder().raw_decode(source.read_text().split('const ORIG=', 1)[1])[0]
    lines = story[n]['p']
    answers = story[n]['c'] + ['Not yet']
    prefix = f'mt-{child}-adv1-'
    url = f'https://offline.invalid/milling-table/{child}-adventure/'
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=height), is_mobile=phone,
                              has_touch=phone, offline=True, service_workers='block',
                              reduced_motion='reduce' if phone else 'no-preference')

    def local(route):
        req = route.request
        if req.url == url and req.method == 'GET':
            return route.fulfill(path=source, content_type='text/html; charset=utf-8')
        asset = Path(urlsplit(req.url).path.lstrip('/')).resolve()
        if (req.url.startswith('https://offline.invalid/') and req.method == 'GET' and
                asset.parent in (Path.cwd()/'fonts', Path.cwd()/'audio') and asset.is_file()):
            return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    p.set_default_timeout(60000)
    ev, wait = p.evaluate, p.wait_for_function
    point = p.touchscreen.tap if phone else p.mouse.click

    def photo(label):
        if args.pictures:
            folder = args.pictures / f'{child}-{width}'
            folder.mkdir(parents=True, exist_ok=True)
            p.screenshot(path=folder / (label + '.jpg'), quality=94)

    def click(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def advance():
        received = []
        for _ in range(20):
            wait('__gp.idle() || __gp.msg() || __gp.opts().length')
            message = ev('__gp.msg()')
            if not message:
                assert not errors, errors
                return received
            received.append(message)
            if message == lines[1]:
                photo('reply')
            if 'wela’lin' in message:
                photo('thanks')
            ev('__gp.dismiss()')
            wait('m=>__gp.msg()!==m', arg=message)
        raise AssertionError(received)

    def command(words):
        wait('__gp.idle()')
        p.fill('#cmdin', words)
        p.keyboard.press('Enter')
        return advance()

    def visit(teacher):
        if teacher:
            command('teacher')
        else:
            click('[data-v=menu]')
            click('[data-a=chap]')
        click(f'[data-a=c_{scene}]')
        assert advance() == lines[:1]
        assert ev('__gp.scene()') == scene

    def reading():
        # Compare the saved place, including both history and one-time rewards.
        return ev("""n=>{
            const {score,got,notes,words,inv,hot,f}=__gp.S();
            return [score,got,notes,words,inv,hot,f['q_'+n],__told.untold(n)];
        }""", n)

    def restore():
        assert command('restore') == ['Game restored.']

    def resume():
        # Wait for a real automatic save at this step, then re-enter with a fresh JS heap.
        wait("""key=>{
            const saved=JSON.parse(JSON.parse(localStorage.getItem(key))).S;
            return JSON.stringify(saved.f)===JSON.stringify(__gp.S().f)
                && JSON.stringify(saved.notes)===JSON.stringify(__gp.S().notes);
        }""", arg=prefix+'auto')
        p.reload()
        click('#bcont')
        assert not advance()

    def tap_speaker(y):
        click('[data-v=talk]')
        if phone and not angus:
            # The head and chest used to choose different answers on release.
            point(134, y)
        else:
            target = ev('id=>__aud.tapPoint(id).pt', person+n)
            rect = p.locator('#cv').bounding_box()
            point(rect['x'] + rect['width'] * target[0] / 320,
                  rect['y'] + rect['height'] * target[1] / 190)

    def expect_choices():
        assert ev('__gp.opts()') == answers
        assert ev('__gp.scene()') == scene
        photo('choices')

    p.goto(url)
    click('#bnew')
    advance()
    visit(True)
    command('save')
    first = reading()
    for i in range(4):
        if i:
            restore()
        if i == 3:
            resume()
        assert reading() == first
        assert command(talk) == lines[1:2]
        assert reading()[0] == first[0]+1
    print(child, width, 'same-tab and fresh-tab replies passed')
    assert command(talk if angus else 'talk man') == lines[2:3]
    assert command('look clearings' if angus else talk) == lines[3:]
    if angus:
        # Dismiss the history note over an answer, then explicitly select Not yet.
        p.fill('#cmdin', talk)
        p.keyboard.press('Enter')
        wait('!!__gp.msg()')
        assert ev('__gp.msg()') == story[n]['hnote']
        p.wait_for_timeout(220)  # Existing reading panel debounces accidental double taps.
        point(width/2, height/2)
        wait('__gp.opts().length || __gp.carding()')
        expect_choices()
        p.locator('[data-a=o2]').press('Enter')
    else:
        assert 'Piktuk' in command('use chair')[0]
    command('save')
    ready = reading()
    for attempt, y in enumerate((425, 407)):
        if attempt:
            restore()
            resume()
        assert reading() == ready
        photo('before-talk')
        tap_speaker(y)
        assert not advance()
        expect_choices()
        index = attempt if angus else 1-attempt
        click(f'[data-a=o{index}]')
        next_page = str(story[n]['to'][index])
        wait('s=>__gp.scene()===s && !!__gp.msg()', arg='p'+next_page)
        assert story[next_page]['p'][0] in advance()
        if attempt and angus:
            assert command(talk) == story['214']['p'][1:2]
            assert story['214']['p'][2] in command('talk mother')
            assert 'basket' in ev('__gp.S().inv')
        assert ev("JSON.parse(localStorage.getItem('mt-adv-shared')).w.includes('welalin')") == bool(attempt)
        assert ev('k=>JSON.parse(JSON.parse(localStorage.getItem(k))).S.scene', prefix+'lastc') == scene
        photo('earned' if attempt else 'other')
    restore()
    assert reading() == ready
    # Holding Enter while submitting the command must not pick the first answer.
    p.fill('#cmdin', talk)
    p.keyboard.down('Enter')
    wait('__gp.opts().length')
    assert ev('document.activeElement.dataset.a') == 'o0'
    p.keyboard.down('Enter')
    p.keyboard.up('Enter')
    expect_choices()
    p.locator('[data-a=o2]').press('Space')
    wait('!!__gp.msg()')
    assert advance() == ['There’s a quiet pause.']
    # A new TEACHER visit starts afresh even if the notebook already contains the note.
    visit(True)
    assert command(talk) == lines[1:2]
    visit(False)
    assert command(talk) == lines[1:2]
    assert command(talk if angus else 'talk man') == lines[2:3]
    assert command('look clearings' if angus else talk) == lines[3:]
    command('save')
    note = [story[n]['hnote']] if angus else []
    for i in range(2):
        if i:
            restore()
            resume()
        assert command(talk) == note
        expect_choices()
        click('[data-a=o2]')
        if not angus:
            wait('!!__gp.msg()')
            advance()
    assert reading()[0] == ready[0]
    assert not ev('__told.left') and not errors, errors
    ctx.close()
    print(child, width, 'choices, returns and chapters passed')


with sync_playwright() as pw:
    # Keep the inspectable 2D view at the same scale throughout.
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                 args=['--mute-audio', '--disable-webgl', '--disable-background-networking',
                                       '--host-resolver-rules=MAP * ~NOTFOUND'])
    for child in ('mary', 'angus'):
        for phone in (True, False):
            check(browser, child, phone)
    browser.close()
