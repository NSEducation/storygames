"""Offline review package smoke test. Run after python preview_tool.py."""
import os,shutil,time
from pathlib import Path
from playwright.sync_api import sync_playwright

def wait_for_clip(frame, duration):
    # Poll from Python. Playwright's wait_for_function uses eval inside the
    # sandboxed story, which the offline file intentionally forbids.
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if frame.evaluate("""d => SND.on && SND._audio().ctx.state==='running'
                && __plays.some(x=>x.state==='running' && Math.abs(x.duration-d)<.02)""", duration):
            return
        time.sleep(.05)
    raise AssertionError(f"Expected {duration}s playback, saw {frame.evaluate('__plays')}")

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROME_PATH') or shutil.which('google-chrome'),headless=True,args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
    page=browser.new_page(viewport={'width':1366,'height':768})
    page.set_default_timeout(12000)
    errors=[];requests=[]
    page.on('pageerror',lambda e:errors.append(str(e)[:200]))
    page.on('request',lambda r:requests.append(r.url[:100]) if r.url.startswith('http') else None)
    page.on('console',lambda m:print(m.type,m.text[:175]) if m.type in ('warning','error') else None)
    page.add_init_script("""(()=>{
      const orig=AudioBufferSourceNode.prototype.start;
      window.__plays=[];
      AudioBufferSourceNode.prototype.start=function(...args){
        const result=orig.apply(this,args);
        window.__plays.push({duration:this.buffer?.duration,state:this.context.state});
        return result;
      }
    })()""")
    page.goto(Path('Storygames-Sound-Review.html').resolve().as_uri())
    for slug,id,duration in [('day-the-soldiers-came','501',45),('what-the-box-remembers','509',1.215)]:
        if id=='509': page.locator('#scenes').select_option(slug+'/'+id)
        page.wait_for_function("i=>document.querySelector('#game').title.endsWith(i)",arg=id)
        f=page.frame_locator('#game')
        f.locator("#perspective-activity-"+id).wait_for(state="attached")
        f.locator('.pq-launch').wait_for(state='visible')
        frame=page.locator('#game').element_handle().content_frame()
        assert frame.evaluate("String(current)")==id
        assert frame.evaluate("!SND.on && __plays.length===0")
        f.locator('#soundBtn').press('Enter')
        wait_for_clip(frame, duration)
        f.locator('.pq-launch').press('Enter')
        f.locator('.pq-world').wait_for(state='visible')
        if id=='509':
            f.locator('.pq-clues button').first.press('Enter')
            wait_for_clip(frame, .627)
        f.locator('.pq-launch').press('Enter')
        f.locator('#soundBtn').press('Enter')
        assert frame.evaluate("!SND.on && !SND.playing")
        print('Private file verified',slug,id,frame.evaluate('__plays'),flush=True)
    page.locator('#scenes').select_option('what-the-box-remembers/')
    page.frame_locator('#game').locator('#sheet .cover').wait_for(state='visible')
    assert not requests,requests
    assert not errors,errors
    print('PASS isolated offline student story, pilot audio, quest switch, opening, no remote requests')
    browser.close()
