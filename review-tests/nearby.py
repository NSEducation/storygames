"""Walk into and out of every optional place in Chromium, with no external requests."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import argparse
import shutil
from threading import Thread

from playwright.sync_api import sync_playwright
from quest_tasks import CLASSIC, ROOT, Quiet
from walk_routes import QUESTS_PER_GAME, TOTAL_QUESTS


def visit(page, scene, touch, pictures):
    find = page.locator
    stage = find('.pq-stage')
    stage.wait_for()
    classic = scene in CLASSIC

    def more(selector):
        find('.fq-explore-menu').tap()
        find(selector).tap()

    def check_markers():
        if classic:
            assert not stage.locator(':is(.pq-beacon,.pq-marker,.fq-way,.fq-exit,.fq-bubble):visible').count()
        else:
            assert find('.fq-way').is_visible(), scene
            assert find('.pq-beacon:visible').count() == 3

    check_markers()
    start = find('.pq-count').text_content()
    label = find('.pq-location').inner_text()
    if pictures:
        find('.fq-game').screenshot(path=pictures / (scene + '.png'))
    if touch and classic:
        more('.fq-passage')
    elif touch:
        find('.fq-way').tap()
    else:
        stage.press('4')
    page.wait_for_function("document.querySelector('.pq-stage').dataset.place && document.querySelector('.pq-stage').dataset.place!=='quest'")
    assert find('.pq-location').inner_text() != label
    assert not find('.fq-way').is_visible()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    if pictures:
        find('.fq-game').screenshot(path=pictures / (scene + '-nearby.png'))
    for i in range(2):
        if classic:
            check_markers()
        if touch and classic:
            more(f'.pq-targets button[data-stop="{i}"]')
        elif touch:
            find('.pq-beacon').nth(i).tap()
        else:
            stage.press(str(i + 1))
        find('.fq-widen').wait_for()
        assert not find('.pq-beacon:visible').count()
        assert find('.fq-line').inner_text() in find('.fq-reading').text_content()
        assert page.evaluate("""()=>{
          const gl=document.querySelector('.pq-world').getContext('webgl');
          return !gl.isContextLost()&&!gl.getError();
        }""")
        if touch:
            find('.fq-widen').tap()
        else:
            stage.press('Escape')
    if classic:
        back = 'Back to yard' if scene == 'pubnicoYard' else 'Back to hall'
        assert find('.fq-passage').inner_text() == back
    if touch:
        find('.fq-passage').tap()
    else:
        stage.press('3')
    find('.pq-stage[data-place=quest]').wait_for()
    check_markers()
    assert find('.pq-count').text_content() == start
    assert find('.pq-location').inner_text() == label
    assert find('.pq-near').get_attribute('data-stop') == '3'
    stage.press('1')
    clue = page.evaluate('STORY_WALKS[current].clues[0][0]') if classic else find('.pq-beacon').first.get_attribute('title')
    if scene == 'fishingWalk704':
        # The hall describes the tin. Instructions live in Hint.
        find('.fq-heading .fq-label').filter(has_text=clue).wait_for()
        assert 'Alice' in find('.fq-line').inner_text()
        assert not find('.fq-item').count()
        assert find('.pq-count').text_content() == start
    else:
        find('.pq-detail').wait_for()
        assert find('.pq-detail').text_content().startswith(clue)
    print('OK', scene, flush=True)


def check_crossing(browser, origin):
    """A live animal, reduced motion, field book, and context loss in Émile's house."""
    page = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True)
    page.route('**/*', lambda r: r.continue_() if r.request.method == 'GET' and r.request.url.startswith(origin) else r.abort())
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.add_init_script("""{
      // Observe just the moving mesh, without changing the scene clock.
      const proto=WebGLRenderingContext.prototype, upload=proto.bufferData;
      window.crossingPositions=[];
      proto.bufferData=function(target,data,usage){
        if(usage===this.STREAM_DRAW)crossingPositions.push(data[0]);
        return upload.apply(this,arguments);
      };
    }""")
    page.goto(origin + 'day-the-soldiers-came/')
    page.evaluate('go("703",false)')
    find = page.locator
    stage = find('.pq-stage')
    find('.pq-launch').tap()
    page.wait_for_function('new Set(crossingPositions).size>3')
    page.emulate_media(reduced_motion='reduce')
    find('.fq-pause[hidden]').wait_for(state='attached')
    count = page.evaluate('crossingPositions.length')
    page.wait_for_timeout(600)
    # A late texture load may redraw the stationary cat.
    assert page.evaluate('n=>new Set(crossingPositions.slice(n-1)).size===1', count)
    stage.press('4')
    inside = find('.pq-stage[data-place=kitchen]')
    inside.wait_for()
    page.keyboard.down('ArrowRight')
    try:
        page.wait_for_function("Number(document.querySelector('.pq-stage').dataset.x)>0")
    finally:
        page.keyboard.up('ArrowRight')
    stage.press('1')
    find('.fq-widen').wait_for()
    stage.press('Escape')
    stage.press('e')
    find('.fq-widen').wait_for()
    find('.fq-widen').tap()
    assert not find('.fq-book').count()
    stage.press('3')
    find('.pq-stage[data-place=quest]').wait_for()
    find('.fq-explore-menu').tap()
    find('.pq-targets button').first.tap()
    find('.pq-detail').wait_for()
    assert stage.get_attribute('data-place') == 'quest'
    source, recipient = page.evaluate('FIELD_TASKS.pubnicoYard.pair')
    for i in [source, recipient, 3 - source - recipient]:
        stage.press(str(i + 1))
        page.wait_for_function("""i=>{
            const detail=document.querySelector('.pq-detail');
            return detail.offsetWidth && detail.textContent.startsWith(STORY_WALKS[703].clues[i][0]);
        }""", arg=i)
        if i != recipient:
            find('.fq-act').tap()
        stage.press('4')
        inside.wait_for()
        if i == source:
            stage.press('Escape')
            find('.fq-item').tap()
            assert find('.fq-item').get_attribute('aria-pressed') == 'true'
        elif i == recipient:
            find('.fq-explore-menu').tap()
            find('.fq-navigation > summary').tap()
            find('.pq-home').tap()
            assert stage.get_attribute('data-place') == 'quest'
    page.evaluate("""document.querySelector('.pq-world').getContext('webgl')
                    .getExtension('WEBGL_lose_context').loseContext()""")
    find('.pq-body .pq-vista').wait_for()
    assert find('.fq-reading').is_visible()
    assert 'Pubnico' in find('.pq-location').inner_text()
    assert find('.fq-finish').is_visible()
    find('.fq-return').tap()
    find('#myJourney').tap()
    find('.jr-menu button:has-text("Field book")').tap()
    assert find('.jr-note').count() == find('.jr-record').count() == 3
    assert not errors, errors
    page.close()
    print('OK animal crossing, motion preference, field book, E, context loss and My Journey')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--crossing', action='store_true')
    parser.add_argument('--touch', action='store_true')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--pictures', type=Path)
    parser.add_argument('--game', action='append', choices=QUESTS_PER_GAME)
    args = parser.parse_args()
    if args.pictures:
        args.pictures.mkdir(exist_ok=True, parents=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=ROOT)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        origin = f'http://127.0.0.1:{server.server_port}/'
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
            args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
        if args.crossing:
            check_crossing(browser, origin)
            browser.close()
            server.shutdown()
            return
        page = browser.new_page(reduced_motion='reduce', is_mobile=args.touch, has_touch=args.touch,
            viewport=dict(width=390, height=844) if args.touch else dict(width=1366, height=768))
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.set_default_timeout(18000)
        page.route('**/*', lambda r: r.continue_() if r.request.method == 'GET' and r.request.url.startswith(origin) else r.abort())
        if args.preview:
            page.goto(origin + 'quest-preview/')
            scenes = page.evaluate('games.flatMap((b,i)=>Object.entries(b.quests).map(([id,q])=>[i,id,q.setting]))')
            assert len(scenes) == 20
            for index, passage, scene in scenes:
                page.evaluate('([i,id])=>{book.value=i;changeBook(id)}', [index, passage])
                if page.locator('.dory-walk').count():
                    page.locator('.dory-walk').press('Enter')
                page.locator('.pq-walk').press('Enter')
                visit(page, scene, args.touch, args.pictures)
                assert not errors, errors
        else:
            total = 0
            for slug in args.game or QUESTS_PER_GAME:
                page.goto(origin + slug + '/')
                scenes = page.evaluate('Object.entries({...STORY_WALKS,...PERSPECTIVE_QUESTS}).map(([id,q])=>[id,q.setting])')
                assert len(scenes) == QUESTS_PER_GAME[slug], (slug, len(scenes))
                for passage, scene in scenes:
                    print('Opening', scene, flush=True)
                    page.evaluate('id=>go(id,false)', passage)
                    before = page.evaluate('JSON.stringify([current,trail])')
                    page.locator('.pq-launch').press('Enter')
                    if scene == 'fishingWalk704':
                        page.locator('.hall-continue').press('Enter')
                    if page.locator('.dory-walk').count():
                        page.locator('.dory-walk').press('Enter')
                    visit(page, scene, args.touch, args.pictures)
                    page.locator('.fq-return' if scene in CLASSIC else '.pq-body > .secondary').press('Enter')
                    assert before == page.evaluate('JSON.stringify([current,trail])')
                    assert not errors, errors
                    total += 1
            assert args.game or total == TOTAL_QUESTS, total
        browser.close()
        server.shutdown()


if __name__ == '__main__':
    main()
