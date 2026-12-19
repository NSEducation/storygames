"""Check the playable meshes in all 209 quests and 20 standalone previews.

Run with Python, Playwright and Chromium. The game still creates its WebGL
buffers, compiles shaders and poses the figures. Skip rasterization like
emile_walks.py. Compare a preview with the matching in-story figure.
"""
from argparse import ArgumentParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import shutil

from playwright.sync_api import sync_playwright
from emile_walks import ROOT, ORIGIN, PROBE
from walk_routes import QUESTS_PER_GAME

CHECK = """async ([folder, id, preview]) => {
  const q = preview ? games[folders.indexOf(folder)].quests[id] : storyActivity(id);
  const c = window.castCanvas ||= document.createElement('canvas');
  const gl = c.getContext('webgl', {alpha:false,antialias:false});
  delete c.mesh;
  c.draws = 0;
  const w = pqWorld(c, q.setting, q.profile);
  try {
    await w.ready;
    w.paint(0, 0, {x:-56,z:110,yaw:.26,phase:1,moving:true,follow:false,
        orbit:0,pins:false,objects:[],projected:[],inspect:null,ambient:null});
    if(!c.mesh || !c.draws || gl.getError() || !Number.isFinite(c.mesh.height) ||
       c.mesh.height < 20 || c.mesh.height > 110) throw Error(folder + '/' + id);
    return [c.mesh.height, c.mesh.points, c.mesh.joints];
  } finally {
    w.dispose();
  }
}"""


def check(browser, root, mode):
    context = browser.new_context(reduced_motion='reduce', service_workers='block')
    errors = []

    def serve(route):
        req = route.request
        local = (root / unquote(urlsplit(req.url).path.lstrip('/'))).resolve()
        if local.is_dir():
            local /= 'index.html'
        if req.url.startswith(ORIGIN) and req.method == 'GET' and local.is_relative_to(root) and local.is_file():
            route.fulfill(path=local)
        else:
            errors.append(req.url[:100])
            route.abort()

    context.route('**/*', serve)
    context.add_init_script(PROBE.replace('FAST', 'true'))
    baseline = {}
    for game in [*QUESTS_PER_GAME, 'quest-preview']:
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:180]))
        page.on('console', lambda m: errors.append(m.text[:180]) if m.type == 'error' else None)
        page.goto(f'{ORIGIN}{game}/?graphics={mode}')
        assert page.evaluate('pqSchool()') == (mode == 'school')
        if game != 'quest-preview':
            ids, extra = page.evaluate('[Object.keys(PERSPECTIVE_QUESTS),Object.keys(STORY_WALKS)]')
            assert len(set(ids + extra)) == QUESTS_PER_GAME[game]
            for passage in ids + extra:
                mesh = page.evaluate(CHECK, [game, passage, False])
                if passage in ids:
                    baseline[game, passage] = mesh
            count = len(ids + extra)
        else:
            assert len(baseline) == 20
            for key, mesh in baseline.items():
                assert page.evaluate(CHECK, [*key, True]) == mesh, key
            count = len(baseline)
        assert not errors, errors
        print(game, mode, count, 'meshes OK', flush=True)
        page.close()
    context.close()


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--mode', choices=['school', 'high'], default='school')
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage',
            '--disable-background-networking'])
        check(browser, args.root.resolve(), args.mode)
        browser.close()
