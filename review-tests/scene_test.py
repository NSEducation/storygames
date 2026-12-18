"""Sweep all cue mappings via direct passage and event calls in Chromium.

This tests file selection, decoding and cancellation with the real story renderer.
pilot_test.py and matrix_test.py exercise the student-facing controls separately.
"""
import functools
import os
import shutil
import threading
from http.server import ThreadingHTTPServer

from playwright.sync_api import sync_playwright
import lifecycle_test as checks

ROUTES = {'day-the-soldiers-came':'qalipu', 'milling-table':'mary',
          'what-the-box-remembers':'ruth', 'words-we-carry':'lizzie', 'world-war-one':'nurse'}


def verify(page, expected):
    path = '/audio/' + expected + '.ogg'
    page.wait_for_function('file=>qa.starts.includes(file)', arg=path)
    assert page.evaluate('[qa.requests,qa.starts]') == [[path],[path]], path
    page.evaluate('qa.requests.length = qa.starts.length = 0')


def main():
    handler = functools.partial(checks.QuietHandler, directory=str(checks.ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        checks.URL = f'http://127.0.0.1:{server.server_port}/'
        threading.Thread(target=server.serve_forever, daemon=True).start()
        exe = os.getenv('CHROME_PATH') or shutil.which('google-chrome') or shutil.which('chromium')
        browser = pw.chromium.launch(executable_path=exe, headless=True)
        seen = set()
        for game, role in ROUTES.items():
            with checks.story(browser, game, role) as page:
                scenes, calls = page.evaluate('[SCENE_RECORDINGS, BIRD_RECORDINGS]')
                page.evaluate('go(Object.keys(SCENE_RECORDINGS)[0], false)')
                assert not page.evaluate('qa.requests.length')
                page.locator('#soundBtn').press('Enter')
                for index, (sid, plan) in enumerate(scenes.items()):
                    if index:
                        page.evaluate('id=>go(id,false)', sid)
                    assert page.evaluate('String(current)') == sid
                    for event, clip in plan.items():
                        if event != 'entry':
                            assert not page.evaluate('qa.requests.length')
                            page.evaluate('ev=>{ SND.detail(current,ev); SND.detail(current,ev); }',event)
                        verify(page, clip)
                        seen.add(clip)
                    assert not page.evaluate('qa.requests.length')
                # Exercise every allowed call directly. The ward must refuse it.
                if not plan:
                    page.evaluate("SND.chickadee()")
                    assert not page.evaluate('qa.requests.length')
                    page.evaluate('go(Object.keys(SCENE_RECORDINGS)[0],false)')
                    first = next(iter(scenes.values()))
                    if first.get('entry'):
                        verify(page, first['entry'])
                for key, clip in calls.items():
                    page.evaluate('bird=>SND.call(bird)', key)
                    verify(page, clip)
                    seen.add(clip)
                page.locator('#soundBtn').press('Enter')
                page.wait_for_function('!SND.on && qa.level()<.001')
                assert not page.evaluate('qa.requests.length')
                print('PASS',game,sum(map(len,scenes.values())),'scene events,',len(calls),'call mappings')
        assert len(seen) == 18, seen
        print('PASS all',len(seen),'selected recordings')
        browser.close()
        server.shutdown()


if __name__ == '__main__':
    main()
