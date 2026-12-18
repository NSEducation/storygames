"""Measure the student's actual river signal. Only TTS timing is held for repeatable checks."""
from pilot_test import *
with sync_playwright() as w:
    browser=w.chromium.launch(executable_path=os.environ['CHROME_PATH'],headless=True,args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
    page=browser.new_page(viewport={'width':1366,'height':768})
    page.set_default_timeout(20000)
    page.add_init_script(monitor)
    page.add_init_script("""(()=>{
      window.spoken=[];
      speechSynthesis.speak=u=>spoken.push(u.text);
      const d=BaseAudioContext.prototype.decodeAudioData;
      BaseAudioContext.prototype.decodeAudioData=async function(...a) {
        const buffer=await d.apply(this,a);
        if(window.hold && buffer.duration>44)await new Promise(resolve=>window.release=resolve);
        return buffer;
      };
    })()""")
    errs=[]
    page.on('pageerror',lambda e:errs.append(str(e)))
    def route(r):
        url=r.request.url
        if url.startswith(origin) or (url.startswith('https://mikmaqonline.org/') and r.request.method=='GET' and r.request.resource_type=='media'):
            return r.continue_()
        r.abort()
    page.route('**/*',route)
    page.goto(origin+'day-the-soldiers-came/#character=qalipu')
    page.locator('.class-start').press('Enter')
    page.wait_for_function("String(current)==='501'")
    page.locator('#soundBtn').press('Enter')
    page.wait_for_function('_pilot.starts.length===1')
    page.evaluate("""()=>{
      const {ctx,master}=SND._audio(), a=ctx.createAnalyser();
      a.fftSize=8192; master.connect(a);
      window.level=()=>{const v=new Float32Array(a.fftSize);a.getFloatTimeDomainData(v);
        return 10*Math.log10(v.reduce((t,s)=>t+s*s,0)/v.length);};
      window.gain=()=>SND._audio().master.gain.value;
    }""")
    page.wait_for_timeout(1450)
    normal=page.evaluate("level()")
    page.locator('#speak').press('Enter')
    page.wait_for_function("spoken.length>0 && gain()<.09")
    page.wait_for_timeout(420)
    low=page.evaluate("level()")
    print('Chrome river RMS dBFS, normal and during held read-aloud',normal,low,'TTS text',page.evaluate('spoken[0].slice(0,60)'))
    assert -80<normal<-24 and  low<normal-15
    page.locator('#speak').press('Enter')
    page.wait_for_function("gain()>.89")
    # Use real original pronunciation. No replacement speech or audio if remote access fails.
    page.evaluate("""()=>{
      window.wordlog=[]; window.wordSources=[];
      const play=HTMLMediaElement.prototype.play;
      HTMLMediaElement.prototype.play=function(){
        wordSources.push(this.src);
        // Capture before the game's ended handler starts restoring the mix.
        for(const ev of ['playing','ended','error']) {
          this.addEventListener(ev,()=>wordlog.push([ev,gain(),this.duration]),true);
        }
        return play.call(this);
      };
    }""")
    page.locator('.story .term').filter(has_text=re.compile('ka.t',re.I)).first.press('Enter')
    page.locator('#wordpop .wp-play').first.press('Enter')
    assert page.evaluate('wordSources.length===1 && Object.values(HEAR).some(h=>h[2]===wordSources[0])')
    try:page.wait_for_function("wordlog.some(x=>x[0]==='ended'||x[0]==='error')", timeout=10000)
    except Exception:page.evaluate("wordAudio?.pause()")
    log=page.evaluate('wordlog')
    if not log or any(event[0]=='error' for event in log):
        print('SKIP external pronunciation unavailable',log)
    else:
        assert [event[0] for event in log]==['playing','ended'],log
        assert .05 < log[-1][1] < .10 and log[-1][2] > 0,log
        print('PASS original pronunciation with reduced ambience',log)
    page.wait_for_function('gain()>.89')
    page.evaluate("SND.duck(true,'word');SND.duck(true);SND.duck(false);")
    page.wait_for_function('gain()<.09')
    page.evaluate("SND.duck(false,'word')")
    page.wait_for_function('gain()>.89')
    page.locator('#soundBtn').click()
    page.evaluate("window.hold=true")
    page.locator('#soundBtn').click()
    page.wait_for_function('!!window.release')
    page.locator('#soundBtn').click()
    page.evaluate('window.release()')
    page.wait_for_timeout(500)
    assert page.evaluate('_pilot.starts.length===1 && !SND.on')
    page.route('**/bsb-2754.ogg',lambda r:r.fulfill(status=200,body='bad ogg'))
    page.evaluate("window.hold=false")
    page.locator('#soundBtn').click()
    page.wait_for_timeout(700)
    assert page.evaluate("_pilot.starts.length===1 && SND.on && String(current)==='501'")
    assert not errs,errs
    print('PASS speech controls, overlap, meter, post-decode mute, corrupt audio')
    browser.close()
