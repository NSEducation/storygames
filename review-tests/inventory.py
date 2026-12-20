"""Check pickups, later item use and saves without contacting the class service.

python3 review-tests/inventory.py day-the-soldiers-came
Without arguments, test every game with an inventory. This isolates the input
layer with a camera stub. Check real rendered scenes and cursor placement too.
"""
import shutil
import sys

from playwright.sync_api import sync_playwright

import five_walks as fw


CHECK = r"""async flat => {
  if(typeof pubnico==='function')pubnico=()=>null;
  pqWorld=()=>flat?null:({
    dispose(){},paint(c,d,p){return p?.objects?.map(()=>[120,120])||[[1,1],[2,2],[3,3]]},
    portraitView(){return null},turn(){},sceneHit(){return -1},weatherDelay:9000
  });
  const check=(v,t)=>{if(!v)throw Error(current+' '+t)};
  const get=s=>sheet.querySelector(s);
  const click=s=>{const el=get(s);check(el&&!el.disabled,'missing '+s);el.click()};
  const item=k=>'.carry-quest button[data-item="'+k+'"]';
  function aim(i){
    if(flat)click('.pq-clues button:nth-child('+(i+1)+')');
    else get('.pq-stage').dispatchEvent(new KeyboardEvent('keydown',{key:String(i+1),bubbles:true}));
  }
  function open(){
    click('.pq-launch');
    if(get('.hall-history[open]'))click('.hall-continue');
    check(get('.carry-quest').offsetWidth>0,'missing bag');
    check(!get('.carry-story').offsetWidth,'two bags');
    check(document.documentElement.scrollWidth<=innerWidth+1,'overflow');
  }
  const images=await Promise.all([...Object.keys(GAME.items),...Object.keys(CARRY.extra)].map(async k=>{
    const img=new Image();img.src=carryPicture(k);await img.decode();return img.src;
  }));
  const quests=Object.keys({...STORY_WALKS,...PERSPECTIVE_QUESTS});
  const starts=Object.values(HEROES).map(h=>h.start);
  let pickups=0,uses=0;
  for(const id of quests){
    const matches=CARRY.uses[id]||[], list=CARRY.finds[id]||[];
    const finds=Array.isArray(list[0])?list:list.length?[list]:[];
    check(matches.length||starts.includes(id),'missing later puzzle '+id);
    newRun();PLACE.skip=true;go(id,false);open();
    for(const [key,i] of finds){
      check(carryItem(key)&&!PACK.has(key),'pickup before action '+key);
      if(!flat)click('.fq-verb-use');
      aim(i);
      if(flat&&!PACK.has(key))click('.fq-act');
      check(PACK.has(key)&&get(item(key)),'missing find '+key);
      if(!GAME.search[id]||GAME.search[id][0]===key)check(get('.carry-search').disabled,'repeat search');
      check(placeLive(placeHeroKey(id))?.pk.includes(key),'unsaved find '+key);
      pickups++;
    }
    click('.fq-return');
    if(!matches.length)continue;
    // Test each designed solution, including objects from mutually exclusive paths.
    for(const [key,target,problem,result,from] of matches){
      check(carryItem(key)&&STORY[from]&&String(from)!==id&&target>=0&&target<3,'bad pair '+key);
      PACK.add(key);
    }
    carrySave();open();
    for(const [key,target,problem,result] of matches){
      const slot=item(key),code=id+'.'+key;
      check(!carrySolved.has(code),'already solved '+code);
      click(slot);
      check(get('.fq-line').textContent===problem,'missing prompt '+key);
      if(!flat)check(get('.fq-pointer').src===carryPicture(key),'cursor '+key);
      aim((target+1)%3);
      check(!carrySolved.has(code)&&PACK.has(key),'wrong target '+key);
      aim(target);
      check(carrySolved.has(code)&&PACK.has(key)&&get(slot).classList.contains('carry-used'),'lost '+key);
      check(get('.fq-line').textContent===result,'missing result '+key);
      check(placeLive(placeHeroKey(id)).pu.includes(code),'unsaved result '+key);
      uses++;
    }
    click('.fq-return');
  }
  for(const first of starts){
    const a=CARRY.finds[first];check(a,'empty start '+first);
    const [k,i]=Array.isArray(a[0])?a[0]:a;
    PLACE.skip=true;go(first,false);check(!carrySolved.size&&!PACK.has(k),'leaked inventory');
    open();if(!flat)click('.fq-verb-use');aim(i);
    if(flat&&!PACK.has(k))click('.fq-act');
    click('.fq-return');
    const hero=placeHeroKey(first),transfer=placeCloud();
    check(transfer.h[hero].pk.includes(k),'missing class find');
    placeDrop(hero);newRun();placeMerge(transfer);placeResume(hero);
    check(PACK.has(k)&&get('.carry-story button[data-item="'+k+'"]'),'restore '+k);
  }
  for(const key of Object.keys(GAME.items))PACK.add(key);
  carrySave();
  while(!get('.carry-story .carry-page:last-child').disabled)click('.carry-story .carry-page:last-child');
  check(get('.carry-story button[data-item="'+[...PACK].pop()+'"]'),'unreachable tenth item');
  click('.carry-story .carry-page:first-child');
  return {quests:quests.length,pickups,uses,images:images.length};
}"""


def check(browser, game, flat):
    errors = []
    page = fw.offline_page(browser, game, flat, errors, flat, True)
    try:
        result = page.evaluate(CHECK, flat)
        assert not errors, errors[:2]
        print(game, 'text' if flat else 'controls', result, flush=True)
    finally:
        page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--disable-gpu'])
        for game in sys.argv[1:] or fw.GAMES:
            if 'const CARRY =' in (fw.ROOT/game/'index.html').read_text():
                for text in (True, False):
                    check(browser, game, text)
        browser.close()
