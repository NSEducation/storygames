"""Check all nine Pubnico conversation pictures offline. Use --out DIR to save screenshots."""
import argparse
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GAME = 'day-the-soldiers-came'
PREVIEW = 'quest-preview'
ORIGIN = 'https://offline.test/'
EMILE = '.pq-illustrated.pq-speaking canvas.pq-illustration'
LOCAL = '.fq-chat[open] canvas.fq-portrait'


def run(browser, root, out, game, width, text):
    story, touch = game == GAME, width < 600
    tag = f'{game}-{width}'
    errors = []
    images = {}

    def serve(route):
        req = route.request
        path = (root / unquote(urlsplit(req.url).path.lstrip('/'))).resolve()
        if path.is_dir():
            path = path / 'index.html'
        if req.url.startswith(ORIGIN) and req.method == 'GET' and path.is_relative_to(root) and path.is_file():
            route.fulfill(path=path)
        else:
            errors.append(req.url[:120])
            route.abort()

    context = browser.new_context(viewport=dict(width=width, height=844 if touch else 768),
                                  is_mobile=touch, has_touch=touch, reduced_motion='reduce',
                                  service_workers='block')
    context.route('**/*', serve)
    if text:
        context.add_init_script("""const original=HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext=function(type,...opts){
            return type.startsWith('webgl') ? null : original.call(this,type,...opts);
          }""")
    page = context.new_page()
    page.set_default_timeout(120000)
    page.on('pageerror', lambda e: errors.append(str(e)[:220]))
    page.on('console', lambda m: errors.append(m.text[:220]) if m.type == 'error'
            or m.type == 'warning' and ('INVALID_' in m.text or 'GL_ERROR' in m.text) else None)
    locate = page.locator

    def press(selector, i=0):
        btn = locate(selector).nth(i)
        if touch:
            btn.tap()
        else:
            btn.press('Enter')

    def check_frame(name, selector=EMILE):
        if text:
            assert not locate(selector).is_visible()
            return
        canvas = locate(f'{selector}[data-shown="{name}"]')
        canvas.wait_for()
        if selector == EMILE:
            assert not locate('.pq-world').is_visible()
        # Check displayed pixels. Small RGB samples keep the comparison fast
        # even when returning to the same image several times.
        rgb = canvas.evaluate("""e=>{
          if(e.dataset.frame!==e.dataset.shown || document.documentElement.scrollWidth>innerWidth+1)
            throw Error('stale picture or horizontal overflow');
          const box=e.getBoundingClientRect();
          if(e.width<box.width || e.height<box.height || Math.abs(e.width/e.height-box.width/box.height)>.03)
            throw Error('stretched or undersized portrait');
          const probe=document.createElement('canvas');
          probe.width=32;probe.height=24;
          const ctx=probe.getContext('2d');
          ctx.drawImage(e,0,0,32,24);
          const data=ctx.getImageData(0,0,32,24).data;
          return Array.from(data).filter((v,i)=>i%4!==3);
        }""")
        assert max(rgb) - min(rgb) > 50, ('blank', name)
        if name in images:
            assert rgb == images[name], ('unexpected change', name)
            return
        for other, sample in images.items():
            delta = sum(abs(x-y) for x, y in zip(sample, rgb)) / len(rgb)
            assert delta > 3, ('pictures look the same', name, other, delta)
        images[name] = rgb
        if out:
            canvas.screenshot(path=out / f'{tag}-{name}.png')
            page.screenshot(path=out / f'{tag}-{name}-ui.jpg', quality=92)

    def healthy_world():
        assert locate('.pq-world').is_visible()
        assert not locate('.pq-illustration').is_visible()
        assert locate('.pq-world').evaluate("""e=>{
            const gl=e.getContext('webgl');
            return gl&&!gl.isContextLost()&&gl.getError()===0;
        }""")

    def measure():
        press('.fq-measure')
        dialog = locate('dialog.gauge-check[open]')
        dialog.wait_for()
        assert dialog.locator('canvas').is_visible() != text
        slider = locate('.gauge-slider')
        slider.press('ArrowRight')
        assert slider.input_value() == '17'
        assert not locate('.gauge-release').is_visible()
        press('.gauge-align')
        assert 'harbour' in locate('.gauge-note').inner_text()
        press('.gauge-release')
        assert not slider.is_visible()
        assert 'harbour' in locate('.gauge-title').inner_text()
        if not text:
            page.wait_for_timeout(300)
            assert dialog.locator('canvas').evaluate("c=>c.getContext('webgl').getError()===0")
            if out:
                dialog.screenshot(path=out / f'{tag}-return.png')
        press('.gauge-align')
        assert slider.is_visible() and not locate('.gauge-release').is_visible()
        press('.gauge-close')
        dialog.wait_for(state='hidden')
        # The dialog's close handler restores focus on the following frame.
        locate('.gauge-check').wait_for(state='detached')

    def worker(role):
        stage = locate('.pq-stage.pq-roaming')
        pos = 'e=>[e.dataset.x,e.dataset.z,e.dataset.place]'
        start = stage.evaluate(pos)
        press('.fq-watch')
        assert locate('.fq-watch').get_attribute('aria-pressed') == 'true'
        healthy_world()
        if out:
            stage.screenshot(path=out / f'{tag}-{role}-closeup.png')
        press('.fq-right')
        press('.fq-gear')
        if out:
            stage.screenshot(path=out / f'{tag}-{role}-work.png')
        press('.fq-ask-local')
        locate('.fq-chat[open]').wait_for()
        press('.fq-questions button')
        assert locate('.fq-said').is_visible()
        press('.fq-bye')
        locate('.pq-stage:focus').wait_for()
        press('.fq-watch')
        assert locate('.fq-watch').get_attribute('aria-pressed') == 'false'
        assert start == stage.evaluate(pos)
        healthy_world()

    def interview():
        press('.pq-talk')
        locate('.pq-topics').wait_for()
        check_frame('emile')
        turns = page.evaluate("PERSPECTIVE_QUESTS['701'].interview.turns")
        assert len(turns) == locate('.pq-ask').count() == 2
        for i, (ask, answer, follow, reply) in enumerate(turns):
            assert locate('.pq-ask').nth(i).inner_text().strip() == ask
            press('.pq-ask', i)
            assert locate('.pq-asked').inner_text() == ask and answer in locate('.pq-reply').inner_text()
            check_frame(('window', 'papa')[i])
            assert locate('.pq-follow').inner_text().strip() == follow
            press('.pq-follow')
            assert locate('.pq-asked').inner_text() == follow and reply in locate('.pq-reply').inner_text()
            check_frame(('thinking', 'family')[i])
            assert locate('.pq-think').is_visible() and not locate('.pq-follow').is_visible()
            press('.pq-again')
            check_frame('emile')
            assert locate('.pq-ask').nth(i).inner_text().startswith('✓')
        press('.pq-ask')
        check_frame('window')
        press('.pq-back')
        assert not locate('.pq-interview').is_visible()
        assert locate('.pq-explore').get_attribute('aria-pressed') == 'true'

    def chat(inside):
        person = page.evaluate('WALK_PEOPLE.fishing.' + ('side' if inside else 'main[0]'))
        greet, respond = ('fisher', 'speaking') if inside else ('father', 'measuring')
        press('.fq-people button', int(text and inside))
        locate('.fq-chat[open]').wait_for()
        assert locate('.fq-chat-head h3').inner_text().strip() == person['name']
        if story and not text:
            # The earlier close-up started a conversation. The walking
            # stop resumes it, including the response and the follow-up.
            assert locate('.fq-said').inner_text() == person['turns'][0][1]
            assert locate('.fq-questions button').first.inner_text() == person['turns'][0][2]
            press('.fq-again')
        check_frame(greet, LOCAL)
        for i, (_, answer, _, reply) in enumerate(person['turns']):
            press('.fq-questions button', i)
            assert locate('.fq-said').inner_text() == answer
            check_frame(respond, LOCAL)
            press('.fq-questions button[data-follow]:visible')
            assert locate('.fq-said').inner_text() == reply
            check_frame(respond, LOCAL)
        press('.fq-again')
        check_frame(greet, LOCAL)
        assert not locate('.fq-said').is_visible()
        press('.fq-bye')
        locate('.fq-chat[open]').wait_for(state='hidden')
        if not text:
            locate('.pq-stage:focus').wait_for()

    try:
        page.goto(ORIGIN + game + '/?graphics=high#' + ('character=emile' if story else GAME + '/701'))
        if story:
            press('.class-start')
            assert page.evaluate('String(current)') == '701'
            history = page.evaluate('JSON.stringify([current,trail])')
            press('.pq-launch')
        if text:
            locate('.pq-body .pq-vista img').wait_for()
            assert not locate('.dory').count()
            measure()
            interview()
            chat(False)
            chat(True)
            press('.pq-clues button')
            locate('.pq-detail').wait_for()
        else:
            locate('.dory-note[hidden]').wait_for(state='attached')
            assert locate('.dory-select').input_value() == 'high'
            press('.dory-walk')
            locate('.pq-stage').wait_for()
            if not locate('.pq-stage.pq-roaming').is_visible():
                press('.pq-walk')
            locate('.pq-stage.pq-roaming').wait_for()
            assert locate('.fq-graphics select').input_value() == 'high'
            healthy_world()
            interview()
            healthy_world()
            press('.pq-walk')
            stage = locate('.pq-stage.pq-roaming')
            x = stage.get_attribute('data-x')
            if touch:
                press('.pq-pad button[data-dir=right]')
            else:
                stage.press('ArrowRight')
            assert float(stage.get_attribute('data-x')) > float(x)
            press('.pq-home')
            assert stage.get_attribute('data-x') == x
            worker('papa')
            measure()
            chat(False)
            press('.fq-passage')
            locate('.pq-stage[data-place=store]').wait_for()
            healthy_world()
            worker('fisher')
            chat(True)
            press('.fq-passage')
            locate('.pq-stage[data-place=quest]').wait_for()
            press('.pq-targets button', 1)
            locate('.pq-detail').wait_for()
            position = stage.evaluate('e=>[e.dataset.place,e.dataset.x,e.dataset.z]')
            locate('.fq-graphics select').select_option('school')
            healthy_world()
            assert page.evaluate('pqSchool()')
            assert position == stage.evaluate('e=>[e.dataset.place,e.dataset.x,e.dataset.z]')
            assert '1 of 3' in locate('.pq-count').first.inner_text()
            press('.pq-talk')
            check_frame('window')
            press('.pq-again')
            check_frame('emile')
            press('.pq-modes button:last-child')
            locate('.fq-reading').wait_for()
            assert not locate('.pq-stage').is_visible()
            press('.pq-modes button:last-child')
            check_frame('emile')
            press('.pq-explore')
            healthy_world()
            assert len(images) == 9
        if story:
            press('.pq-launch')
            assert page.evaluate('JSON.stringify([current,trail])') == history
        else:
            page.evaluate("openQuest('5')")
            locate('.fq-reading' if text else '.pq-stage').wait_for()
            assert not locate('.pq-illustration').count()
        assert not errors, errors
        print(tag, 'text fallback' if text else 'nine distinct pictures, controls, High and School', 'OK', flush=True)
    finally:
        context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--full', action='store_true', help='Run both widths on each page')
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage'])
        cases = [(GAME, 390), (PREVIEW, 1366)]
        if args.full:
            cases.extend([(PREVIEW, 390), (GAME, 1366)])
        for slug, size in cases:
            for fallback in [True, False]:
                run(browser, args.root.resolve(), args.out, slug, size, fallback)
        browser.close()
