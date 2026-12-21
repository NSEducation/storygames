"""Offline dialogue, follow-up, save and retry checks. Run with zero or more game folders.

python3 -B review-tests/dialogue.py milling-table
Uses the real phone text fallback for all speakers and a desktop camera stub
for empty-ground pointer events. See conversations.py for rendered portraits.
"""
import os
import shutil
import sys

from playwright.sync_api import sync_playwright

import five_walks as fw


CHECK = r"""flat => {
  render=id=>sheet.replaceChildren(perspectiveQuest(id)); // Skip unrelated story illustrations.
  if(typeof pubnico==='function')pubnico=()=>null;
  pqWorld=()=>flat?null:({
    dispose(){},paint(c,d,p){return p?.objects?.map(()=>[120,120])||[[1,1],[2,2],[3,3]]},
    portraitView(){return null},turn(){},sceneHit(){return -1},groundPoint(){return [0,0]},weatherDelay:9000
  });
  const get=s=>sheet.querySelector(s), list=s=>[...sheet.querySelectorAll(s)];
  const check=(ok,msg)=>{if(!ok)throw Error(current+' '+msg)};
  const visible=n=>!!n?.offsetWidth && !!n.offsetHeight;
  function hit(s){
    const b=typeof s==='string'?get(s):s;
    check(visible(b)&&!b.disabled,'unavailable '+(b?.textContent||s));
    b.click();
  }
  const all={...STORY_WALKS,...PERSPECTIVE_QUESTS};
  let people=0,pets=0,retries=0;
  for(const [id,{setting}] of Object.entries(all)){
    const {main,side,bench}=WALK_PEOPLE[setting], pet=WALK_ASIDES[setting];
    newRun();PLACE.skip=true;go(id,false);hit('.pq-launch');
    if(get('.hall-history[open]'))hit('.hall-continue');
    if(visible(get('.dory-walk')))hit('.dory-walk');
    const expected=[];
    const state=()=>JSON.stringify([current,trail,[...PACK],get('.pq-count').textContent,get('.fq-progress').textContent]);
    const before=state();
    function checkTalk(){
      const same=row=>JSON.stringify(row?.talk||[])===JSON.stringify(expected);
      check(same(journeyPages[trail.length]),'wrong conversation history');
      const saved=placeLive(placeHeroKey(id));
      if(saved)check(same(saved.jr?.[trail.length]),'wrong saved history');
    }
    if(!flat){
      hit('.fq-talk-menu');
      const canvas=get('.pq-world'), box=canvas.getBoundingClientRect();
      // Synthetic events do not have a browser-owned pointer to capture.
      canvas.setPointerCapture=()=>{};
      for(let n=1;n<=3;n++){
        for(const type of ['pointerdown','pointerup'])canvas.dispatchEvent(new PointerEvent(type,{
          bubbles:true,isPrimary:true,pointerId:1,pointerType:'mouse',
          clientX:box.left+box.width*.75,clientY:box.top+box.height*.8
        }));
        const hint=get('.fq-task-hint');
        check(n<3?!visible(hint):visible(hint)&&hint.textContent.includes(main[0].name),'talk hint at '+n);
        check(!get('.fq-chat[open]'),'empty ground opened conversation');
      }
      checkTalk();retries++;
    }else{
      const speakers=[...main,...(bench?[bench]:[]),side], buttons=list('.fq-people button');
      check(buttons.length===speakers.length,'speaker list');
      const choices=()=>list('.fq-questions button').filter(visible);
      function conversation(person,button,key){
        const {name,turns}=person;
        function open(){
          hit(button);
          check(get('.fq-chat[open] h3')?.textContent===name,'wrong speaker '+name);
          check(get('.fq-chat').scrollWidth<=get('.fq-chat').clientWidth+1,'overflow '+name);
          return get('.fq-ask').textContent;
        }
        const hello=open();
        check(hello&&(!person.hello||hello===person.hello),'greeting '+name);
        // Start with the last choice. Its pending follow-up should move to the top.
        for(const [i,lines] of [...turns.entries()].reverse()){
          check(lines.length===4&&lines.every(s=>typeof s==='string'&&s.trim()),'incomplete topic '+name);
          for(const step of [0,2]){
            const prompt=lines[step],answer=lines[step+1];
            hit(choices().find(b=>b.textContent===prompt));
            check(visible(get('.fq-said'))&&get('.fq-said').textContent===answer,'reply to '+prompt);
            if(key!==null)expected.push(key+'.'+i+(step?'.2':'.1'));
            checkTalk();
            hit('.fq-continue');
            if(key!==null&&i===turns.length-1){
              hit('.fq-bye');
              check(open()===(step?hello:answer)&&visible(get('.fq-ask')),'resume '+name+' '+step);
              if(!step)check(choices()[0]?.textContent===lines[2],'pending question '+name);
            }
          }
        }
        hit('.fq-again');
        check(turns.every(([q],i)=>choices()[i]?.textContent===q),'restart '+name);
        hit('.fq-bye');checkTalk();
      }
      for(const [i,person] of speakers.entries()){
        conversation(person,buttons[i],person===side?'away':person===bench?'bench':String(i));
        people++;
      }
      const petButton=get('.fq-pet-talk');
      check(visible(petButton)===!!pet,'unexpected or missing animal');
      if(pet){conversation(pet,petButton,null);pets++;}
      if(setting==='pubnicoYard'){
        // The original wharf cat has its own controls and local script.
        hit('.fq-cat');
        check(choices().length===2,'wharf cat topics');
        for(let i=0;i<4;i++){
          hit(choices()[0]);check(get('.fq-said').textContent,'wharf cat reply');
          hit('.fq-continue');checkTalk();
        }
        hit('.fq-bye');
      }
    }
    check(before===state(),'story, bag or clue progress changed');
    hit('.fq-return');
  }
  if(flat)check(pets===Object.keys(WALK_ASIDES).length,'unreachable animal');
  // The note on a return visit belongs to an earlier story choice.
  // Supply its recorded edge, then remove it to check the other branch.
  let memories=0;
  if(flat)for(const [id,paths] of Object.entries(WALK_MEMORIES)){
    for(const {start,to,turn} of paths){
      newRun();PLACE.skip=true;go(id,false);
      check(!walkMemory(id),'memory without a choice');
      trail=to===id?[start]:[start,to];
      RUNPATH=[{from:start,to,idx:0}];
      render(id);hit('.pq-launch');
      if(get('.hall-history[open]'))hit('.hall-continue');
      hit('.fq-people button');
      for(const step of [0,2]){
        check(get('.fq-recall')?.textContent===turn[step],'memory question');
        hit('.fq-recall');
        check(get('.fq-said').textContent===turn[step+1],'memory reply');
        hit('.fq-continue');
      }
      hit('.fq-bye');hit('.fq-return');
      RUNPATH=[];
      check(!walkMemory(id),'memory retained on another branch');
      memories++;
    }
  }
  return flat?{people,pets,memories}:{retries};
}"""


def check(browser, game, flat):
    errors = []
    page = fw.offline_page(browser, game, flat, errors, flat, True)
    try:
        result = page.evaluate(CHECK, flat)
        assert not errors, errors[:2]
        print(game, result, flush=True)
    finally:
        page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or shutil.which('chromium'),
                                     args=['--disable-gpu'])
        for game in sys.argv[1:] or fw.GAMES:
            if sys.argv[1:] or 'const WALK_ASIDES' in (fw.ROOT/game/'index.html').read_text():
                for text in (True, False):
                    check(browser, game, text)
        browser.close()
