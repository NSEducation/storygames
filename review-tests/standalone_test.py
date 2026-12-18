"""Run with Python Playwright and Chromium. No class data or external requests.

Check the separate adventure prototypes, not the embedded quests. Start all 19
from New game and deep link to other chapters including one silent scene.
Check Continue after each one. Only speech timing is held for metering.
"""
import functools
import http.server
import os
import shutil
import threading
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from matrix_test import PROBE, SITE, Quiet, routes

URL = "http://127.0.0.1:8074/"
MUIN = "day-the-soldiers-came/muin-adventure"
RUTH = "what-the-box-remembers/ruth-adventure"
LIZZIE = "words-we-carry/adventure"
# Chapter links cover other scene-entry recordings except Frank 922 and
# the Somme 204, which are intervening pages without chapter links.
CHAPTERS = {
    (RUTH, "p509"): "bsb-3053",
    (LIZZIE, "dec6"): None,
    ("day-the-soldiers-came/anne-adventure", "p68"): "bsb-2754",
    (MUIN, "p526"): "bsb-2856",
    ("day-the-soldiers-came/pierre-adventure", "p360"): "bsb-2856",
    ("milling-table/angus-adventure", "p224"): "bsb-3053",
    ("milling-table/kirsty-adventure", "p3"): "bsb-2856",
    ("milling-table/mary-adventure", "p505"): "bsb-0227",
    ("what-the-box-remembers/isaac-adventure", "p205"): "bsb-1046",
    ("what-the-box-remembers/sam-adventure", "p34"): "bsb-3053",
    ("words-we-carry/chickadee-adventure", "p721"): "bsb-1046",
    ("words-we-carry/muin-adventure", "p507"): "bsb-1046",
    ("words-we-carry/muin-adventure", "p509"): "bsb-1820",
    ("world-war-one/nurse-adventure", "p304"): "bsb-1046",
}
# An unlisted opening should not request any recording. Keep this list
# independent of the implementation so an accidental new request fails.
OPENING = {
    MUIN: "bsb-2754",
    "day-the-soldiers-came/emile-adventure": "bsb-1046",
    "milling-table/kirsty-adventure": "bsb-1046",
    "milling-table/angus-adventure": "bsb-1046",
    RUTH: "bsb-1046",
    LIZZIE: "bsb-1046",
    "words-we-carry/theresa-adventure": "bsb-2754",
    "world-war-one/home-adventure": "bsb-0227",
    "world-war-one/vimy-adventure": "bsb-0908",
}

# Find the final gain on a recorded clip's actual output path, independent
# of the names used by the game. No replacement audio or synthetic samples.
OBSERVE = """(() => {
  const links = new WeakMap();
  const connect = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function(to, ...args) {
    links.set(this, to);
    return connect.call(this, to, ...args);
  };
  const start = AudioBufferSourceNode.prototype.start;
  window.endedClips = 0;
  AudioBufferSourceNode.prototype.start = function(...args) {
    const count = audioProbe.starts.length;
    const result = start.apply(this, args);
    if (audioProbe.starts.length > count) {
      this.addEventListener("ended", () => endedClips++, {once:true});
      let node = this;
      while (links.has(node) && links.get(node) !== this.context.destination)
        node = links.get(node);
      window.outputGain = () => node.gain.value;
    }
    return result;
  };
  window.words = [];
  speechSynthesis.speak = utterance => words.push(utterance.text);
})();"""


def check(browser, path, touch, scene=None):
    expected = CHAPTERS[path, scene] if scene else OPENING.get(path)
    label = path + (f" {scene}" if scene else "") + (" touch" if touch else " keys")
    print(label, end=" ", flush=True)
    viewport = dict(width=390, height=844) if touch else dict(width=1366, height=768)
    context = browser.new_context(viewport=viewport, has_touch=touch,
                                  is_mobile=touch, service_workers="block")
    context.set_default_timeout(20000)
    requests, errors = [], []

    def route(r):
        req = r.request
        if req.method != "GET" or not req.url.startswith(URL):
            errors.append("unexpected external request or write")
            return r.abort()
        file = urlsplit(req.url).path
        if file.endswith(".ogg"):
            requests.append(file)
        r.continue_()

    context.route("**/*", route)
    context.add_init_script(script=PROBE + OBSERVE)
    page = context.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text[:240]) if m.type == "error" else None)
    page.on("response", lambda r: errors.append(str(r.status)) if r.status >= 400 else None)

    def hit(selector):
        button = page.locator(selector)
        button.wait_for(state="visible")
        if touch:
            button.tap()
        else:
            button.press("Enter")

    def sound_is(enabled):
        label = page.locator("#snd").get_attribute("aria-label")
        assert ("Sound is on" if enabled else "Sound is off") in label, label

    try:
        opening = URL + path + "/"
        page.goto(opening + (f"#scene={scene}" if scene else ""))
        sound_is(False)
        if not scene:
            assert "prototype" in page.locator("#title").inner_text().lower()
            hit("#bnew")
        page.locator("#title").wait_for(state="hidden")
        page.locator("#cv:visible, #world:visible").first.wait_for(state="visible")
        # Move past the introductory card after its minimum display time.
        if page.locator("#card.show").is_visible():
            page.wait_for_timeout(720)
            # A story dialog can open while the timed chapter card fades.
            if "angus-adventure" in path or page.locator("#ov.show").is_visible():
                page.locator("#card.show").wait_for(state="hidden")
            elif page.locator("#card.show").is_visible():
                if touch:
                    page.locator("#card").tap()
                else:
                    page.keyboard.press("Enter")
        page.wait_for_function("Object.keys(localStorage).some(k=>k.endsWith('-auto'))")
        place = page.evaluate("[__gp.S().scene, __gp.S().room, __gp.S().score]")
        if scene:
            assert place[0] == scene, place
        assert not requests and page.evaluate("!audioProbe.decodes.length"), requests
        hit("#snd")
        sound_is(True)
        if expected:
            page.wait_for_function("audioProbe.starts.length > 0")
            starts = page.evaluate("audioProbe.starts")
            assert all(s["ogg"] and s["state"] == "running" for s in starts), starts
            assert [s["path"] for s in starts] == [f"/audio/{expected}.ogg"], starts
            if path == MUIN and not scene:
                page.wait_for_function("outputGain() > .8")
                hit("#rab")
                page.wait_for_function("words.length && outputGain() < .12")
                hit("#rab")
                page.wait_for_function("outputGain() > .8")
        else:
            page.wait_for_timeout(350)
            assert page.evaluate("!audioProbe.decodes.length")
        hit("#snd")
        sound_is(False)
        if expected:
            page.wait_for_function("endedClips === 1")
        assert requests == ([f"/audio/{expected}.ogg"] if expected else []), requests
        assert page.evaluate("[__gp.S().scene, __gp.S().room, __gp.S().score]") == place
        page.goto(opening)
        sound_is(False)
        hit("#bcont")
        page.locator("#title").wait_for(state="hidden")
        page.wait_for_function("__gp.xy()[2] === __gp.S().room")
        assert page.evaluate("[__gp.S().scene, __gp.S().room, __gp.S().score]") == place
        assert page.evaluate("!audioProbe.decodes.length")
        assert len(requests) == int(bool(expected)), requests
        assert not errors, errors
        print(place[0], expected or "quiet", "PASS", flush=True)
    finally:
        context.close()


def main():
    folders = sorted(str(p.parent.relative_to(SITE))
                     for slug in routes() for p in (SITE/slug).glob("*adventure/index.html"))
    assert len(folders) == 19 and OPENING.keys() <= set(folders)
    handler = functools.partial(Quiet, directory=str(SITE))
    with http.server.ThreadingHTTPServer(("127.0.0.1", 8074), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                exe = os.getenv("CHROME_PATH") or shutil.which("google-chrome") or shutil.which("chromium")
                browser = pw.chromium.launch(executable_path=exe, headless=True,
                    args=["--disable-gpu"])
                print("Chromium", browser.version, flush=True)
                for touch in (True, False):
                    for path in folders:
                        check(browser, path, touch)
                    for path, scene in CHAPTERS:
                        check(browser, path, touch, scene)
                browser.close()
        finally:
            server.shutdown()
    print(f"PASS 19 openings and {len(CHAPTERS)} chapters, keyboard and simulated touch, "
          f"{2 * (len(folders) + len(CHAPTERS))} sessions")


if __name__ == "__main__":
    main()
