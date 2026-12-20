"""Check the playable Émile mesh, graphics toggle and walking controls offline.

Uses real WebGL contexts, uploads, shaders and movement. Draws submit zero
vertices by default so this structural test can run alongside visual reviews.
Use --portraits DIR to render the player close-ups, check the face colour
and retain review captures, or --render for every frame.
"""
import argparse
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GAME = 'day-the-soldiers-came'
PREVIEW = 'quest-preview'
ORIGIN = 'https://offline.test/'
SERVICE = {'710', '713', '717', '722', '723', '785'}
CIVIL = {'701', '703', '704', '739', '770'}

# Measure the geometry at the GPU boundary without changing any game files.
# The playable figure is the last object in the static 10-float vertex buffer.
PROBE = """
(() => {
  const fast = FAST;
  const names = new WeakMap();
  function hook(proto, name, probe) {
    const original = proto[name];
    proto[name] = function(...args) {
      probe(this, args);
      return original.apply(this, args);
    };
  }
  for(const proto of [WebGLRenderingContext.prototype, WebGL2RenderingContext.prototype]){
    hook(proto, 'drawArrays', (gl, a) => {
      if (a[2] > 0) gl.canvas.draws = (gl.canvas.draws || 0)+1;
      if (fast && !window.showPortrait) a[2] = 0;
    });
    hook(proto, 'drawElements', (gl, a) => { if (fast && !window.showPortrait) a[1] = 0; });
  }
  const glp = WebGLRenderingContext.prototype;
  const uniform = glp.getUniformLocation;
  glp.getUniformLocation = function(program, name) {
    const location = uniform.call(this, program, name);
    if (location) names.set(location, name);
    return location;
  };
  hook(glp, 'uniform3fv', (gl, [loc, value]) => {
    const label = names.get(loc);
    if(label === 'actor') gl.canvas.actor = [...value];
    if(label === 'gait' && Math.hypot(value[0],value[1]) > .1)
      gl.canvas.steps = (gl.canvas.steps || 0) + 1;
  });
  hook(glp, 'texImage2D', (gl, args) => {
    const src = args.at(-1);
    if(src?.width && [gl.TEXTURE8,gl.TEXTURE9].includes(gl.getParameter(gl.ACTIVE_TEXTURE)))
      gl.canvas.face = [src.width,src.height];
  });
  hook(glp, 'bufferData', (gl, [target, values, usage]) => {
    if (target !== gl.ARRAY_BUFFER || usage !== gl.STATIC_DRAW ||
        !(values instanceof Float32Array) || values.length < 3000) return;
    const joints = {};
    let points = 0, minY = Infinity, maxY = -Infinity, capRed = 0, capBlue = 0;
    for(let i = values.length-10; i >= 0; i -= 10){
      const part = Math.round(values[i+9]*100);
      if (part < 300 || part >= 1200) break;
      for(let j = i; j < i+10; j++) if(!Number.isFinite(values[j])) throw Error('Invalid player vertex');
      minY = Math.min(minY, values[i+1]);
      maxY = Math.max(maxY, values[i+1]);
      if(part === 334) { capRed += values[i+6]; capBlue += values[i+8]; }
      joints[part] = (joints[part] || 0)+1;
      points++;
    }
    if(points > 1000) gl.canvas.mesh = {points, joints, height:maxY-minY, capRed, capBlue};
  });
})();
"""


def run(browser, args, slug):
    story = slug == GAME
    errors = []
    # Moving joints are intentionally disabled in reduced motion mode.
    context = browser.new_context(viewport=dict(width=720, height=990),
                                  reduced_motion='no-preference', service_workers='block')

    def serve(route):
        request = route.request
        relative = unquote(urlsplit(request.url).path.lstrip('/'))
        if relative == slug + '/' and args.staged:
            path = (args.staged / f'player-{slug}.html').resolve()
            base = args.staged
        else:
            path = (args.root / relative).resolve()
            base = args.root
            if path.is_dir():
                path /= 'index.html'
        if (request.url.startswith(ORIGIN) and request.method == 'GET'
                and path.is_relative_to(base) and path.is_file()):
            route.fulfill(path=path)
        else:
            errors.append(request.url[:140])
            route.abort()

    context.route('**/*', serve)
    context.add_init_script(PROBE.replace('FAST', 'false' if args.render else 'true'))
    page = context.new_page()
    page.set_default_timeout(90000 if args.render or args.portraits else 30000)
    page.on('pageerror', lambda e: errors.append(str(e)[:220]))
    page.on('console', lambda m: errors.append(m.text[:230]) if m.type == 'error'
            or m.type == 'warning' and ('INVALID_' in m.text or 'GL_ERROR' in m.text) else None)
    find = page.locator
    page.goto(ORIGIN + slug + '/?graphics=high#' + ('character=emile' if story else GAME + '/701'))
    if story:
        find('.class-start').click()
        ids = page.evaluate("""() => ['701', ...Object.keys(STORY_WALKS)
          .filter(id => String(STORY_WALKS[id].from)==='701')]""")
        assert set(ids) == CIVIL | SERVICE, ids
    else:
        ids = ['701']
    records = {}
    for i, passage in enumerate(ids):
        if story:
            page.evaluate('id => go(id,false)', passage)
            before = page.evaluate('JSON.stringify([current,trail])')
            find('.pq-launch').press('Enter')
            if passage == '704':
                find('.hall-continue').press('Enter')
        if find('.dory-walk').count():
            find('.dory-walk').press('Enter')
        stage = find('.pq-stage.pq-roaming')
        if not stage.is_visible():
            find('.pq-walk').press('Enter')
        stage.wait_for()
        canvas = find('.pq-world')
        quality = find('.fq-graphics select')

        classic = passage in ('703', '704')

        def classic_menu(selector):
            if classic and find(selector).get_attribute('aria-expanded') != 'true':
                find(selector).press('Enter')

        def home():
            classic_menu('.fq-explore-menu')
            if classic and not find('.pq-home').is_visible():
                find('.fq-navigation > summary').press('Enter')
            find('.pq-home').press('Enter')

        # Alternate the starting mode to rebuild once per passage.
        for mode in (['school', 'high'] if i % 2 else ['high', 'school']):
            if quality.input_value() != mode:
                previous = stage.evaluate('s=>[s.dataset.x,s.dataset.z]')
                classic_menu('.fq-settings')
                quality.select_option(mode)
                assert previous == stage.evaluate('s=>[s.dataset.x,s.dataset.z]')
            assert page.evaluate('pqSchool()') == (mode == 'school')
            assert canvas.is_visible()
            assert find('.pq-beacon:visible').count() == (0 if classic else 3)
            assert not find('.pq-body .pq-vista').is_visible()
            assert not errors, errors
            page.wait_for_function("() => document.querySelector('.pq-world').face")
            mesh = canvas.evaluate("""c => {
              const gl = c.getContext('webgl');
              if(!gl || gl.isContextLost() || gl.getError() || !c.draws) throw Error('WebGL failure');
              return {...c.mesh, face:c.face};
            }""")
            tag = (slug, passage, mode)
            assert mesh.get('points', 0) > 3000 and mesh['points'] % 3 == 0, (tag, mesh)
            assert 35 < mesh['height'] < 95, (tag, mesh)
            # Face, eyes, hair, cap, torso, articulated arms and legs.
            assert all(str(key) in mesh['joints'] for key in
                       [306, 312, 323, 334, 400, 500, 600, 700, 800, 900, 1000, 1100]), (tag, mesh)
            # In West Pubnico the second tile belongs to the person Émile meets.
            edge = 512 if mode == 'school' else 1024
            assert mesh['face'] == [edge * (2 if passage in ('701', '703', '704') else 1), edge], (tag, mesh)
            classic_menu('.fq-settings')
            inspect = find('.fq-self')
            assert inspect.is_visible() and inspect.get_attribute('aria-pressed') == 'false'
            position = stage.evaluate('s=>[s.dataset.place,s.dataset.x,s.dataset.z]')
            for expected in ('true', 'false'):
                if args.portraits:
                    page.evaluate('enabled => window.showPortrait=enabled', expected == 'true')
                inspect.click()
                if args.portraits and expected == 'true':
                    capture = args.portraits / f'{slug}-{passage}-{mode}.png'
                    canvas.evaluate("c => c.scrollIntoView({block:'center',behavior:'instant'})")
                    canvas.screenshot(path=capture)
                    # In an earlier version the portrait fill mixed in texture
                    # coordinates, yielding a cyan and purple face at school.
                    from PIL import Image
                    with Image.open(capture) as frame:
                        w, h = frame.size
                        cheek = frame.convert('RGB').crop((int(w*.466), int(h*.416),
                                                          int(w*.531), int(h*.526)))
                        pixels = [cheek.getpixel((x, y)) for y in range(cheek.height) for x in range(cheek.width)]
                        assert sum(r > b for r, g, b in pixels) > .60*len(pixels), (tag, capture)
                assert inspect.get_attribute('aria-pressed') == expected
                assert position == stage.evaluate('s=>[s.dataset.place,s.dataset.x,s.dataset.z]')
            x = float(stage.get_attribute('data-x'))
            stage.focus()
            page.keyboard.down('ArrowRight')
            try:
                page.wait_for_function("""x=>{
                  const s=document.querySelector('.pq-stage'), c=s.querySelector('.pq-world');
                  return +s.dataset.x>x && c.actor?.[0]>x && c.steps>0;
                }""", arg=x, timeout=5000)
            finally:
                page.keyboard.up('ArrowRight')
            home()
            assert float(stage.get_attribute('data-x')) == x
            classic_menu('.fq-settings')
            find('.fq-follow').press('Enter')
            assert find('.fq-follow').get_attribute('aria-pressed') == 'true'
            find('.fq-follow').press('Enter')
            assert canvas.evaluate("c=>!c.getContext('webgl').getError()")
            assert not errors, errors
            if args.rooms:
                page.emulate_media(reduced_motion='reduce')
                for exit_button in ['.fq-passage', '.fq-road']:
                    classic_menu('.fq-explore-menu')
                    if not find(exit_button).is_visible():
                        continue
                    find(exit_button).press('Enter')
                    # The preview has no data-place until the first transition.
                    # Wait until the walk has actually reached the room.
                    find('.pq-stage.pq-roaming[data-place]:not([data-place=quest])').wait_for()
                    assert canvas.is_visible(), (tag, exit_button)
                    classic_menu('.fq-settings')
                    inspect.press('Enter')
                    assert inspect.get_attribute('aria-pressed') == 'true'
                    inspect.press('Enter')
                    assert not canvas.evaluate('c=>c.getContext("webgl").getError()')
                    classic_menu('.fq-explore-menu')
                    find('.fq-passage').press('Enter')
                    find('.pq-stage.pq-roaming[data-place=quest]').wait_for()
                    home()
                page.emulate_media(reduced_motion='no-preference')
            records[passage, mode] = mesh
        assert records[passage, 'high']['points'] > records[passage, 'school']['points']
        print(slug, passage, 'service' if passage in SERVICE else 'civilian',
              'triangles High/School', *(records[passage, m]['points']//3 for m in ('high', 'school')),
              'controls OK', flush=True)
        if story:
            find('.fq-return' if classic else '.pq-launch').press('Enter')
            assert page.evaluate('JSON.stringify([current,trail])') == before
    assert not errors, errors
    context.close()
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--staged', type=Path, help='Directory containing player-<slug>.html')
    parser.add_argument('--rooms', action='store_true', help='Visit each adjoining room in both settings')
    parser.add_argument('--render', action='store_true')
    parser.add_argument('--portraits', type=Path, help='Check close-ups with Pillow and save PNGs')
    args = parser.parse_args()
    args.root = args.root.resolve()
    if args.portraits:
        args.portraits.mkdir(parents=True, exist_ok=True)
    if args.staged:
        args.staged = args.staged.resolve()
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage'])
        game = run(br, args, GAME)
        preview = run(br, args, PREVIEW)
        br.close()
    for mode in ('high', 'school'):
        assert game['701', mode] == preview['701', mode]
        cap = lambda p: game[p, mode]['capRed'] / game[p, mode]['capBlue']
        assert min(map(cap, SERVICE)) > max(map(cap, CIVIL))
    print('11 quests and preview, both outfits, High and School OK')
