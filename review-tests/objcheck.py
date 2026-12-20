"""Check that repeated looks stay in the scene, and Hint supplies the question.

python3 review-tests/objcheck.py [--game milling-table] [--full-size] [--phone]
Reduced-size mode uses live shaders with a 160 by 90 gameplay buffer. The
page, controls and text keep their original dimensions. All URLs are local.
"""
from argparse import ArgumentParser
from pathlib import Path
import os
import shutil
import sys

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
if HERE.name != 'review-tests':
    sys.path.insert(0, str(HERE / 'storygames' / 'review-tests'))
from five_walks import offline_page, GAMES

# Each pair gives the new passage and the zero-based target to inspect, followed
# by an earlier object walk with a paper prompt for the no-WebGL branch.
ELEVEN_CASES = {
    'words-we-carry': ('15', 2, '16', 0),
    'day-the-soldiers-came': ('27', 0, '287', 1),
    'milling-table': ('28', 0, '20', 1),
    'what-the-box-remembers': ('16', 2, '520', 1),
    'world-war-one': ('31', 2, '28', 0),
}


CASES = {
    'words-we-carry': ('13', 0, '16', 0),
    'day-the-soldiers-came': ('24', 0, '287', 1),
    'milling-table': ('4', 1, '20', 1),
    'what-the-box-remembers': ('4', 2, '520', 1),
    'world-war-one': ('13', 0, '28', 0),
}


def exercise(page, game, text, phone, pictures, cases):
    new, target, paper, reading = cases[game]
    passage, i = (paper, reading) if text else (new, target)
    meta = page.evaluate("""id => {
      go(id, false);
      const q = storyActivity(id);
      return {title:q.title, intro:q.intro, targets:FIELD_TASKS[q.setting].targets,
              state:JSON.stringify([current,trail,RUNPATH,[...PACK]])};
    }""", passage)
    root = page.locator('.pq-card')
    stage = root.locator('.pq-stage')

    def press(selector):
        control = root.locator(selector)
        if phone:
            control.tap()
        else:
            control.click()

    def snapshot(view):
        assert root.locator('dialog[open]').count() == 0
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        if pictures:
            root.screenshot(path=str(pictures / f'{game}-{passage}-{view}.png'))

    def invitation(visible):
        for selector in ('.pq-invitation', ':scope > h2', '.pq-intro'):
            assert root.locator(selector).is_visible() == visible, selector

    invitation(True)
    press('.pq-launch')
    invitation(False)
    assert root.locator('.pq-stage.pq-roaming').is_visible() != text
    press('.fq-hint')
    hint = root.locator('.fq-task-hint')
    assert hint.is_visible() and meta['title'] in hint.inner_text() and meta['intro'] in hint.inner_text()
    snapshot('hint')
    target = meta['targets'][i]
    if text:
        option = root.locator('.pq-clues button').nth(i)
        if phone:
            option.tap()
        else:
            option.click()
        snapshot('text')
        press('.fq-act')
        assert root.locator('.fq-response').inner_text() == target['result']
    else:
        press('.fq-verb-walk')
        stage.press(str(i + 1))
        root.locator('.fq-widen').wait_for()
        assert root.locator('.fq-progress').text_content() == '0/3'
        assert target['action'] in root.locator('.fq-line').inner_text()
        snapshot('arrival')
        press('.fq-verb-look')
        stage.press('Enter')
        assert root.locator('.fq-widen').is_visible()
        assert root.locator('.fq-progress').text_content() == '0/3'
        assert target['action'] in root.locator('.fq-line').inner_text()
        snapshot('repeat')
        press('.fq-verb-use')
        stage.press('Enter')
        assert root.locator('.fq-line').inner_text() == target['result']
        assert root.locator('.fq-progress').text_content() == '1/3'
        assert root.locator('.pq-world').evaluate("""c=>{
          const gl=c.getContext('webgl');
          return gl && !gl.isContextLost() && gl.getError()===gl.NO_ERROR;
        }""")
        snapshot('used')
        press('.fq-widen')
    press('.fq-return')
    invitation(True)
    assert page.evaluate("JSON.stringify([current,trail,RUNPATH,[...PACK]])") == meta['state']
    assert page.evaluate("document.activeElement.matches('.pq-launch')")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--game', action='append', choices=GAMES)
    parser.add_argument('--full-size', action='store_true')
    parser.add_argument('--phone', action='store_true')
    parser.add_argument('--pictures', type=Path)
    parser.add_argument('--new', action='store_true',
                        help='Pick a 3D object from the eleven-quest update in each game')
    args = parser.parse_args()
    if args.pictures:
        args.pictures.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or shutil.which('chromium'),
             args=['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-dev-shm-usage'])
        for game in args.game or GAMES:
            errors = []
            for text in (True, False):
                page = offline_page(browser, game, args.phone, errors, text, args.full_size)
                exercise(page, game, text, args.phone, args.pictures, ELEVEN_CASES if args.new else CASES)
                page.close()
                assert not errors, errors
                print(game, 'text' if text else '3D', 'OK', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
