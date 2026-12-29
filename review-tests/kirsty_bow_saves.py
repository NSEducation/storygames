"""Kirsty at Piktuk. Check the saved words and the three figures on the shore.

Run python3 review-tests/kirsty_bow_saves.py with Chromium and Playwright.
Supply an earlier adventure index with --legacy to exercise real older saves.
Without it the test removes the new visit marker to model the older format.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import threading
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from kirsty_bow import bow_page, shore_marks

ROOT = Path(__file__).resolve().parents[1]
SK = 'mt-kirsty-adv1-'
FIGURES = [[122, 46, 42], [46, 74, 110], [94, 74, 58]]


class PlayerFiles(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/milling-table/kirsty-adventure/':
            data = self.server.game
            kind = 'text/html; charset=utf-8'
        elif path.startswith(('/fonts/', '/audio/')):
            folder = 'fonts' if path.startswith('/fonts/') else 'audio'
            asset = self.server.assets / folder / Path(path).name
            kind = {'.woff2': 'font/woff2', '.js': 'text/javascript', '.ogg': 'audio/ogg'}[asset.suffix]
            data = asset.read_bytes()
        else:
            self.send_response(204)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def exercise(page, server, new, old, fallback):
    url = 'http://127.0.0.1:%d/milling-table/kirsty-adventure/' % server.server_port
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda e: errors.append(e.text) if e.type == 'error' else None)
    ev = page.evaluate
    painted = b'const piktuk={' in new and not fallback

    def opening():
        page.goto(url + '?scene=p17')
        page.wait_for_function('__gp.msg()')

    def read(prefix):
        assert ev('__gp.msg()').startswith(prefix), ev('__gp.msg()')
        ev('__gp.dismiss()')

    def act(command):
        page.wait_for_function('__gp.idle()')
        ev('v=>__gp.parse(v)', command)

    def checkpoint():
        act('save')
        read('Game saved.')
        return json.loads(ev("JSON.parse(localStorage.getItem('mt-kirsty-adv1-save'))"))

    def next_step(stage):
        if stage == 1:
            act('look trees')
            read('The trees come right down')
        if stage == 2:
            act('look shore')
            read('This is Piktuk.')
        if stage == 3:
            act('use shore')
            read('The Hector arrived')
            assert ev('__gp.opts()') == ['Walk along the shore while the others unload', 'Not yet']
            ev('__gp.pickOpt(1)')

    def ready():
        page.wait_for_function('__gp.idle()')
        if painted:
            page.wait_for_function('__aud.bow().active && cv.width===1344')
        ev('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))')

    def verify(stage):
        ready()
        actual = ev("""() => {
          const s=__gp.S()
          return [s.scene,s.score,s.notes.length,__told.untold(17)]
        }""")
        unread = [[1,2,'f'],[2,'f'],['f'],[]][stage]
        assert actual == ['p17',min(3,stage+1),int(stage == 3),unread], (stage, actual)
        samples=shore_marks(page)
        assert all((a == colour) == (stage < 2) for a,colour in zip(samples, figures)), (stage, samples, figures)

    # Restore a bookmark taken after the trees, before the piper plays.
    server.game = new
    opening()
    read('On the fifteenth')
    ready()
    figures = shore_marks(page) if painted else FIGURES
    next_step(1)
    checkpoint()
    next_step(2)
    act('restore')
    read('Game restored.')
    verify(1)
    next_step(2)
    next_step(3)
    verify(3)
    # The choice itself answers Father. Declining should not add generic dialogue.
    act('talk father')
    assert ev('__gp.opts()') == ['Help Father build a shelter before dark','Not yet']
    ev('__gp.pickOpt(1)')
    page.wait_for_timeout(120)
    assert ev('__gp.idle()'), ev('__gp.msg()')

    for legacy in [True, False]:
        server.game = old if legacy and old else new
        opening()
        read('On the fifteenth')
        saves = []
        for stage in range(4):
            next_step(stage)
            snapshot = checkpoint()
            if legacy and not old:
                snapshot['S']['f'].pop('k17note', None)
            saves.append(snapshot)

        # Continue and Restore each use the same four genuine task boundaries.
        server.game = new
        for stage, saved in enumerate(saves):
            # Replace the fixture while at the title. A running room may autosave.
            page.goto(url)
            ev("""([prefix,state])=>{
              for(const key of ['auto','save'])
                localStorage.setItem(prefix+key,JSON.stringify(JSON.stringify(state)))
            }""", [SK,saved])
            page.click('#bcont')
            verify(stage)
            for step in range(stage+1,4):
                next_step(step)
            verify(3)
            act('restore')
            read('Game restored.')
            verify(stage)
            for step in range(stage+1,4):
                next_step(step)
            act('use shore')
            assert ev('__gp.opts()') == ['Walk along the shore while the others unload','Not yet']
            ev('__gp.pickOpt(1)')
            verify(3)

        if legacy:
            if painted:
                # Older saves allowed walking over the hatch and through people.
                # Restore those legal locations and walk off the nearest safe plank.
                for x,y in [(263,154),(69,158),(90,183)]:
                    position = dict(saves[1],hx=x,hy=y)
                    page.goto(url)
                    ev("""([prefix,state])=>localStorage.setItem(prefix+'auto',
                       JSON.stringify(JSON.stringify(state)))""", [SK,position])
                    page.click('#bcont')
                    verify(1)
                    here = ev('__gp.xy().slice(0,2)')
                    print('Older position', [x,y], 'resumed at', here)
                    assert (here == [x,y]) == (y == 183)
                    page.keyboard.down('ArrowDown')
                    try:
                        page.wait_for_function('__gp.hero().y>=183',timeout=12000)
                    finally:
                        page.keyboard.up('ArrowDown')
                    page.keyboard.down('a')
                    try:
                        page.wait_for_function('__gp.hero().x<39',timeout=16000)
                    finally:
                        page.keyboard.up('a')
                    verify(1)
            # A former teacher visit saved its previous completion as the chapter opening.
            ev("""([prefix,state])=>localStorage.setItem(prefix+'reach',
              JSON.stringify({p17:JSON.stringify(state)}))""", [SK,saves[3]])
            page.goto(url)
            page.click('#bcont')
            page.click('[data-v="menu"]')
            ev("__gp.click('chap')")
            ev("__gp.click('c_p17')")
            read('On the fifteenth')
            assert ev('__told.untold(17)') == [1,2,'f']
            next_step(1)
            next_step(2)
            # Keep the previous note in the notebook, but offer it on this fresh visit.
            checkpoint()
            act('restore')
            read('Game restored.')
            assert ev('__told.untold(17)') == ['f']
            next_step(3)
            verify(3)

    # A new teacher visit also has its own opening, tasks and note.
    act('TEACHER')
    ev("__gp.click('c_p17')")
    page.wait_for_function('__gp.carding()')
    page.wait_for_function('__gp.msg()')
    read('On the fifteenth')
    assert ev('__told.untold(17)') == [1,2,'f']
    for step in range(1,4):
        next_step(step)
    verify(3)
    assert not ev('__told.left') and not errors, errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path, default=ROOT/'milling-table/kirsty-adventure/index.html')
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--legacy', type=Path)
    parser.add_argument('--fallback', action='store_true',help='Break the painting in memory to check drawing saves')
    parser.add_argument('--width', type=int, choices=[390,1366])
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',0),PlayerFiles) as server, sync_playwright() as play:
        server.assets = args.assets
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser = play.chromium.launch(executable_path=shutil.which('chromium'),args=['--mute-audio'])
        try:
            for w in ([args.width] if args.width else (390,1366)):
                page = browser.new_page(viewport={'width':w,'height':844 if w==390 else 768},
                    is_mobile=w==390,has_touch=w==390,reduced_motion='reduce' if w==390 else 'no-preference')
                exercise(page,server,bow_page(args.page,args.fallback),args.legacy and args.legacy.read_bytes(),args.fallback)
                page.close()
                print(w,'Continue, Restore, chapter, teacher and legacy saves passed.')
        finally:
            browser.close()
            server.shutdown()
