"""Offline Chromium regression for the first choice in Kirsty's Adventure.

Run python3 review-tests/kirsty_loch_broom.py. Add --baseline to reproduce the
old touch error against a pre-fix --page. Optional --evidence saves local images.
Use --title-only for the July painting, including its still and fallback (needs Pillow).
Add --before FILE to capture the previous title alongside it.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ROOM = '/milling-table/kirsty-adventure/'
URL = 'https://offline.invalid' + ROOM
OFFERS = {'p2': 'Go and find Seanmhair', 'p3': 'Help Mother', 'p4': 'Walk down'}
ROOMS = {'p2': 'smhouse', 'p3': 'home73', 'p4': 'clachan'}
HEIGHT = {320: 650, 390: 844, 650: 320, 1366: 768}
# Native painting coordinates. Ship, three heads, Mother's hand, Donald's hands.
DETAILS = [(814, 306, 1070, 487), (1170, 137, 1408, 357), (1370, 206, 1623, 453),
           (1017, 475, 1218, 662), (1308, 485, 1435, 619), (1094, 834, 1251, 948)]
SMOKE = (366, 280, 520, 425)
WATER = (565, 490, 1014, 558)
# Observe the same physical gesture across the replacement of a note by a choice.
EVENTS = """window.eventsSeen = [];
for (const kind of ['pointerdown','pointercancel','pointerup','click']) {
 document.addEventListener(kind, e => {
   if (!e.target.closest('#ov, #cv')) return;
   const el = e.target.closest('button') || e.target;
   eventsSeen.push([e.type, e.pointerId, el.dataset.a || el.tagName, e.detail]);
 }, true);
}"""


def check(browser, args, width, reduced=False):
    phone = width < 700
    baseline = args.baseline
    title_only = getattr(args, 'title_only', False)
    prefix = f"{'before' if baseline else 'after'}-{width}"
    if reduced:
        prefix += '-reduced'
    ctx = browser.new_context(
        viewport={'width': width, 'height': HEIGHT[width]},
        is_mobile=phone, has_touch=phone, offline=True, service_workers='block',
        reduced_motion='reduce' if reduced else 'no-preference')
    ctx.set_default_timeout(5500)
    ctx.set_default_navigation_timeout(30000)
    errors = []

    def local(route):
        u = urlsplit(route.request.url)
        path = args.page if u.path == ROOM else args.assets / u.path.lstrip('/')
        asset = u.path == '/audio/bsb-1046.ogg' or (path.suffix in ('.woff2', '.js')
                 and path.resolve().parent in (args.assets / 'audio', args.assets / 'fonts'))
        if (u.netloc != 'offline.invalid' or route.request.method != 'GET'
                or not (u.path == ROOM or asset)):
            errors.append('Unexpected request ' + u.path[:75])
            route.abort()
            return
        route.fulfill(path=path)

    ctx.route('**/*', local)
    page = ctx.new_page()
    page.add_init_script(EVENTS)
    page.on('pageerror', lambda err: errors.append(str(err)[:180]))
    page.on('console', lambda msg: errors.append(msg.text[:180]) if msg.type == 'error' else None)
    evaluate = page.evaluate
    wait = page.wait_for_function

    def shot(name):
        if args.evidence:
            filename = f'before-{width}-title' if name == 'before' else f'{prefix}-{name}'
            page.screenshot(path=args.evidence / f'{filename}.jpg', quality=93 if title_only else 68)

    def activate(selector):
        button = page.locator(selector)
        button.tap() if phone else button.click()

    def dismiss(touch=False):
        # The game ignores input in the first 180 ms of a message.
        wait('!!__gp.msg()')
        page.wait_for_timeout(220)
        if touch:
            activate('#box')
        else:
            page.keyboard.press('Enter')
        page.wait_for_timeout(55)

    def settle():
        for _ in range(6):
            page.wait_for_timeout(50)
            if not evaluate('!!__gp.msg()'):
                break
            dismiss(phone)
        wait('__gp.idle()')

    def enter():
        page.wait_for_timeout(700)
        if baseline and evaluate('__gp.msg()') == 'There’s a quiet pause.':
            print(prefix, 'old delayed reply over the incoming card')
            shot('pause')
            activate('#box')
            page.wait_for_timeout(95)
        if page.locator('#card.show').count():
            activate('#card')
        wait('!!__gp.msg() || __gp.idle()')
        settle()

    def command(words):
        entry = page.locator('#cmdin')
        entry.fill(words)
        entry.press('Enter')
        page.wait_for_timeout(80)

    def check_controls(cover=False, fallback=False):
        if cover:
            if not fallback:
                page.locator('#screen.painted #coverArt').wait_for()
            evaluate('document.fonts.ready')
            assert page.get_by_role('button', name='Make a suggestion').is_visible()
            assert evaluate('''!scrollX && !scrollY && document.documentElement.scrollWidth <= innerWidth
                            && document.documentElement.scrollHeight <= innerHeight'''), prefix
        # Check the actual overlaid buttons, including the Read toggle when available.
        controls = evaluate("""cover => {
          const visible = (cover ? ['sgSuggest','bnew','bcont','bhow','bhub'] : ['sgSuggest','snd','rab'])
            .map(id => document.getElementById(id)).filter(b => !b.hidden);
          return visible.map(b => {
            const {x,y,width:w,height:h} = b.getBoundingClientRect();
            const top = document.elementFromPoint(x+w/2,y+h/2);
            return [b.id,x,y,w,h,!b.disabled && b.contains(top)];
          });
        }""", cover)
        if cover and not fallback:
            art = page.locator('#coverArt')
            assert art.evaluate('c => [c.width,c.height]') == [1625, 968]
            assert art.get_attribute('role') == 'img' and 'Hector' in art.get_attribute('aria-label')
            b = art.bounding_box()
            assert (0 <= b['x'] <= width-b['width'] and 0 <= b['y'] <= HEIGHT[width]-b['height']), b
            assert abs(b['height']-b['width']*968/1625) < 1
            protected = [(b['x']+x*b['width']/1625, b['y']+y*b['height']/968,
                          (r-x)*b['width']/1625, (d-y)*b['height']/968)
                         for x,y,r,d in DETAILS + [SMOKE, WATER]]
        elif cover:
            b = page.locator('#cv').bounding_box()
            # Bounding box of the Hector, from the top of the mast to the hull.
            protected = [(b['x'] + b['width'] * 186/320, b['y'] + b['height'] * 55/190,
                          b['width'] * 54/320, b['height'] * 36/190)]
        else:
            b = page.locator('#box').bounding_box()
            protected = [(b['x'], b['y'], b['width'], b['height'])]
        assert controls and controls[0][0] == 'sgSuggest'
        if cover:
            assert {'bnew', 'bhow', 'bhub'} <= {button[0] for button in controls}
        for label, x, y, w, h, reachable in controls:
            assert reachable and min(w, h) >= 44, (label, controls)
            assert 0 <= x <= width - w and 0 <= y <= page.viewport_size['height'] - h
            for left, top, wide, high in protected:
                assert (x+w <= left or y+h <= top or left+wide <= x or top+high <= y), (
                    label, protected, controls)
            protected.append((x, y, w, h))

    def try_controls():
        before = evaluate('[__gp.msg(),__gp.opts()]')
        activate('#sgSuggest')
        wait('document.querySelector("#sgFeedback").open')
        activate('#sgCancel')
        wait('!document.querySelector("#sgFeedback").open')
        if not evaluate('document.querySelector("#game").classList.contains("cover")'):
            for state in ['true', 'false']:
                activate('#snd')
                assert page.locator('#snd').get_attribute('aria-pressed') == state
        assert evaluate('[__gp.msg(),__gp.opts()]') == before

    def point(verb, x, y):
        activate(f'#bar [data-v="{verb}"]')
        b = page.locator('#cv').bounding_box()
        xx = b['x'] + b['width'] * x / 320
        yy = b['y'] + b['height'] * y / 190
        page.touchscreen.tap(xx, yy) if phone else page.mouse.click(xx, yy)
        page.wait_for_timeout(100)

    def offer(dest):
        options = evaluate('__gp.opts()')
        assert len(options) == 2 and options[0].startswith(OFFERS[dest]), (dest, options)
        assert options[1] == 'Not yet' and evaluate('__gp.scene()') == 'p1'

    def decline(expect_pause=False):
        activate('#box [data-a=o1]')
        page.wait_for_timeout(170)
        assert evaluate('__gp.msg()') == ('There’s a quiet pause.' if expect_pause else None)
        settle()

    def hillside(moving):
        # The backing pixels change with the room. Clicks stay in the 320 × 190 grid.
        assert page.locator('#cv').evaluate('c => [c.width,c.height]') == [1628, 966]
        counts = evaluate("""async moving => {
          const c=document.querySelector('#cv'), g=c.getContext('2d');
          const read=()=>new Uint32Array(g.getImageData(0,0,c.width,c.height).data.buffer);
          const a=read();
          await new Promise(resolve=>setTimeout(resolve,700));
          const b=read();
          if(!moving)return [a.every((pixel,i)=>pixel===b[i])];
          // Two roofs, open water, reflection, solid hull and creel.
          return [[26,65,62,91],[232,72,261,99],[82,86,172,101],[179,94,209,105],
                  [190,83,227,91],[158,126,180,141]].map(([x,y,r,d])=>{
            let n=0;
            for(let j=Math.ceil(y*c.height/190);j<d*c.height/190;j++)
              for(let i=Math.ceil(x*c.width/320);i<r*c.width/320;i++)
                if(a[j*c.width+i]!==b[j*c.width+i])n++;
            return n;
          });
        }""", moving)
        if moving:
            assert min(counts[:4]) > 50 and counts[4:] == [0, 0], counts
        else:
            assert counts == [True], 'Motion off changed the hillside'

    def walk():
        # Walk away even with reduced motion. The character must leave the original spot.
        for key,goal in [('ArrowLeft','<96'),('ArrowRight','>=119')]:
            page.keyboard.down(key)
            try:
                wait('__gp.hero().x'+goal)
            finally:
                page.keyboard.up(key)
            assert evaluate('__gp.xy().slice(1)') == [166, 'lochside']
            if key == 'ArrowLeft':
                assert evaluate('__gp.hero().dir') == 'left'
                shot('walk')

    def hover_labels():
        # A tall label must fit the canvas and the visible portion of a short screen.
        failures = evaluate("""() => {
          const cv=document.querySelector('#cv'), r=cv.getBoundingClientRect();
          const label=document.querySelector('#sceneLabel');
          return [[39,108],[176,126],[196,137],[211,79],[276,87],[279,119]].filter(([x,y])=>{
            cv.dispatchEvent(new PointerEvent('pointermove',{pointerType:'mouse',
              clientX:r.left+x*r.width/320,clientY:r.top+y*r.height/190}));
            const b=label.getBoundingClientRect();
            const clear=b.bottom<=r.top+51*r.height/190 ||
              (r.top<4 && (b.right<=r.left+179*r.width/320 || b.left>=r.left+244*r.width/320));
            return !(b.width>0 && b.left>=Math.max(0,r.left) && b.right<=Math.min(innerWidth,r.right)
              && b.top>=Math.max(4,r.top) && b.bottom<=Math.min(innerHeight,r.top+.5*r.height) && clear);
          });
        }""")
        assert not failures, (prefix, 'Label overlaps or leaves the visible picture', failures)

    def scrolled_labels():
        activate('#bar [data-v=walk]')
        evaluate('window.scrollTo(0,document.body.scrollHeight); document.body.scrollTop=document.body.scrollHeight')
        wait('document.querySelector("#cv").getBoundingClientRect().top < -40')
        page.wait_for_timeout(120)
        hover_labels()
        r = page.locator('#cv').bounding_box()
        for contact, x, y, name in [(page.mouse.move, 211, 79, 'the Hector'),
                                    (page.touchscreen.tap, 176, 126, 'the peats')]:
            contact(r['x']+r['width']*x/320, r['y']+r['height']*y/190)
            label = page.locator('#sceneLabel')
            assert label.text_content() == name and label.is_visible()
            b = label.bounding_box()
            assert b['y'] >= 4 and b['y']+b['height'] <= r['y']+.5*r['height'], b
        shot('scrolled-label')
        evaluate('window.scrollTo(0,0); document.body.scrollTop=0')
        wait('document.querySelector("#sceneLabel").hidden')

    def start():
        page.goto(URL, wait_until='load')
        wait('!!window.__gp')
        evaluate('document.fonts.ready')
        assert 'PROTOTYPE' in page.locator('#title').inner_text()
        if not baseline:
            check_controls(cover=True)
            try_controls()
        shot('title')
        activate('#bnew')
        enter()
        assert evaluate('[__gp.scene(),__gp.room()]') == ['p1', 'lochside']
        assert evaluate('__gp.motion()') == (not reduced)
        # Dismissing the introduction must leave the initial Walk action selected.
        if not baseline:
            assert evaluate('__gp.S().verb') == 'walk'
        shot('opening')
        if not baseline:
            hillside(not reduced)
            walk()
            hover_labels()

    def sightline():
        if baseline or width not in (390, 1366):
            return
        # The hull ends at y=93. All four faces, including Donald's, are above y=156.
        view = page.locator('#cv').bounding_box()
        box = page.locator('#box').bounding_box()
        assert box and box['y'] >= view['y']+156*view['height']/190, (prefix, view, box)
        assert box['y']+box['height'] <= HEIGHT[width], (prefix, box)

    def play():
        point('look', 211, 79)
        sightline()
        settle()
        point('talk', 150, 140)
        sightline()
        settle()
        assert evaluate('__aud.step().look') == 'smhouse'
        activate('#hintb')
        settle()
        activate('#hintb')
        hint = evaluate('__gp.msg()')
        assert hint == 'Look at Seanmhair’s house, up the hill.'
        settle()
        command(hint)
        if baseline:
            assert evaluate('__aud.step().look') == 'smhouse'
            settle()
            point('look', 39, 108)
        assert evaluate('__gp.msg()').startswith('Your seanmhair')
        settle()
        assert evaluate('__gp.S().score') == 4

    def hold_through_offer(key, dest):
        # The browser can activate Enter on repeat and Space on keyup.
        page.keyboard.down(key)
        try:
            page.wait_for_timeout(390)
            offer(dest)
            assert evaluate('document.activeElement.dataset.a') == 'o0'
            for _ in range(3):
                page.keyboard.down(key)
                page.wait_for_timeout(40)
        finally:
            page.keyboard.up(key)
        page.wait_for_timeout(100)
        offer(dest)
        print(prefix, 'held', key, 'left', dest, 'offer open')

    def notes(with_touch):
        point('use', 279, 119)
        assert evaluate('__gp.msg()').startswith('The Hector sailed')
        dismiss(with_touch)
        assert evaluate('__gp.msg()').startswith('Why did they go?')
        if not baseline:
            check_controls()
            # Leave keyboard focus in place for the desktop held-key check.
            if phone:
                try_controls()
        shot('last-note')
        evaluate('eventsSeen.length=0')
        if not phone and not baseline:
            page.wait_for_timeout(220)
            hold_through_offer('Space' if reduced else 'Enter', 'p4')
        else:
            dismiss(with_touch)
        page.wait_for_timeout(130)
        events = evaluate('eventsSeen')
        print(prefix, 'last note', events, evaluate('__gp.scene()'))
        if baseline and with_touch:
            assert evaluate('__gp.scene()') == 'p4'
            assert events[0][0] == 'pointerdown' and events[0][2] != 'o0'
            assert events[-1][:3] == ['click', events[0][1], 'o0']
            shot('unexpected-exit')
            return
        offer('p4')
        shot('choice')
        decline()

    def switch(on):
        command('motion on' if on else 'motion off')
        settle()
        t = evaluate('__gp.amb()')
        page.wait_for_timeout(160)
        assert evaluate('__gp.motion()') == on
        assert (evaluate('__gp.amb()') > t) == on
        if not baseline:
            hillside(on)

    def menu(action):
        activate('#bar [data-v=menu]')
        activate(f'#box [data-a={action}]')
        settle()

    def painting(moving, name):
        from io import BytesIO
        from PIL import Image, ImageChops

        check_controls(cover=True)
        assert evaluate('__gp.motion()') == moving
        # Compare what the student sees, including the phone's downsampling.
        b = page.locator('#coverArt').bounding_box()

        def frame():
            return Image.open(BytesIO(page.screenshot())).convert('RGB')

        first = frame()
        page.wait_for_timeout(760)
        delta = ImageChops.difference(first, frame())
        shot(name)
        counts = []
        for x,y,r,d in [SMOKE, WATER]:
            box = (int(b['x']+b['width']*x/1625)-1, int(b['y']+b['height']*y/968)-1,
                   int(b['x']+b['width']*r/1625)+2, int(b['y']+b['height']*d/968)+2)
            counts.append(sum(delta.crop(box).convert('L').histogram()[8:]))
            if moving:
                delta.paste(0, box)
        print(prefix, name, 'visible smoke and water pixels', counts)
        assert not delta.getbbox(), delta.getbbox()
        assert min(counts) >= 10 if moving else not any(counts)
        if width == 390 and name == 'title':
            # Sample the full native canvas through the eight-second loop, including the join.
            change = evaluate("""async boxes => {
              const ctx = document.querySelector('#coverArt').getContext('2d');
              const pixels = () => new Uint32Array(ctx.getImageData(0,0,1625,968).data.buffer);
              const base = pixels(), start = __gp.amb(), wall = performance.now();
              do {
                await new Promise(done => setTimeout(done, 150));
                const now = pixels();
                for(let i=0;i<now.length;i++) if (now[i]!==base[i]) {
                  const x=i%1625, y=Math.floor(i/1625);
                  if(!boxes.some(([l,t,r,b])=>l<=x && x<r && t<=y && y<b)) return [x,y];
                }
                if (performance.now()-wall>20000) return 'animation stalled';
              } while (boxes.length ? __gp.amb()-start < 8.2 : performance.now()-wall < 900);
              return null;
            }""", [SMOKE,WATER] if moving else [])
            assert change is None, change

    def titles():
        if args.before and not reduced:
            page.route(URL, lambda route: route.fulfill(path=args.before), times=1)
            page.goto(URL)
            evaluate('document.fonts.ready')
            shot('before')
        page.goto(URL)
        assert not page.locator('#bcont').is_visible()
        assert 'PROTOTYPE' in page.locator('#title').inner_text()
        painting(not reduced, 'title')
        try_controls()
        activate('#bhow')
        activate('#box [data-a=ok]')
        check_controls(cover=True)
        if reduced:
            return
        # Use the actual switch and autosave. Check both directions after a reload.
        activate('#bnew')
        enter()
        if width == 650:
            scrolled_labels()
        for state in ['off', 'on']:
            assert evaluate('[__gp.scene(),__gp.room()]') == ['p1', 'lochside']
            activate('#bar [data-v=menu]')
            activate('#box [data-a=motion]')
            assert page.locator('#box [data-a=motion]').inner_text() == 'Motion: '+state
            activate('#box [data-a=close]')
            page.reload()
            assert page.locator('#bcont').is_visible()
            painting(state == 'on', 'saved-'+state)
            activate('#bcont')
            settle()
            wait('document.querySelector("#cv").width === 1628')
            assert evaluate('__gp.scene()') == 'p1' and page.locator('#cv').is_visible()
            assert evaluate('__gp.motion()') == (state == 'on')
            hover_labels()

        # Fail all embedded WebPs. Both the title and the playable room must fall back.
        page.add_init_script("""const source = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype,'src');
          Object.defineProperty(HTMLImageElement.prototype,'src',{...source,set(url){
            if (url.startsWith('data:image/webp;')){
              this.addEventListener('error',()=>window.decodeFailed=true);
              url='data:image/webp;base64,AA==';
            }
            source.set.call(this,url);
          }});""")
        page.reload()
        wait('window.decodeFailed')
        assert page.locator('#cv').is_visible() and not page.locator('#coverArt').is_visible()
        check_controls(cover=True, fallback=True)
        assert page.locator('#cv').evaluate("""c => {
          const pixels = c.getContext('2d').getImageData(0,0,c.width,c.height);
          return new Set(new Uint32Array(pixels.data.buffer)).size > 50;
        }""")
        still = page.screenshot()
        page.wait_for_timeout(820)
        assert still == page.screenshot(), 'The fallback room moved'
        shot('fallback')
        activate('#bcont')
        settle()
        assert evaluate('__gp.room()') == 'lochside'
        page.locator('#cv').wait_for()
        assert page.locator('#cv').evaluate('c => [c.width,c.height]') == [320, 190]

    try:
        if title_only:
            titles()
            return
        start()
        if reduced:
            t = evaluate('__gp.amb()')
            page.wait_for_timeout(180)
            assert evaluate('__gp.amb()') == t
        play()
        if not baseline and not phone:
            try_controls()
        if not baseline and not reduced:
            # Check both the label selected at contact and the actual reply.
            for x, y, name, reply in [
                    (211, 79, 'the Hector', 'The Hector'),
                    (105, 94, 'Loch Broom', 'Loch Broom.'),
                    (84, 60, 'the hills', 'The hills around Loch Broom.'),
                    (39, 108, 'Seanmhair’s house', 'Blackhouse'),
                    (276, 87, 'the church at Clachan', 'down on the shore'),
                    (146, 140, 'Father', 'Father.'),
                    (164, 130, 'the peats', 'Peat fire'),
                    (176, 126, 'the peats', 'Peat fire'),
                    (185, 127, 'the peats', 'Peat fire'),
                    (199, 126, 'Mother', 'Mother says'),
                    (176, 157, 'Donald', 'Your little brother'),
                    (250, 127, 'your house', 'Blackhouse'),
                    (255, 137, 'the path down to the shore', 'The path down')]:
                point('look', x, y)
                assert page.locator('#sceneLabel').text_content() == name, (x, y, name)
                assert reply in page.locator('#box').inner_text(), (x, y, reply)
                settle()
            for x, y, line in [(176, 157, 'dragons'), (146, 140, 'looks down at the ship')]:
                point('talk', x, y)
                assert line in evaluate('__gp.msg()')
                sightline()
                settle()
        # In the baseline the last note sits over the first choice at phone size.
        reproduce = baseline and width == 390 and not reduced
        notes(phone and not baseline or reproduce)
        if reproduce:
            start()
            play()
            notes(False)
        if not baseline:
            point('use', 250, 127)
            offer('p3')
            shot('doorway')
            decline()
        if reduced or width == 320:
            print(prefix, 'opening and deliberate decision checked')
            return

        for phrase in ["Seanmhair’s house", "Seanmhair's house", "Grandmother’s house",
                       "Grandmother's house", "grandmother house", "your own house", "home"]:
            command('USE ' + phrase)
            wrong = baseline and ('’' in phrase or "'" in phrase)
            offer('p3' if wrong or phrase in ('your own house', 'home') else 'p2')
            decline()

        if not baseline:
            for phrase, dest in [('house up the hill', 'p2'), ('up the hill', 'p2'),
                                 ('down', 'p4'), ('the hills', None)]:
                if dest:
                    command('USE ' + phrase)
                    offer(dest)
                    decline()
                else:
                    command('Look at ' + phrase)
                    assert evaluate('__gp.msg()') == 'The hills around Loch Broom.'
                    settle()

        if baseline:
            command('Talk to Mother')
        else:
            point('talk', 196, 137)
        offer('p3')
        shot('mother')
        decline(expect_pause=baseline)

        if not phone and not baseline:
            page.locator('#cmdin').fill('Talk to Mother')
            hold_through_offer('Enter', 'p3')
            shot('held-talk')
            page.keyboard.press('Tab')
            assert evaluate('document.activeElement.dataset.a') == 'o1'
            page.keyboard.press('Enter')
            wait('__gp.idle()')
            assert evaluate('__gp.scene()') == 'p1'

        if phone and not baseline:
            # Interrupt the press that opens Mother's offer. A fresh input must work.
            activate('#bar [data-v=talk]')
            b = page.locator('#cv').bounding_box()
            cdp = ctx.new_cdp_session(page)
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{
                'x': b['x'] + b['width'] * 196/320, 'y': b['y'] + b['height'] * 137/190}]})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchCancel', 'touchPoints': []})
            cdp.detach()
            wait('!!__gp.dlg()')
            offer('p3')
            assert evaluate('eventsSeen.some(e=>e[0]==="pointercancel")')
            decline()

        menu('save')
        for index, (verb, x, y, dest) in enumerate([
                ('use', 39, 108, 'p2'), ('use', 237, 116, 'p3'), ('talk', 196, 137, 'p3'),
                ('use', 277, 86, 'p4'), ('use', 279, 119, 'p4')]):
            if index:
                menu('restore')
                assert evaluate('[__gp.scene(),__gp.S().score,__gp.S().notes.length]') == ['p1', 4, 2]
            if index in (1, 3):
                switch(index == 3)
                shot('motion-on' if index == 3 else 'motion-off')
            if baseline and verb == 'talk':
                command('Talk to Mother')
            else:
                point(verb, x, y)
            if baseline and phone and evaluate('__gp.scene()') == dest:
                # Some original p1 picture taps also activate the new first answer.
                events = evaluate('eventsSeen.slice(-3)')
                print(prefix, 'old automatic acceptance', dest, events)
                assert events[0][0] == 'pointerdown' and events[0][2] == 'CANVAS'
                assert events[-1][:3] == ['click', events[0][1], 'o0']
            else:
                offer(dest)
                button = page.locator('#box [data-a=o0]')
                if index == 3:
                    # A zero-detail activation has no preceding pointer contact.
                    button.evaluate('(b)=>b.click()')
                elif index == 4 and not phone:
                    button.press('Enter')
                else:
                    activate('#box [data-a=o0]')
            wait('__gp.scene()!=="p1"')
            enter()
            seen = evaluate('[__gp.scene(),__gp.room()]')
            assert seen == [dest, ROOMS[dest]], seen
            if not baseline:
                if dest == 'p2':
                    # The arrival now has its own painted backdrop and actors.
                    wait('document.querySelector("#cv").width === 1629')
                expected = [1629, 965] if dest == 'p2' else [320, 190]
                assert page.locator('#cv').evaluate('c => [c.width,c.height]') == expected
            shot(f'{index}-{dest}')
            print(prefix, verb, x, y, *seen)
        page.reload(wait_until='load')
        if not baseline:
            check_controls(cover=True)
        activate('#bcont')
        settle()
        assert evaluate('[__gp.scene(),__gp.room()]') == ['p4', 'clachan']
        print(prefix, 'Continue checked')
    finally:
        ctx.close()
        assert not errors, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path, default=ROOT / ROOM.strip('/') / 'index.html')
    parser.add_argument('--assets', type=Path, default=ROOT)
    parser.add_argument('--baseline', action='store_true')
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--width', type=int, choices=list(HEIGHT))
    parser.add_argument('--title-only', action='store_true')
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    if not args.title_only and (args.width == 650 or args.before):
        parser.error('Use --title-only with --width 650 or --before')
    if args.title_only and args.baseline:
        parser.error('Use --before instead of --baseline for title comparisons')
    args.assets = args.assets.resolve()
    if args.evidence:
        args.evidence.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(args.page.read_bytes()).hexdigest()
    print('Adventure SHA-256', digest)
    with sync_playwright() as pw:
        for width in ([args.width] if args.width else HEIGHT if args.title_only else [390, 1366]):
            browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                         args=['--disable-dev-shm-usage',
                                               '--host-resolver-rules=MAP * ~NOTFOUND'])
            try:
                check(browser, args, width)
                if args.title_only or width != 320:
                    check(browser, args, width, reduced=True)
            finally:
                browser.close()
    assert digest == hashlib.sha256(args.page.read_bytes()).hexdigest(), 'Adventure changed during test'


if __name__ == '__main__':
    main()
