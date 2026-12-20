"""Exercise the control layer for each configured quest, including the text fallback.
The camera is stubbed here. Review rendered images separately in Chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit,unquote
import sys,shutil
import five_walks as fw
ROOT=fw.ROOT
JS="""async ({id,flat})=>{
 go(id,false);
 const q=storyActivity(id),task=FIELD_TASKS[q.setting],root=document.querySelector('.pq-card');
 const get=s=>root.querySelector(s), stage=()=>get('.pq-stage');
 const vis=s=>!!get(s)?.offsetWidth;
 function check(b,n){if(!b)throw Error(id+' '+n)}
 function click(s){check(vis(s),'missing '+s);get(s).click()}
 function key(k){stage().dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true}))}
 const tick=()=>new Promise(requestAnimationFrame);
 async function wait(test,name){
   for(let n=0;n<12;n++){if(test())return;await tick()}
   check(false,name+' '+get('.fq-line')?.textContent+' '+get('.pq-notice')?.textContent)
 }
 const invitation=['.pq-invitation',':scope > h2','.pq-intro'];
 check(invitation.every(vis),'invitation missing');
 click('.pq-launch');
 check(!invitation.some(vis),'repeated introduction');
 const hall=q.setting==='fishingWalk704';
 check(vis('.hall-history[open]')===hall,'first history note');
 if(hall){
  check(get('#hall-about').textContent.includes('parish'),'parish description');
  click('.hall-continue');
  check(!get('dialog[open]')&&get('.fq-progress').textContent==='0/3','closing history');
  click('.fq-return');click('.pq-launch');
  check(!get('.hall-history[open]'),'repeated history');
 }
 click('.fq-hint');
 const hint=get('.fq-task-hint');
 check(vis('.fq-task-hint')&&hint.textContent.includes(q.title)&&hint.textContent.includes(q.intro),'scene hint');
 if(hall){
  click('.hall-revisit');
  check(vis('.hall-history[open]'),'reopen history');
  click('#hall-about');
  check(!get('dialog[open]')&&vis('.fq-task-hint'),'return to hint');
 }
 check(!get('.fq-book,.pq-marker,.pq-beacon,.fq-bubble,.fq-way'),'extra icons');
 check(!vis('.fq-handle'),'extra study');
 check(document.documentElement.scrollWidth<=innerWidth+1,'width');
 const actor=WALK_PEOPLE[q.setting].main;
 function chat(name){
  check(vis('.fq-chat[open]')&&get('.fq-chat h3').textContent===name,'chat '+name)
  click('.fq-questions button:not([hidden])');click('.fq-continue');
  click('.fq-questions button[data-follow]');click('.fq-continue');click('.fq-bye')
 }
 if(flat){
  check(vis('.pq-vista:not([hidden])')&&!vis('.pq-world'),'still');
  click('.fq-people button');chat(actor[0].name);
  check(vis('.fq-reading'),'nearby text');
 }else{
  check(vis('.fq-verb-talk')&&vis('.pq-roaming'),'walk launch');
  check(get('.fq-verb-use img').dataset.verb==='hand','hand');
  click('.fq-hint');check(vis('.fq-task-hint')&&!hint.textContent.includes(q.intro),'next hint');
  click('.fq-verb-walk');
  const orig=stage().dataset.z;
  key('1');await wait(()=>vis('.fq-widen'),'walk');
  check(get('.fq-progress').textContent==='0/3'&&stage().dataset.z!==orig,'walk changed progress or stayed still');
  click('.fq-widen');
  click('.fq-verb-look');
  for(const [n,person] of actor.entries()){
    key(''+(5+n));check(vis('.fq-widen'),'missing person '+n);
    click('.fq-verb-talk');check(!vis('.fq-chat[open]'),'early chat');
    key('Enter');chat(person.name);
    click('.fq-widen');click('.fq-verb-look')
  }
  click('.fq-verb-walk');
  for(const k of WALK_LANDSCAPES[q.setting]?.extra?['4','7']:['4']){
    key(k);await wait(()=>stage().dataset.place!=='quest','leave');
    for(const i of ['1','2']){
      key(i);await wait(()=>vis('.fq-widen'),'side view '+k+' '+i);
      click('.fq-widen');
    }
    key('3');await wait(()=>stage().dataset.place==='quest','return')
  }
  check(get('.fq-progress').textContent==='0/3','premature clue');
 }
 const [a,b]=task.pair;
 for(const i of [a,3-a-b,b]){
  if(flat){
   click('.pq-clues button:nth-child('+(i+1)+')');
   check(!vis('.fq-handle')&&!get('dialog[open]'),'text popup '+i);
   click('.fq-act')
  }
  else{
   click('.fq-verb-look');
   const x=stage().dataset.x;
   key(''+(i+1));
   check(x===stage().dataset.x&&vis('.fq-widen')&&!vis('.fq-handle'),'eye '+i);
   const before=get('.fq-progress').textContent;
   key('Enter');
   check(!get('dialog[open]')&&vis('.fq-widen')&&before===get('.fq-progress').textContent,'repeated eye '+i);
   click('.fq-verb-use');key('Enter');
   check(vis('.fq-widen')&&!vis('.fq-handle'),'use '+i);
   click('.fq-widen')
  }
 }
 check(vis('.fq-finish'),'unfinished');
 if(!STORY_WALKS[id]){
  check(vis('.pq-evidence'),'evidence');click('.pq-evidence');
  if(!flat)click('.fq-verb-more');
  click('.pq-talk');click('.pq-ask');click('.pq-follow');
  check(vis('.pq-reply'),'original interview')
 }
 check(document.documentElement.scrollWidth<=innerWidth+1,'overflow');
 click('.fq-return');
 check(invitation.every(vis)&&document.activeElement===get('.pq-launch'),'return to invitation')
}"""
def check(br,g,src,phone,flat):
 errors=[]
 p=br.new_page(viewport={'width':390 if phone else 1366,'height':844 if phone else 768},is_mobile=phone,has_touch=phone,service_workers='block',reduced_motion='reduce')
 p.on('pageerror',lambda e:errors.append(str(e)[:135]))
 def offline(r):
  path=unquote(urlsplit(r.request.url).path.lstrip('/'))
  f=src if path==g+'/' else ROOT/path
  if r.request.url.startswith(fw.ORIGIN) and r.request.method=='GET' and f.is_file() and f.resolve().is_relative_to(ROOT):r.fulfill(path=f)
  else:r.abort()
 p.route('**/*',offline)
 p.goto(fw.ORIGIN+g+'/',timeout=70000)
 p.evaluate("""flat=>{
  if(typeof pubnico==='function')pubnico=()=>null;
  pqWorld=()=>flat?null:({dispose(){},paint(c,d,p){return p?.objects?.map(()=>[120,120])||[[1,1],[2,2],[3,3]]},portraitView(){return null},turn(){},sceneHit(){return -1},weatherDelay:9000})
 }""", flat)
 ids=p.evaluate('Object.keys({...STORY_WALKS,...PERSPECTIVE_QUESTS})')
 n=0
 for id in ids:
  try:
   p.evaluate(JS,dict(id=id,flat=flat))
   if errors:raise AssertionError(errors[:1])
   n+=1
  except Exception as e:
   print(g,phone,flat,id,'FAIL',str(e)[:110],errors[:1],flush=True);errors.clear()
   if int(ids.index(id))-n>=3:break
 print(g,phone,flat,n,'/',len(ids),flush=True)
 p.close()
 return n==len(ids)
if __name__=='__main__':
 with sync_playwright() as pw:
  br=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--disable-gpu','--disable-dev-shm-usage'])
  ok=True
  for g in sys.argv[1:] or fw.GAMES:
   for phone,flat in [(True,False),(False,True)]:
    ok=check(br,g,ROOT/g/'index.html',phone,flat) and ok
  br.close()
  assert ok
