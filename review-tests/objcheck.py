"""Exercise the object study, evidence comparison and keyboard return in Chromium.

python3 review-tests/objcheck.py [--game milling-table] [--full-size] [--phone]
Reduced-size mode uses live shaders with a 160 by 90 gameplay buffer. The study
canvas and game layouts keep their original dimensions. All URLs are local.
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

# Each pair gives the new passage and the zero-based target to turn, followed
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


def open_walk(page, passage, text):
    meta = page.evaluate("""id => {
      go(id, false);
      const q = storyActivity(id);
      if (!q) throw Error('No quest at ' + id);
      const task = FIELD_TASKS[q.setting];
      document.querySelector('.pq-launch').click();
      return {clues:q.clues, targets:task.targets, goal:task.goal, key:q.setting,
              state:JSON.stringify([current,trail,RUNPATH,[...PACK]])};
    }""", passage)
    assert page.locator('.pq-stage.pq-roaming').is_visible() != text
    return meta


def study(page, meta, i, text, phone):
    selector = '.pq-clues button' if text else '.pq-beacon'
    page.locator(selector).nth(i).evaluate('node=>node.click()')
    handle = page.locator('.fq-handle')
    handle.wait_for()
    if phone:
        handle.tap()
    else:
        handle.click()
    box = page.locator('.sg-study[open]')
    box.wait_for()
    assert box.locator('h3').text_content() == meta['targets'][i]['name']
    assert box.evaluate('d=>d.scrollWidth <= d.clientWidth + 1')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
    return box


def close_study(page):
    page.keyboard.press('Escape')
    page.locator('.sg-study[open]').wait_for(state='hidden')
    # Escape restores focus before the native close event clears the study
    # and restores focus itself. Let that callback finish before pressing Enter.
    page.wait_for_function("""document.activeElement.matches('.fq-handle') &&
        !document.querySelector('.sg-study .sg-fold')""")


def back(page, meta):
    page.locator('.pq-body > .secondary').press('Enter')
    assert page.evaluate("JSON.stringify([current,trail,RUNPATH,[...PACK]])") == meta['state']
    assert page.evaluate("document.activeElement.matches('.pq-launch')")


def compare(page, text, phone):
    meta = open_walk(page, '1', text)
    box = study(page, meta, 0, text, phone)
    assert box.locator('canvas').count() == 0
    assert box.locator('.sg-source').inner_text() == meta['targets'][0]['result']
    # The unvisited stop leads to that clue. On return, the comparison
    # must use the first observation and the quest question.
    box.locator('.sg-pair').first.press('Enter')
    page.wait_for_function("""name => {
        const detail=document.querySelector('.pq-detail');
        // The native close event runs after the dialog disappears.
        return !document.querySelector('.sg-study[open],.sg-study .sg-pair') && detail.offsetWidth &&
               detail.textContent.startsWith(name);
    }""", arg=meta['clues'][1][0])
    page.locator('.fq-handle').press('Enter')
    box.wait_for()
    box.locator('.sg-pair').first.press('Enter')
    assert box.locator('[aria-live]').text_content() == meta['targets'][0]['result'] + ' ' + meta['goal']
    close_study(page)
    back(page, meta)


def turn(page, game, text, phone, pictures, cases):
    new, index, paper, reading = cases[game]
    passage, i = (paper, reading) if text else (new, index)
    meta = open_walk(page, passage, text)
    box = study(page, meta, i, text, phone)
    assert box.locator('.sg-source').is_hidden()
    if text:
        assert box.locator('canvas').count() == 0
        assert box.locator('.sg-reveal').inner_text() == 'Read the notes'
    else:
        canvas = box.locator('canvas')

        def snap(name):
            # Read the actual 2D copy of the 3D model. Count changed pixels
            # only in the picture, ignoring captions and focus outlines.
            pixels = canvas.evaluate("""c=>{
              const ctx=c.getContext('2d');
              const p=new Uint32Array(ctx.getImageData(0,0,c.width,c.height).data.buffer);
              let nonblank=0, changed=0;
              for(let j=0;j<p.length;j+=5){
                if(p[j]!==p[0])nonblank++;
                if(c.previous && p[j]!==c.previous[j])changed++;
              }
              c.previous=p;
              return [nonblank,changed];
            }""")
            assert pixels[0] > 200, (game, name, 'blank', pixels)
            if pictures:
                canvas.screenshot(path=str(pictures / f'{game}-{passage}-{name}.png'))
            return pixels[1]

        snap('front')
        box.locator('.sg-right').press('Enter')
        changed = snap('turned')
        box.locator('.sg-over').press('Enter')
        above = snap('above')
        assert min(changed, above) > 200, (game, changed, above)
        assert box.locator('.sg-over').inner_text() == 'Front view'
        assert page.locator('.pq-world').evaluate("""c=>{
          const gl=c.getContext('webgl');
          return gl && !gl.isContextLost() && gl.getError()===gl.NO_ERROR;
        }""")
        print(game, passage, 'changed samples', changed, above, flush=True)
    box.locator('.sg-reveal').press('Enter')
    note = box.locator('.sg-source')
    assert note.is_visible() and note.inner_text() == meta['targets'][i]['result']
    assert note.evaluate('p=>p===document.activeElement')
    close_study(page)
    back(page, meta)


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
                compare(page, text, args.phone)
                turn(page, game, text, args.phone, args.pictures, ELEVEN_CASES if args.new else CASES)
                page.close()
                assert not errors, errors
                print(game, 'text' if text else '3D', 'OK', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
