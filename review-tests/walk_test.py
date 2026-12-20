"""Exercise every added walk in a local checkout. No live site calls or saves.

Usage: python3 walk_test.py repo_path output_dir
The only passage shortcut is go(id, false). Movement, discovery, text mode and
leaving the walk all use actual buttons. Desktop uses a mouse + keyboard.
Mobile uses touch emulation and the game's reduced-motion option by default.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import sys
import threading
import time
import traceback

from playwright.sync_api import sync_playwright

GAMES = ['day-the-soldiers-came', 'what-the-box-remembers', 'milling-table',
         'words-we-carry', 'world-war-one']
VIEWPORTS = {'desktop': (1366, 768), 'mobile': (390, 844)}
# Read data from each actual story. A teacher catalogue cannot list these walks.
WALKS = """() => {
  if (typeof STORY_WALKS==='undefined') throw Error('STORY_WALKS is missing from this build');
  return Object.entries(STORY_WALKS).map(([id, walk]) => ({
    id, from: String(walk.from), setting: walk.setting, location: walk.location,
    passageFound: Boolean(STORY[id]), sourceFound: Boolean(PERSPECTIVE_QUESTS[walk.from]),
    clues: walk.clues.map(c=>c[0]), stops: walk.walk.stops
  }));
}"""
PASSAGE = """() => ({
  id:String(current), words:document.querySelector('#sheet .story')?.textContent,
  choices:[...document.querySelectorAll('#sheet .choice,#sheet button.primary')]
    .filter(b=>!b.closest('.pq-card')).map(b=>[b.textContent,b.disabled]),
  trail:trail.map(String)
})"""
# A separate geometry check covers initial point → each stop plus every
# directed pair of stops. The UI tests below still walk the real scene.
GEOMETRY = """id => {
  const plan=STORY_WALKS[id].walk;
  const paths=pqRoutes(plan);
  let tested=0, detours=0;
  for (const start of [[-56,110], ...plan.stops]) {
    for (const end of plan.stops) {
      if (start===end) continue;
      const path=paths.route(start,end);
      if (!paths.open(...start) || !path?.length ||
          !path.every((point,i)=>paths.open(...point) && paths.clear(i ? path[i-1] : start, point)))
        throw Error('No safe route between '+start+' and '+end);
      tested++;
      if(path.length>1) detours++;
    }
  }
  return {tested,detours};
}"""
POSITION = """el => [+el.dataset.x, +el.dataset.z]"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def require(test, message):
    if not test:
        raise AssertionError(message)


def run_walk(page, rec, options):
    walk = rec['walk']
    sid = walk['id']
    touch = rec['viewport'] == 'mobile'
    require(walk['sourceFound'] and walk['passageFound'], 'Source quest or story passage missing')
    require(len(walk['clues']) == len(walk['stops']) > 0, 'Missing stops or mismatched clues')

    def use(button, *, keyboard=False):
        if touch:
            button.evaluate("b=>b.scrollIntoView({block:'center',behavior:'instant'})")
            button.tap()
        elif keyboard:
            button.press('Enter')
        else:
            button.click()

    rec['geometry'] = page.evaluate(GEOMETRY, sid)
    page.evaluate('id=>go(id,false)', sid)
    before = page.evaluate(PASSAGE)
    require(before['id'] == sid and before.get('words'), f'Expected passage {sid}, saw {before["id"]}')
    rec['choicesBefore'] = len(before['choices'])
    launch = page.locator('.pq-launch')
    use(launch)
    if page.locator('.hall-history[open]').count():
        use(page.locator('.hall-continue'))
    stage = page.locator('.pq-stage')
    stage.wait_for(state='visible')
    require(stage.evaluate("s=>s.classList.contains('pq-roaming')"), 'Walk should open in roaming mode')
    require(page.locator('.pq-world').is_visible(), 'Missing 3D canvas')
    require(not page.locator('.pq-vista:visible').count(), 'Unexpected still picture fallback')
    targets = page.locator('.pq-targets button')
    require(targets.count() == len(walk['stops']), 'Wrong number of destination buttons')
    rec['motionReduced'] = page.evaluate("Boolean(motionOff())")
    rec['location'] = page.locator('.pq-location').inner_text()
    rec['start'] = stage.evaluate(POSITION)
    stage.evaluate("s=>s.scrollIntoView({block:'center',behavior:'instant'})")
    page.evaluate('document.fonts.ready')
    page.evaluate("()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")
    rec['screenshot'] = rec['name'] + '.png'
    page.screenshot(path=options.output_dir / rec['screenshot'])
    if options.stage_shots:
        stage.screenshot(path=options.output_dir / (rec['name']+'-stage.png'))
    rec['overflow'] = page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
    require(rec['overflow'] <= 1, f'Page overflows by {rec["overflow"]} pixels')
    rec['visited'] = []
    for i, expected in enumerate(walk['clues']):
        rec['step'] = f'Walk to {i+1} · {expected}'
        target = targets.nth(i)
        require(target.get_attribute('data-stop') == str(i), 'Wrong target sequence')
        use(target, keyboard=True)
        near = page.locator(f'button.pq-near[data-stop="{i}"]:not(:disabled)')
        near.wait_for(state='visible')
        here = stage.evaluate(POSITION)
        require(here != (rec['visited'][-1]['at'] if i else rec['start']),
                f'Position unchanged on approach to stop {i+1}')
        require(expected in near.inner_text(), 'Nearby button references wrong clue')
        use(near)
        detail = page.locator('.pq-detail')
        detail.wait_for(state='visible')
        require(expected in detail.inner_text(), 'Wrong observation after walking')
        require(expected in page.locator('.pq-note[data-active=true] h3').inner_text(),
                'Wrong notebook entry after walking')
        rec['visited'].append({'index': i, 'label': expected, 'at': here})

    rec['step'] = 'Text view'
    use(page.locator('.pq-modes button:last-child'), keyboard=True)
    require(stage.is_hidden(), '3D stage still visible in text mode')
    clues = page.locator('.pq-clues button')
    require(clues.count() == len(walk['clues']), 'Missing text alternatives')
    rec['textClues'] = 0
    for i, expected in enumerate(walk['clues']):
        clue = clues.nth(i)
        use(clue, keyboard=True)
        require(clue.get_attribute('aria-pressed') == 'true', 'Text clue inactive')
        require(expected in page.locator('.pq-detail').inner_text(), 'Wrong text clue')
        rec['textClues'] += 1

    rec['step'] = 'Return to story'
    use(launch)
    require(launch.get_attribute('aria-expanded') == 'false' and not stage.count(),
            '3D stage did not close')
    require(page.evaluate(PASSAGE) == before, 'Passage, story, choices or history changed')
    rec['returned'] = sid
    rec.pop('step', None)


def run_view(browser, view, slug, options, url, report):
    width, height = VIEWPORTS[view]
    touch = view == 'mobile'
    reduced = options.motion == 'reduce' or options.motion == 'auto' and touch
    context = browser.new_context(viewport={'width': width, 'height': height},
        is_mobile=touch, has_touch=touch, reduced_motion='reduce' if reduced else 'no-preference',
        service_workers='block')
    page = context.new_page()
    page.set_default_timeout(options.timeout)
    issues = []

    def network(route):
        req = route.request
        if req.method != 'GET' or not req.url.startswith(url):
            issues.append('Blocked external request or write ' + req.url[:100])
            return route.abort()
        route.continue_()

    page.route('**/*', network)
    page.on('pageerror', lambda e: issues.append(str(e)[:400]))
    page.on('console', lambda m: issues.append(m.text[:400]) if m.type == 'error' else None)
    page.on('response', lambda r: issues.append(f'{r.status} {r.url}') if r.status >= 400 else None)
    try:
        page.goto(url + slug + '/')
        walks = page.evaluate(WALKS)
        require(walks, 'No new walks found')
        for walk in walks:
            if options.ids and walk['id'] not in options.ids:
                continue
            name = f"{slug}-{walk['id']}-{view}"
            print('START', name, walk.get('setting'), flush=True)
            row = dict(name=name, game=slug, walk=walk, viewport=view, passed=False)
            report['cases'].append(row)
            start = time.monotonic()
            try:
                run_walk(page, row, options)
                require(not issues, repr(issues))
                row['passed'] = True
            except Exception as err:
                row['failed'] = str(err)[:1200]
                row['issues'] = issues[:10]
                traceback.print_exc(limit=3)
                try:
                    row['state'] = page.evaluate("""()=>({
                      passage:String(current), notice:document.querySelector('.pq-notice')?.innerText,
                      near:document.querySelector('.pq-near')?.innerText,
                      mode:document.querySelector('.pq-mode')?.innerText})""")
                    page.screenshot(path=options.output_dir/(name+'-error.png'), timeout=8000)
                except Exception:
                    pass
            row['seconds'] = round(time.monotonic()-start, 2)
            print('PASS' if row['passed'] else 'FAIL', name, row['seconds'], row.get('step',''),
                  row.get('state',''), flush=True)
            issues.clear()
            save(report, options)
    finally:
        context.close()


def save(report, options):
    (options.output_dir/'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo_path', type=Path)
    parser.add_argument('output_dir', type=Path)
    parser.add_argument('--games', nargs='+', choices=GAMES, default=GAMES)
    parser.add_argument('--views', nargs='+', choices=list(VIEWPORTS), default=list(VIEWPORTS))
    parser.add_argument('--ids', nargs='+')
    parser.add_argument('--timeout', type=int, default=45000)
    parser.add_argument('--port', type=int, default=8116)
    parser.add_argument('--motion', choices=['auto','reduce','normal'], default='auto')
    parser.add_argument('--stage-shots', action='store_true')
    options = parser.parse_args()
    options.output_dir.mkdir(parents=True, exist_ok=True)
    report = {'cases': [], 'errors': [], 'viewports': VIEWPORTS}
    exe = os.getenv('CHROME_PATH') or shutil.which('chromium') or shutil.which('google-chrome')
    handler = partial(Handler, directory=str(options.repo_path.resolve()))
    with ThreadingHTTPServer(('127.0.0.1', options.port), handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/'
        browser = pw.chromium.launch(executable_path=exe, args=['--enable-unsafe-swiftshader',
            '--use-angle=swiftshader', '--disable-dev-shm-usage'])
        report['browser'] = browser.version
        for view in options.views:
            for slug in options.games:
                try:
                    run_view(browser, view, slug, options, url, report)
                except Exception as e:
                    print('ERROR', view, slug, str(e)[:260], flush=True)
                    report['errors'].append([view, slug, str(e)[:450]])
                    save(report, options)
        browser.close()
        server.shutdown()
    cases = report['cases']
    report['passed'] = sum(row['passed'] for row in cases)
    save(report, options)
    print(f"{report['passed']}/{len(cases)} walks passed. {len(report['errors'])} setup errors.")
    return int(not cases or report['passed'] != len(cases) or bool(report['errors']))


if __name__ == '__main__':
    sys.exit(main())
