"""Check route isolation and bookmarked discoveries for My Journey in What the Box Remembers. No external requests."""

import functools
import os
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/"
target = base + "what-the-box-remembers/#character="


def exercise(br, touch, blocked):
    p = br.new_page(
        viewport={"width": 390, "height": 844} if touch else {"width": 1366, "height": 768},
        has_touch=touch,
        is_mobile=touch,
        reduced_motion="reduce",
    )
    p.set_default_timeout(18000)
    errors = []
    requests = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on(
        "request",
        lambda r: (
            requests.append(r.url)
            if not r.url.startswith((base, "blob:", "data:")) or r.method != "GET"
            else None
        ),
    )
    p.route(
        "**/*",
        lambda r: (
            r.continue_() if r.request.method == "GET" and r.request.url.startswith(base) else r.abort()
        ),
    )
    p.add_init_script(
        """{const get=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){return type.startsWith('webgl')?null:get.call(this,type,...args);};}"""
    )
    if blocked:
        p.add_init_script(
            """Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Disabled','SecurityError')}})"""
        )

    def hit(locator):
        e = p.locator(locator).first if isinstance(locator, str) else locator
        if touch:
            e.evaluate('el=>el.scrollIntoView({block:"center",behavior:"instant"})')
            e.tap()
        else:
            e.press("Enter")

    def at(where):
        value = p.evaluate("String(current)")
        assert value == str(where), (value, where)

    def snapshot():
        return p.evaluate(
            """()=>JSON.stringify([current,trail,RUNPATH,PROG,RUN,[...PACK],placeAll(),Object.keys(memory).filter(k=>k.includes('discovery')).map(k=>memory[k]),SND.on])"""
        )

    def journey():
        before = snapshot()
        hit("#myJourney")
        box = p.locator("dialog.journey[open]")
        box.wait_for(state="visible")
        result = {}
        for key in ("Story", "People", "Field book", "Documents", "Words"):
            hit(box.get_by_role("button", name=key, exact=True))
            result[key] = box.text_content()
            assert box.evaluate("el=>el.scrollWidth<=el.clientWidth+1"), ("overflow", key)
        p.keyboard.press("Escape")
        box.wait_for(state="detached")
        assert p.evaluate("document.activeElement.id") == "myJourney"
        assert snapshot() == before, "Reading the journey mutated game or bookmark"
        return result

    def exclude(j, *terms):
        for key, text in j.items():
            for term in terms:
                assert term not in text, (key, term, text[:300])

    def choose(label, n):
        hit(
            p.locator("button.choice:visible").filter(has_text=label).first
            if label
            else 'button.primary:has-text("Keep reading")'
        )
        at(n)

    def begin(name):
        p.goto(target + name)
        hit(".class-start")

    def progress(label):
        print(
            "PASS",
            ("touch" if touch else "keys"),
            ("no-storage" if blocked else "saved"),
            label,
            flush=True,
        )

    try:
        begin("ruth")
        at(501)
        j = journey()
        exclude(j, "Ask Grandpa about", "Seaview", "Miss Pearl", "Bev", "The city’s plan")
        assert "Grandpa Isaac" in j["People"]
        hit('.story button.term:has-text("Basin")')
        p.keyboard.press("Escape")
        choose("Ask Grandpa about", 502)
        choose("", 505)
        choose("Sit with the elders", 507)
        hit(".pop-doc .popchip")
        p.keyboard.press("Escape")
        choose("", 508)
        choose("Go to the meeting", 509)
        hit(".pop-doc .popchip")
        p.keyboard.press("Escape")
        hit(".pq-launch")
        hit(".pq-clues button:first-child")
        hit(".fq-act")
        hit(".pq-body > .secondary")
        cl, unused, result = p.evaluate(
            "()=>{const q=storyActivity('509');return [q.clues[0][1],q.clues[1][1],FIELD_TASKS[q.setting].targets[0].result]}"
        )
        j = journey()
        exclude(j, "Stay quiet and listen", "Stand up and say it", "Your school in Halifax", unused)
        assert "Ask Grandpa about" in j["Story"] and "Go to the meeting" in j["Story"]
        for check in ("The city’s plan", "A report on Africville"):
            assert check in j["Documents"], j["Documents"]
        assert "Basin" in j["Words"], j["Words"]
        assert "Johnsons" in j["People"]
        assert cl in j["Field book"] and result in j["Field book"], j["Field book"]
        progress(
            "story, people, glossary, 2 source cards and one clue only, no next choices, read-only snapshots"
        )
        choose("Stay quiet and listen", 513)
        if not blocked:
            p.reload()
            hit(".class-start")
            hit('button:has-text("Continue where you left off")')
            at(513)
            j = journey()
            assert (
                "Stay quiet and listen" in j["Story"]
                and cl in j["Field book"]
                and "The city’s plan" in j["Documents"]
            )
            progress("resume")
        hit("#undo")
        at(509)
        j = journey()
        exclude(j, "Stay quiet and listen", "Your school in Halifax")
        assert cl in j["Field book"]
        hit("#undo")
        at(508)
        j = journey()
        exclude(j, "Go to the meeting", "A meeting at Seaview church", cl, result, "The city’s plan")
        assert "A report on Africville" in j["Documents"]
        choose("Stay home and ask", 510)
        choose("", 513)
        j = journey()
        exclude(j, "Go to the meeting", "A meeting at Seaview church", cl, result, "The city’s plan")
        assert "Stay home and ask" in j["Story"]
        progress("Undo twice, alternative path to same destination")
        if not blocked:
            p.reload()
            hit(".class-start")
            hit('button:has-text("Start again from the beginning")')
        else:
            p.evaluate("()=>{placeDrop('ruth');go('501',false)}")
        at(501)
        j = journey()
        exclude(
            j,
            cl,
            result,
            "Seaview",
            "The city’s plan",
            "A report on Africville",
            "Miss Pearl",
            "Bev",
            "BAY-sin",
        )
        choose("Reel it in", 519)
        choose("Go swimming", 504)
        choose("Stay on the beach", 610)
        j = journey()
        exclude(j, cl, result, "Seaview", "The city’s plan", "A report on Africville", "Miss Pearl")
        assert "Bev" in j["People"]
        progress("new run and beach ending")
        hit('button:has-text("Play as Sam")')
        at(1)
        j = journey()
        exclude(j, "Bev", "Grandpa Isaac", cl, "The city’s plan", "A report on Africville", "Basin")
        assert "Hannah" in j["People"]
        begin("isaac")
        at(201)
        j = journey()
        exclude(
            j, "Bev", "Grandpa Isaac", cl, "The city’s plan", "A report on Africville", "Hannah", "Basin"
        )
        assert "recruiting office" in j["Story"]
        assert not errors and not requests, (errors, requests)
        progress("cross-character isolation, no external requests/errors")
    except Exception:
        print("FAIL", errors, requests, p.evaluate("current"), flush=True)
        raise
    finally:
        p.close()


try:
    with sync_playwright() as w:
        br = w.chromium.launch(
            headless=True,
            executable_path=os.getenv("CHROME_PATH") or shutil.which("chromium"),
            args=["--disable-gpu"],
        )
        for t, b in [(False, False), (True, False), (False, True)]:
            exercise(br, t, b)
        br.close()
finally:
    server.shutdown()
