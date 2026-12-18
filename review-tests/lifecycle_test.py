"""Offline Playwright checks for the five student stories, run from the checkout.

Real audio files and decoders. Hold one completed decode to reproduce a race.
Simulate tab visibility and speech timing. No class data or media requests
leave localhost. Direct jumps cover the quiet passages and WWI crossings.
"""
import functools
import os
import shutil
import threading
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8073/'
RIVER = 'day-the-soldiers-came'
CHURCH = 'what-the-box-remembers'
WAR = 'world-war-one'

# Track fetches even when cancelled or cached, and source starts even for
# inline or synthesized layers. The delay is after the real decoder returns.
PROBE = """(() => {
  const paths = new WeakMap();
  const qa = window.qa = {requests:[], starts:[], stops:[], spoken:[]};
  const fetch = window.fetch;
  window.fetch = function(input, ...args) {
    const path = new URL(input.url || input, location.href).pathname;
    if (path.endsWith('.ogg')) qa.requests.push(path);
    return fetch.call(this, input, ...args);
  };
  const read = Response.prototype.arrayBuffer;
  Response.prototype.arrayBuffer = async function(...args) {
    const bytes = await read.apply(this, args);
    paths.set(bytes, new URL(this.url).pathname);
    return bytes;
  };
  const decode = BaseAudioContext.prototype.decodeAudioData;
  BaseAudioContext.prototype.decodeAudioData = async function(data, ...args) {
    const path = paths.get(data);
    const audio = await decode.call(this, data, ...args);
    if (path) paths.set(audio, path);
    if (qa.hold && path === qa.hold) {
      await new Promise(resolve => { qa.release = resolve; });
      qa.released = true;
    }
    return audio;
  };
  for (const prototype of [AudioBufferSourceNode.prototype, OscillatorNode.prototype]) {
    const start = prototype.start;
    prototype.start = function(...args) {
      const result = start.apply(this, args);
      const path = paths.get(this.buffer) || 'inline';
      qa.starts.push(path);
      this.addEventListener('ended', () => qa.stops.push(path), {once:true});
      return result;
    };
  }
  // Keep the actual narration control active, independently of OS voices.
  speechSynthesis.speak = utterance => qa.spoken.push(utterance.text);
  qa.show = visible => {
    Object.defineProperty(document,'hidden',{configurable:true,value:!visible});
    Object.defineProperty(document,'visibilityState',{configurable:true,value:visible?'visible':'hidden'});
    document.dispatchEvent(new Event('visibilitychange'));
  };
  qa.level = () => SND._audio().master.gain.value;
})();"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def story(browser, slug, role, touch=False, block_storage=False):
    ctx = browser.new_context(viewport={'width':1366,'height':768},
                              has_touch=touch, service_workers='block')
    try:
        ctx.route('**/*', lambda r: r.continue_() if r.request.method == 'GET'
                  and r.request.url.startswith(URL) else r.abort())
        ctx.add_init_script(script=PROBE)
        if block_storage:
            ctx.add_init_script("""Object.defineProperty(window, 'localStorage', {
                get() { throw new DOMException('Blocked in test','SecurityError'); }
            })""")
        page = ctx.new_page()
        page.set_default_timeout(10000)
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.goto(f'{URL}{slug}/#character={role}')
        yield page
        assert not errors, (slug, errors)
    finally:
        ctx.close()


def restore(browser, touch):
    with story(browser, RIVER, 'qalipu', touch) as p:
        def hit(selector):
            button = p.locator(selector)
            if touch:
                button.tap()
            else:
                button.press('Enter')

        def saved(enabled):
            assert p.locator('#soundBtn').get_attribute('aria-pressed') == str(enabled).lower()
            assert p.evaluate("load(KEY_SOUND, false)") == enabled

        sound = '#soundBtn'
        saved(False)
        hit(sound)
        saved(True)
        p.reload()
        saved(True)
        assert p.evaluate('!SND.on && !qa.requests.length && !qa.starts.length')
        hit(sound)  # First action must not briefly enable a saved preference.
        saved(False)
        p.wait_for_timeout(300)
        assert p.evaluate('!SND.on && !qa.requests.length && !qa.starts.length')
        hit(sound)
        p.reload()
        saved(True)
        assert p.evaluate('!SND.on && !qa.requests.length && !qa.starts.length')
        hit('.class-start')
        p.wait_for_function("""SND.on && String(current)==='501'
          && SND._audio().ctx.state==='running' && qa.starts.includes('/audio/bsb-2754.ogg')""")
        assert p.evaluate('qa.requests') == ['/audio/bsb-2754.ogg']
        p.evaluate('qa.show(false)')
        p.wait_for_function("qa.stops.includes('/audio/bsb-2754.ogg')")
        p.evaluate('qa.show(true)')
        p.wait_for_timeout(300)
        assert p.evaluate("qa.starts.filter(s=>s==='/audio/bsb-2754.ogg').length===1")
        hit(sound)
        p.reload()
        saved(False)
        assert p.evaluate('!SND.on && !qa.requests.length')
    print('PASS saved preference, first mute, tab hide/return', 'touch' if touch else 'keyboard')


def after_hide(browser):
    with story(browser, CHURCH, 'ruth') as p:
        p.evaluate("go('509')")
        p.locator('#soundBtn').press('Enter')
        p.wait_for_function("qa.starts.includes('/audio/bsb-3053.ogg')")
        p.evaluate('qa.show(false)')
        p.wait_for_function("qa.stops.includes('/audio/bsb-3053.ogg')")
        p.evaluate('qa.show(true)')
        p.locator('.pq-launch').press('Enter')
        p.locator('.pq-explore').press('Enter')
        p.locator('.pq-clues button').first.press('Enter')
        p.wait_for_function("qa.starts.includes('/audio/bsb-0164.ogg')")
        assert p.evaluate('qa.requests') == ['/audio/bsb-3053.ogg','/audio/bsb-0164.ogg']
    print('PASS first new quest detail after hiding and returning to the story')


def leave_quest(browser):
    with story(browser, CHURCH, 'ruth', block_storage=True) as p:
        p.evaluate("go('509')")
        p.locator('#soundBtn').press('Enter')
        p.wait_for_function("qa.starts.includes('/audio/bsb-3053.ogg')")
        p.locator('.pq-launch').press('Enter')
        p.evaluate("qa.hold='/audio/bsb-0164.ogg'")
        p.locator('.pq-explore').press('Enter')
        p.locator('.pq-clues button').first.press('Enter')
        p.wait_for_function('!!qa.release')
        p.get_by_role('button', name='Return to the story', exact=True).press('Enter')
        assert p.locator('.pq-body').is_hidden()
        p.evaluate('qa.release()')
        p.wait_for_function('qa.released')
        p.wait_for_timeout(300)
        assert p.evaluate("String(current)==='509' && SND.on && !qa.starts.includes(qa.hold)")
        p.locator('.pq-launch').press('Enter')
        p.locator('.pq-evidence').first.wait_for(state='visible')
        p.get_by_role('button', name='Return to the story', exact=True).press('Enter')
        assert p.evaluate('qa.requests') == ['/audio/bsb-3053.ogg','/audio/bsb-0164.ogg']
    print('PASS returning cancels a late quest sound, clue remembered with storage blocked')


def speech_and_video(browser):
    with story(browser, RIVER, 'qalipu') as p:
        p.locator('.class-start').press('Enter')
        p.locator('#soundBtn').press('Enter')
        p.wait_for_function("qa.starts.includes('/audio/bsb-2754.ogg') && qa.level()>.89")
        # Use the actual player open/close functions. Its external iframe is
        # blocked, so this checks independent gain control, not video playback.
        p.evaluate('__vid.openPlayer(__vid.VIDS[0])')
        p.wait_for_function("qa.level()<.09")
        p.evaluate("document.querySelector('#speak').click()")
        p.wait_for_function('qa.spoken.length>0')
        p.evaluate('__vid.closePlayer()')
        p.wait_for_timeout(450)
        assert p.evaluate('qa.level()<.09'), 'video close unmuted the river during reading'
        p.locator('#speak').press('Enter')
        p.wait_for_function('qa.level()>.89')
    print('PASS independent speech and video attenuation')


def quiet_and_crossings(browser):
    total = muted = 0
    for slug, role, wards in [('milling-table','mary',['522']),
                              ('words-we-carry','lizzie',[]), (WAR,'nurse',['313'])]:
        with story(browser, slug, role) as p:
            empty, quiet = p.evaluate("""() => [
                Object.keys(STORY).filter(id=>STORY[id].snd?.length===0), [...QUIET].map(String)
            ]""")
            total += len(empty)
            ids = sorted(set(empty + quiet + wards))
            muted += len(ids)
            p.evaluate('id=>go(id)', ids[0])
            p.locator('#soundBtn').press('Enter')
            p.wait_for_function("SND.on && SND._audio().ctx.state==='running'")
            for sid in ids:
                p.evaluate("id=>go(id)", sid)
                assert p.evaluate("String(current)") == sid, (slug,sid)
                assert p.evaluate('SND.on && !qa.requests.length && !qa.starts.length'), (slug,sid)
            p.wait_for_timeout(450)
            assert p.evaluate('!qa.requests.length && !qa.starts.length'), slug
            if slug == WAR:
                for sid in ['14','15','16','212','213','214']:
                    p.evaluate("""id=>{qa.requests.length=qa.starts.length=0;go(id)}""", sid)
                    assert p.evaluate("String(current)") == sid
                    cue = p.evaluate("id=>SCENE_RECORDINGS[id]?.entry || null", sid)
                    expected = ['/audio/'+cue+'.ogg'] if cue else []
                    if cue:
                        p.wait_for_function("path=>qa.starts.includes(path)", arg=expected[0])
                    p.wait_for_timeout(150)
                    assert p.evaluate('qa.requests') == expected, sid
                    assert p.evaluate("qa.starts.filter(s=>s!=='inline')") == expected, sid
    assert total == 44 and muted == 48, (total, muted)
    print('PASS', muted, 'quiet passages including wards and all 44 empty lists, 6 WWI crossings')


def main():
    handler = functools.partial(QuietHandler, directory=str(ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 8073),handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                exe = os.getenv('CHROME_PATH') or shutil.which('google-chrome') or shutil.which('chromium')
                browser = pw.chromium.launch(executable_path=exe,headless=True,
                    args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
                print('Chromium',browser.version)
                restore(browser, False)
                restore(browser, True)
                after_hide(browser)
                leave_quest(browser)
                speech_and_video(browser)
                quiet_and_crossings(browser)
                browser.close()
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
