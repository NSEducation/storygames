"""Exercise each prototype's cast offline with Playwright and Chromium.

Open the regular New game screen. Use the built-in review hooks to try the
standing, working and speaking poses, then visit a scene with a change in
appearance. Returning to the original passage should restore the old drawing.
"""
from argparse import ArgumentParser
import re
import shutil
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

from adventure_art import paths
from emile_walks import ROOT, ORIGIN


POSES = """hero => {
  const people = __gp.cast();
  function check(canvas, who) {
    const ctx = canvas.getContext('2d', {willReadFrequently: true});
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    if (!pixels.some((v,i) => i%4 === 3 && v > 0)) throw Error('Blank image for ' + who);
  }
  for (const who of people) {
    for (const [blink,talk] of [[false,false],[true,false],[false,true]])
      check(__gp.por(who,blink,talk), who);
    for (const [i,dir] of ['down','right','up','left'].entries())
      check(__gp.spr(who,dir,i,null,0), who);
    for (const pose of ['sit','hold','wind','reach'])
      check(__gp.spr(who,'right',0,pose,0), who);
  }
  const passage = {anne:83, emile:815, sam:44, angus:221, frank1:957, home1:438}[hero];
  if (passage) {
    const state = __gp.S(), who = hero === 'home1' ? 'tom' : hero;
    const image = () => __gp.spr(who,'right',0,null,0);
    const scene = state.scene, {fin,endpg} = state.f, before = image();
    state.scene = 'p' + passage;
    if (hero === 'anne' || hero === 'emile') {
      state.f.fin = 1;
      state.f.endpg = passage;
    }
    if (image() === before) throw Error('Stale costume for ' + who);
    Object.assign(state.f, {fin,endpg});
    state.scene = scene;
    if (image() !== before) throw Error('Failed to restore ' + who);
  }
  return people.length;
}"""


def exercise(browser, root, phone):
    errors = []

    def serve(route):
        req = route.request
        local = (root / unquote(urlsplit(req.url).path.lstrip('/'))).resolve()
        if local.is_dir():
            local /= 'index.html'
        if req.url.startswith(ORIGIN) and local.is_relative_to(root) and local.is_file():
            route.fulfill(path=local)
        else:
            errors.append(req.url[:120])
            route.abort()

    size = (390, 844) if phone else (1366, 768)
    context = browser.new_context(reduced_motion='reduce', service_workers='block',
                                  viewport=dict(width=size[0], height=size[1]),
                                  is_mobile=phone, has_touch=phone)
    context.route('**/*', serve)
    total = 0
    for route, path in paths(root).items():
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:160]))
        page.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
        page.goto(ORIGIN + route)
        start = page.locator('#bnew')
        start.tap() if phone else start.press('Enter')
        page.wait_for_function('window.__gp && __gp.S() && __gp.S().f')
        hero = re.search(r"const HERO='([^']+)'", path.read_text())
        count = page.evaluate(POSES, hero[1] if hero else 'lizzie')
        assert count and not errors, (route, errors)
        print(route, size[0], count, flush=True)
        total += count
        page.close()
    context.close()
    return total


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage',
            '--disable-background-networking'])
        desktop, mobile = [exercise(browser, args.root.resolve(), phone) for phone in (False, True)]
        assert desktop == mobile
        print('Cast entries on each screen size', desktop)
        browser.close()
