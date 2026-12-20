"""Open each quest passage directly, then complete tasks using the student controls."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
from threading import Thread
from playwright.sync_api import sync_playwright
from walk_routes import QUESTS_PER_GAME, TOTAL_QUESTS

ROOT = Path(__file__).resolve().parents[1]
CLASSIC = {'pubnicoYard', 'fishingWalk704'}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(p, passage, task, touch, pictures):
    name, first, last = task
    yard = name == 'pubnicoYard'
    classic = name in CLASSIC
    hall = name == 'fishingWalk704'
    leave = '.fq-return' if classic else '.pq-body > .secondary'
    other = 3 - first - last
    locate = p.locator

    def hit(target):
        item = locate(target) if isinstance(target, str) else target
        if touch:
            item.tap()
        else:
            item.press('Enter')

    def visit(i):
        if touch and classic:
            hit('.fq-explore-menu')
            hit(locate('.pq-targets button').nth(i))
        elif touch:
            hit(locate('.pq-beacon').nth(i))
        else:
            locate('.pq-stage').press(str(i+1))
        if hall:
            p.wait_for_function("""i=>{
              const el=document.querySelector('.fq-heading:not(.fq-task-hint)');
              return el.offsetWidth && (el.textContent.includes(storyActivity(String(current)).clues[i][0])
                || document.querySelector('.fq-finish').offsetWidth);
            }""", arg=i)
            return
        p.wait_for_function("""i=>{
          const el=document.querySelector('.pq-detail');
          return el.offsetWidth && el.textContent.startsWith(storyActivity(String(current)).clues[i][0]);
        }""", arg=i)

    p.evaluate('id=>go(id,false)', passage)
    before = p.evaluate('()=>JSON.stringify([current,trail])')
    hit('.pq-launch')
    if hall and locate('.hall-history[open]').count():
        hit('.hall-continue')
    if locate('.dory-walk').count():
        hit('.dory-walk')
    locate('.pq-stage.pq-roaming').wait_for()
    assert locate('.pq-beacon:visible').count() == (0 if classic else 3)
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    if pictures:
        p.screenshot(path=pictures/f'{name}-{"phone" if touch else "keys"}.png')
    if touch:
        hit('.fq-hint')
    else:
        locate('.pq-stage').press('h')
    if hall:
        assert locate('.fq-goal .fq-task-hint').is_visible()
        assert not locate('.fq-line').is_visible()
        hit('.fq-verb-walk')
        assert locate('.fq-line').is_visible()
    else:
        assert locate('.fq-advice p').inner_text().strip()
        hit('.fq-dismiss')
    if classic:
        hit('.fq-settings')
    if touch:
        hit('.fq-left')
    else:
        locate('.pq-stage').press('q')
    hit('.fq-follow')
    assert locate('.fq-follow').get_attribute('aria-pressed') == 'true'
    hit('.fq-follow')
    if classic:
        assert not locate('.fq-pins').count()
        hit('.fq-settings')
    else:
        hit('.fq-pins')
        assert not locate('.pq-beacon:visible').count()
        hit('.fq-pins')
    if hall:
        hit('.fq-verb-look')
        visit(first)
        assert locate('.fq-progress').text_content() == '0/3'
        hit('.fq-verb-use')
        assert locate('.fq-progress').text_content() == '0/3'
        picture = locate('.pq-world')
        if touch:
            picture.tap()
            assert not locate('.fq-pointer').is_visible()
        else:
            pointer = locate('.fq-pointer')
            for x in (90, 260):
                picture.hover(position={'x': x, 'y': 130})
                assert pointer.is_visible()
                assert pointer.get_attribute('src') == locate('.fq-verb-use img').get_attribute('src')
                assert abs(pointer.bounding_box()['x'] + 6 * 36 / 32 - picture.bounding_box()['x'] - x) < 2
            assert locate('.fq-progress').text_content() == '0/3'
            locate('.pq-stage').press('Enter')
        assert locate('.fq-progress').text_content() == '1/3'
        assert 'last coins' in locate('.fq-line').inner_text()
        assert not locate('.fq-item').count()
        hit('.fq-widen')
        visit(other)
        assert locate('.fq-progress').text_content() == '2/3'
        hit('.fq-widen')
        visit(last)
    else:
        visit(first)
        hit('.fq-zoom')
        assert not locate('.pq-beacon:visible').count()
        hit('.fq-zoom')
        hit('.fq-act')
        assert locate('.fq-response').is_visible()
        if yard:
            hit('.fq-watch')
        hit('.fq-item')
        visit(other)
        assert not locate('.fq-item').is_disabled()
        assert locate('.fq-item-message').is_visible()
        hit('.fq-act')
        if yard:
            hit('.fq-watch')
        visit(last)
    if hall:
        assert not locate('.fq-item').count()
    else:
        assert locate('.fq-item').is_disabled()
    assert locate('.fq-finish').is_visible()
    if classic:
        assert not locate('.fq-book, .fq-journal').count()
        assert locate('.fq-progress').text_content() == '3/3'
    else:
        if touch:
            hit('.fq-book')
        else:
            locate('.pq-stage').press('b')
        assert locate('.fq-journal[open] .fq-entry').count() == 3
        assert locate('.fq-journal .fq-tool-name').count() == 2
        hit('.fq-close')
    hit(leave)
    assert before == p.evaluate('()=>JSON.stringify([current,trail])')
    assert p.evaluate("document.activeElement.matches('.pq-launch')")
    hit('.pq-launch')
    assert locate('.fq-finish').is_visible()
    if hall:
        assert not locate('.pq-note:visible').count()
    else:
        assert locate('.pq-note:visible').count() == 3
    if classic:
        hit('.fq-settings')
    hit('.pq-modes button:last-child')
    assert not locate('.pq-stage').is_visible()
    assert locate('.pq-note:visible').count() == 3
    hit('.pq-clues button:first-child')
    assert locate('.fq-response').is_visible()
    hit(leave)
    assert before == p.evaluate('()=>JSON.stringify([current,trail])')

    hit('#myJourney')
    hit('.jr-menu button:has-text("Field book")')
    assert locate('.jr-note').count() == 3
    assert locate('.jr-record').count() == 3
    hit('.jr-close')
    assert before == p.evaluate('()=>JSON.stringify([current,trail])')


def text_tasks(browser, origin, books):
    """Open the other stop first, use the item last and simulate blocked storage."""
    page = browser.new_page(reduced_motion='reduce',viewport={'width': 320,'height': 640},
                            has_touch=True,is_mobile=True)
    problems = []
    page.on('pageerror',lambda e: problems.append(str(e)))
    page.route('**/*',lambda r: r.continue_() if r.request.method=='GET' and r.request.url.startswith(origin) else r.abort())
    page.add_init_script("""{
      Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Disabled','SecurityError')}});
      const get=HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext=function(type,...args){
        return type.startsWith('webgl')?null:get.call(this,type,...args);
      };
    }""")
    for book in books:
        page.goto(origin+book['slug']+'/')
        count = page.evaluate("""()=>{
          const all={...PERSPECTIVE_QUESTS,...STORY_WALKS};
          for(const [id,q] of Object.entries(all)){
            go(id,false);
            const task=FIELD_TASKS[q.setting], [a,b]=task.pair;
            const get=s=>document.querySelector('.pq-card '+s);
            const hit=s=>get(s).click();
            hit('.pq-launch');
            get('.hall-history[open] .hall-continue')?.click();
            if(get('.pq-stage').offsetWidth)throw Error(id+' expected text view');
            for(const i of [b,3-a-b,a]){
              hit('.pq-clues button:nth-child('+(i+1)+')');
              hit('.fq-act');
              if(get('.fq-response').textContent!==task.targets[i].result)throw Error(id+' task feedback');
            }
            if(q.setting==='fishingWalk704'){
              if(get('.fq-item')||!get('.fq-finish').offsetWidth)throw Error(id+' automatic comparison');
              hit('.fq-return');
              hit('.pq-launch');
              if(!get('.fq-finish').offsetWidth)throw Error(id+' in-memory record');
              hit('.fq-return');
              continue;
            }
            if(get('.fq-finish').offsetWidth)throw Error(id+' early finish');
            hit('.fq-hint');
            hit('.fq-hint');
            hit('.fq-hint');
            const hint=get('.fq-advice p');
            if(!hint.offsetWidth||!hint.textContent.includes(task.use))throw Error(id+' hint');
            hit('.fq-dismiss');
            const classic=!!document.querySelector('.pq-card.fq-classic');
            const leave=classic?'.fq-return':'.pq-body > .secondary';
            if(classic){
              if(get('.fq-book'))throw Error(id+' unexpected field book');
              hit('.pq-clues button:nth-child('+(b+1)+')');
            }else{
              hit('.fq-book');
              const band=get('.fq-journal .fq-tool-name');
              const light=rgb=>rgb.match(/\\d+/g).slice(0,3).reduce((sum,channel,index)=>{
                const c=Number(channel)/255;
                return sum+[.2126,.7152,.0722][index]*(c<=.04045?c/12.92:((c+.055)/1.055)**2.4);
              },0);
              const style=getComputedStyle(band);
              const fg=light(style.color),bg=light(style.backgroundColor);
              if((Math.max(fg,bg)+.05)/(Math.min(fg,bg)+.05)<4.5)throw Error(id+' field book contrast');
              document.querySelectorAll('.fq-revisit')[b].click();
            }
            if(!get('.fq-act').offsetWidth || get('.fq-act').textContent!==task.use)throw Error(id+' revisit');
            hit('.fq-act');
            if(!get('.fq-finish').offsetWidth)throw Error(id+' item application');
            if(document.documentElement.scrollWidth>innerWidth+1)throw Error(id+' horizontal overflow');
            hit(leave);
            hit('.pq-launch');
            if(!get('.fq-finish').offsetWidth)throw Error(id+' in-memory record');
            hit(leave);
            if(String(current)!==id)throw Error(id+' return');
          }
          return Object.keys(all).length;
        }""")
        assert not problems,problems
        print('Text, reverse order and blocked storage',book['slug'],count,flush=True)
    page.close()


def detail_views(browser, origin, books):
    """Check the close-up cameras on the actual quest pages at a narrow width."""
    page = browser.new_page(viewport={'width':360,'height':760},reduced_motion='reduce',
                            has_touch=True,is_mobile=True)
    problems = []
    page.on('pageerror',lambda e: problems.append(str(e)))
    page.route('**/*',lambda r: r.continue_() if r.request.method=='GET' and r.request.url.startswith(origin) else r.abort())
    for book in books:
        page.goto(origin+book['slug']+'/')
        total = page.evaluate("""async()=>{
          const frames=()=>new Promise(requestAnimationFrame);
          const all={...PERSPECTIVE_QUESTS,...STORY_WALKS};
          let subjects=0,framed=0;
          for(const [id,q] of Object.entries(all)){
            go(id,false);
            const root=document.querySelector('.pq-card');
            const get=s=>root.querySelector(s);
            get('.pq-launch').click();
            get('.hall-history[open] .hall-continue')?.click();
            get('.dory-walk')?.click();
            const classic=!!document.querySelector('.pq-card.fq-classic');
            const hall=q.setting==='fishingWalk704';
            if(hall)get('.fq-verb-look').click();
            const gl=get('.pq-world').getContext('webgl');
            for(const [i,t] of FIELD_TASKS[q.setting].targets.entries()){
              const tag=q.setting+' '+t.name;
              const pin=root.querySelectorAll('.pq-beacon')[i];
              if(classic){
                if(pin?.offsetWidth)throw Error('Unexpected marker '+tag);
                get('.fq-explore-menu').click();
                get('.pq-targets button[data-stop="'+i+'"]').click();
              }else{
                if(!pin.offsetWidth)throw Error('Missing marker '+tag);
                pin.click();
              }
              await frames();
              if(hall ? get('.fq-handle')?.offsetWidth || !get('.fq-heading:not(.fq-task-hint)').textContent.includes(t.name)
                      : !get('.fq-zoom').offsetWidth || !get('.pq-detail').textContent.startsWith(q.clues[i][0]))
                throw Error('Arrival '+tag);
              if(t.view){
                if(t.view.length!==7 || !t.view.every(Number.isFinite))throw Error('Camera '+tag);
                framed++;
              }
              const back=hall?'.fq-widen':'.fq-watch';
              if(!hall)get('.fq-zoom').click();
              if((classic?!get(back).offsetWidth:pin.offsetWidth) || !get('.pq-world').offsetWidth || gl.isContextLost() || gl.getError())
                throw Error('Inspect '+tag);
              get(hall?back:'.fq-zoom').click();
              if(classic?get(back).offsetWidth:!pin.offsetWidth)throw Error('Return '+tag);
              subjects++;
            }
            get(classic?'.fq-return':'.pq-body > .secondary').click();
            if(String(current)!==id)throw Error('Passage '+id);
          }
          return [subjects,framed];
        }""")
        assert not problems,problems
        print('Detail views and custom angles',book['slug'],total,flush=True)
    page.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--pictures', type=Path)
    parser.add_argument('--game', action='append', choices=QUESTS_PER_GAME)
    parser.add_argument('--input', choices=['keys','touch','text','zoom','all'], default='all')
    args = parser.parse_args()
    if args.pictures:
        args.pictures.mkdir(exist_ok=True,parents=True)
    books = json.JSONDecoder().raw_decode((ROOT/'teachers/index.html').read_text().split('const books=')[1])[0]
    with ThreadingHTTPServer(('127.0.0.1',0), partial(Quiet, directory=ROOT)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        origin = f'http://127.0.0.1:{server.server_port}/'
        br = pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or shutil.which('chromium'),
                                args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        problems = []
        if args.input in ('text','all'):
            text_tasks(br,origin,[b for b in books if not args.game or b['slug'] in args.game])
        if args.input in ('zoom','all'):
            detail_views(br,origin,[b for b in books if not args.game or b['slug'] in args.game])
        for touch in (False,True) if args.input not in ('text','zoom') else ():
            if args.input == ('keys' if touch else 'touch'):
                continue
            count = 0
            for book in books:
                slug = book['slug']
                if args.game and slug not in args.game:
                    continue
                p = br.new_page(has_touch=touch,is_mobile=touch,reduced_motion='reduce',
                                viewport=dict(width=390,height=844) if touch else dict(width=1366,height=768))
                p.set_default_timeout(18000)
                p.route('**/*', lambda r: r.continue_() if r.request.method=='GET' and r.request.url.startswith(origin) else r.abort())
                p.on('pageerror',lambda e: problems.append(str(e)))
                p.on('response',lambda r: problems.append(str(r.status)) if r.status >= 400 else None)
                p.on('console',lambda m: problems.append(m.text) if m.type=='error' else None)
                p.goto(origin+slug+'/')
                tasks = p.evaluate("""()=>Object.fromEntries(Object.entries({...PERSPECTIVE_QUESTS,...STORY_WALKS})
                    .map(([id,q])=>[id,[q.setting,...FIELD_TASKS[q.setting].pair]]))""")
                assert len(tasks) == QUESTS_PER_GAME[slug], (slug, len(tasks))
                for passage, task in tasks.items():
                    print('Starting',slug,passage,task[0],flush=True)
                    exercise(p,passage,task,touch,args.pictures)
                    assert not problems,problems
                    count += 1
                    print('OK',count,task[0],'touch' if touch else 'keys',flush=True)
                p.close()
            if not args.game:
                assert count == TOTAL_QUESTS, count
        br.close()
        server.shutdown()


if __name__ == '__main__':
    main()
