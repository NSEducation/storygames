"""Browser QA for the real student pages. Run from repo root with Playwright installed."""
import os, sys, json, threading, functools, shutil, re, traceback
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright
base=Path(os.getenv('SITE_ROOT','site' if Path('site/AGENTS.md').exists() else '.')).resolve()
out=Path('pilot_artifacts')
out.mkdir(exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(base)))
threading.Thread(target=server.serve_forever,daemon=True).start()
origin=f'http://127.0.0.1:{server.server_port}/'
# Observe real browser decode and start/ended events without supplying replacement audio.
monitor="""(()=>{
const sources=new WeakMap(), decodes=new WeakMap(), pv=window._pilot={requests:[],starts:[],ends:[],decoded:[],abort:[],block:false,waiters:[]};
const fetchOrig=window.fetch;
window.fetch=async function(input,opt) {
 let url=String(input.url||input);if(!url.includes('.ogg'))return fetchOrig.apply(this,arguments);
 const name=url.split('/').pop().split('?')[0];pv.requests.push(name);
 opt?.signal?.addEventListener('abort',()=>pv.abort.push(name));
 const r=await fetchOrig.apply(this,arguments);
 if(pv.block)await new Promise(resolve=>pv.waiters.push(resolve));
 return r;
};
const arrayBuffer=Response.prototype.arrayBuffer;
Response.prototype.arrayBuffer=async function(){const buf=await arrayBuffer.call(this);sources.set(buf,this.url.split('/').pop().split('?')[0]);return buf;};
const slice=ArrayBuffer.prototype.slice;
ArrayBuffer.prototype.slice=function(){const b=slice.apply(this,arguments);if(sources.has(this))sources.set(b,sources.get(this));return b;};
const decode=BaseAudioContext.prototype.decodeAudioData;
BaseAudioContext.prototype.decodeAudioData=function(ab,ok,fail){
 const name=sources.get(ab);if(!name)return decode.apply(this,arguments);
 const note=buf=>{if(!decodes.has(buf)){decodes.set(buf,name);pv.decoded.push([name,buf.duration]);}return buf;};
 const promise=decode.call(this,ab,ok?b=>ok(note(b)):undefined,fail);
 return promise.then(note);
};
const start=AudioBufferSourceNode.prototype.start;
AudioBufferSourceNode.prototype.start=function(){
 const name=decodes.get(this.buffer);
 const result=start.apply(this,arguments);
 if(name){pv.starts.push([name,String(current),this.context.state]);this.addEventListener('ended',()=>pv.ends.push(name));}
 return result;
};
})()"""
def test(browser,hero,touch,race):
    isr=hero=='ruth'
    game='what-the-box-remembers' if isr else 'day-the-soldiers-came'
    target,other,cue=('509','513','bsb-3053.ogg') if isr else ('501','502','bsb-2754.ogg')
    label=hero+'-'+('touch' if touch else 'keys')+'-'+(race or 'story')
    ctx=browser.new_context(viewport=dict(width=390 if touch else 1366,height=844 if touch else 768),has_touch=touch,is_mobile=touch)
    page=ctx.new_page();page.set_default_timeout(20000)
    page.add_init_script(monitor)
    errors=[];network=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('response',lambda r:network.append((r.status,r.url)) if '.ogg' in r.url else None)
    # Never submit class records or update the public counter.
    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin) else route.abort())
    def hit(selector):
        if selector=='#soundBtn' and not page.locator(selector).is_visible(): hit('#menuBtn')
        obj=page.locator(selector).first if isinstance(selector,str) else selector
        obj.wait_for(state='visible')
        if touch:
            obj.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
            obj.tap()
        else: obj.press('Enter')
    def at(num):
        page.wait_for_function('id=>String(current)===id',arg=str(num))
    def state():
        return page.evaluate('({at:String(current),playing:SND.playing,on:SND.on,pilot:_pilot})')
    def started(name):
        page.wait_for_function('name=>_pilot.starts.some(s=>s[0].endsWith(name))',arg=name)
    def button(name):
        return page.get_by_role('button',name=name,exact=True)
    def snap(name):
        page.screenshot(path=str(out/(label+'-'+name+'.png')))
    def choose(): hit('button.choice:has-text("Stay quiet and listen")' if isr else 'button.choice:has-text("Go with Kitpu tomorrow")')
    try:
        page.goto(origin+game+'/#character='+hero)
        hit('.class-start');at('501')
        if isr:
            for sel,dest in [('button.choice:has-text("Ask Grandpa about")',502),('button.primary:has-text("Keep reading")',505),('button.choice:has-text("Sit with the elders")',507),('button.primary:has-text("Keep reading")',508),('button.choice:has-text("Go to the meeting")',509)]:
                hit(sel);at(dest)
        assert not state()['pilot']['requests'] and not state()['on'],state()
        if race:
            page.evaluate('_pilot.block=true')
            hit('#soundBtn')
            page.wait_for_function('_pilot.waiters.length>0')
            if race=='mute': hit('#soundBtn')
            else: choose();at(other)
            page.evaluate('_pilot.block=false;_pilot.waiters.splice(0).forEach(done=>done())')
            page.wait_for_timeout(1200)
            stats=state()
            assert any(x.endswith(cue) for x in stats['pilot']['requests']),stats
            assert not any(x[0].endswith(cue) for x in stats['pilot']['starts']),stats
            assert stats['playing']!=target and (race!='mute' or not stats['on']),stats
            assert not errors,errors
            print('PASS',label,stats,flush=True)
            return
        before=page.locator('.choices button.choice:visible').all_text_contents()
        hit('#soundBtn');started(cue)
        assert state()['playing']==target and state()['on'],state()
        page.locator('.pq-launch').scroll_into_view_if_needed()
        snap('story')
        hit('.pq-launch')
        page.locator('.pq-world').wait_for(state='visible')
        page.locator('.pq-walk').wait_for(state='visible')
        page.locator('.pq-world').scroll_into_view_if_needed()
        snap('3D')
        assert page.locator('.pq-stage.pq-roaming').is_visible()
        pos=page.locator('.pq-you').get_attribute('style')
        if touch:hit('.pq-pad [data-dir=up]')
        else:page.locator('.pq-stage').press('ArrowUp')
        page.wait_for_function("old=>document.querySelector('.pq-you').getAttribute('style')!==old",arg=pos)
        if touch: hit('.pq-walk')
        else:page.locator('.pq-stage').press('Escape')
        hit('.pq-clues button')
        if isr: started('bsb-0164.ogg')
        hit('.pq-evidence')
        hit('.pq-answer .choices button.choice')
        assert page.locator('.pq-explain').is_visible()
        hit('.pq-talk');hit('.pq-ask');hit('.pq-follow')
        assert page.locator('.pq-think').is_visible()
        hit('.pq-back')
        hit(button('Text view'))
        assert not page.locator('.pq-world').is_visible()
        hit(button('3D view'))
        hit(button('Return to the story'));at(target)
        assert not page.locator('.pq-body').is_visible()
        assert page.locator('.choices button.choice:visible').all_text_contents()==before
        assert state()['playing']==target and state()['on'],state()
        assert sum(1 for row in state()['pilot']['starts'] if row[0].endswith(cue))==1,state()
        hit('#soundBtn');page.wait_for_timeout(900)
        assert not state()['on'] and not state()['playing'],state()
        assert any(x.endswith(cue) for x in state()['pilot']['ends']),state()
        assert all(r[0]==200 for r in network),network
        assert not errors,errors
        print('FLOW',label,state(),flush=True)
        choose();at(other)
        page.reload();hit('.class-start');hit('button:has-text("Continue where you left off")');at(other)
        hit('#undo');at(target)
        assert not state()['on'] and not state()['pilot']['requests'],state()
        hit('.pq-launch');page.locator('.pq-evidence').first.wait_for(state='visible')
        hit(button('Return to the story'))
        assert not state()['pilot']['requests'] and not errors,(state(),errors)
        print('PASS',label,'2D, 3D, walking, clues, evidence, dialogue, text, return, sound, mute, save, reload, Undo, saved clue',flush=True)
    except Exception:
        print('FAIL',label,errors,network,page.evaluate("({here:window._pilot,buttons:[...document.querySelectorAll('button')].filter(b=>b.offsetWidth>0).map(b=>b.innerText).slice(0,70)})"),flush=True)
        snap('failure')
        raise
    finally:ctx.close()
if __name__=='__main__':
    failed=0
    with sync_playwright() as w:
        chrome=os.environ.get('CHROME_PATH') or shutil.which('google-chrome') or shutil.which('chromium')
        browser=w.chromium.launch(executable_path=chrome,headless=True,args=['--enable-unsafe-swiftshader','--use-angle=swiftshader','--no-sandbox'])
        print('Chromium',browser.version,flush=True)
        for hero in ('qalipu','ruth'):
            for touch,race in [(False,''),(True,''),(False,'mute'),(True,'navigation')]:
                try:test(browser,hero,touch,race)
                except Exception:
                    traceback.print_exc();failed+=1
        browser.close()
    server.shutdown()
    if failed:raise SystemExit(str(failed)+' pilot scenarios failed')
