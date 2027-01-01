"""Play through both document pairs in Kirsty's Adventure.

Run python3 review-tests/kirsty_documents.py from the site root with
Playwright and Chromium. The teacher menu skips to Hugh and to spring.
"""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import threading

from playwright.sync_api import sync_playwright
from kirsty_bow_saves import PlayerFiles

ROOT = Path(__file__).resolve().parents[1]


def play_route(browser, server, width):
    phone = width == 390
    origin = f'http://127.0.0.1:{server.server_port}'
    p = browser.new_page(viewport={'width': width, 'height': 844 if phone else 768},
                         is_mobile=phone, has_touch=phone, service_workers='block',
                         reduced_motion='reduce' if phone else 'no-preference')
    p.set_default_timeout(60000)
    p.route('**/*', lambda r: r.continue_() if r.request.url.startswith(origin + '/') else r.abort())
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
    ev, wait, press = p.evaluate, p.wait_for_function, p.keyboard.press
    hit = p.tap if phone else p.click
    data = server.game.split(b'const DOCS=', 1)[1].split(b'\n', 1)[0]
    docs = json.JSONDecoder().raw_decode(data.decode())[0]

    def check_view():
        assert ev("""() => {
            const rect = id => document.getElementById(id).getBoundingClientRect();
            const a = rect('cv'), b = rect('box'), r = rect('status'), d = document.documentElement;
            return Math.max(b.left-a.right,b.top-a.bottom) >= 5 && a.top>=r.bottom &&
                Math.max(a.right,b.right)<=innerWidth && Math.max(a.bottom,b.bottom)<=innerHeight &&
                box.scrollWidth<=box.clientWidth && box.scrollTop===0 &&
                d.scrollHeight<=innerHeight && d.scrollWidth<=innerWidth;
        }"""), (width, ev('__gp.scene()'), p.text_content('#box h2'))

    def command(text):
        wait('__gp.idle()')
        p.fill('#cmdin', text)
        press('Enter')

    def read(words, title=None):
        wait('__gp.msg()')
        actual = ev('__gp.msg()')
        assert words in actual, (words, actual)
        if title:
            check_view()
            assert p.text_content('#box h2') == title
            assert p.text_content('#box p') == words == ev('__gp.msg()')
            press('End')
            assert ev('box.scrollTop+box.clientHeight >= box.scrollHeight-1')
        p.wait_for_timeout(210)
        if phone:
            hit('#box')
        else:
            press('Enter')
        wait('s=>__gp.msg()!==s', arg=actual)

    def action(text, words):
        command(text)
        read(words)

    def choice(label):
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [label, 'Not yet']
        hit('#box [data-a=o0]')

    def document(n, doc_id, label, first):
        wait('__gp.idle()')
        state = ev('__gp.S()')
        assert state['scene'] == 'p' + str(n)
        key = 'doc_' + doc_id
        for flags in ('got', 'f'):
            assert bool(state[flags].get(key)) == (not first)
        if first:
            hit('[data-v=menu]')
            hit('#box [data-a=docs]')
        else:
            command('DOCS' if n == 19 else 'DOCUMENTS')
        wait('__gp.opts().length')
        assert ev('__gp.opts()') == [label, 'Back to the game']
        check_view()
        hit(f'#box [data-a=d_{doc_id}]')
        d = docs[doc_id]
        read(f'“{d["quote"]}”\n\n{d["plain"]}', label)
        assert ev('__gp.S().score') == state['score']
        read(d['ask'] + '\n\nThe document: ' + d['doc'] + '.\nWhere it is kept: ' + d['where'] + '.', 'Think about it')
        wait('__gp.idle()')
        after = ev('__gp.S()')
        assert after['score'] == state['score'] + (2 if first else 0)
        assert after['got'][key] == after['f'][key] == 1
        for field in ('scene', 'room', 'notes', 'hot', 'inv', 'cnt', 'verb', 'item'):
            assert after[field] == state[field], field
        assert p.is_visible('#cmdin') and p.is_visible('[data-v=menu]')
        assert not errors, errors
        print(width, n, label, state['score'], 'to', after['score'], after['inv'], flush=True)

    d1, d6 = 'No settlement at Piktuk, 1767', 'Remembering 1773, 2018'
    p.goto(origin + '/milling-table/kirsty-adventure/')
    hit('#bnew')
    read('You are Kirsty MacKay.')
    command('TEACHER')
    hit('[data-a=c_p16]')
    read('short rations')
    action('talk Hugh', 'opens the sack')
    read('careful man')
    action('look sack', 'taste terrible')
    action('talk Donald', 'real passenger')
    choice('Give part of your share to Donald')
    read('drops her anchor')
    document(17, 'd1', d1, True)
    action('look trees', 'You do not know yet')
    action('look shore', 'This is Piktuk')
    action('use shore', 'His account cannot tell us')
    choice('Walk along the shore while the others unload')
    read('walk along the shore')
    action('take shell', 'in your pocket')
    assert 'shell' in ev('__gp.S().inv')
    action('save', 'Game saved.')
    action('restore', 'Game restored.')
    document(19, 'd1', d1, False)
    action('look posts', 'People live here now')

    command('TEACHER')
    hit('[data-a=c_p32]')
    read('Spring comes')
    document(32, 'd6', d6, True)
    action('look potatoes', 'first potatoes')
    action('talk mother', 'Mother asks you')
    action('use harbour', '78 of the Hector passengers')
    choice('Stay here on the harbour and keep clearing')
    read('You stay.')
    document(50, 'd6', d6, False)
    action('talk husband', 'You hide the wool.')
    read('You grow up.')
    action('look harbour', 'Every winter')
    wait('__gp.idle()')
    assert ev('__gp.S().got.doc_d1 && __gp.S().got.doc_d6')
    assert not errors, errors
    p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path, default=ROOT / 'milling-table/kirsty-adventure/index.html')
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--width', type=int, choices=[390, 1366])
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', 0), PlayerFiles) as server, sync_playwright() as pw:
        server.game, server.assets = args.page.read_bytes(), args.assets
        threading.Thread(target=server.serve_forever, daemon=True).start()
        chromium = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        try:
            for width in [args.width] if args.width else [390, 1366]:
                play_route(chromium, server, width)
                print(width, 'both document pairs and the next actions passed', flush=True)
        finally:
            chromium.close()
            server.shutdown()
