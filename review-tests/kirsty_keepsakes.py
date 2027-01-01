"""Try the five carried pictures and their drawings in the playable adventure.

Use the test hook to put all five in one bag, even across separate routes.
The phone gets the original file. On the Chromebook one painting is broken
and two arrive while their controls are in use.
"""
import argparse
import json
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM
from kirsty_spruce import check_panel, set_size


ITEMS = ('spindle', 'shell', 'snowshoes', 'foodlist', 'potatoes')


def check(browser, assets, source, width):
    phone = width == 390
    errors = []
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]), offline=True,
                              has_touch=phone, is_mobile=phone, service_workers='block',
                              reduced_motion='reduce' if phone else 'no-preference')
    words = json.JSONDecoder().raw_decode(source.split('const GAME=', 1)[1])[0]['items']
    if not phone:
        assert source.count('image.src=src;') == 1
        source = source.replace('image.src=src;', """
        if(id==='shell')image.src='data:image/webp;base64,MA==';
        else if(id==='spindle'||id==='foodlist')(window.late??={})[id]=()=>image.src=src;
        else image.src=src;""")

    def local(route):
        req = route.request
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if req.url == HOST + ROOM:
                return route.fulfill(body=source, content_type='text/html; charset=utf-8')
            asset = (assets / urlsplit(req.url).path.lstrip('/')).resolve()
            if asset.parent in (assets/'fonts', assets/'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    page = ctx.new_page()
    page.set_default_timeout(90000)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = page.evaluate, page.wait_for_function

    def hit(selector):
        button = page.locator(selector)
        button.tap() if phone else button.click()

    def image(where, item, size):
        target = f'{where} canvas[data-keepsake="{item}"]'
        wait('([q,w])=>document.querySelector(q)?.width===w', arg=[target, size])
        canvas = page.locator(target)
        assert canvas.is_visible()
        assert canvas.evaluate("""c=>c.width===c.height &&
            c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(x=>x)""")

    page.goto(HOST + ROOM, timeout=180000)
    hit('#bnew')
    wait('!!__gp.msg()')
    ev('__gp.dismiss()')
    wait('__gp.idle()')
    set_size(page, hit, 'largest')
    ev('ids=>ids.forEach(id=>__gp.give(id))', ITEMS)
    assert page.locator('#hot button').count() == 9
    hit('#bar [data-v=inv]')
    for item in ITEMS:
        size = 16 if not phone and item in ('shell', 'spindle', 'foodlist') else 320
        image('.inv', item, size)
        image('#hot', item, size)
    assert ev("document.activeElement.dataset.id") == 'spindle'
    if phone:
        hit('.inv [data-id=spindle]')
    else:
        page.keyboard.press('Enter')
        old = ev("document.querySelector('#cv').style.cursor")
        ev('late.spindle()')
        image('#hot .on', 'spindle', 320)
        cursor = ev("document.querySelector('#cv').style.cursor")
        assert old != cursor and '16 16, crosshair' in cursor
    assert ev('[__gp.S().item,__gp.S().verb]') == ['spindle', 'item']
    hit('#bar [data-v=look]')
    picture = page.locator('#cv').bounding_box()
    for number, item in enumerate(ITEMS, 1):
        if phone:
            hit(f'#hot [data-id={item}]')
        else:
            page.keyboard.press(str(number))
        wait('!!__gp.msg()')
        assert ev('__gp.msg()') == words[item]['text']
        if item == 'foodlist' and not phone:
            image('#box', item, 16)
            ev('late.foodlist()')
        image('#box', item, 16 if not phone and item == 'shell' else 320)
        check_panel(page, picture, rotate=item == 'foodlist')
        page.wait_for_timeout(210)
        hit('#box canvas') if phone else page.keyboard.press('Enter')
        wait('__gp.idle()')
    page.fill('#cmdin', 'look clam shell')
    page.keyboard.press('Enter')
    image('#box', 'shell', 320 if phone else 16)
    assert ev('__gp.msg()') == words['shell']['text']
    assert ev('__gp.S().inv') == list(ITEMS)
    assert not errors, errors
    ctx.close()
    print(width, 'keepsakes passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    args = parser.parse_args()
    root = args.assets.resolve()
    html = (args.page or root/ROOM.strip('/')/'index.html').read_text()
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                      args=['--mute-audio', '--disable-gpu',
                                            '--host-resolver-rules=MAP * ~NOTFOUND'])
        for width in HEIGHT:
            check(chromium, root, html, width)
        chromium.close()
