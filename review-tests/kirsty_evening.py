"""Play the dance in Kirsty's Adventure through the controls in Chromium.

Start in the hold, or take the spindle from Seanmhair first. With --previous,
make both saves in the earlier release and reload the new one. With --fault,
break one picture before starting and play the old drawing through to 12.
No injected game state. Use kirsty_hold.py for both approaches and all offers.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM, evening_annie


def check(browser, args, width, reduced):
    phone = width == 390
    source = args.page.read_bytes()
    if args.fault:
        # Leave every other embedded picture intact, including Clachan's people.
        prefix, evening = source.split(b'const deckDance={')
        pattern = rb"this\." + args.fault.encode() + rb"\.src='data:image/webp;base64,[^']+'"
        evening, count = re.subn(pattern, b"this."+args.fault.encode()+b".src='data:image/webp;base64,MA=='", evening)
        assert count == 1
        source = prefix + b'const deckDance={' + evening
    html = args.previous.read_bytes() if args.previous else source
    ctx = browser.new_context(viewport=dict(width=width, height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              service_workers='block', reduced_motion='reduce' if reduced else 'no-preference')
    ctx.set_default_timeout(40000)
    ctx.set_default_navigation_timeout(95000)
    errors = []

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if path == ROOM:
                return route.fulfill(body=html, content_type='text/html; charset=utf-8')
            asset = (args.assets / path.lstrip('/')).resolve()
            if asset.parent in (args.assets/'fonts', args.assets/'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:100])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    prefix = f"{width}-{'reduced' if reduced else 'motion'}"
    painted = not (args.previous or args.fault)

    def hit(selector):
        loc = p.locator(selector)
        loc.tap() if phone else loc.click()

    def idle():
        wait('__gp.idle()')

    def shot(name, canvas=False):
        if args.evidence:
            target = p.locator('#cv') if canvas else p
            target.screenshot(path=args.evidence/f'{prefix}-{name}.jpg', quality=68)

    def line(words, name=None):
        wait('!!__gp.msg()')
        text = ev('__gp.msg()')
        assert words in text, (words, text)
        p.wait_for_timeout(225)
        print(prefix,words,flush=True)
        if name:
            shot(name)
        if painted and ev('__gp.scene()==="p9"'):
            assert ev("""() => {
                const r=cv.getBoundingClientRect()
                return document.querySelector('#box').getBoundingClientRect().top > r.top+143*r.height/190
            }"""), text
        hit('#box p') if phone else p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=text)

    def command(words):
        idle()
        p.locator('#cmdin').fill(words)
        p.keyboard.press('Enter')

    def point(x, y):
        r = p.locator('#cv').bounding_box()
        return r['x'] + x*r['width']/320, r['y'] + y*r['height']/190

    def act(verb, x, y, label=None, words=None):
        idle()
        hit('#bar [data-v='+verb+']')
        (p.touchscreen.tap if phone else p.mouse.click)(*point(x, y))
        if label:
            actual = p.locator('#sceneLabel').text_content()
            assert actual == label, (verb, x, y, label, actual)
        if words:
            line(words)

    def teacher(n):
        command('teacher')
        hit(f'#box [data-a=c_p{n}]')

    def menu(action):
        idle()
        hit('#bar [data-v=menu]')
        hit('#box [data-a='+action+']')
        if action == 'motion':
            p.keyboard.press('Escape')
        else:
            line('Game saved.' if action == 'save' else 'Game restored.')
        idle()

    def state():
        idle()
        return ev("""() => {
            const {scene, room, f, inv, score, notes, words, got}=__gp.S()
            return [scene, room, f.q_9, inv, score, notes, words, got, __told.untold(9)]
        }""")

    def motion(on):
        idle()
        assert ev('__gp.motion()') == on
        # Four runs of waves, two stretches of sail, an unmoving band on the
        # mast and each dancer separately. Include the piper's changing grip.
        results = ev("""async () => {
            const g=cv.getContext('2d')
            const regions=[[175,350,95,95],[510,349,90,96],[823,350,62,72],[1145,352,83,92],
                [275,0,225,120],[850,0,260,120],[630,0,49,422],
                [33,515,102,135],[357,528,75,206],[480,520,102,180],[867,454,89,245],
                [1040,427,82,246],[730,391,88,193],[0,0,1344,798]]
            const sample=()=>regions.map(r=>g.getImageData(...r).data)
            const start=sample(),peak=regions.map(()=>0)
            for(let frame=0;frame<8;frame++){
                await new Promise(r=>setTimeout(r,413))
                sample().forEach((buf,i)=>{
                    let changes=0
                    for(let j=0;j<buf.length;j+=4)
                        if(buf[j]!==start[i][j]||buf[j+1]!==start[i][j+1]||buf[j+2]!==start[i][j+2])changes++
                    peak[i]=Math.max(changes,peak[i])
                })
            }
            return peak
        }""")
        print(prefix, 'motion', on, results, flush=True)
        assert results[6] == 0
        if on:
            assert min(results[:6]+results[7:]) > 10
        else:
            assert results[-1] == 0

    def edge():
        # The original drawing ended its sky two pixels short of the sea.
        assert ev("""() => {
            const k=cv.width/320, g=cv.getContext('2d')
            const data=g.getImageData(0,Math.round(80*k),cv.width,Math.round(2*k)).data
            return data.every((v,i)=>i%4!==3||v===255) &&
              [5,62,129,187,262].every(x=>{
                const pixel=g.getImageData(Math.floor(k*x),Math.floor(81*k),1,1).data
                return pixel[0]+pixel[1]+pixel[2]>105
              })
        }""")

    def move():
        idle()
        hit('#bar [data-v=walk]')
        hit('#spdb')
        if phone:
            session = ctx.new_cdp_session(p)
            x,y = point(293,184)
            session.send('Input.dispatchTouchEvent', dict(type='touchStart',touchPoints=[dict(x=x,y=y)]))
            try:
                wait('__gp.holding() && __gp.hero().x>287')
            finally:
                session.send('Input.dispatchTouchEvent',dict(type='touchEnd',touchPoints=[]))
                session.detach()
        else:
            p.keyboard.down('ArrowDown')
            try:
                wait('__gp.hero().y>184')
            finally:
                p.keyboard.up('ArrowDown')
            p.keyboard.down('d')
            try:
                wait('__gp.hero().x>284')
            finally:
                p.keyboard.up('d')
        idle()
        assert not ev('__gp.holding()')
        hit('#spdb')
        a = ev('__gp.hero()')
        assert a['dir']=='right' and a['x']>280, a
        p.wait_for_timeout(280)
        assert a == ev('__gp.hero()')
        print(prefix,'crossed the deck',a,flush=True)

    def inventory():
        assert ev('__gp.count("spindle")') == 1
        hit('#bar [data-v=walk]')
        if phone:
            hit('#hot [data-id=spindle]')
        else:
            p.keyboard.press('1')
        assert ev('__gp.S().item') == 'spindle'
        hit('#hot [data-id=spindle]')
        assert not ev('__gp.S().item')
        if phone:
            hit('#bar [data-v=inv]')
        else:
            p.keyboard.press('e')
        hit('#box [data-id=spindle]')
        assert ev('__gp.S().item') == 'spindle'
        (p.touchscreen.tap if phone else p.mouse.click)(*point(179,117))
        line('somewhere else')
        command('look spindle')
        line('worn smooth')

    def hints(nudge, second, exact):
        for text in [nudge,second,exact]:
            idle()
            hit('#hintb')
            line(text)

    try:
        p.goto(HOST + ROOM)
        hit('#bnew')
        line('Kirsty MacKay')
        if painted:
            teacher(2)
            line('sitting by the fire')
            act('use',42,126,words='fresh peat')
            act('talk',182,121,words='puts her spindle')
            line('Idle hands')
            line('closes your fingers')
            act('talk',182,121,words='Tapadh leat')
        teacher(8)
        line('hold is dark')
        act('talk',236,152,words='Frasers')
        act('look',96,153,words='young man')
        act('talk',96,153,words='Between about 180 and 190')
        hit('#box [data-a=o0]')
        wait('__gp.scene()==="p9" && __gp.carding()')
        p.wait_for_timeout(520)
        shot('card')
        line('eats your oatcake','arrival')
        idle()
        assert ev('__gp.motion()') == (not reduced)
        assert ev('[__aud.deck().active,cv.width,cv.height]') == (
            [True,1344,798] if painted else [False,320,190])
        if not args.previous:
            edge()
        shot('waiting',True)
        before = state()
        print(prefix,'on deck',before[:5],flush=True)
        assert before[:3] == ['p9','hdeck',0]
        if painted:
            assert ev('__gp.xy()') == [157,174,'hdeck']
            assert ev('__aud.people().length') == 5
            for ident in ev('Object.keys(__aud.deck().targets)'):
                actual = ev('id=>__aud.tapPoint(id)',ident)
                assert actual.get('share',0)>0,(ident,actual)
            hints('owes you','Talk to the piper','speech bubble')
            for x,y,label,words in [
                (65,89,'the sea','The sea.'),(58,128,'the rail','180 and 190'),
                (156,65,'the mast','music and dancing'),(105,8,'the mast','music and dancing'),
                (193,43,'the mast','music and dancing'),(61,158,'the hatch','dark hold'),
                (303,123,'the water barrel','water barrel'),(283,146,'a coil of rope','wet rope'),
                (157,136,'yourself','Kirsty MacKay'),(179,107,'The piper','The piper.'),
                (128,137,'Annie','Annie Fraser'),(21,125,'Donald','Donald.'),
                (216,125,'A dancer','One of the young'),(259,112,'The old men','not danced in years')
            ]:
                act('look',x,y,label,words)
            act('use',62,127,'the rail','hold on to the rail')
            act('use',60,157,'the hatch','Not now.')
            act('use',283,146,'a coil of rope','wet rope is already coiled')
            act('talk',128,131,'Annie','laughing too hard')
            act('talk',216,124,'A dancer','concentrating')
            act('talk',21,124,'Donald','eyes shut')
            act('talk',259,112,'The old men','busy dancing')
            inventory()
            assert state()[2:6] == before[2:6]
        act('talk',176,142,'The piper','wipes the crumbs')
        one = state()
        assert one[2] == 1 and one[-1] == [1,2,'f']
        assert one[4] == before[4]+1
        shot('playing',True)
        menu('save')
        if painted:
            hints('start the dancing','Dance with Annie','speech bubble')
            act('look',259,130,'The old men','not danced in years')
        act('talk',*evening_annie(p),'Annie')
        line('That wasn','joke')
        line('That evening','laughing')
        two = state()
        assert two[2] == 2 and two[-1] == [2,'f']
        assert two[4] == one[4]+1
        shot('dancing',True)
        if not args.fault:
            wait("""() => {
                const s=JSON.parse(JSON.parse(localStorage.getItem('mt-kirsty-adv1-auto'))).S
                return s.scene==='p9' && s.f.q_9===2
            }""")
            html = source
            p.reload()
            hit('#bcont')
            wait('__aud.deck().active')
            assert state() == two
            if args.previous:
                # Preserve a clear old position until the player rejoins.
                assert ev('__gp.xy()') == [150,170,'hdeck']
                act('talk',128,136,'Annie','laughing too hard')
            assert ev('__gp.xy()') == [94,176,'hdeck']
            if painted:
                motion(not reduced)
                menu('motion')
                motion(reduced)
                menu('motion')
                hints('dancing now','Look at the old men','Pick the eye')
                move()
                act('talk',128,136,'Annie')
                if not reduced:
                    wait('__gp.hero().x<260')
                    if phone:
                        p.touchscreen.tap(*point(302,90))
                    else:
                        p.keyboard.press('Escape')
                line('laughing too hard')
                idle()
                assert ev('__gp.xy()') == [94,176,'hdeck']
        menu('restore')
        assert state() == one
        command('talk Annie')
        line('That wasn')
        line('That evening')
        act('look',252,142,'The old men','For one evening')
        line('best-known')
        line('weeks go on')
        idle()
        assert ev('[__gp.scene(),__aud.deck().active,__told.left]') == ['p12',False,[]]
        assert ev('[__aud.hold().active,__aud.hold().page,cv.width,cv.height,typeof cv.onclick]') == [
            True,12,1344,798,'function']
        assert not errors, errors
        print(prefix,'passed',args.fault or args.previous or 'painted',flush=True)
    except Exception:
        print(prefix,errors,ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page',type=Path)
    parser.add_argument('--width',type=int,choices=list(HEIGHT))
    parser.add_argument('--motion',choices=('on','reduced'))
    parser.add_argument('--evidence',type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--previous',type=Path)
    source.add_argument('--fault',choices=('people','sunset'))
    args = parser.parse_args()
    args.assets=args.assets.resolve()
    args.page=args.page or args.assets/ROOM.strip('/')/'index.html'
    print('Adventure SHA-256',sha256(args.page.read_bytes()).hexdigest(),flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-gpu','--host-resolver-rules=MAP * ~NOTFOUND',
                                           '--disk-cache-size=1','--media-cache-size=1'])
        for width in ([args.width] if args.width else HEIGHT):
            settings = [args.motion=='reduced'] if args.motion else (
                [width==390] if args.fault or args.previous else [True,False])
            for reduced in settings:
                check(browser,args,width,reduced)
        browser.close()
