"""From the site root, test TEACHER and older saves on the two routes to wela’lin."""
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
    number = '212' if angus else '522'
    scene = 'p' + number
    first = 'talk boy' if angus else 'talk frank'
    prefix = f'mt-{child}-adv1-'
    url = f'https://offline.invalid/milling-table/{child}-adventure/'
    source = getattr(args, child)
    text = source.read_text()
    story = json.JSONDecoder().raw_decode(text.split('const ORIG=', 1)[1])[0]
    width, height = (390, 844) if phone else (1366, 768)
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

    def photo(label):
        if args.pictures:
            folder = args.pictures / f'{child}-{width}'
            folder.mkdir(parents=True, exist_ok=True)
            p.screenshot(path=folder / (label + '.jpg'), quality=94)

    def click(selector):
        target = p.locator(selector)
        target.tap() if phone else target.click()

    def advance():
        lines = []
        for _ in range(20):
            wait('__gp.idle() || __gp.msg() || __gp.opts().length')
            message = ev('__gp.msg()')
            if message:
                lines.append(message)
                if message == story[number]['p'][1]:
                    photo('talk')
                if 'wela’lin' in message:
                    photo('thanks')
                ev('__gp.dismiss()')
                wait('m=>__gp.msg()!==m', arg=message)
            else:
                assert not errors, errors
                return lines
        raise AssertionError(lines)

    def command(words):
        wait('__gp.idle()')
        p.fill('#cmdin', words)
        p.keyboard.press('Enter')
        return advance()

    def bag(items, label=None):
        click('[data-v=inv]')
        assert ev('__gp.dlg()').startswith('Your bag')
        assert ev("[...document.querySelectorAll('#box [data-a=sel]')].map(b=>b.dataset.id)") == items
        if label:
            photo(label)
        click('#box [data-a=x]')

    p.goto(url)
    photo('title')
    click('#bnew')
    advance()
    photo('opening')
    command('teacher')
    photo('teacher')
    click(f'#box [data-a=c_{scene}]')
    wait('s=>__gp.scene()===s && !!__gp.msg()', arg=scene)
    advance()
    photo('idle')
    assert ev('__gp.S().inv') == []
    bag([], 'bag')
    assert story[number]['p'][1] in command(first)
    command('talk boy' if angus else 'talk man')
    command('look clearings' if angus else 'talk frank')
    if not angus:
        assert any('Piktuk' in line for line in command('use chair'))
    command(first)
    assert ev('__gp.opts().slice(0,2)') == story[number]['c']
    photo('choice')
    click('#box [data-a=o1]' if angus else '#box [data-a=o0]')
    wait('s=>__gp.scene()===s && !!__gp.msg()', arg='p214' if angus else 'p523')
    lines = advance()
    if angus:
        command('talk boy')
        lines = command('talk mother')
    assert story['214' if angus else '523']['p'][2 if angus else 0] in lines
    assert ev("JSON.parse(localStorage.getItem('mt-adv-shared')).w.includes('welalin')")
    bag(['basket'] if angus else [], 'earned')

    # Add all real keepsakes to a save. Keep a selected item, notes and the score across reloads.
    items = ['basket', 'knife', 'board'] if angus else ['mkbasket', 'songbook', 'letter', 'petition']
    ev('items=>items.forEach(id=>__gp.give(id))', items)
    held = items[1]
    click(f'#hot [data-id={held}]')
    command('save')
    saved = ev('k=>JSON.parse(JSON.parse(localStorage.getItem(k)))', prefix + 'save')
    assert saved['S']['item'] == held
    command('restore')
    assert ev('__gp.S().inv') == items
    bag(items)

    # Reproduce the former inventory entry and an older history note in the same snapshot.
    old_note = json.JSONDecoder().raw_decode(text.split('const revised=new Map([', 1)[1].strip()[1:])[0]
    current = story['207']['fact'] if angus else story['504']['hnote']
    saved['S']['notes'].append(old_note)
    saved['S']['inv'].insert(1, 'tin')
    # Seed on the title screen so a running game's autosave cannot overwrite the fixture.
    p.reload()
    ev("""([prefix, snapshot])=>{
        for (const slot of ['auto','save']) localStorage.setItem(prefix+slot,JSON.stringify(JSON.stringify(snapshot)));
        // Also exercise a bookmark with the invalid item selected.
        snapshot.S.hot.push('tin');
        snapshot.S.cnt.tin=1;
        snapshot.S.item='tin';
        localStorage.setItem(prefix+'reach',JSON.stringify({[snapshot.S.scene]:JSON.stringify(snapshot)}));
    }""", [prefix, saved])
    click('#bcont')
    game = json.JSONDecoder().raw_decode(text.split('const GAME=', 1)[1])[0]
    look = 'look ' + held
    detail = game['items'][held]['text']
    for slot in ('continue', 'restore', 'restore'):
        if slot == 'restore':
            command('restore')
        assert command(look) == [detail]
        actual = ev('k=>JSON.parse(JSON.parse(localStorage.getItem(k))).S', prefix + 'auto')
        assert actual['inv'] == actual['hot'] == items
        assert actual['item'] == held and actual['score'] == saved['S']['score']
        assert actual['notes'] == saved['S']['notes'][:-1] + [current]
        bag(items)
    # Issue the first command in the same turn as the restore, before the next frame.
    assert ev("""words=>{
        __gp.back(__gp.scene());
        __gp.parse(words);
        return __gp.msg();
    }""", look) == detail
    advance()
    state = ev('__gp.S()')
    assert state['inv'] == state['hot'] == items and 'tin' not in state['cnt']
    assert state['item'] is None and state['verb'] == 'walk'
    bag(items)
    assert not errors, errors
    ctx.close()
    print(child, width, 'passed')


with sync_playwright() as pw:
    # Exercise the built-in pixel view so software 3D rendering doesn't delay inventory checks.
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                 args=['--mute-audio', '--disable-webgl', '--disable-background-networking',
                                       '--host-resolver-rules=MAP * ~NOTFOUND'])
    for child in ('mary', 'angus'):
        for phone in (True, False):
            check(browser, child, phone)
    browser.close()
