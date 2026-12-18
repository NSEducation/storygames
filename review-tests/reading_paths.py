"""Check the five ending screens and teacher resources in local Chromium.

Jump directly to endings with an empty pack, so auto-rescue cannot redirect
the test. Real clicks exercise both branches of Ruth's church decision.
No requests leave the loopback server, and the browser profile is disposable.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


ENDINGS = """() => {
  const ids = Object.keys(STORY).filter(id => STORY[id].end);
  const seen = new Set();
  for (const id of ids) {
    const hero = heroOf(id);
    const key = Object.keys(HEROES).find(k => HEROES[k] === hero);
    seen.add(key);
    PACK.clear();
    TRAITS = {courage: 1, caution: 10};  // simulated pre-review progress
    go(id, false);
    const reflection = document.querySelector('#sheet .reflection');
    if (current !== id || !PATH_QUESTIONS[key] ||
        !reflection?.textContent.includes(PATH_QUESTIONS[key]) ||
        document.querySelector('.traitrow') || reflection.textContent.includes('×'))
      throw Error('Check the reflection at ' + id);
  }
  return [ids.length, [...seen].sort()];
}"""

GUIDES = """({art, recipes}) => {
  for (const [items, show] of [[art, artGuide], [recipes, recipePage]]) {
    for (const {id} of items) {
      show(id);
      if (!(document.querySelector('.sheet')?.innerText.length > 100))
        throw Error('Missing guide for ' + id);
    }
  }
}"""


def check(browser, origin, book):
    slug = book['slug']
    page = browser.new_page(reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.route('**/*', lambda r: r.continue_() if r.request.method == 'GET'
               and r.request.url.startswith(origin) else r.abort())
    page.goto(origin + slug + '/')
    assert page.evaluate('CLASS_SAVE_ON') is False
    count, roles = page.evaluate(ENDINGS)
    assert roles == sorted(person['key'] for person in book['characters'])
    if slug == 'what-the-box-remembers':
        for i, target in enumerate(['606', '513']):
            page.evaluate('() => {go("501",false); go("509")}')
            page.locator('#sheet .choices button.choice').nth(i).evaluate('e=>e.click()')
            assert page.evaluate('''id => current === id &&
                RUNPATH.at(-1)?.to === id && !Object.keys(TRAITS).length''', target)
            if target == '606':
                assert 'Ruth' in page.locator('.reflection').inner_text()
    page.evaluate(GUIDES, book)
    assert not errors, (slug, errors)
    page.close()
    print(slug, len(roles), 'roles,', count, 'endings,',
          len(book['art']), 'art projects,', len(book['recipes']), 'recipes', flush=True)
    return count


def main():
    html = (ROOT / 'teachers/index.html').read_text(encoding='utf-8')
    books, _ = json.JSONDecoder().raw_decode(html.split('const books=', 1)[1].lstrip())
    handler = partial(Quiet, directory=str(ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        origin = f'http://127.0.0.1:{server.server_port}/'
        exe = os.environ.get('CHROME_PATH') or shutil.which('chromium') or shutil.which('google-chrome')
        browser = pw.chromium.launch(executable_path=exe, args=['--disable-gpu'])
        assert sum(check(browser, origin, b) for b in books) == 258
        browser.close()
        server.shutdown()


if __name__ == '__main__':
    main()
