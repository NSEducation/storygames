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
def check(browser, width):
    mobile=width==390
    errors=[]
    page=browser.new_page(viewport={'width':width,'height':844 if mobile else 768},
                          has_touch=mobile,is_mobile=mobile)
    page.add_init_script(CLOCK)
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('console',lambda m: errors.append(m.text[:200]) if m.type=='error' else None)
    page.on('request',lambda r: errors.append(r.url) if not r.url.startswith(ROOT.split('lantern-reach/')[0]) else None)
    page.set_default_timeout(45000)
    page.goto(ROOT)
    page.wait_for_function('ready||document.body.classList.contains("failed")')
    assert page.evaluate('ready'),errors
    def snap(name):
        if OUT:page.screenshot(path=Path(OUT)/f'harbour-{width}-{name}.jpg',quality=94)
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
    tap('camera')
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
    page.locator('#quality').select_option('light')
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
    print('PASS',width,'row, steer, telescope, sounds, signal, camera, suggestion, graphics, reset')
    page.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=shutil.which('chromium'),
             args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        for width in (1366,390):check(b,width)
        page=b.new_page()
        page.add_init_script('HTMLCanvasElement.prototype.getContext=()=>null')
        page.goto(ROOT)
        page.wait_for_selector('#failure')
        assert page.locator('#failure a').first.get_attribute('href')=='crossing.mp4'
        print('PASS no WebGL fallback')
        b.close()
