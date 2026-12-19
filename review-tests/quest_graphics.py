"""Exercise both graphics settings and fallback on the six self-contained pages.

Run python3 review-tests/quest_graphics.py with Chromium, Playwright and Pillow.
Use --desktop or --phone and optionally one or more game folder names.

Uses an offline route handler and Chromium's software WebGL at real buffer sizes.
No external calls, class accounts, or persistent user data. This is a browser
compatibility check, not a measurement of a physical Chromebook's frame rate.
"""
from argparse import ArgumentParser
from tempfile import gettempdir
from io import BytesIO
from pathlib import Path
import json, shutil, traceback
from time import monotonic
from urllib.parse import unquote, urlsplit
from PIL import Image, ImageStat
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent if HERE.name=='review-tests' else HERE/'storygames'
ORIGIN='https://storygames.test/'
GAMES={
    'words-we-carry':('chickadee','705'),
    'day-the-soldiers-came':('anne','23'),
    'milling-table':('angus','204'),
    'what-the-box-remembers':('sam','11'),
    'world-war-one':('vimy','24'),
    'quest-preview':(None,None),
}
SELECT='.fq-graphics select'
GET="() => [pqSchool(),localStorage.getItem('storygames.questGraphics')]"
STAGE='.pq-stage'
ROAM='.pq-stage.pq-roaming'
POS='s=>[s.dataset.place,s.dataset.x,s.dataset.z]'
NO_GPU="""if(location.search.includes('graphics=school')){
 const orig=HTMLCanvasElement.prototype.getContext;
 HTMLCanvasElement.prototype.getContext=function(kind,...args){
   return /webgl/i.test(kind)?null:orig.call(this,kind,...args);
 };
}"""
GPU="""e=>{
 const gl=e.getContext('webgl');
 if (!gl || gl.isContextLost()) throw Error('Missing WebGL context');
 const code=gl.getError();
 if (code) throw Error('WebGL error '+code);
 return [gl.drawingBufferWidth,gl.drawingBufferHeight];
}"""


def exercise(browser, opt, game, touch):
    role,sid=GAMES[game]
    width,height=(390,844) if touch else (1366,768)
    dest=opt.out/f'{game}-{width}'
    start=monotonic()
    row=dict(game=game,width=width,passage=sid,errors=[],buffers={},checks=[])
    errors=row['errors']
    def serve(r):
        req=r.request
        path=(opt.root/unquote(urlsplit(req.url).path.lstrip('/'))).resolve()
        if path.is_dir():path=path/'index.html'
        if req.url.startswith(ORIGIN) and req.method=='GET' and path.is_relative_to(opt.root) and path.is_file():
            r.fulfill(path=path)
        else:
            errors.append('Blocked '+req.method+' '+req.url[:160])
            r.abort()
    ctx=browser.new_context(viewport=dict(width=width,height=height),service_workers='block',
        reduced_motion='reduce',is_mobile=touch,has_touch=touch)
    ctx.set_default_timeout(30000)
    ctx.route('**/*',serve)
    # Both clients advertise ample RAM and CPU. Only the desktop reports CrOS.
    ctx.add_init_script("""{
        Object.defineProperty(navigator,'deviceMemory',{get:()=>8});
        Object.defineProperty(navigator,'hardwareConcurrency',{get:()=>8});
    }""")
    if not touch:
        ctx.add_init_script("""Object.defineProperty(navigator,'userAgent',{get:()=>
            'Mozilla/5.0 (X11; CrOS x86_64 16033.0.0) AppleWebKit/537.36 Chrome/132.0.0.0 Safari/537.36'});""")
    p=ctx.new_page()
    p.on('pageerror',lambda e:errors.append(str(e)[:250]))
    p.on('console',lambda m:errors.append(m.type+' '+m.text[:260]) if m.type=='error' or
        m.type=='warning' and ('INVALID_' in m.text or 'GL_ERROR' in m.text) else None)
    p.on('crash',lambda _:errors.append('Chromium crashed'))
    L=p.locator
    def focus(el):
        el.wait_for(state='visible')
        el.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
    def hit(sel,index=0):
        el=L(sel).nth(index)
        focus(el)
        el.tap() if touch else el.press('Enter')
    def fit(label):
        overflow=p.evaluate('document.documentElement.scrollWidth-innerWidth')
        assert overflow<=1,(label,'overflow',overflow)
    def shot(sel,label,canvas=False):
        el=L(sel).first
        focus(el)
        fit(label)
        p.evaluate('document.fonts.ready')
        p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))')
        if canvas:
            L('#toast').wait_for(state='hidden')
            row['buffers'][label]=L('.pq-world').evaluate(GPU)
            assert min(row['buffers'][label])>=128,row['buffers']
        data=p.screenshot(path=str(dest)+'-'+label+'.jpg',type='jpeg',quality=88)
        if canvas:
            box=L('.pq-world').bounding_box()
            im=Image.open(BytesIO(data))
            scene=im.crop(tuple(round(x) for x in (box['x'],box['y'],box['x']+box['width'],box['y']+box['height'])))
            region=scene.crop((scene.width//4,scene.height//3,3*scene.width//4,2*scene.height//3))
            assert ImageStat.Stat(region.convert('L')).stddev[0]>5,(label,'blank canvas')
        row['checks'].append(label)
    def load(where):
        p.goto(ORIGIN+game+'/'+where,timeout=50000)
        p.evaluate('document.fonts.ready')
    def start_walk():
        if role:
            p.evaluate("id=>go(id,false)",sid)
            assert p.evaluate("String(current)")==sid
            hit('.pq-launch')
        L('.pq-body').wait_for()
    def talk():
        hit('.fq-people button')
        L('.fq-chat[open]').wait_for()
        hit('.fq-questions button')
        first=L('.fq-said').inner_text().strip()
        assert first
        hit('.fq-questions button[data-follow]')
        assert L('.fq-said').inner_text().strip() not in ('',first)
        hit('.fq-bye')
        L('.fq-chat[open]').wait_for(state='hidden')
    def pref(value):
        el=L(SELECT)
        focus(el)
        old=L(STAGE).evaluate(POS)
        before=L('.pq-count').inner_text()
        el.select_option(value)
        L(ROAM).wait_for()
        assert L(SELECT).input_value()==value
        assert p.evaluate(GET)==[value=='school',value],p.evaluate(GET)
        assert L(STAGE).evaluate(POS)==old,'graphics changed player location'
        assert before==L('.pq-count').inner_text(),'graphics changed progress'
        assert el.evaluate("e=>e.getBoundingClientRect().right<=innerWidth+1")
    if opt.captures_only:
        try:
            load('' if opt.before else '?graphics='+opt.mode)
            start_walk()
            if not role:hit('.pq-walk')
            L(ROAM).wait_for()
            if not opt.before:assert L(SELECT).input_value()==opt.mode
            p.wait_for_timeout(500)
            shot(STAGE,'before' if opt.before else opt.mode,True)
        finally:ctx.close()
        print(game,width,row['checks'],row['buffers'],errors,flush=True)
        return row
    try:
        load('#character='+role if role else '')
        if role:
            tour=L('.tour')
            if not tour.is_visible():hit('details:has(> .tour) > summary')
            assert tour.locator('svg path').count()>0,'map not drawn'
            old=tour.inner_text()
            hit('.tourctl button',1)
            assert tour.inner_text()!=old,'map did not advance'
            shot('.tourwrap svg','map')
            hit('.class-start')
            assert p.evaluate('k=>String(HEROES[k].start)===String(current)',role)
            assert L('#sheet .story').inner_text().strip()
            shot('#sheet .art-wrap svg','opening')
        start_walk()
        if not role:hit('.pq-walk')
        L(ROAM).wait_for()
        if not opt.before:
            assert L(SELECT).input_value()=='auto'
            assert p.evaluate('pqSchool()')== (not touch),'automatic graphics selection'
        shot(STAGE,'before' if opt.before else 'auto',True)
        old=L(STAGE).evaluate(POS)
        if touch:hit('.pq-targets button')
        else:L(STAGE).press('1')
        L('.pq-detail').wait_for()
        assert L(STAGE).evaluate(POS)!=old,'no movement'
        assert L('.pq-count').inner_text().startswith('1 of 3')
        row['checks'].append('walk')
        if not opt.before:
            pref('school' if touch else 'high')
            shot(STAGE,'school' if touch else 'high',True)
        hit('.fq-passage')
        p.wait_for_function("""()=>{const place=document.querySelector('.pq-stage').dataset.place;
            return place&&place!=='quest'}""")
        side=L(STAGE).evaluate(POS)[0]
        if not opt.before:pref('high' if touch else 'school')
        shot(STAGE,'nearby',True)
        talk()
        row['checks'].append('conversation')
        hit('.fq-passage')
        L(ROAM+'[data-place=quest]').wait_for()
        assert L('.pq-count').inner_text().startswith('1 of 3')
        hit('.pq-modes button:last-child')
        L('.fq-reading').wait_for()
        assert not L(SELECT).is_visible()
        hit('.pq-modes button:last-child')
        L('.pq-world').wait_for()
        if not opt.before:
            assert L(SELECT).input_value()==('high' if touch else 'school')
            L('.pq-world').evaluate(GPU)
        row['checks'].append('text switch')
        if role:hit('.pq-launch')
        if not opt.before:
            load('')
            expected='high' if touch else 'school'
            assert p.evaluate(GET)==[not touch,expected],p.evaluate(GET)
            row['checks'].append('saved')
        p.add_init_script(NO_GPU)
        load('?graphics=school')
        if not opt.before:assert p.evaluate('pqSchool()'),'query setting'
        start_walk()
        L('.pq-body .pq-vista img').wait_for()
        assert L('.pq-body .pq-vista img').evaluate('e=>e.decode().then(()=>e.naturalWidth>0)')
        assert not L(SELECT).is_visible() and not L(STAGE).is_visible()
        hit('.fq-reading summary')
        assert L('.fq-reading p:visible').count()>=2
        hit('.pq-clues button',1)
        L('.pq-detail').wait_for()
        talk()
        shot('.pq-body .pq-vista','fallback')
        if role and not opt.skip_adventure:
            load(role+'-adventure/')
            assert 'prototype' in L('#title').inner_text().lower()
            hit('#bnew')
            L('#title').wait_for(state='hidden')
            L('#card.show').wait_for(state='hidden')
            p.wait_for_timeout(400)
            shot('#cv:visible, #world:visible','adventure')
    except Exception as exc:
        errors.append(str(exc)[:500] or repr(exc))
        traceback.print_exc(limit=3)
        try:p.screenshot(path=str(dest)+'-error.jpg',timeout=3000)
        except Exception:pass
    finally:
        ctx.close()
    row['seconds']=round(monotonic()-start,2)
    print(game,width,row['checks'],row['buffers'],row['seconds'],errors,flush=True)
    return row


if __name__=='__main__':
    ap=ArgumentParser()
    ap.add_argument('--root',type=Path,default=ROOT)
    ap.add_argument('--out',type=Path,default=Path(gettempdir())/'storygames-graphics')
    ap.add_argument('--before',action='store_true',help='pre-selector baseline')
    ap.add_argument('--captures-only',action='store_true',help='only save the quest opening')
    ap.add_argument('--mode',choices=('auto','school','high'),default='high',help='for --captures-only')
    ap.add_argument('--skip-adventure',action='store_true')
    ap.add_argument('--phone',action='store_true')
    ap.add_argument('--desktop',action='store_true')
    ap.add_argument('games',nargs='*')
    opt=ap.parse_args()
    opt.root=opt.root.resolve()
    opt.out.mkdir(exist_ok=True,parents=True)
    rows=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=[
            '--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--disable-background-networking'])
        for game in opt.games or GAMES:
            for touch in ([True] if opt.phone else [False] if opt.desktop else [False,True]):
                rows.append(exercise(browser,opt,game,touch))
                (opt.out/'report.json').write_text(json.dumps(rows,indent=2))
        browser.close()
    assert all(not row['errors'] for row in rows),[r['game'] for r in rows if r['errors']]
