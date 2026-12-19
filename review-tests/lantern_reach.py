"""Run with a local Storygames server. No student comments or counters are sent."""
import os, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = os.environ.get('STORYGAMES_URL', 'http://127.0.0.1:8217/') + 'lantern-reach/'
OUT = os.environ.get('PICTURES')
# Hold the frame clock still between checks. Use the real controls and physics at 60 Hz.
CLOCK = """
const scheduleFrame=window.requestAnimationFrame.bind(window)
window.requestAnimationFrame=fn=>fn.name==='draw'?1:scheduleFrame(fn)
window.advance=(seconds,render=false)=>{
 for(let i=0;i<Math.round(seconds*60);i++)simulate(1/60)
 sizeScene()
 const state=scene()
 if(render)paintScene(state)
 return gl.getError()
}
"""
def check(browser, width, school=False):
    mobile=width==390
    errors=[]
    page=browser.new_page(viewport={'width':width,'height':844 if mobile else 768},
                          has_touch=mobile,is_mobile=mobile)
    page.add_init_script(CLOCK)
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('console',lambda m: errors.append(m.text[:200]) if m.type=='error' else None)
    page.on('request',lambda r: errors.append(r.url) if not r.url.startswith(ROOT.split('lantern-reach/')[0]) else None)
    page.set_default_timeout(45000)
    page.goto(ROOT+('?graphics=school' if school else ''))
    page.wait_for_function('ready||document.body.classList.contains("failed")')
    assert page.evaluate('ready'),errors
    assert page.locator('#quality').input_value()==('school' if school else 'auto')
    preset='school' if school else 'harbour'
    def snap(name):
        if OUT:page.screenshot(path=Path(OUT)/f'{preset}-{width}-{name}.jpg',quality=94)
    def tap(name):
        button=page.locator('#'+name)
        if mobile: button.tap()
        else: button.click()
    def play(dt,render=False):
        assert page.evaluate('([s,r])=>advance(s,r)',[dt,render])==0
    snap('opening')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert page.evaluate('direction().distance>90')
    tap('signal')
    assert page.evaluate('!game.timer&&game.repeat>0')
    tap('camera')
    assert page.evaluate('game.external')
    if school:
        play(.6,True)
        snap('stern')
    tap('camera')
    play(0,True)
    page.mouse.click(317 if mobile else 922,320 if mobile else 170)
    assert page.evaluate('game.scope && game.watchLight')
    play(.8,True)
    snap('lighthouse')
    tap('glass')
    page.keyboard.press("Space")
    assert page.evaluate('game.scope')
    page.keyboard.press("Space")
    tap('audio')
    assert page.evaluate('sound')
    tap('audio')
    page.keyboard.down('ArrowRight')
    play(.6)
    page.keyboard.up('ArrowRight')
    assert page.evaluate('!game.follow && game.heading>.15')
    tap('align')
    assert page.evaluate('game.follow')
    tap('help')
    page.locator('#calm').check()
    snap('settings')
    if not school:page.locator('#quality').select_option('light')
    page.locator('#settings .sg-suggest').click()
    assert 'Lantern Reach' in page.locator('#sgWhere').inner_text()
    page.locator('#sgCancel').click()
    tap('restart')
    assert page.evaluate('!settings.open&&!game.won')
    if mobile:
        rect=page.locator('#row').bounding_box()
        session=page.context.new_cdp_session(page)
        session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':rect['x']+18,'y':rect['y']+20}]})
    else:page.keyboard.down('w')
    assert page.evaluate('down("row")')
    play(21,True)
    if mobile:session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    else:page.keyboard.up('w')
    assert page.evaluate('game.time===0&&direction().distance<45&&!down("row")')
    tap('signal')
    play(1,True)
    snap('lantern')
    play(3.95,True)
    snap('reply')
    assert page.evaluate('game.won && scene().reply>0')
    if school:assert page.evaluate('scene().school && !scene().aa')
    play(3)
    page.keyboard.press('h')
    assert page.locator('#hud').is_hidden()
    page.mouse.click(100,150)
    assert page.locator('#hud').is_visible()
    tap('help')
    page.locator('#quality').select_option('high')
    page.locator('#calm').uncheck()
    tap('restart')
    play(.2,True)
    assert page.evaluate('game.time>0 && !game.won && scene().aa')
    assert not errors,errors
    print('PASS',preset,width,'row, steer, telescope, sounds, signal, camera, suggestion, graphics, reset')
    page.close()

def check_preferences(browser):
    errors=[]
    page=browser.new_page(user_agent='Mozilla/5.0 (X11; CrOS x86_64 16002.0.0) AppleWebKit/537.36 Chrome/130.0 Safari/537.36')
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text[:300]) if m.type=='error' else None)
    page.add_init_script(CLOCK)
    def load(mode,url=ROOT):
        page.goto(url)
        page.wait_for_function('ready',timeout=45000)
        assert page.locator('#quality').input_value()==mode
    def change(mode):
        page.locator('#help').click()
        page.locator('#quality').select_option(mode)
        page.locator('#resume').click()
        assert not page.evaluate('advance(0,true)')
        assert page.evaluate('scene().school')==(mode=='school')
    load('school')
    # A single slow frame does not force a quality change. Persistent
    # pressure decreases resolution. Recovery is deliberately gradual.
    assert page.evaluate("""()=>{
      const first=canvas.width
      adaptSchool(.15)
      for(let i=0;i<29;i++)adaptSchool(1/30)
      sizeScene()
      if(canvas.width!==first)return false
      for(let i=0;i<12;i++)adaptSchool(.1)
      sizeScene()
      if(canvas.width>=first||schoolLevel!==0)return false
      for(let i=0;i<360;i++)adaptSchool(1/30)
      sizeScene()
      return schoolLevel===4 && canvas.width>first
    }""")
    page.keyboard.down('w')
    assert not page.evaluate('advance(3,true)')
    page.keyboard.up('w')
    before=page.evaluate('[game.x,game.z,game.time]')
    for mode in ('light','school','auto'):
        change(mode)
        assert page.evaluate('[game.x,game.z,game.time]')==before
    load('auto')
    load('school',ROOT+'?graphics=school')
    load('auto')
    change('school')
    load('school')
    page.add_init_script('Object.defineProperty(window,"localStorage",{get(){throw new Error("storage disabled")}})')
    load('school')
    change('light')
    load('school')
    assert not errors,errors
    print('PASS simulated CrOS, classroom link, blocked storage, switching modes in place and adaptive detail')
    page.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=shutil.which('chromium'),
             args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        for school in (True,False):
            for width in (1366,390):check(b,width,school)
        check_preferences(b)
        page=b.new_page()
        page.add_init_script('HTMLCanvasElement.prototype.getContext=()=>null')
        page.goto(ROOT)
        page.wait_for_selector('#failure')
        assert page.locator('#failure a').first.get_attribute('href')=='crossing.mp4'
        print('PASS no WebGL fallback')
        b.close()
