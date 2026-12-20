"""Check every character's walks in Chromium, offline.

Run with no arguments for the full desktop set, or try
python3 review-tests/five_walks.py --game milling-table --phone
Phone mode checks the mobile layout with DOM clicks. Use --full-size for the
original supersampled WebGL buffer instead of the faster 160 × 90 render.
For a quicker pass, --since cbec9e4 checks every text fallback and runs the
3D checks on just the newly added walks, plus a held-key crossing.
"""
from argparse import ArgumentParser
import os
from pathlib import Path
import shutil
import subprocess
from time import monotonic
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright
from walk_routes import QUESTS_PER_CHARACTER, QUESTS_PER_GAME, table


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GAMES = tuple(QUESTS_PER_GAME)
ORIGIN = 'https://walks.test/'


def offline_page(browser, game, phone, errors, text, full_size):
    """Serve local game assets, without a web server."""
    page = browser.new_page(reduced_motion='reduce', service_workers='block',
                            viewport=dict(width=390, height=844) if phone else dict(width=1366, height=768),
                            is_mobile=phone, has_touch=phone)
    page.set_default_timeout(18000)
    url = ORIGIN + game + '/'
    def handle(route):
        target = route.request.url
        path = (ROOT / unquote(urlsplit(target).path.lstrip('/'))).resolve()
        if path.is_dir():
            path = path / 'index.html'
        if target.startswith(ORIGIN) and route.request.method == 'GET' and path.is_relative_to(ROOT) and path.is_file():
            route.fulfill(path=path)
        else:
            route.abort()

    page.route('**/*', handle)
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    page.on('crash', lambda _: errors.append('Renderer crashed'))
    if text:
        page.add_init_script("""{
          const get=HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext=function(kind,...args) {
            return /webgl/i.test(kind) ? null : get.call(this,kind,...args);
          };
        }""")
    elif not full_size:
        # This is a control/route test. Only limit the backing buffer for the
        # walking canvas. Keep the real WebGL shaders, geometry, CSS layout,
        # texture canvases and projected pin coordinates.
        page.add_init_script("""{
          const canvas=HTMLCanvasElement.prototype;
          for(const [key,limit] of [['width',160],['height',90]]){
            const d=Object.getOwnPropertyDescriptor(canvas,key);
            Object.defineProperty(canvas,key,{...d,set(value){
              if(this.classList.contains('pq-world')){
                if(d.get.call(this)===limit)return;
                value=limit;
              }
              d.set.call(this,value);
            }});
          }
        }""")
    page.goto(url, timeout=40000)
    page.evaluate('document.fonts.ready')
    return page


INVENTORY = """expected=>{
  const all={...PERSPECTIVE_QUESTS,...STORY_WALKS}, ids=Object.keys(all);
  if(ids.length!==Object.keys(PERSPECTIVE_QUESTS).length+Object.keys(STORY_WALKS).length)
    throw Error('Two walks share a passage');
  for(const [key,hero] of Object.entries(HEROES)) {
    const pages=ids.filter(id=>heroOf(id)===hero);
    if(pages.length!==expected)throw Error(key+' expected '+expected+' walks, got '+pages);
  }
  const added=ids.find(id=>WALK_LANDSCAPES[all[id].setting]?.land);
  if(!added)throw Error('No new walk available for held-key test');
  return {ids,added};
}"""

# Run each scene in the page to avoid round trips for each marker. The game still
# controls movement, route finding, arrival, switching views and task completion.
EXERCISE = """async ({id,text})=>{
  go(String(id),false);
  const root=document.querySelector('.pq-card');
  const get=s=>root.querySelector(s), list=s=>[...root.querySelectorAll(s)];
  const visible=n=>!!n?.offsetWidth && !!n.offsetHeight;
  const state=()=>JSON.stringify([current,trail,RUNPATH,[...PACK],
      [...document.querySelectorAll('#sheet .choices button')].filter(n=>!n.closest('.pq-card'))
        .map(n=>[n.textContent,n.disabled])]);
  const before=state(), q=storyActivity(id), task=FIELD_TASKS[q.setting];
  function check(ok,what){
    if(!ok)throw Error(id+' '+q.setting+' · '+what);
  }
  function hit(s,i=0){
    const n=list(s)[i];
    check(visible(n)&&!n.disabled,'unavailable '+s+' ['+i+']');
    n.click();
  }
  async function until(test,what){
    const limit=performance.now()+9000;
    while(!test()){
      check(performance.now()<limit,what+' timed out at '+get('.pq-notice')?.textContent);
      await new Promise(requestAnimationFrame);
    }
  }
  function fits(where){
    check(document.documentElement.scrollWidth<=innerWidth+1,where+' horizontal overflow');
  }
  check(String(current)===id && !STORY[id].end,'incorrect passage '+JSON.stringify([id,current,STORY[id].end]));
  hit('.pq-launch');
  if(get('.hall-history[open]'))hit('.hall-continue');
  if(get('.dory-walk')) hit('.dory-walk');
  const stage=get('.pq-stage'), pins=()=>list('.pq-beacon').filter(visible);
  const yard=q.setting==='pubnicoYard';
  const hall=q.setting==='fishingWalk704', classic=root.classList.contains('fq-classic');
  const clearView=()=>!list('.pq-beacon,.pq-marker,.fq-way,.fq-exit,.fq-bubble').some(visible);
  const count=()=>get('.pq-count').textContent;
  const exits=[nearbyPlace(q.setting)];
  if(WALK_LANDSCAPES[q.setting]?.extra)exits.push(nearbyPlace(q.setting,true));
  const main=()=>visible(get('.pq-stage.pq-roaming')) && (classic?clearView():pins().length===3) &&
    get('.pq-location').textContent===q.location;
  function press(key){
    stage.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true}));
  }
  function healthy(){
    const gl=get('.pq-world').getContext('webgl');
    check(visible(get('.pq-world')) && gl && !gl.isContextLost() && !gl.getError(),'WebGL');
  }
  if(classic){
    check(!get('.pq-instruction'),'unexpected scene notice');
    check(get('.fq-line').textContent.trim().length,'missing opening caption');
    if(hall)check(get('.fq-line').textContent.includes('Clare') && !get('.fq-item'),'expected Alice’s introduction');
  }
  if(text){
    check(!visible(stage)&&visible(get('.pq-body .pq-vista'))&&visible(get('.fq-reading')),'text fallback');
    hit('.fq-reading summary');
    const notes=list('.fq-reading p').filter(visible);
    check(notes.length===2*exits.length,'nearby text count');
    for(const place of exits)for(const sight of place.sights)
      check(notes.some(n=>n.textContent.includes(sight.note)),place.name+' missing '+sight.label);
    fits('text');
  }else{
    await until(main,'launch');
    if(classic){
      const prompt=get('.fq-line').textContent;
      for(const verb of ['walk','look','use','talk','more']){
        const icon=get('.fq-main-actions .fq-verb-'+verb+' .fq-icon');
        await until(()=>visible(icon)&&icon.naturalWidth>0,verb+' toolbar icon');
        const button=icon.closest('button');
        check(!button.textContent.trim() && button.title &&
          button.getAttribute('aria-label')===button.title,verb+' icon label');
      }
      const use=get('.fq-verb-use img');
      check(use.dataset.verb==='hand','wrong action icon');
      if(hall){
        check(!get('.fq-advice,.fq-dismiss'),'extra hint bar');
        for(let i=0;i<3;i++)press('h');
        const hint=get('.fq-goal .fq-task-hint');
        check(visible(hint)&&!visible(get('.fq-line'))&&hint.textContent.includes('hand'),'inline hand hint');
        hit('.fq-hint');
        check(!visible(hint)&&visible(get('.fq-line')),'task did not return');
        const origin=stage.dataset.x, empty=count();
        hit('.fq-verb-walk');
        press('1');
        await until(()=>visible(get('.fq-widen')),'walk to tin');
        check(!visible(get('.fq-handle')),'extra object button after walking');
        check(stage.dataset.x!==origin&&get('.fq-line').textContent.includes('tin')&&count()===empty,
          'walking should preview the tin without taking a clue');
        hit('.fq-widen');
        press('ArrowRight');
        check(!visible(get('.fq-widen')),'tin reopened while leaving');
        await until(()=>visible(get('.fq-widen')),'walk beside Alice without clicking her');
        stage.dispatchEvent(new KeyboardEvent('keyup',{key:'ArrowRight',bubbles:true}));
        check(get('.fq-line').textContent.includes('Alice')&&!get('.fq-chat[open]')&&count()===empty,
          'approach should show Alice without starting a chat');
        press('Enter');
        check(get('.fq-chat[open] h3')?.textContent==='Alice Comeau'&&count()===empty,'talk from portrait');
        hit('.fq-bye');
        hit('.fq-widen');
        press('ArrowLeft');
        await until(()=>visible(get('.fq-widen')),'walk back to tin');
        stage.dispatchEvent(new KeyboardEvent('keyup',{key:'ArrowLeft',bubbles:true}));
        check(get('.fq-line').textContent.includes('tin')&&count()===empty,'tin did not reopen');
        hit('.fq-widen');
        const atTin=stage.dataset.x;
        hit('.fq-verb-use');
        check(stage.style.getPropertyValue('--yard-pointer').includes(use.src),'action cursor');
        hit('.fq-verb-look');
        press('3');
        const bench=get('.fq-line').textContent;
        check(stage.dataset.x===atTin&&bench.includes('back row'),'eye moved Émile to the bench');
        hit('.fq-verb-talk');
        check(!get('.fq-chat[open]')&&visible(get('.fq-widen'))&&get('.fq-line').textContent===bench,
          'talk opened before selecting the fisherman');
        press('Enter');
        check(get('.fq-chat[open] h3')?.textContent==='The fisherman','bench conversation');
        hit('.fq-bye');
        check(visible(get('.fq-widen')) && get('.fq-line').textContent===bench &&
              !visible(get('.fq-greeting')),'leaving the bench conversation changed the view');
        hit('.fq-widen');
      }
      for(const verb of ['look','use','talk','walk']){
        hit('.fq-verb-'+verb);
        check(get('.fq-line').textContent===prompt,verb+' replaced the task');
      }
    }else check(!!get('.fq-exit')===(exits.length===2),'extra exit count');
    const start=count();
    fits('start');
    for(const [j,place] of exits.entries()){
      if(classic)press(j?'7':'4');
      else hit(j?'.fq-exit':'.fq-way');
      await until(()=>stage.dataset.place===place.kind && visible(stage),'enter '+place.name);
      check(get('.pq-location').textContent===place.name && place.sights.length===2,'place or sights');
      check(!visible(get('.fq-way'))&&!visible(get('.fq-exit')),'exit still shown');
      fits(place.name);
      for(const [i,sight] of place.sights.entries()){
        if(classic){
          check(clearView(),'unexpected markers in '+place.name);
          check(list('.pq-targets button')[i]?.textContent.includes(sight.label),'missing '+sight.label);
          press(String(i+1));
        }else{
          check(pins()[i]?.title===sight.label,'missing '+sight.label);
          hit('.pq-beacon',i);
        }
        await until(()=>visible(get('.fq-widen')),sight.label);
        check(!pins().length && get('.fq-line').textContent===sight.note,'wrong sight '+sight.label);
        fits(sight.label);
        hit('.fq-widen');
      }
      healthy();
      press('3');
      await until(()=>stage.dataset.place==='quest' && main(),'return from '+place.name);
      check(count()===start,'detour changed clue count');
    }
  }

  const [first,last]=task.pair, other=3-first-last;
  for(const i of (hall&&text ? [last,other,first] : [first,other,last])){
    if(classic&&!text){
      // Eye previews a clue. The hand acts on it. The hall compares the clues automatically.
      const previous=count();
      hit('.fq-verb-look');
      press(String(i+1));
      await until(()=>visible(get('.fq-widen')) && (yard || (hall
        ? get('.fq-heading:not(.fq-task-hint) .fq-label').textContent===task.targets[i].name
        : get('.fq-line').textContent.includes(task.targets[i].action))),'look '+i);
      check(count()===previous && clearView(),'look changed progress or exposed a marker');
      check(!visible(get('.fq-handle')),'extra object button after looking');
      if(!yard){
        press('Enter');
        check(!get('dialog[open]') && visible(get('.fq-widen')) && count()===previous,
          'looking again should leave the close-up in place without opening a dialog');
      }
      hit('.fq-verb-use');
      check(count()===previous&&visible(get('.fq-widen')),'selecting the hand changed the clue');
      press('Enter');
      check(get('.pq-detail').textContent.startsWith(q.clues[i][0]),'clue '+i);
      check(visible(get('.fq-line')) && (yard||get('.fq-line').textContent===task.targets[i].result),'task response '+i);
      if(!hall&&i===other)check(visible(get('.fq-item'))&&!get('.fq-item').disabled &&
          get('.fq-item').getAttribute('aria-pressed')==='true','incorrect target consumed item');
      hit('.fq-widen');
    }else{
      if(yard&&!text)press(String(i+1));
      else hit(text?'.pq-clues button':'.pq-beacon',i);
      await until(()=>visible(get('.pq-detail')) &&
        get('.pq-detail').textContent.startsWith(q.clues[i][0]),'clue '+i);
      if(!hall&&i===other)check(visible(get('.fq-item-message'))&&!get('.fq-item').disabled,'incorrect target');
      if(hall||i!==last)hit('.fq-act');
      check(visible(get('.fq-response')) && get('.fq-response').textContent===task.targets[i].result,
        'task response '+i);
    }

    if(hall)check(!get('.fq-item')&&!root.innerText.includes(task.tool),'unexpected collection note');
    else if(i===first){
      hit('.fq-item');
      check(get('.fq-item').getAttribute('aria-pressed')==='true','item was not selected');
    }
  }
  check(count()==='3 of 3 found' && (hall||get('.fq-item').disabled) && visible(get('.fq-finish')) &&
    get('.fq-finish').textContent.includes(task.finish),'task incomplete');
  if(!text)healthy();
  fits('task');
  if(classic){
    check(!get('.fq-book')&&!get('.fq-journal'),'unexpected field book');
    if(!text){
      hit('.fq-explore-menu');
      check(visible(get('.fq-progress')),'missing progress');
      check(list('.pq-targets button[data-done=true]').length===3,'completed destinations');
    }
    check(get('.fq-progress').textContent==='3/3','completed tasks');
    if(!hall)check(get('.fq-item').textContent.includes(task.tool),'used item');
    hit('.fq-return');
  }else{
    hit('.fq-book');
    const entries=list('.fq-journal[open] .fq-entry');
    check(entries.length===3 && entries.every((n,i)=>n.textContent.includes(task.targets[i].result)),
      'field book entries');
    check(get('.fq-journal').textContent.includes(task.finish),'field book completion');
    hit('.fq-close');
    hit('.pq-body > .secondary');
  }
  check(state()===before && document.activeElement===get('.pq-launch'),'story state or focus changed');
  fits('story');
  return exits.length;
}"""


def held_key(page, passage):
    """Cross the first left-hand threshold on foot without selecting a destination."""
    kind = page.evaluate("""id=>{
      go(String(id),false);
      document.querySelector('.pq-launch').click();
      return nearbyPlace(storyActivity(id).setting).kind;
    }""", passage)
    stage = page.locator('.pq-stage.pq-roaming')
    stage.wait_for()
    stage.focus()
    def hold(key, condition):
        page.keyboard.down(key)
        try:
            page.wait_for_function("() => {const s=document.querySelector('.pq-stage').dataset; return " +
                                   condition + ";}")
        finally:
            page.keyboard.up(key)

    hold('ArrowLeft', "s.place && s.place!=='quest'")
    if stage.get_attribute('data-place') != kind:
        raise RuntimeError(f'{passage} wrong exit')
    page.keyboard.press('3')
    page.wait_for_function("document.querySelector('.pq-stage').dataset.place==='quest'")
    # A tap further into this threshold must not bounce the player back inside.
    page.keyboard.press('ArrowLeft')
    if stage.get_attribute('data-place') != 'quest':
        raise RuntimeError(f'{passage} exit re-triggered before stepping clear')
    hold('ArrowRight', "s.place==='quest' && Number(s.x)>-144")
    # A speaker shortcut must never select the second exit.
    page.keyboard.press('6')
    page.evaluate("()=>new Promise(requestAnimationFrame)")
    if page.locator('.fq-fisher').count():
        assert page.locator('.fq-chat[open] h3').inner_text() == 'The fisherman'
        page.keyboard.press('Escape')
        page.locator('.fq-widen').click()
        stage.focus()
    if stage.get_attribute('data-place') != 'quest' or page.locator('.fq-chat[open]').count():
        raise RuntimeError(f'{passage} missing person shortcut changed place')
    hold('ArrowLeft', "s.place && s.place!=='quest'")
    hold('ArrowDown', "s.place==='quest'")
    page.evaluate("document.querySelector('.fq-classic .fq-return, .pq-body > .secondary').click()")
    print('Held ArrowLeft', passage, kind, flush=True)


def previous_walks(game, revision):
    """Read the two quest tables from an earlier local checkout revision."""
    page = subprocess.check_output(
        ['git', 'show', '--end-of-options', f'{revision}:{game}/index.html'],
        cwd=ROOT, encoding='utf-8')
    return set(table(page, 'STORY_WALKS')) | set(table(page, 'PERSPECTIVE_QUESTS'))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--game', action='append', choices=GAMES)
    parser.add_argument('--phone', action='store_true')
    parser.add_argument('--full-size', action='store_true')
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument('--entry-only', action='store_true', help='Only check the held-key crossing for each game')
    subset.add_argument('--since', metavar='REV', help='Check all text views and the 3D walks added since REV')
    args = parser.parse_args()
    since = monotonic()
    total = nearby = text_total = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or shutil.which('chromium'),
            args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
        for game in args.game or GAMES:
            errors = []
            previous = previous_walks(game, args.since) if args.since else set()
            for text in ((False,) if args.entry_only else (True, False)):
                page = offline_page(browser, game, args.phone, errors, text, args.full_size)
                walks = page.evaluate(INVENTORY, QUESTS_PER_CHARACTER)
                mode = 'text' if text else '3D'
                print(game, mode, flush=True)
                missing = previous.difference(walks['ids'])
                if missing:
                    raise RuntimeError(f'{game} missing previous quest passages: {sorted(missing)}')
                ids = [i for i in walks['ids'] if text or i not in previous]
                for passage in ([] if args.entry_only else ids):
                    try:
                        n = page.evaluate(EXERCISE, dict(id=passage, text=text))
                        if text:
                            text_total += 1
                        else:
                            total += 1
                            nearby += n
                            if total % 5 == 0:
                                print(total, 'walks checked,', round(monotonic()-since, 1), 's elapsed', flush=True)
                        if errors:
                            raise RuntimeError(errors)
                    except Exception as exc:
                        raise RuntimeError(f'{game} {passage} {mode} {errors}') from exc
                if not text and (args.entry_only or game == (args.game or GAMES)[0]):
                    held_key(page, ids[0] if args.since and ids else walks['added'])
                page.close()
                if errors:
                    raise RuntimeError(errors)
                if not args.entry_only:
                    print('OK', len(ids), 'walks', round(monotonic()-since, 1), 's elapsed', flush=True)
        browser.close()
    if args.entry_only:
        return
    expected = sum(QUESTS_PER_GAME[g] for g in args.game or GAMES)
    if text_total != expected:
        raise RuntimeError(f'Expected {expected} text views, got {text_total}')
    if not total or (not args.since and total != text_total):
        raise RuntimeError(f'Unexpected 3D coverage: {total} walks for {text_total} text views')
    print('Phone' if args.phone else 'Desktop', total, '3D walks,', nearby, 'detours,', text_total, 'text views passed')


if __name__ == '__main__':
    main()
