"""Check Émile's hall, ward, homecoming and fishing pictures, labels and alternate portraits.
Run with python3 review-tests/pubnico_reading.py. The browser stays on localhost.
"""
from functools import partial
from http.server import ThreadingHTTPServer
import shutil
from threading import Thread

from playwright.sync_api import sync_playwright

from opening_art import Quiet, ROOT, TIPS, page_for, scene

BOOK = 'day-the-soldiers-came/'
PICTURES = {704: (12, 'Alice’s tin box'), 739: (11, 'Snowshoes'),
            807: (11, 'Uniform'), 812: (12, 'Walking cane'), 820: (11, 'Dory'),
            734: (4, 'Émile'), 735: (4, 'Cup of water'),
            753: (4, 'Arm sling'), 880: (4, 'Maman’s wool quilt'),
            771: (8, 'Lobster'),
            773: (10, 'Debate notes'), 800: (8, 'Oar'), 892: (10, 'Copied page')}
PORTRAITS = {
    'emile': [701],
    'emileQuiet': [702, 776, 777, 800, 893],
    'emileWard': [753],
    'emileFever': [737, 880],
    'emileWoods': [815],
    'emileVimy': [821],
    'emileArmy': [739, 754, 755, 756, 757, 805, 806, 807, 808, 809, 810,
                  812, 813, 814, 820, 881, 882, 891],
}

# A highlight can exist but be scrolled behind the tools when a student taps
# a label at the end of the list. Measure against both scroll containers.
VISIBLE = """mark => {
  const rect = node => node.getBoundingClientRect();
  const dialog = mark.closest('dialog');
  const canvas = rect(mark.closest('.folio-canvas'));
  const tools = rect(dialog.querySelector('.folio-tools'));
  const text = rect(dialog.querySelector('.folio-text p'));
  const r = rect(mark), x = r.left+r.width/2, y = r.top+r.height/2;
  return x>=canvas.left-1 && x<=canvas.right+1 &&
         y>=Math.max(canvas.top,tools.bottom)-1 && y<=canvas.bottom+1 &&
         text.top>=canvas.bottom-1 && text.bottom<=Math.min(rect(dialog).bottom,innerHeight)+1;
}"""


def check(browser, origin, phone):
    errors = []
    page = page_for(browser, origin, BOOK, phone, errors)

    def hit(button):
        if phone:
            button.tap()
        else:
            button.press('Enter')

    for frame, ids in PORTRAITS.items():
        for number in ids:
            assert page.evaluate("""async n => {
              const card = printSitter('emile', n);
              await card.decode();
              return card.dataset.sitting;
            }""", number) == frame, (number, frame)

    for number, (count, key) in PICTURES.items():
        art = scene(page, number)
        tips = art.evaluate(TIPS)
        if number in (734, 735, 753, 880):
            assert art.evaluate('''e => e.classList.contains('ward-scene') &&
                new Set([...e.querySelectorAll('[data-sitter]')].map(n=>n.dataset.sitter)).size===3 &&
                !!e.querySelector('.anim-breathe')'''), number
            assert bool(art.locator('.anim-flame').count()) == (number != 753)
            assert {'Hospital bed', 'Lieutenant', 'Veil'} <= {t.split('|')[0] for t in tips}
        if number in (739, 807, 812, 820):
            assert art.evaluate("e=>e.classList.contains('home-step')")
            assert any(t.startswith('Walking cane|') for t in tips) == (number == 812)
        assert len(tips) >= count and key in [t.split('|')[0] for t in tips], number
        hit(page.locator('.folio-open').first)
        dialog = page.locator('dialog.folio[open]')
        hit(dialog.locator('.folio-fit'))
        assert dialog.locator('.folio-canvas').evaluate(
            'e=>e.scrollWidth<=e.clientWidth+1 && e.scrollHeight<=e.clientHeight+1'), number
        for i, tip in enumerate(tips):
            button = dialog.locator('.folio-tip').nth(i)
            hit(button)
            assert button.get_attribute('aria-pressed') == 'true', (number, tip)
            assert dialog.locator('.folio-text p').text_content() == tip.replace('|', ' — ', 1)
            assert dialog.locator('.folio-hit').first.evaluate(VISIBLE), (number, tip)
        page.keyboard.press('Escape')
        page.wait_for_function("document.activeElement.matches('.folio-open')")
    assert not errors, errors
    print(page.viewport_size, 'portraits, Fit, enlarged details and focus return OK')
    page.close()


if __name__ == '__main__':
    handler = partial(Quiet, directory=str(ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-background-networking', '--disable-gpu'])
        for mobile in (False, True):
            check(browser, f'http://127.0.0.1:{server.server_port}/', mobile)
        browser.close()
