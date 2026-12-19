"""Offline integration checks for Émile's dory. Use --out DIR for review pictures."""
import argparse
import base64
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GAME = 'day-the-soldiers-came'
ORIGIN = 'https://local.test/'
PREVIEW = 'quest-preview'
HASH = '#' + GAME + '/701'


def run(browser, out, game, width, no_gpu=False):
    preview = game == PREVIEW
    touch = width < 600
    mode = 'school' if touch else 'high'
    tag = f'{game}-{width}'
    errors = []

    def route(request):
        path = (ROOT / unquote(urlsplit(request.request.url).path.lstrip('/'))).resolve()
        if path.is_dir():
            path = path / 'index.html'
        if (request.request.url.startswith(ORIGIN) and request.request.method == 'GET'
                and path.is_relative_to(ROOT) and path.is_file()):
            request.fulfill(path=path)
        else:
            errors.append(request.request.url[:120])
            request.abort()

    context = browser.new_context(viewport=dict(width=width, height=844 if touch else 768),
                                  reduced_motion='reduce', has_touch=touch, is_mobile=touch)
    context.route('**/*', route)
    if no_gpu:
        context.add_init_script("""const orig=HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext=function(type,...opts){
            return type.startsWith('webgl')?null:orig.call(this,type,...opts);
          }""")
    p = context.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)[:240]))
    p.on('console', lambda m: errors.append(m.text[:220]) if m.type == 'error'
         or m.type == 'warning' and ('INVALID_' in m.text or 'Harbour' in m.text) else None)
    p.set_default_timeout(50000)
    locate = p.locator

    def press(b):
        if touch:
            b.tap()
        else:
            b.press('Enter')

    def action(name):
        press(p.get_by_role('button', name=name, exact=True))

    def picture(name):
        canvas = locate('.dory-canvas')
        assert canvas.evaluate("""e=>{
            const gl=e.getContext('webgl2');
            return !gl.isContextLost()&&!gl.getError()&&e.width>=250&&e.height>=135
              &&document.documentElement.scrollWidth<=innerWidth+1;
        }"""), (name, errors)
        if out:
            canvas.screenshot(path=out/f'{tag}-{name}.jpg', quality=94)

    p.goto(ORIGIN + game + '/?graphics=' + mode + (HASH if preview else '#character=emile'))
    if not preview:
        press(locate('.class-start'))
        assert p.evaluate('String(current)') == '701'
        route_before = p.evaluate('JSON.stringify([current,trail])')
        press(locate('.pq-launch'))
    if no_gpu:
        locate('.pq-body .pq-vista img').wait_for()
        assert not locate('.dory').count()
        press(locate('.pq-clues button').first)
        locate('.pq-detail').wait_for()
    else:
        locate('.dory-note[hidden]').wait_for(state='attached')
        picture('harbour')
        assert locate('.dory-select').input_value() == mode
        if out and preview:
            # Capture a fresh frame, before the WebGL drawing buffer is discarded.
            cover = locate('.dory-canvas').evaluate("""e=>new Promise(resolve=>{
              const gl=e.getContext('webgl2'),draw=gl.drawArrays;
              gl.drawArrays=function(...args){
                draw.apply(this,args);
                if(gl.getParameter(gl.FRAMEBUFFER_BINDING))return;
                gl.drawArrays=draw;
                const c=document.createElement('canvas');
                c.width=640;c.height=360;
                c.getContext('2d').drawImage(e,0,0,640,360);
                resolve(c.toDataURL('image/webp',.94).split(',')[1]);
              };
              e.dispatchEvent(new KeyboardEvent('keydown',{key:'Home'}));
            })""")
            (out/'fishing.webp').write_bytes(base64.b64decode(cover))
        action('Haul the trap')
        p.get_by_role('button', name='Check the catch').wait_for()
        picture('trap')
        action('Check the catch')
        picture('catch')
        action('Look ashore')
        picture('store')
        action('Lower the trap')
        action('Row closer')
        locate('.dory-select').select_option('high' if touch else 'school')
        picture('changed')
        action('Walk and talk')
        if preview:
            press(locate('.pq-walk'))
        locate('.pq-roaming').wait_for()
        assert locate('.pq-count').first.inner_text().startswith('2 of 3')
        press(locate('.fq-people button').first)
        press(locate('.fq-questions button').first)
        assert locate('.fq-said').inner_text().strip()
        p.evaluate("document.querySelector('.fq-chat').close()")
        action('Back to the dory')
        action('Text view')
        locate('.fq-reading').wait_for()
        assert locate('.pq-count').first.inner_text().startswith('2 of 3')
    if preview:
        p.evaluate("openQuest('5')")
        locate('.pq-world' if not no_gpu else '.fq-reading').wait_for()
    else:
        press(locate('.pq-launch'))
        assert p.evaluate('JSON.stringify([current,trail])') == route_before
    assert not errors, errors
    print(tag, 'text fallback' if no_gpu else 'dory, clues, modes, conversation and return', 'OK', flush=True)
    context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage'])
        for slug, size in [(GAME, 390), (PREVIEW, 1366)]:
            run(br, args.out, slug, size, True)
            run(br, args.out, slug, size)
        br.close()
