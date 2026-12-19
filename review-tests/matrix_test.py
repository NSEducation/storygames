"""Run from a repository checkout with Python Playwright and Chrome.

Opening pages, the map, controls and sample adventures use the actual UI.
go(id) jumps past intervening story choices for deterministic quest coverage.
Audio logs describe actual requests, decoding and Web Audio source starts,
not subjective loudness, sound quality or physical Chromebook performance.
"""
import argparse
import functools
import http.server
import json
import os
import shutil
import socket
import threading
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8061/"
ROOT = Path(__file__).resolve().parents[1]
SITE = Path(os.environ.get("SITE_ROOT", ROOT if (ROOT / "teachers/index.html").exists() else ROOT / "site"))
SAMPLES = {
    "words-we-carry": "chickadee",
    "day-the-soldiers-came": "anne",
    "milling-table": "angus",
    "what-the-box-remembers": "sam",
    "world-war-one": "vimy",
}
# Observe the real decoders and buffers without substituting fake audio.
PROBE = """(() => {
  const known=new WeakMap(), buffers=new WeakMap();
  const probe=window.audioProbe={decodes:[],starts:[],media:[]};
  const read=Response.prototype.arrayBuffer;
  Response.prototype.arrayBuffer=async function(...args) {
    const data=await read.apply(this,args);
    if(this.url.startsWith(location.origin+'/'))known.set(data,new URL(this.url).pathname);
    return data;
  };
  const decode=BaseAudioContext.prototype.decodeAudioData;
  BaseAudioContext.prototype.decodeAudioData=function(data,...args){
    const event={path:known.get(data)||'inline or copied',bytes:data.byteLength,
      ogg:String.fromCharCode(...new Uint8Array(data,0,Math.min(4,data.byteLength)))==='OggS'};
    probe.decodes.push(event);
    const result=decode.call(this,data,...args);
    result.then(b=>{buffers.set(b,event);event.seconds=b.duration},e=>{event.failed=e.name});
    return result;
  };
  const start=AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start=function(...args){
    const result=start.apply(this,args), entry=buffers.get(this.buffer);
    if(entry)probe.starts.push({path:entry.path,bytes:entry.bytes,ogg:entry.ogg,
      at:typeof current==='undefined'?'':String(current),state:this.context.state});
    return result;
  };
  document.addEventListener('playing',e=>{
    if(e.target.currentSrc?.startsWith(location.origin+'/'))
      probe.media.push(new URL(e.target.currentSrc).pathname);
  },true);
})();"""

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def serve():
    try:
        with socket.create_connection(("127.0.0.1", 8061), timeout=1):
            return None
    except OSError:
        handler = functools.partial(Quiet, directory=str(SITE))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 8061), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server

def routes():
    src = (SITE / "teachers/index.html").read_text(encoding="utf-8")
    books, _ = json.JSONDecoder().raw_decode(src.split("const books=", 1)[1].lstrip())
    games = {b["slug"]: {c["key"]: list(map(str,c["scenes"])) for c in b["characters"]} for b in books}
    assert set(games) == set(SAMPLES)
    assert sum(map(len,games.values())) == 19
    assert sum(len(ids) for g in games.values() for ids in g.values()) == 20
    return games

def exercise(browser, slug, who, ids, touch, out, test_map=False):
    width, height = (390,844) if touch else (1366,768)
    kind = "touch" if touch else "keyboard"
    adventure = who is None
    tag = f"{slug}-{who or 'adventure'}-{kind}"
    row = dict(game=slug, role=who, input=kind, width=width, height=height,
               opened=[], completed=[], errors=[], blocked=[], ogg=[], snapshots=[])
    ctx = browser.new_context(viewport=dict(width=width,height=height),
                              is_mobile=touch, has_touch=touch, service_workers="block")
    ctx.set_default_timeout(40000)
    def route(r):
        req=r.request
        if req.method == "GET" and req.url.startswith(URL):
            return r.continue_()
        row["blocked"].append([req.method,urlsplit(req.url).hostname])
        return r.abort()
    def response(r):
        path=urlsplit(r.url).path
        if path.lower().endswith(".ogg"):
            row["ogg"].append([path,r.status])
        if r.status >= 400:
            row["errors"].append(f"{r.status} {path}")
    ctx.route("**/*",route)
    ctx.add_init_script(script=PROBE)
    p=ctx.new_page()
    p.on("pageerror",lambda e: row["errors"].append(str(e)[:350]))
    p.on("console",lambda m: row["errors"].append(m.text[:240]) if m.type=="error" and "ERR_FAILED" not in m.text else None)
    p.on("response",response)
    def hit(css,index=0):
        item=p.locator(css).nth(index)
        item.wait_for(state="visible")
        if touch:
            item.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
            item.tap()
        else:
            item.press("Enter")
    def shot(css,name):
        item=p.locator(css).first
        item.wait_for(state="visible")
        item.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
        p.wait_for_timeout(420)
        file=f"{tag}-{name}.png"
        p.screenshot(path=str(out/file),animations="disabled")
        row["snapshots"].append(file)
    def sound(enabled):
        if not p.locator("#soundBtn").is_visible():
            hit("#menuBtn")
        hit("#soundBtn")
        assert p.evaluate("SND.on") == enabled, "wrong sound state"
        assert p.locator("#soundBtn").get_attribute("aria-pressed")==str(enabled).lower()
    def verify_cue(sid,event):
        cue=p.evaluate("""([sid,kind])=>typeof SCENE_RECORDINGS==='undefined'?null:
                        SCENE_RECORDINGS[sid]?.[kind]""",[sid,event])
        if not cue:
            return
        row.setdefault("expected",[]).append([sid,event,cue])
        p.wait_for_function("""([sid,id])=>audioProbe.starts.some(x=>
          x.ogg&&x.path.endsWith('/'+id+'.ogg')&&x.at===sid)""",arg=[sid,cue])
    try:
        if adventure:
            p.goto(f"{URL}{slug}/{SAMPLES[slug]}-adventure/")
            assert "prototype" in p.locator("#title").inner_text().lower()
            hit("#bnew")
            p.locator("#title").wait_for(state="hidden")
            shot("#cv:visible, #world:visible","start")
            row["adventure"]=SAMPLES[slug]
        else:
            p.goto(f"{URL}{slug}/#character={who}")
            assert not p.evaluate("SND.on"), "new profile should be muted"
            assert not row["ogg"], "unexpected load before sound on"
            if test_map:
                tour=p.locator(".tour")
                # Open the background section as a student would before using Next.
                if not tour.is_visible():
                    hit("details:has(> .tour) > summary")
                tour.wait_for(state="visible")
                assert tour.locator("svg path").count()>0, "missing map drawing"
                before=tour.inner_text()
                hit(".tourctl button",1)
                assert before!=tour.inner_text(), "map did not advance"
                shot(".tourwrap svg","map")
                row["map"]=True
            hit(".class-start")
            start=p.evaluate("key=>HEROES[key].start",who)
            assert p.evaluate("String(current)")==start, "opening passage mismatch"
            assert p.locator("#sheet .story").inner_text().strip(), "missing opening story"
            shot("#sheet .art-wrap svg","opening")
            row["opening"]=start
            sound(True)
            p.wait_for_function("SND._audio().ctx.state==='running'")
            verify_cue(start,"entry")
            for sid in ids:
                if p.evaluate("String(current)")!=sid:
                    p.evaluate("id=>go(id)",sid)
                    verify_cue(sid,"entry")
                    entry="go(id)"
                else:
                    entry="opening"
                assert p.evaluate("String(current)")==sid
                assert p.evaluate("id=>PERSPECTIVE_QUESTS[id].title",sid) in p.locator(".pq-card h2").inner_text()
                choices="#sheet > .choices button, #sheet > .row button.primary"
                labels=p.locator(choices).all_text_contents()
                assert labels, "no story navigation"
                row["opened"].append([sid,entry])
                hit(".pq-launch")
                if p.locator(".dory-walk").count():
                    hit(".dory-walk")
                assert p.locator(".pq-stage").is_visible(), p.locator(".pq-mode").inner_text()
                shot(".pq-stage",sid)
                assert p.locator(".pq-stage.pq-roaming").is_visible(), "walk unavailable"
                dot=p.locator(".pq-you")
                start_xy=dot.get_attribute("style")
                if touch:
                    hit(".pq-pad [data-dir=up]")
                else:
                    p.locator(".pq-stage").press("ArrowUp")
                p.wait_for_function("old=>document.querySelector('.pq-you').getAttribute('style')!==old",arg=start_xy)
                verify_cue(sid,'step')
                hit(".pq-talk")
                hit(".pq-ask")
                reply=p.locator(".pq-reply").inner_text()
                hit(".pq-follow")
                assert reply and p.locator(".pq-reply").inner_text()!=reply, "no follow-up reply"
                hit(".pq-back")
                hit(".pq-clues button",0)
                verify_cue(sid,"clue0")
                hit(".pq-modes button:text-is('Text view')")
                assert not p.locator(".pq-stage").is_visible(), "text mode did not hide stage"
                for i in (1,2):
                    hit(".pq-clues button",i)
                    verify_cue(sid,"clue"+str(i))
                assert p.locator(".pq-note:visible").count()==3
                hit(".pq-evidence")
                hit(".pq-answer .choices button")
                assert p.locator(".pq-explain").is_visible()
                assert p.locator(".pq-note h3").first.inner_text() in p.locator(".pq-evidence-line").inner_text()
                key=f"storygames-perspective-discovery-v1:{slug}:{sid}"
                assert p.evaluate("key=>JSON.parse(localStorage.getItem(key))",key)==[0,1,2]
                hit(".pq-body > button.secondary")
                assert p.locator(".pq-body").is_hidden()
                assert p.evaluate("String(current)")==sid and labels==p.locator(choices).all_text_contents()
                row["completed"].append(sid)
            sound(False)
            p.wait_for_timeout(450)
            row["mute"]=not p.evaluate("SND.on")
    except Exception as exc:
        import traceback
        row["errors"].append(traceback.format_exc()[-1600:])
        try:
            p.screenshot(path=str(out/f"{tag}-error.png"))
        except Exception:
            pass
    finally:
        try:
            row["audio"]=p.evaluate("window.audioProbe")
            for event in row["audio"]["decodes"]:
                if event.get("failed"):
                    row["errors"].append(str(event))
        finally:
            ctx.close()
    print(tag,row["completed"],"ogg",len(row["ogg"]),row["errors"] or "OK",flush=True)
    return row

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--game",action="append",choices=tuple(SAMPLES))
    parser.add_argument("--out",type=Path,default=Path("matrix-results"))
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    games=routes()
    rows=[]
    server=serve()
    with sync_playwright() as pw:
        exe=os.environ.get("CHROME_PATH") or shutil.which("google-chrome") or shutil.which("chromium")
        browser=pw.chromium.launch(executable_path=exe,headless=True,
             args=["--enable-unsafe-swiftshader","--use-angle=swiftshader","--disable-dev-shm-usage"])
        print("Chromium",browser.version,flush=True)
        for slug in args.game or games:
            for touch in (False,True):
                samples=[*games[slug].items(),(None,[])]
                for i,(key,ids) in enumerate(samples):
                    rows.append(exercise(browser,slug,key,ids,touch,args.out,test_map=i==0))
                    (args.out/"results.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
        browser.close()
    if server:
        server.shutdown()
    failed=sum(bool(r["errors"]) for r in rows)
    print("Passed openings, maps, adventures, quests:",
          *(sum(bool(r.get(k)) and not r["errors"] for r in rows) for k in ("opening","map","adventure")),
          sum(len(r["completed"]) for r in rows if not r["errors"]), "failed sessions:",failed)
    return int(bool(failed))

if __name__=="__main__":
    raise SystemExit(main())
