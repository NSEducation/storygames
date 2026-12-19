"""Check the local My Journey view in five games. No external traffic or class submissions."""

import json
import os
import shutil
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BOOKS = json.JSONDecoder().raw_decode(
    (ROOT / "teachers/index.html").read_text().split("const books=")[1]
)[0]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


# Feed each view one actual passage, including endings and pages without a location.
# Exercise source text separately from the interaction that unlocks it.
PAGES = """() => {
  const stats = {pages:0, endings:0, sources:0, links:0};
  for(const [id,s] of Object.entries(STORY)) {
    newRun();
    current=id;
    trail=[];
    const old=JSON.stringify(PROG);
    const keys=sourcesAt(id).map(([k])=>k);
    journeyPages=[{id,docs:keys}];
    openJourney(document.body);
    const d=document.querySelector('dialog.journey[open]');
    const body=d.querySelector('.jr-content');
    const check=()=>{
      if(/\\[\\[|undefined|\\[object Object\\]/.test(body.textContent))
        throw Error('Unresolved text on '+id+' '+body.textContent.slice(0,100));
    };
    if(!d.querySelector('.jr-title')?.textContent || !d.querySelector('.jr-portrait').getAttribute('src'))
      throw Error('No page title or portrait at '+id);
    if(body.querySelectorAll('p.jr-prose').length!==s.p.length) throw Error('Missing text on '+id);
    for(const b of d.querySelectorAll('.jr-menu button')) {b.click(); check();}
    if(body.querySelectorAll('.source').length!==keys.length ||
       keys.some(k=>!body.textContent.includes(SOURCES[k].where)))
      throw Error('Source citation at '+id);
    if(typeof PHOTOS!=='undefined' && PHOTOS[id]) {
      if(d.querySelector('.photobtn')) throw Error('Unseen picture '+id);
      journeyPages[0].pictures=[id];
      d.querySelector('.jr-menu button:last-child').click();
      if(body.querySelector('.photobtn')?.getAttribute('href')!==PHOTOS[id][0])
        throw Error('Picture link at '+id);
      stats.links++;
    }
    d.close();d.remove();
    if(JSON.stringify(PROG)!==old)throw Error('Review changed progress on '+id);
    stats.pages++;
    stats.endings+=s.end?1:0;
    stats.sources+=keys.length;
  }
  return stats;
}"""


def check(browser, origin, book, mode):
    slug = book["slug"]
    touch = mode == "touch"
    size = (390, 844) if touch else (1366, 768)
    page = browser.new_page(
        viewport=dict(zip(("width", "height"), size)),
        has_touch=touch,
        is_mobile=touch,
        reduced_motion="reduce",
    )
    page.set_default_timeout(18000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text[:180]) if m.type == "error" else None)
    page.route(
        "**/*",
        lambda r: (
            r.continue_() if r.request.method == "GET" and r.request.url.startswith(origin) else r.abort()
        ),
    )
    url = origin + slug + "/"
    page.goto(url)
    run = page.evaluate
    if mode == "edges":
        # An older bookmark has choices but no page-specific discovery lists.
        # Marked vocabulary should stay out of the class export.
        run("""()=> {
          const key=Object.keys(HEROES)[0];
          go(HEROES[key].start,false);
          let s=STORY[current];
          if(s.c) sheet.querySelector('.choices button.choice').click(); else go(s.next);
          const p=placeAll();
          delete p.h[key].jr;
          save(PLACE.key,p);
          placeResume(key);
          if(journeyPath().length!==2 || journeyPages.length)throw Error('older bookmark');
          rememberJourney('words',Object.keys(GLOSSARY)[0]);
          if('jr' in placeCloud().h[key])throw Error('local notes in class packet');
        }""")
        if slug == "words-we-carry":
            run("""()=> {
              go('201',false);
              go('290');
              sheet.querySelectorAll('.choices button.choice')[1].click();
              go('206');
              if (journeyPath().map(row=>row.id).join()!=='206,291,290,201') throw Error('summary route');
              document.querySelector('#myJourney').click();
              const d=document.querySelector('dialog.journey');
              for (const b of d.querySelectorAll('.jr-menu button')) {
                b.click();
                if (['202','203','204','205'].some(id=>d.textContent.includes(STORY[id].p[0])))
                  throw Error('Skipped scene exposed');
              }
              d.close();
            }""")
        if slug == "milling-table":
            run("""()=> {
              go('201',false);
              sheet.querySelector('button.choice').click();
              go('205');
              for (const i of [1,0]) {
                const b=sheet.querySelectorAll('.choices button.choice')[i];
                const label=b.textContent;
                b.click();
                placeResume('angus');
                if (current!=='206' || journeyPath()[1].choice!==label)throw Error('wrong ship');
                backTo('205');
                if (journeyPath()[0].choice)throw Error('rewind');
              }
            }""")
        if slug == "world-war-one":
            run("""()=> {
              go('401',false);
              go('407');
              const link=sheet.querySelector('a.photobtn');
              link.addEventListener('click',e=>e.preventDefault());
              link.click();
              document.querySelector('#myJourney').click();
              const d=document.querySelector('dialog.journey');
              d.querySelector('.jr-menu button:last-child').click();
              if(d.querySelector('a.photobtn').href!==link.href)throw Error('picture credit');
              d.close();
            }""")
        print("Edges passed", slug, flush=True)
    elif mode == "pages":
        print(slug, run(PAGES), flush=True)
    else:

        def hit(selector):
            el = page.locator(selector).first
            if touch:
                el.evaluate('e=>e.scrollIntoView({block:"center",behavior:"instant"})')
                el.tap()
            else:
                el.press("Enter")

        def view(count):
            snapshot = "JSON.stringify([current,trail,RUNPATH,placeAll(),PROG,journeyPages,[...PACK]])"
            before = run(snapshot)
            hit("#myJourney")
            panel = page.locator("dialog.journey[open]")
            assert panel.locator(".jr-entry").count() == count, (slug, key, count, errors)
            assert (
                panel.locator(".jr-key").inner_text().lower()
                == run("castTitles[placeHeroKey(current)]").lower()
            )
            assert panel.locator(".jr-entry .jr-title").first.inner_text()
            hit(".jr-now summary")
            assert panel.locator(".jr-now .jr-prose").first.is_visible()
            for label in ["People", "Field book", "Words", "Documents", "Story"]:
                hit('.jr-menu button:has-text("' + label + '")')
                assert panel.locator(".jr-content").evaluate(
                    "e=>e.clientWidth+1>=e.scrollWidth && e.clientHeight>60"
                )
            if touch:
                hit(".jr-close")
            else:
                page.keyboard.press("Escape")
            panel.wait_for(state="detached")
            assert run("document.activeElement.id") == "myJourney"
            assert run(snapshot) == before, (slug, key, "review changed progress")

        for person in book["characters"]:
            key = person["key"]
            page.goto(url + "#character=" + key)
            page.wait_for_selector(".class-start")
            hit(".class-start")
            initial = run("current")
            assert initial == run("k=>HEROES[k].start", key), (slug, key, initial)
            view(1)
            if page.locator(".story button.term:not(.histterm)").count():
                hit(".story button.term:not(.histterm)")
                page.keyboard.press("Escape")
                assert run("journeyPages[0].words.length>0")
            action = page.locator(".choices button.choice:visible").count()
            hit(".choices button.choice:visible" if action else 'button.primary:has-text("Keep reading")')
            dest = run("current")
            assert dest != initial and run("trail.length===1"), (slug, key, dest)
            view(2)
            if not run("!!STORY[current].end"):
                page.reload()
                hit(".class-start")
                hit(".placebox button.primary")
                assert run("current") == dest
                view(2)
                hit("#undo")
                assert run("current") == initial
                view(1)
            print("PASS", slug, key, mode, initial, dest, flush=True)
        assert run("()=>{openVoyages(null,0);return !!document.querySelector('#sheet svg path')}")
    assert not errors, (slug, mode, errors[:2])
    page.close()


if __name__ == "__main__":
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=ROOT)) as server,
        sync_playwright() as pw,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/"
        br = pw.chromium.launch(
            executable_path=os.environ.get("CHROME_PATH") or shutil.which("chromium"),
            args=["--disable-gpu", "--disable-dev-shm-usage"],
        )
        for mode in sys.argv[1:] or ["pages", "edges", "keys", "touch"]:
            for game in BOOKS:
                check(br, base, game, mode)
        br.close()
