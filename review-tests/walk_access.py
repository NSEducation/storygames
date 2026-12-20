"""Verify the story handoff, marker interaction and non-WebGL path in Chromium.

Run locally with Playwright. A network boundary blocks anything beyond the game.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
from threading import Thread
from playwright.sync_api import sync_playwright

from walk_routes import QUESTS_PER_CHARACTER, QUESTS_PER_GAME

ROOT = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=ROOT)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        origin = f'http://127.0.0.1:{server.server_port}/'
        br = pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or shutil.which('chromium'),
                                args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        problems = []
        for fallback in (True, False):
            page = br.new_page(has_touch=True, is_mobile=True, reduced_motion='reduce',
                               viewport={'width': 390, 'height': 844})
            page.route('**/*', lambda r: r.continue_() if r.request.method=='GET' and r.request.url.startswith(origin) else r.abort())
            page.on('pageerror', lambda e: problems.append(str(e)))
            page.on('response', lambda r: problems.append(str(r.status)) if r.status >= 400 else None)
            if fallback:
                page.add_init_script("""const get=HTMLCanvasElement.prototype.getContext;
                  HTMLCanvasElement.prototype.getContext=function(type,...args){
                    return type.startsWith('webgl')?null:get.call(this,type,...args)
                  }""")
                page.goto(origin+'teachers/')
                assert page.locator('a.play[href*="#character="]').count()==19
                counts = page.locator('.quest-count').all_text_contents()
                assert len(counts) == 19 and all(label.startswith(f'{QUESTS_PER_CHARACTER} ') for label in counts), counts
                assert not page.locator('a[href*="quest-preview"],a[href*="adventure/"]').count()
                print('Teacher links and counts OK')
            books = json.JSONDecoder().raw_decode((ROOT/'teachers/index.html').read_text().split('const books=')[1])[0]
            for book in books:
                slug = book['slug']
                page.goto(origin+slug+'/')
                assert page.locator('.hp-play').is_visible()
                assert not page.locator('.hp-adv,a[href*="adventure/"],a[href*="quest-preview"]').count()
                if fallback:
                    # Test every scene using the real no-WebGL branch, including still decoding.
                    count = page.evaluate("""async()=>{
                      const ids=Object.keys({...PERSPECTIVE_QUESTS,...STORY_WALKS});
                      for(const id of ids) {
                        go(id,false);
                        const q=document.querySelector('.pq-card'), launch=q.querySelector('.pq-launch');
                        const img=q.querySelector('.pq-vista img');
                        await img.decode();
                        if(img.naturalWidth!==640)throw Error('Failed to load image for '+id);
                        launch.click();
                        q.querySelector('.hall-history[open] .hall-continue')?.click();
                        const fallback=q.querySelector('.pq-body .pq-vista img');
                        await fallback.decode();
                        if(!fallback.offsetWidth||!q.querySelector('.pq-stage').hidden||!q.querySelector('.pq-walk').hidden)throw Error('Fallback '+id);
                        q.querySelector('.pq-clues button').click();
                        if(!q.querySelector('.pq-detail').offsetWidth)throw Error('Clue '+id);
                        q.querySelector('.pq-body > .secondary').click();
                        if(String(current)!==id||!q.querySelector('.pq-body').hidden||document.activeElement!==launch)throw Error('Return '+id);
                      }
                      return ids.length;
                    }""")
                    assert count == QUESTS_PER_GAME[slug], (slug, count)
                    print(slug, count, 'still views, clues and return OK')
                else:
                    # Start the first storyline from its own character link.
                    who = book['characters'][0]['key']
                    page.goto(origin+slug+'/#character='+who)
                    page.locator('.class-start').tap()
                    assert page.evaluate('key=>String(current)===String(HEROES[key].start)', who)
                    page.locator('.pq-launch').tap()
                    page.locator('.pq-stage.pq-roaming').wait_for()
                    pin = page.locator('.pq-stage .pq-beacon:visible').first
                    label = pin.get_attribute('title')
                    pin.tap()
                    page.locator('.pq-detail').wait_for(state='visible')
                    assert page.locator('.pq-detail').inner_text().startswith(label)
                    page.locator('.pq-explore').tap()
                    marker = page.locator('.pq-marker').first
                    marker.focus()
                    assert page.locator('.pq-caption').inner_text() in marker.get_attribute('aria-label')
                    page.evaluate("""()=>document.querySelector('.pq-world').getContext('webgl')
                       .getExtension('WEBGL_lose_context').loseContext()""")
                    page.locator('.pq-body .pq-vista img').wait_for(state='visible')
                    page.locator('.pq-clues button').last.tap()
                    page.locator('.pq-body > .secondary').tap()
                    assert page.evaluate('key=>String(current)===String(HEROES[key].start)', who)
                    print(slug, 'direct marker tap, keyboard label, WebGL loss and return OK')
            page.close()
        br.close()
        server.shutdown()
        assert not problems, problems


if __name__ == '__main__':
    main()
