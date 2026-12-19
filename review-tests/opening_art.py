"""Exercise the 19 opening illustrations without contacting counters or class services.
Run with python3 review-tests/opening_art.py [all|game-slug] [--phone|--desktop].
"""
from argparse import ArgumentParser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import subprocess
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GAMES = {
    'milling-table': [1, 201, 501],
    'words-we-carry': [1, 201, 501, 701, 900],
    'day-the-soldiers-came': [1, 201, 501, 701],
    'what-the-box-remembers': [1, 201, 501],
    'world-war-one': [1, 201, 301, 401],
}


class Quiet(SimpleHTTPRequestHandler):
    # Read each page once so both devices see the exact same version.
    pages = {}

    def do_GET(self):
        body = self.pages.get(self.path)
        if body is None:
            return super().do_GET()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


TIPS = """svg => [...new Set([...svg.querySelectorAll('[data-tip],[data-tip-off]')]
  .map(n => n.getAttribute('data-tip') || n.getAttribute('data-tip-off')).filter(Boolean))]"""

# Use browser hit testing. Some objects are strokes and some have an invisible
# touch target over an illustration. A bounding-box centre alone is unreliable.
POINT = """(svg, original) => {
  const board = svg.getBoundingClientRect();
  const old = new Set(original);
  const hits = [...svg.querySelectorAll('[data-tip]')].map(n => {
    const b = n.getBoundingClientRect();
    const left = Math.max(board.left,b.left), right = Math.min(board.right,b.right);
    const top = Math.max(board.top,b.top), bottom = Math.min(board.bottom,b.bottom);
    return {n, tip:n.dataset.tip, left, top, w:right-left, h:bottom-top};
  }).filter(it=>it.tip && it.w>0 && it.h>0)
    .sort((a,b) => Number(old.has(a.tip))-Number(old.has(b.tip)) || b.w*b.h-a.w*a.h);
  function target(x,y) {
    const leaf = document.elementFromPoint(x,y);
    if (!svg.contains(leaf) || leaf.closest('.chick,.glint,.critter,[data-owl]')) return null;
    return leaf.closest('[data-tip]');
  }
  const offsets = [.5,.3,.7,.15,.85,.06,.94];
  for(const radius of [6,2,0]){
    for(const {n,tip,left,top,w,h} of hits) {
      if(Math.min(w,h)<2*radius) continue;
      for(const u of offsets) for(const v of offsets) {
        const x=Math.round(left+w*u), y=Math.round(top+h*v);
        if(target(x,y)!==n)continue;
        if(!radius || [[0,radius],[radius,0],[-radius,0],[0,-radius]].every(
            ([dx,dy])=>target(x+dx,y+dy)===n))return {x,y,tip,radius};
      }
    }
  }
  return null;
}"""


def page_for(browser, origin, path, phone, errors):
    dims = dict(width=390, height=844) if phone else dict(width=1366, height=768)
    page = browser.new_page(viewport=dims, service_workers='block', reduced_motion='reduce',
                            has_touch=phone, is_mobile=phone)
    page.set_default_timeout(12000)
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda m: errors.append(m.text[:240])
            if m.type == 'error' and 'ERR_FAILED' not in m.text else None)
    page.route('**/*', lambda r: r.continue_() if r.request.method == 'GET'
               and r.request.url.startswith(origin) else r.abort())
    page.goto(origin + path, timeout=40000)
    page.evaluate('document.fonts.ready')
    return page


def scene(page, passage):
    page.evaluate('id=>go(String(id),false)', passage)
    art = page.locator('.art-wrap svg.art').first
    art.wait_for(state='visible')
    return art


def exercise(page, passage, original, phone):
    art = scene(page, passage)
    assert art.get_attribute('aria-label'), 'no illustration description'
    # Arbitrary base64 bytes can spell "NaN". Validate decoded illustrations
    # separately and keep checking the actual SVG, including image geometry.
    assert art.evaluate("""async s=>{
      const copy = s.cloneNode(true);
      for(const layer of copy.querySelectorAll('image[href^="data:image/"]')){
        const img = new Image();
        img.src = layer.getAttribute('href');
        await img.decode();
        if(!img.naturalWidth || !img.naturalHeight) return false;
        layer.removeAttribute('href');
      }
      return !/(NaN|undefined)/.test(copy.outerHTML);
    }"""), 'invalid SVG values or illustration'
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), 'page overflow'
    all_tips = art.evaluate(TIPS)
    missing = set(original) - set(all_tips)
    art.evaluate("""async s => {
      s.scrollIntoView({block:'center',behavior:'instant'});
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
    }""")
    point = art.evaluate(POINT, original)
    assert point, 'no hittable non-game object'
    x, y, tip = point['x'], point['y'], point['tip']
    title, _, note = tip.partition('|')
    pointer = page.touchscreen.tap if phone else page.mouse.click
    page.evaluate("""() => {
        window.openingTapped = [];
        for (const type of ['pointerdown','click','scroll']) {
            document.addEventListener(type,e=>window.openingTapped.push([
              type,e.clientX,e.clientY,e.target.tagName,e.target.closest?.('[data-tip]')?.dataset.tip
            ]),{capture:true,once:true});
        }
    }""")
    pointer(x, y)
    tooltip = page.locator('#looktip')
    try:
        tooltip.wait_for(state='visible', timeout=2000)
    except Exception as exc:
        raise AssertionError(f"expected {point} got {page.evaluate('window.openingTapped')}") from exc
    actual = tooltip.evaluate("""t => [t.querySelector('strong')?.textContent,
       t.querySelector('span:not(.lookmute)')?.textContent||'']""")
    assert actual == [title, note], f'point {point} displayed {actual}'
    assert tooltip.evaluate("""t=>{const r=t.getBoundingClientRect();return r.top>=0&&
        r.left>=0&&r.bottom<=innerHeight+1&&r.right<=innerWidth+1}"""), f'clipped tip {title}'
    pointer(x, y)
    tooltip.wait_for(state='hidden', timeout=3500)

    def hit(item):
        item.tap() if phone else item.click()

    trigger = page.locator('.folio-open').first
    hit(trigger)
    modal = page.locator('dialog.folio[open]')
    modal.wait_for()
    big = modal.locator('.folio-canvas svg.art')
    assert big.is_visible() and big.get_attribute('aria-label') == art.get_attribute('aria-label')
    names = modal.locator('.folio-tip').all_text_contents()
    assert names == [t.partition('|')[0] for t in all_tips], 'modal lost labels'
    hit(modal.locator('.folio-fit'))
    fitted = big.bounding_box()['width']
    hit(modal.locator('.folio-tip').nth(all_tips.index(tip)))
    explanation = modal.locator('.folio-text p').text_content()
    assert explanation == title + (' — ' + note if note else ''), f'wrong enlarged text {explanation}'
    assert big.bounding_box()['width'] > fitted*1.4, 'selection did not enlarge'
    assert modal.locator('.folio-hit').count() > 0, 'selection did not highlight'
    page.keyboard.press('Escape')
    modal.wait_for(state='hidden')
    page.wait_for_function("document.activeElement.matches('.folio-open')", timeout=3500)
    assert not missing, f'original full label text missing {sorted(missing)}'
    return f'{title} ({len(original)} preserved, {len(all_tips)-len(original)} added)'


def snapshot(book, rev):
    path = book+'/index.html'
    if rev == 'worktree':
        return (ROOT/path).read_bytes()
    return subprocess.check_output(['git','show',f'{rev}:{path}'],cwd=ROOT)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game', nargs='?', default='all', choices=['all',*GAMES])
    parser.add_argument('--base', default='35708cd7bfd6c609c7d0f1c3ca28f81044abe06f')
    parser.add_argument('--against', default='worktree')
    parser.add_argument('--ids', nargs='+', type=int, default=[])
    devices = parser.add_mutually_exclusive_group()
    devices.add_argument('--desktop', action='store_true')
    devices.add_argument('--phone', action='store_true')
    args = parser.parse_args()
    failed, passed = [], 0
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet, directory=str(ROOT))) as srv, sync_playwright() as pw:
        Thread(target=srv.serve_forever,daemon=True).start()
        origin = f'http://127.0.0.1:{srv.server_port}/'
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
            args=['--disable-background-networking','--disable-dev-shm-usage','--disable-gpu'])
        for book, ids in GAMES.items():
            if args.game not in ['all', book]:
                continue
            ids = [i for i in ids if not args.ids or i in args.ids]
            if not ids:
                continue
            errors = []
            path = book+'/'
            old = path+'?base'
            Quiet.pages = {'/'+old:snapshot(book,args.base), '/'+path:snapshot(book,args.against)}
            p = page_for(browser, origin, old, False, errors)
            reference = {i:scene(p,i).evaluate(TIPS) for i in ids}
            p.close()
            for phone in ([True] if args.phone else [False] if args.desktop else [False,True]):
                device = 'phone' if phone else 'desktop'
                p = page_for(browser, origin, path, phone, errors)
                for i in ids:
                    label = f'{book} {i} {device}'
                    try:
                        result = exercise(p, i, reference[i], phone)
                        passed += 1
                        print('PASS', label, result, flush=True)
                    except Exception as exc:
                        failed.append(label)
                        print('FAIL', label, str(exc)[:1000], flush=True)
                        if p.locator('dialog.folio[open]').count():
                            p.keyboard.press('Escape')
                        p.mouse.move(1,1)
                p.close()
            if errors:
                failed.append(book+' errors')
                print('ERRORS',book,errors[:6],flush=True)
        browser.close()
    print(passed,'passed.',len(failed),'failed.',failed,flush=True)
    if failed or not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
