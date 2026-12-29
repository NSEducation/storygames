"""Walk Kirsty's Adventure to both views from the bow in offline Chromium.

Use --page PATH to test a staged adventure with --assets REPO for its local
fonts and sounds. No state injection, game commands are entered in the game.
"""
import argparse
import json
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from kirsty_hold import HEIGHT, HOST, ROOM


def capture(p, path, key):
    path.mkdir(parents=True,exist_ok=True)
    p.screenshot(path=path/f'{key}-screen.png')
    raw = p.evaluate("""async () => {
        const cv = document.querySelector('#cv'), g = cv.getContext('2d');
        const prior = new Uint32Array(cv.width*cv.height);
        const frames=[], changes=[], times=[];
        const read=() => new Uint32Array(g.getImageData(0,0,cv.width,cv.height).data.buffer);
        const start=__gp.amb(), on=__gp.motion();
        let first, t;
        do {
            t = await new Promise(requestAnimationFrame);
            first ??= t;
            const buf=read();
            const dt=__gp.amb()-start;
            times.push([t,dt]);
            let count=0,x0=cv.width,y0=cv.height,x1=0,y1=0;
            for(let i=0;i<buf.length;i++)if(prior[i]!==buf[i]){
                let x=i%cv.width,y=Math.floor(i/cv.width);
                count++; x0=Math.min(x0,x); y0=Math.min(y0,y);
                x1=Math.max(x1,x); y1=Math.max(y1,y);
            }
            if(count){
                const png = cv.toDataURL().split(',')[1];
                let index=frames.indexOf(png);
                if(index<0) index = frames.push(png)-1;
                changes.push([times.length-1,t,t-first,index,count,x0,y0,x1,y1]);
                prior.set(buf);
            }
        } while (t-first<30000 && (on ? __gp.amb()-start<5.2 : t-first<2600));
        return {times,changes,frames,on,story:__gp.msg(),page:__aud.pg(),scale:__gp.fs()};
    }""")
    for i,f in enumerate(raw.pop('frames')):
        (path/f'{key}-raw{i}.png').write_bytes(b64decode(f))
    (path/f'{key}.json').write_text(json.dumps(raw,indent=1))
    print(key,'times',raw['times'][0],raw['times'][-1],len(raw['times']),'changes',raw['changes'][:12])


def play(browser, args, route, width, reduced):
    html = args.page.read_bytes()
    phone = width == 390
    prefix = f"{width}-{'reduced' if reduced else 'on'}-{route}"
    errors = []
    ctx = browser.new_context(viewport=dict(width=width,height=HEIGHT[width]),
                              is_mobile=phone, has_touch=phone, offline=True,
                              service_workers='block', reduced_motion='reduce' if reduced else 'no-preference')
    ctx.set_default_timeout(90000)
    ctx.set_default_navigation_timeout(180000)

    def local(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.method == 'GET' and req.url.startswith(HOST + '/'):
            if path == ROOM:
                return route.fulfill(body=html, content_type='text/html; charset=utf-8')
            asset = (args.assets / path.lstrip('/')).resolve()
            if asset.parent in (args.assets/'fonts', args.assets/'audio') and asset.is_file():
                return route.fulfill(path=asset)
        errors.append(req.url[:120])
        route.abort()

    ctx.route('**/*', local)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text[:150]) if m.type == 'error' else None)
    ev, wait = p.evaluate, p.wait_for_function
    cv = p.locator('#cv')

    def idle():
        wait('__gp.idle()')
        assert not errors and not ev('__told.left'), errors

    def shot(key):
        if key and args.evidence:
            if key in ('56','56-story','look-again','idle') and not ev('__gp.fs()'):
                # The dialog can obscure both figures. Capture the displayed screen and
                # the exact browser canvas underneath it, without touching the page.
                png = ev("document.querySelector('#cv').toDataURL().split(',')[1]")
                (args.evidence / f'{prefix}-{key}-canvas.png').write_bytes(b64decode(png))
            scale = '-max' if ev('__gp.fs()') == 2 else ''
            p.screenshot(path=args.evidence / f'{prefix}-{key}{scale}.jpg', quality=89)

    def hit(selector):
        target = p.locator(selector)
        if phone:
            b = target.bounding_box()
            cx,cy = b['x']+b['width']/2, b['y']+b['height']/2
            if 0 < cy < HEIGHT[width] and target.evaluate('(t,xy)=>t.contains(document.elementFromPoint(...xy))',[cx,cy]):
                p.touchscreen.tap(cx,cy)
            else:
                target.tap()
        else:
            target.press('Enter')

    def scroll_text(key, text):
        box = p.locator('#box')
        distance = 'b=>b.scrollHeight-b.clientHeight-b.scrollTop'
        if box.evaluate(distance) < 2:
            return
        if phone:
            cdp = ctx.new_cdp_session(p)
            b = box.bounding_box()
            x = b['x']+b['width']/2
            y = b['y']+b['height']-20

            def finger(event, value):
                pts = [] if value is None else [dict(x=x,y=value)]
                cdp.send('Input.dispatchTouchEvent',dict(type=event,touchPoints=pts))
            try:
                for _ in range(12):
                    if box.evaluate(distance) < 2:
                        break
                    finger('touchStart',y)
                    for j in range(1,7):
                        finger('touchMove',y-j*(b['height']-40)/6)
                    finger('touchEnd',None)
                    p.wait_for_timeout(250)
                    assert ev('__gp.msg()') == text
            finally:
                cdp.detach()
        else:
            p.keyboard.press('End')
        assert box.evaluate(distance)<2 and ev('__gp.msg()') == text
        print(prefix,key,'reached bottom of text',box.evaluate('b=>b.scrollTop'))
        shot(key+'-bottom')

    def line(words, key='', hold=False):
        wait('!!__gp.msg() || __gp.opts().length>0')
        text = ev('__gp.msg()')
        assert text and words in text, (words, text, ev('__gp.opts()'))
        print(prefix, key, text, flush=True)
        p.wait_for_timeout(220)
        if key=='56' and args.capture:
            capture(p,args.capture,prefix+('-max' if ev('__gp.fs()')==2 else ''))
        if key in ('56','56-story','56-note','history','17','trees','shore'):
            panel = p.locator('#box').bounding_box()
            picture = cv.bounding_box()
            top = (panel['y'] - picture['y']) * 190 / picture['height']
            print(prefix,key,'panel begins at',round(top,1),'of 190')
        shot(key)
        if args.largest and key in ('history','shore','trees','question','document'):
            scroll_text(key,text)
        if phone:
            if args.baseline and key in ('history','56-note'):
                p.touchscreen.tap(5,110)
            else:
                hit('#box p')
        elif hold:
            p.keyboard.down('Enter')
            try:
                wait('__gp.opts().length>0')
                p.keyboard.down('Enter')
            finally:
                p.keyboard.up('Enter')
        else:
            p.keyboard.press('Enter')
        wait('text => __gp.msg() !== text', arg=text)

    def point(x,y):
        b = cv.bounding_box()
        return b['x'] + x*b['width']/320, b['y'] + y*b['height']/190

    def command(text):
        idle()
        p.locator('#cmdin').fill(text)
        p.keyboard.press('Enter')

    def act(text, x, y, *words, label=None, key=''):
        idle()
        if phone or ' ' not in text:
            hit('#bar [data-v='+text.split()[0]+']')
            (p.touchscreen.tap if phone else p.mouse.click)(*point(x,y))
            if label:
                actual = p.locator('#sceneLabel').text_content()
                assert actual == label, (text,x,y,label,actual)
        else:
            command(text)
        for i, phrase in enumerate(words):
            line(phrase, key if not i else '')

    def answer(label, decline=False, key=''):
        wait('__gp.opts().length>0 || !!__gp.msg()')
        assert ev('__gp.opts()') == [label,'Not yet'], ev('[__gp.opts(),__gp.msg()]')
        assert ev('document.activeElement.dataset.a') == 'o0'
        shot(key)
        if phone:
            hit(f'#box [data-a=o{int(decline)}]')
        else:
            if decline:
                p.keyboard.press('Tab')
            p.keyboard.press('Enter')

    def menu(key):
        idle()
        hit('#bar [data-v=menu]')
        hit(f'#box [data-a={key}]')
        if key == 'motion':
            hit('#box [data-a=close]') if phone else p.keyboard.press('Escape')
        elif key in ('save','restore'):
            line('Game saved' if key == 'save' else 'Game restored')
            idle()

    def state():
        idle()
        return ev("""() => {
            const {scene,room,f,score,inv,notes,got,words} = __gp.S()
            return [scene, f.q_17, score, room, inv, notes, got, words, __gp.xy(), __told.untold(17)]
        }""")

    def visit(route):
        if route == 'direct':
            p.goto(HOST+ROOM+'?scene=p17&node=17')
            return
        p.goto(HOST+ROOM)
        p.locator('#bnew').wait_for()
        hit('#bnew')
        line('Kirsty MacKay')
        if route == 'teacher':
            command('teacher')
            hit('#box [data-a=c_p17]')
            return

        dance = route == 'give'
        act('look',211,79,'old ship')
        act('talk',150,140,'rent')
        act('look',39,108,'grandmother')
        act('use',276 if dance else 237,87 if dance else 116,'Hector sailed','Why did they go?')
        hit('#box [data-a=o0]')
        if not dance:
            line('The sea chest is not big')
            act('use',101,154,'fold the blanket')
            act('use',141,163,'iron pot goes')
            act('use',184,124,'take the stone out','four times.')
            act('use',22,58)
        line('Nearly everyone')
        act('talk',150,138,'holds your hand')
        act('use',225,106,'Afterward')
        act('look',44,68,'You look back')
        if dance:
            act('use rail',97,119,'communion')
            answer('Stand at the rail and watch the hills until they are gone')
            line('sails fill')
            act('look singer',200,135,'singing')
            act('look hills',45,69,'Beannachd')
        else:
            act('use hatch',60,158,'communion')
            answer('Go below and find a place for your family in the hold')
        line('hold is dark')
        act('talk Annie',236,152,'Frasers')
        act('look piper',96,153,'young man')
        if dance:
            act('talk piper',96,153,'Between about 180 and 190')
            answer('Share your oatcakes with the piper')
            line('eats your oatcake')
            act('talk piper',176,142,'wipes the crumbs')
            act('talk Annie',128,143,'That wasn','That evening', key='9')
            act('look men',252,142,'For one evening','best-known')
        else:
            act('use bunk',64,112,'Between about 180 and 190')
            answer('Keep your oatcakes. You might need them')
            line('tuck your oatcakes')
            act('use bunk',71,118,'fuzzy','grey and furry')
            act('talk Donald',53,126,'beard')
        line('The weeks go on')
        act('look blankets',302,85,'Then the sickness')
        if dance:
            act('talk Mother',260,120)
            answer('Help Mother nurse the sick')
            wait('__gp.scene()==="p13"')
            act('use barrels',194,123,'carry water')
            act('talk Annie',65,110,'little brother','Eighteen','smallpox')
        else:
            act('talk Donald',48,120)
            answer('Keep Donald away from the sick, and keep him busy')
            wait('__gp.scene()==="p14"')
            act('talk Donald',18,134,'tell him every story')
            act('talk Annie',65,110,'very quiet','smallpox')
        line('nearly there')
        act('use bunk',41,66,'both hands','For days a gale')
        act('look hatch',164,56,'blows itself out','storm off Newfoundland')
        line('Everyone is on short rations')
        act('talk Hugh',254,116,'opens the sack','Not Hugh McLeod', key='16')
        act('look sack',248,151,'They taste terrible')
        assert ev("JSON.parse(localStorage.getItem('mt-adv-shared')).p.includes('9')") == dance
        act('use hatch',164,56,'real passenger')
        if dance:
            choice = 'Go up on deck to stand beside the piper'
            answer(choice,True)
            act('use hatch',164,56)
            saved = ev('[__gp.S().score,__gp.S().inv,__gp.S().notes,__gp.S().words,__gp.xy()]')
            answer(choice,key='16-hatch')
            line('On the last morning','56')
            assert ev('[__aud.pg(),__gp.xy(),__aud.people().map(a=>a.id)]') == ['56',[160,174,'hbow'],['piper17']]
            line('For the rest of your life','56-story')
            line('The piper of the Hector','56-note',hold=not args.baseline)
            wait('__gp.opts().length>0 || __aud.pg()!=="56"')
            assert ev('__gp.opts()[0]') == 'Quick quiz: what do you remember?', ev('[__gp.opts(),__aud.pg()]')
            print(prefix,ev('__gp.dlg()'))
            assert ev('__gp.S().score') == saved[0]+5
            assert ev('JSON.parse(localStorage.getItem("mt-kirsty-adv1-ends"))') == ['56']
            assert not ev('__told.untold(56)')
            shot('56-ending')
            hit('#box [data-a=quiz]')
            hit('#box [data-a=back]')
            hit('#box [data-a=last]')
            idle()
            assert ev('[__gp.S().score,__gp.S().inv,__gp.S().notes,__gp.S().words,__gp.xy()]') == saved
            assert ev('__gp.scene()') == 'p16' and not ev('__told.untold(16)')
            if args.capture:
                # Revisit through Last choice. Check large text and motion off independently.
                menu('tsize')
                hit('#box [data-a=tsize]')
                hit('#box [data-a=close]')
                assert ev('__gp.fs()') == 2
                menu('motion')
                act('use hatch',164,56)
                answer(choice)
                line('On the last morning','56')
                line('For the rest of your life','56-story')
                line('The piper of the Hector','56-note',hold=True)
                wait('__gp.opts().length>0')
                assert ev('__gp.S().score') == saved[0]+5
                hit('#box [data-a=last]')
                menu('motion')
                menu('tsize')
                hit('#box [data-a=close]')
            act('talk Donald',63,133)
            answer('Give part of your share to Donald',key='16-give')
        else:
            line('Share your food')
            act('use sack',248,151)
            answer('Eat your share',key='16-eat')

    def check_targets(step):
        idle()
        ids = ['me','father17','mother17','donald17','annie17','piper17',
               'houses','trees','shore','harbour','hatch']
        assert sorted(o['id'] for o in ev('__aud.people()')) == sorted(ids[1:6])
        shares = ev('ids=>ids.map(id=>__aud.tapPoint(id).share || 0)',ids)
        print(prefix,step,'sample hits (%)',dict(zip(ids,shares)), flush=True)
        for name, share in zip(ids,shares):
            if args.baseline and name == 'houses' and step == 0:
                assert share == 0
            else:
                assert share, (name,share)
        assert ev('__gp.xy()') == [150,170,'hbow']
        if not args.baseline:
            assert shares[6] == 100 and shares[8] >= 70, shares

    def marks():
        # Sample each of the three tiny coats separately, within the canvas.
        return ev("""() => {
            const g=cv.getContext('2d')
            return [93,101,109].map(x=>Array.from(g.getImageData(x,70,1,1).data))
        }""")

    def movement():
        # Compare surroundings, water and figures separately, in the canvas
        # beneath any transient labels.
        for i in range(3):
            if i:
                menu('motion')
            idle()
            on = ev('__gp.motion()')
            assert on == (reduced if i == 1 else not reduced)
            result = ev("""async () => {
                const g=cv.getContext('2d'), start=__gp.amb()
                const read=()=>g.getImageData(0,0,320,190).data
                const frame=read(), tally=[0,0,0,0]
                for(let i=0;i<7;i++){
                    await new Promise(r=>setTimeout(r,255))
                    const data=read(), counts=[0,0,0,0]
                    for(let j=0;j<data.length;j+=4){
                        if(data[j]===frame[j] && data[j+1]===frame[j+1] && data[j+2]===frame[j+2])continue
                        let y=j/1280
                        counts[y<40?0:y<80?1:y<110?2:3]++
                    }
                    counts.forEach((n,i)=>tally[i]=Math.max(tally[i],n))
                }
                return [__gp.amb()-start,tally]
            }""")
            print(prefix,'motion',on,result)
            assert bool(result[0]) == on
            if not on:
                assert not any(result[1])
        hit('#bar [data-v=walk]')
        hit('#spdb')
        if phone:
            cdp = ctx.new_cdp_session(p)
            # Chromium used to redirect this hold on the last plank to the inventory.
            x,y = point(295,184)
            assert ev('xy=>document.elementFromPoint(...xy).id',[x,y]) == 'cv'
            cdp.send('Input.dispatchTouchEvent',dict(type='touchStart',touchPoints=[dict(x=x,y=y)]))
            try:
                print(prefix,'hold start',x,y,ev('[__gp.holding(),__gp.S().verb,__gp.xy()]'))
                wait('__gp.holding() && __gp.hero().x>278',timeout=12000)
            finally:
                cdp.send('Input.dispatchTouchEvent',dict(type='touchEnd',touchPoints=[]))
                cdp.detach()
        else:
            for button,condition in [('ArrowDown','y>182'),('d','x>278')]:
                p.keyboard.down(button)
                try:
                    wait('__gp.hero().'+condition)
                finally:
                    p.keyboard.up(button)
        idle()
        hit('#spdb')
        pos = ev('__gp.xy()')
        assert pos[0] > 275 and not ev('__gp.holding()')
        p.wait_for_timeout(300)
        assert pos == ev('__gp.xy()')
        print(prefix,'stopped',pos)
        shot('walked')

    def document():
        menu('docs')
        assert p.locator('[data-a=d_d1]').text_content() == 'No settlement at Piktuk, 1767'
        hit('[data-a=d_d1]')
        line('will not allow any settlement','document')
        line('How is offering food','question')

    def sights():
        for text,x,y,label,phrase in [
            ('look me',151,154,'yourself','Kirsty MacKay'),
            ('look Mother',120,149,'Mother','on deck to look'),
            ('talk Mother',120,149,'Mother','a long time'),
            ('look Annie',240,152,'Annie','Annie.'),
            ('talk Annie',240,152,'Annie','looking at the trees too'),
            ('look brother',138,163,'Donald','Donald.'),
            ('talk Donald',138,163,'Donald','Can you see any houses'),
            ('look Father',90,142,'Father','Father.'),
            ('look pipes',196,134,'The piper','The piper.'),
            ('talk music',196,134,'The piper','his pipes ready'),
            ('use pipes' if phone else 'play pipes',196,134,'The piper','speech bubble'),
            ('look hatch',263,154,'the hatch','The hatch.'),
            ('use hatch',263,154,'the hatch','Try the eye'),
            ('look water',48,96,'the harbour','September 15, 1773')]:
            act(text,x,y,phrase,label=label)
        if not args.baseline:
            act('look house',206,65,'Only a few houses',label='a few houses')
            act('look people',93,71,'Look at the trees',label='the shore')
            # The middle of each person's head and the beach below the houses.
            for x,y in [(101,64),(93,65),(109,65),(215,77)]:
                print(prefix,'early tap',x,y)
                act('look',x,y,'Look at the trees',label='the shore')
        act('talk Father',90,142,'Look at the trees',label='Father')
        act('use shore',115,79,'Look at the trees',label='the shore')

    def test():
        visit(route)
        line('fifteenth','17')
        start = state()
        print(prefix,'start',start)
        assert start[:2] == ['p17',0] and start[-1] == [1,2,'f']
        assert not ev('__gp.S().f.fin')
        if args.largest and route == 'direct':
            menu('tsize')
            hit('#box [data-a=tsize]')
            hit('#box [data-a=close]')
            assert ev('__gp.fs()') == 2
        shot('idle')
        check_targets(0)
        coats = marks()
        assert len(set(tuple(c) for c in coats)) == 3
        if route == 'direct':
            sights()
            assert state() == start
            for phrase in ('Everyone who can stand','Look at the trees','tap the trees'):
                hit('#hintb')
                line(phrase)
        else:
            act('talk Donald',138,163,'Can you see any houses',label='Donald',key='donald')
        act('look trees',147,52,'You do not know yet',label='the trees',key='trees')
        partial = state()
        assert partial[:3] == ['p17',1,start[2]+1] and partial[-1] == [2,'f']
        check_targets(1)
        assert marks() == coats
        if route == 'direct':
            for phrase in ('Somebody is on the shore','Look at the shore','tap the shore'):
                hit('#hintb')
                line(phrase)
            if not args.baseline:
                act('look',229,69,'Only a few houses',label='a few houses')
            act('talk Father',90,142,'Look at the shore',label='Father')
            act('use shore',93,72,'Look at the shore',label='the shore')
        act('look shore',93,72,'This is Piktuk',label='the shore',key='shore')
        done = state()
        check_targets(2)
        print(prefix,'shore',coats,marks())
        assert done[:3] == ['p17',2,start[2]+2] and done[-1] == ['f']
        assert done[4:6] == start[4:6] and 'piktuk' in done[7]
        assert (marks() == coats) == args.baseline
        shot('look-again')
        if route == 'direct':
            for x,y in [(100,70),(109,70),(24,76),(310,74)]:
                act('look',x,y,'The shore at Piktuk.',label='the shore')
            if not args.baseline:
                act('look',215,77,'The shore at Piktuk.',label='the shore')
                for x,y in [(101,64),(93,65),(109,65)]:
                    act('look',x,y,'all the way round.',label='the trees')
            for x,y in [(206,64),(228,68)]:
                act('look',x,y,'Only a few houses',label='a few houses')
            act('look forest',156,48,'all the way round.',label='the trees')
            act('talk piper',196,134,'his pipes ready',label='The piper')
            act('talk Donald',138,163,'Can you see any houses',label='Donald')
            assert state() == done
        use = route in ('eat','teacher')
        father = 'Help Father build a shelter before dark'
        beach = 'Walk along the shore while the others unload'

        def request(on_shore):
            if on_shore:
                act('use shore',100,71,label='the shore')
            else:
                act('talk Father',90,142,label='Father')
        request(use)
        line('His account cannot tell us','history',hold=not args.baseline)
        answer(beach if use else father,True,key='decline')
        declined = state()
        assert declined[:5] == done[:5] and declined[-1] == []
        assert len(declined[5]) == len(done[5])+1
        request(not use)
        answer(father if use else beach,True)
        assert state() == declined
        if route == 'direct':
            document()
            assert state()[2] == start[2]+4
            document()
            assert state()[2] == start[2]+4
            for on_shore,next_scene in [(False,'p18'),(True,'p19')]:
                request(on_shore)
                answer(beach if on_shore else father)
                wait('op=>__gp.story().last?.next===op',arg=next_scene)
                hit('#box [data-a=ok]')
                idle()
            assert state()[2] == start[2]+4
            movement()
            return
        request(use)
        answer(beach if use else father,key='choice')
        if use:
            line('The beach is covered','19')
            assert state()[0] == 'p19'
            document()
            assert state()[2] == declined[2]+3
        else:
            wait('__gp.scene()==="p18"')
            assert state()[2] == declined[2]+1
            shot('18')
            act('use branches',49,133,'You drag a spruce branch','There is no shelter for you here')
        assert not errors and not ev('__told.left')
    try:
        test()
        print(prefix,'passed',flush=True)
    except Exception:
        print(prefix,errors, ev('window.__gp && [__gp.scene(),__gp.msg(),__gp.opts(),__gp.xy()]'))
        shot('failed')
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--page', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    parser.add_argument('--motion', choices=['on','reduced'])
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--visit', choices=['direct','teacher','eat','give'])
    parser.add_argument('--baseline',action='store_true',help='Allow known 1.8.22 overlaps and dismiss the history note outside the answer buttons')
    parser.add_argument('--capture',type=Path,help='On the give route, record 56 at normal and largest type with opposite motion settings')
    parser.add_argument('--largest',action='store_true',help='Scroll to the last words in the direct scene at largest type')
    args = parser.parse_args()
    args.assets = args.assets.resolve()
    args.page = args.page or args.assets / ROOM.strip('/') / 'index.html'
    if args.evidence:
        args.evidence.mkdir(exist_ok=True, parents=True)
    print('Adventure SHA-256', sha256(args.page.read_bytes()).hexdigest(), flush=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                args=['--disable-gpu', '--disable-accelerated-2d-canvas', '--host-resolver-rules=MAP * ~NOTFOUND',
                                      '--disk-cache-size=1', '--media-cache-size=1'])
        for w in [args.width] if args.width else HEIGHT:
            for reduced in [args.motion=='reduced'] if args.motion else [True,False]:
                for route in [args.visit] if args.visit else ['direct','teacher','eat','give']:
                    play(br,args,route,w,reduced)
        br.close()
