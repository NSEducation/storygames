"""Check every walk-up conversation in Chromium. All requests stay local.

The default run checks all embedded quests with a Chromebook viewport and keyboard.
Use --since cbec9e4 to check only newly added quest passages.
Combine --preview, --touch and --text to check the standalone page, phone
controls and WebGL fallback. Use --pictures DIR to collect walking portraits.
"""
import argparse
import base64
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import shutil
from threading import Thread
from time import monotonic

from playwright.sync_api import sync_playwright
from five_walks import GAMES, previous_walks
from quest_tasks import ROOT, Quiet
from walk_routes import QUESTS_PER_GAME, TOTAL_QUESTS


def activate(button, touch):
    if touch:
        button.tap()
    else:
        button.press('Enter')


def progress(page):
    """Both the visible counts and the saved clues and actions must be unchanged."""
    return page.evaluate("""() => [
        document.querySelector('.pq-count').textContent,
        document.querySelector('.fq-total, .fq-progress').textContent,
        Object.keys(localStorage).filter(k => k.startsWith('storygames-perspective-discovery-')
            || k.startsWith('storygames-web-preview-')).sort().map(k => [k, localStorage[k]])
    ]""")


def save_portrait(canvas, path):
    # Check the portrait copy, not the live scene behind the dialog.
    data = canvas.evaluate("""canvas => {
        const pixels = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
        return new Uint32Array(pixels.buffer).some((c, i, a) => c !== a[0]) ? canvas.toDataURL() : null;
    }""")
    assert data, f'Blank portrait {path}'
    path.write_bytes(base64.b64decode(data.split(',', 1)[1]))


def conversations(page, args, scene, area, people, classic):
    buttons = page.locator('.fq-people button:visible')
    chat = page.locator('dialog.fq-chat[open]')
    for i, person in enumerate(people):
        if classic and not args.text:
            activate(page.locator('.fq-explore-menu'), args.touch)
        buttons.first.wait_for()
        assert buttons.count() == len(people), (scene, area, buttons.all_text_contents())
        name = person['name']
        tag = (scene, area, name)
        assert name in buttons.nth(i).text_content(), tag
        activate(buttons.nth(i), args.touch)
        chat.wait_for()
        assert chat.locator('h3').text_content() == name, tag
        hall = scene.endswith('-fishingWalk704') and not args.preview
        assert chat.evaluate("d => d.classList.contains('hall-talk')") == hall, tag
        if hall and not args.text:
            assert chat.evaluate('''d => {
                const pic = d.querySelector('.fq-portrait').getBoundingClientRect();
                const bubble = d.querySelector('.fq-exchange').getBoundingClientRect();
                return pic.width > 0 && pic.right < bubble.left && pic.bottom > bubble.top &&
                       pic.top < bubble.bottom && d.getBoundingClientRect().top >= 0;
            }'''), tag
        if scene.endswith('-fishingWalk704'):
            assert chat.locator('.fq-ask:visible').inner_text() == 'Hello, Émile!', tag
        assert chat.evaluate('d => d.scrollWidth <= d.clientWidth + 1'), tag
        if not args.text and 'stop' in person:
            position = page.locator('.pq-stage').evaluate('s => [+s.dataset.x, +s.dataset.z]')
            assert all(abs(a-b) < 1 for a, b in zip(position, person['stop'])), (tag, position)
        canvas = chat.locator('canvas.fq-portrait, .fq-portrait canvas')
        if args.text:
            assert not canvas.is_visible(), tag
        elif args.pictures:
            canvas.wait_for()
            save_portrait(canvas, args.pictures / f'{scene}-{area}-{i+1}.png')

        choices = chat.locator('.fq-questions button:visible')
        assert choices.count() == len(person['turns']) == 2, tag
        for question, reply, follow, more in person['turns']:
            for prompt, expected in [(question, reply), (follow, more)]:
                option = choices.filter(has_text=prompt)
                assert option.count() == 1, (tag, prompt, choices.all_text_contents())
                activate(option, args.touch)
                answer = chat.locator('.fq-said')
                assert answer.is_visible() and answer.text_content() == expected, (tag, prompt)
                if classic:
                    assert not choices.count() and not chat.locator('.fq-asked').count(), tag
                    advance = chat.locator('.fq-continue')
                    assert advance.evaluate('el => document.activeElement === el'), tag
                    activate(advance, args.touch)
                    if hall:
                        assert chat.locator('.fq-ask:visible').text_content() == expected, tag
                else:
                    assert answer.evaluate('el => document.activeElement === el'), tag
            assert not choices.filter(has_text=follow).count(), tag
        if i == 0:
            activate(chat.locator('.fq-again'), args.touch)
            assert choices.count() == 2, tag
            for question, *_ in person['turns']:
                assert choices.filter(has_text=question).count() == 1, tag
        if area != 'side' and i == 0:
            page.keyboard.press('Escape')
        else:
            activate(chat.locator('.fq-bye'), args.touch)
        chat.wait_for(state='hidden')
        if scene.endswith('-fishingWalk704'):
            assert not page.locator('.fq-greeting').is_visible(), tag
            if args.text:
                activate(buttons.nth(i), args.touch)
                assert chat.locator('.fq-ask:visible').inner_text() == 'Hello, Émile!', tag
                activate(chat.locator('.fq-bye'), args.touch)
                chat.wait_for(state='hidden')


def meet_alice(page, touch):
    """Try Alice herself, then her portrait, before using the conversation menu."""
    canvas = page.locator('.pq-world')
    stage = page.locator('.pq-stage')
    position = lambda: stage.evaluate('s => [s.dataset.x, s.dataset.z]')
    start = position()
    def point(x, y):
        size = canvas.bounding_box()
        action = canvas.tap if touch else canvas.click
        action(position=dict(x=size['width'] * x, y=size['height'] * y))
    for close in (False, True):
        if close:
            activate(page.locator('.fq-verb-look'), touch)
            point(.406, .515)
            page.locator('.fq-widen').wait_for()
            assert 'Clare' in page.locator('.fq-line').inner_text()
            point(.5, .36)
        else:
            point(.406, .515)
        chat = page.locator('.fq-chat[open]')
        assert chat.locator('h3').text_content() == 'Alice Comeau'
        assert chat.locator('.fq-questions button:visible').count() == 2
        # A tap on the portrait is inside the conversation. A tap in
        # the blurred space above it should return to exactly this view.
        portrait = chat.locator('.fq-portrait')
        if touch:
            portrait.tap()
        else:
            portrait.click()
        assert chat.is_visible()
        background = chat.tap if touch else chat.click
        background(position={'x': 24, 'y': 24})
        chat.wait_for(state='hidden')
        page.wait_for_function("document.activeElement.matches('.pq-stage')")
        assert page.locator('.fq-widen').is_visible() == close
        assert position() == start
    activate(page.locator('.fq-widen'), touch)
    activate(page.locator('.fq-verb-walk'), touch)


def visit(page, args, slug, setting):
    scene = f'{slug}-{setting}'
    # The whole gallery and the embedded walks now have the icon toolbar.
    classic = page.locator('.pq-card.fq-classic').count() == 1
    people = page.evaluate('key => WALK_PEOPLE[key]', setting)
    assert people['main'] and people['side'], scene
    main = list(people['main'])
    if 'bench' in people:
        main.append(people['bench'])
    stage = page.locator('.pq-stage')
    before = progress(page)
    if args.text:
        assert not stage.is_visible(), scene
        if not args.preview:
            assert page.evaluate("document.activeElement.matches('.fq-people button')"), scene
        conversations(page, args, scene, 'text', [*main, people['side']], classic)
    else:
        page.locator('.pq-stage.pq-roaming').wait_for()
        location = page.locator('.pq-location')
        start = location.inner_text()
        if setting == 'fishingWalk704' and not args.preview:
            meet_alice(page, args.touch)
            assert progress(page) == before, scene
        conversations(page, args, scene, 'main', main, classic)
        assert progress(page) == before, scene
        if args.touch and classic:
            page.locator('.fq-explore-menu').tap()
            page.locator('.fq-passage').tap()
        elif args.touch:
            page.locator('.fq-way').tap()
        else:
            stage.press('4')
        page.locator('.pq-stage[data-place]:not([data-place=quest])').wait_for()
        assert location.inner_text() != start, scene
        conversations(page, args, scene, 'side', [people['side']], classic)
        if args.touch:
            page.locator('.fq-passage').tap()
        else:
            stage.press('3')
        page.locator('.pq-stage[data-place=quest]' if classic else '.fq-way').wait_for()
        assert location.inner_text() == start and stage.get_attribute('data-place') == 'quest', scene
        assert page.locator('.pq-world').evaluate("""c => {
            const gl = c.getContext('webgl');
            return gl && !gl.isContextLost() && !gl.getError();
        }"""), scene
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), scene
    assert progress(page) == before, scene
    return len(main) + 1


def run(page, args, origin):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' and 'ERR_FAILED' not in m.text else None)
    page.route('**/*', lambda r: r.continue_() if r.request.method == 'GET'
               and r.request.url.startswith(origin) else r.abort())
    if args.text:
        page.add_init_script("""{
            const get = HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext = function(type, ...args) {
                return type.startsWith('webgl') ? null : get.call(this, type, ...args);
            };
        }""")
    total = speakers = skipped = 0
    if args.preview:
        page.goto(origin + 'quest-preview/')
    for slug in args.game or GAMES:
        if args.preview:
            scenes = page.evaluate("""slug => Object.entries(games[folders.indexOf(slug)].quests)
                .map(([id, q]) => [id, q.setting])""", slug)
        else:
            page.goto(origin + slug + '/')
            scenes = page.evaluate("""Object.entries({...STORY_WALKS, ...PERSPECTIVE_QUESTS})
                .map(([id, q]) => [id, q.setting])""")
            assert len(scenes) == QUESTS_PER_GAME[slug], (slug, len(scenes))
            if args.since:
                previous = previous_walks(slug, args.since)
                missing = previous - dict(scenes).keys()
                assert not missing, (slug, 'missing previous walks', missing)
                scenes = [(i, setting) for i, setting in scenes if i not in previous]
                skipped += len(previous)
        for passage, setting in scenes:
            if args.scene and args.scene != setting:
                continue
            start = monotonic()
            print('Opening', slug, setting, flush=True)
            if args.preview:
                page.evaluate('([slug, id]) => {book.value = folders.indexOf(slug); changeBook(id)}',
                              [slug, passage])
                if page.locator('.dory-walk').count():
                    activate(page.locator('.dory-walk'), args.touch)
                if not args.text and not page.locator('.pq-stage.pq-roaming').count():
                    activate(page.locator('.pq-walk'), args.touch)
            else:
                page.evaluate('id => go(id, false)', passage)
                route = page.evaluate('JSON.stringify([current, trail])')
                activate(page.locator('.pq-launch'), args.touch)
                if setting == 'fishingWalk704':
                    note = page.locator('.hall-history[open]')
                    assert note.is_visible()
                    if args.touch:
                        page.touchscreen.tap(18, 18)
                    else:
                        page.keyboard.press('Escape')
                    note.wait_for(state='hidden')
                if page.locator('.dory-walk').count():
                    activate(page.locator('.dory-walk'), args.touch)
            count = visit(page, args, slug, setting)
            if not args.preview:
                activate(page.locator('.fq-return' if page.locator('.pq-card.fq-classic').count() else '.pq-body > .secondary'), args.touch)
                assert route == page.evaluate('JSON.stringify([current, trail])'), setting
            assert not errors, errors
            total += 1
            speakers += count
            print(f'OK {setting}, {count} speakers, {monotonic()-start:.1f}s', flush=True)
    assert total and (args.game or args.scene or total + skipped == (20 if args.preview else TOTAL_QUESTS)), total
    return total, speakers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--touch', action='store_true')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--preview', action='store_true')
    source.add_argument('--since', metavar='REV', help='Only test walks added since REV')
    parser.add_argument('--text', action='store_true', help='Disable WebGL before loading pages')
    parser.add_argument('--pictures', type=Path)
    parser.add_argument('--game', action='append', choices=GAMES)
    parser.add_argument('--scene', help='Run just this setting, e.g. pubnicoYard')
    args = parser.parse_args()
    if args.pictures:
        args.pictures.mkdir(exist_ok=True, parents=True)
    start = monotonic()
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=ROOT)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
            args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
        page = browser.new_page(reduced_motion='reduce', is_mobile=args.touch, has_touch=args.touch,
            viewport=dict(width=390, height=844) if args.touch else dict(width=1366, height=768))
        total, speakers = run(page, args, f'http://127.0.0.1:{server.server_port}/')
        browser.close()
        server.shutdown()
    print(f'Passed {total} quests and {speakers} conversations in {monotonic()-start:.1f}s')


if __name__ == '__main__':
    main()
