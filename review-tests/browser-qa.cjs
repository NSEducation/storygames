const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const games = {
  'day-the-soldiers-came': [5,201,501,701],
  'milling-table': [24,201,224,522],
  'words-we-carry': [7,220,513,721,922],
  'world-war-one': [3,205,313,407],
  'what-the-box-remembers': [34,201,509],
};
const base='http://127.0.0.1:8765';
const out='qa-output';fs.mkdirSync(out,{recursive:true});
let count=0,failures=[];
const check=async (label,fn)=>{
  try { await fn(); count++; console.log('PASS',label); }
  catch (err){ failures.push({label,error:String(err.stack||err)});console.error('FAIL',label,err);}
};
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 for(const profile of [{name:'chromebook',width:1366,height:768,touch:false},{name:'phone',width:390,height:844,touch:true}]){
  const context=await browser.newContext({viewport:{width:profile.width,height:profile.height},hasTouch:profile.touch,isMobile:profile.touch,deviceScaleFactor:1});
  context.setDefaultTimeout(7000);
  // No class records, analytics, or other external requests.
  await context.route('**/*',r=>r.request().url().startsWith(base)||r.request().url().startsWith('data:')?r.continue():r.abort());
  for(const [game,ids] of Object.entries(games)){
   if(process.env.QA_GAME&&process.env.QA_GAME!==game)continue;
   const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e.stack||e)));
   page.on('console',m=>{if(m.type()==='error'&&!/net::ERR_FAILED/.test(m.text()))errors.push(m.text());});
   await check(profile.name+' '+game+' initial page',async()=>{
    await page.goto(base+'/'+game+'/',{waitUntil:'domcontentloaded'});
    await page.locator('body').waitFor();assert((await page.locator('body').innerText()).length>100);
    await page.screenshot({path:path.join(out,profile.name+'-'+game+'-opening.png')});
   });
   await check(profile.name+' '+game+' opening story and ending map',async()=>{
    await page.evaluate(()=>go(Object.values(HEROES)[0].start,false));
    await page.locator('.art-wrap svg').first().waitFor({state:'visible'});
    assert((await page.locator('.story').first().innerText()).length>10);
    await page.evaluate(()=>go(Object.keys(STORY).find(k=>STORY[k].end&&!STORY[k].death),false));
    await page.locator('.the-end').waitFor({state:'visible'});
    const map=page.locator('.mapbox svg').first();
    await map.waitFor({state:'visible'});
    assert((await map.boundingBox()).width>120);
    await map.screenshot({path:path.join(out,profile.name+'-'+game+'-map.png')});
   });
   for(const id of ids){
    await check(profile.name+' '+game+' scene '+id,async()=>{
     // Direct scene setup is used only to reach the exact scene quickly.
     // All subsequent activity actions are input events in real Chromium.
     await page.evaluate(id=>go(String(id),false),id);
     const launch=page.getByRole('button',{name:'Enter the 3D scene',exact:true});
     assert.equal(await launch.count(),1);
     if(profile.touch)await launch.tap();else{await launch.focus();await launch.press('Enter');}
     const q=page.locator('.pq-card'),stage=q.locator('.pq-stage');
     await stage.waitFor({state:'visible',timeout:10000});
     assert.equal(await q.locator('.pq-voice').count(),2);
     const pixel=await q.locator('canvas').evaluate(c=>{const gl=c.getContext('webgl');return {width:c.width,height:c.height,gl:!!gl,lost:gl?.isContextLost()};});
     assert(pixel.gl&&!pixel.lost&&pixel.width<=960);
     await stage.evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}));await stage.screenshot({path:path.join(out,profile.name+'-'+game+'-'+id+'.png')});
     // Exercise the same walk controls a student gets. Only read positions from the page.
     {
      const walk=q.locator('.pq-walk'),home=q.locator('.pq-home');
      const activate=button=>profile.touch?button.tap():button.press('Enter');
      const position=()=>stage.evaluate(el=>[Number(el.dataset.x),Number(el.dataset.z)]);
      const spawn=[-56,110];
      assert.equal(await walk.getAttribute('aria-pressed'),'false');
      await activate(walk);
      assert.equal(await walk.getAttribute('aria-pressed'),'true');
      assert(await stage.evaluate(el=>el.tabIndex===0&&el===document.activeElement),'walking needs keyboard focus');
      assert.deepEqual(await position(),spawn,'unexpected starting position');

      // Playwright taps end immediately. Hold a real touch through Chrome until a frame records movement.
      const touch=profile.touch?await context.newCDPSession(page):null;
      async function step(input,axis,sign,allowBlocked=false){
       const finger=['up','down','left','right'].includes(input);
       const start=await position();
       if(finger){
        const button=q.locator('.pq-pad button[data-dir="'+input+'"]');
        await button.tap({trial:true});
        const box=await button.boundingBox();
        assert(box&&box.width>=44&&box.height>=44,'small or missing walk button '+input);
        await touch.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[
         {x:box.x+box.width/2,y:box.y+box.height/2,id:1}
        ]});
       }else{
        assert(await stage.evaluate(el=>el===document.activeElement),'walk input lost focus at '+input);
        await page.keyboard.down(input);
       }
       try{
        await page.waitForFunction(({axis,value})=>{
         const el=document.querySelector('.pq-stage');
         return el&&Number(el.dataset[axis])!==value;
        },{axis:axis===0?'x':'z',value:start[axis]},{timeout:allowBlocked?850:3000});
       }catch(e){
        if(!allowBlocked||e.name!=='TimeoutError')throw e;
       }finally{
        if(finger)await touch.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
        else await page.keyboard.up(input);
       }
       const delta=(await position())[axis]-start[axis];
       if(allowBlocked&&delta===0)return false;
       assert(delta*sign>0,input+' moved in the wrong direction or did not move, delta='+delta);
       return true;
      }
      async function exercise(right,left,up,down){
       // If one side is blocked, first make room on the other side and retry the original input.
       const clear=await step(right,0,1,true);
       await step(left,0,-1);
       if(!clear)await step(right,0,1);
       await step(up,1,-1);
       await step(down,1,1);
       const stopped=await position();
       await stage.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
       assert.deepEqual(await position(),stopped,'player continued walking after release of '+down);
      }
      try{
       await exercise('d','a','w','s');
       await exercise('ArrowRight','ArrowLeft','ArrowUp','ArrowDown');
       if(touch)await exercise('right','left','up','down');
      }finally{if(touch)await touch.detach();}

      const stop=String(id%3);
      const target=q.locator('.pq-targets button[data-stop="'+stop+'"]');
      const near=q.locator('.pq-near');
      const departure=await position();
      await activate(target);
      await page.waitForFunction(({stop,departure})=>{
       const el=document.querySelector('.pq-stage'),btn=document.querySelector('.pq-near');
       return el&&btn&&!btn.disabled&&btn.dataset.stop===stop&&
        (Number(el.dataset.x)!==departure[0]||Number(el.dataset.z)!==departure[1]);
      },{stop,departure},{timeout:9000});
      await stage.evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}));await stage.screenshot({path:path.join(out,profile.name+'-'+game+'-'+id+'-walk.png')});
      assert.equal(await near.getAttribute('data-stop'),stop);
      assert.equal(await q.locator('.pq-note:visible').count(),0,'walking should not automatically select a clue');
      await activate(near);
      const found=q.locator('.pq-note').nth(Number(stop));
      await found.waitFor({state:'visible'});
      assert.equal(await q.locator('.pq-note:visible').count(),1);
      assert((await found.innerText()).includes(await page.evaluate(({id,stop})=>PERSPECTIVE_QUESTS[id].clues[stop][1],{id,stop})));
      await activate(home);
      await page.waitForFunction(([x,z])=>{
       const el=document.querySelector('.pq-stage');
       return el&&Number(el.dataset.x)===x&&Number(el.dataset.z)===z;
      },spawn,{timeout:3000});
      await activate(walk);
      assert.equal(await walk.getAttribute('aria-pressed'),'false');
      await q.locator('.pq-marker').first().waitFor({state:'visible'});
      assert(await found.isVisible(),'returning to overview lost the clue');
     }

     const use=async el=>{if(profile.touch)await el.tap();else{await el.focus();await el.press('Enter');}};
     const talk=q.locator('.pq-talk'),panel=q.locator('.pq-interview');
     const quiz=await page.evaluate(id=>PERSPECTIVE_QUESTS[id].interview,id);
     await use(talk);
     await panel.waitFor({state:'visible'});
     assert.equal(await q.locator('.pq-marker:visible').count(),0);
     await page.waitForTimeout(510);
     assert(await stage.isVisible(),'3D lost during interview');
     for(let p=0;p<2;p++){
      await use(q.locator('.pq-ask').nth(p));
      assert((await q.locator('.pq-reply').innerText()).includes(quiz.turns[p][1]));
      assert(await q.locator('.pq-dialogue').evaluate(e=>e===document.activeElement));
      if(!p){
       await page.waitForTimeout(780);
       await stage.evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}));await stage.screenshot({path:path.join(out,profile.name+'-'+game+'-'+id+'-speaker.png')});
       await panel.screenshot({path:path.join(out,profile.name+'-'+game+'-'+id+'-dialogue.png')});
      }
      await use(q.locator('.pq-follow'));
      assert((await q.locator('.pq-reply').innerText()).includes(quiz.turns[p][3]));
      assert.equal(await q.locator('.pq-think').innerText(),quiz.compare);
      assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await use(q.locator('.pq-again'));
     }
     await use(q.locator('.pq-explore'));
     await q.locator('.pq-marker').first().waitFor({state:'visible'});
     // Ensure all three touch targets fit in the canvas and don't overlap.
     for(const angle of [0,1,2,-1,-2]){
      if(angle===0){}else if(angle>0){await q.getByRole('button',{name:'Look right',exact:true}).click();}
      else if(angle===-1){await q.getByRole('button',{name:'Centre view'}).click();await q.getByRole('button',{name:'Look left',exact:true}).click();}
      else await q.getByRole('button',{name:'Look left',exact:true}).click();
      // Measure all targets against the same frame, even if the viewport scrolls.
      const {bounds,sr}=await stage.evaluate(el=>{
       const rect=n=>{const r=n.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height};};
       return {bounds:[...el.querySelectorAll('.pq-marker')].map(rect),sr:rect(el)};
      });
      assert.equal(bounds.length,3);
      bounds.forEach(b=>assert(b.w>=44&&b.h>=44&&b.x>=sr.x-1&&b.y>=sr.y-1&&b.x+b.w<=sr.x+sr.w+1&&b.y+b.h<=sr.y+sr.h+1,'marker clipped '+JSON.stringify({b,sr,angle})));
      for(let i=1;i<bounds.length;i++)assert(bounds[i-1].x+bounds[i-1].w<=bounds[i].x+1,'markers overlap');
     }
     await q.getByRole('button',{name:'Centre view'}).click();
     const markers=q.locator('.pq-marker');if(profile.touch)await markers.nth(0).tap();else await markers.nth(0).click();
     await q.getByRole('button',{name:'Text view',exact:true}).click();
     assert(!(await stage.isVisible()));
     await use(talk);
     await use(q.locator('.pq-ask').first());
     await use(q.locator('.pq-follow'));
     assert(await q.locator('.pq-think').isVisible());
     await use(q.locator('.pq-back'));
     assert(!(await stage.isVisible()));
     const clues=q.locator('.pq-clues button');
     for(let i=1;i<3;i++){if(profile.touch)await clues.nth(i).tap();else await clues.nth(i).click();}
     assert.equal(await q.locator('.pq-note:visible').count(),3);
     await q.locator('.pq-evidence').first().click();
     await q.locator('.pq-answer .choice').first().click();
     assert((await q.locator('.pq-evidence-line').innerText()).includes('Evidence you selected'));
     await q.locator('.pq-answer .choice').last().click();
     assert.equal(await q.locator('.pq-answer .choice[aria-pressed=true]').count(),1);
     await q.getByRole('button',{name:'Return to the story',exact:true}).click();
     assert(!(await q.locator('.pq-body').isVisible()));
     await launch.click();assert.equal(await q.locator('.pq-note:visible').count(),3);
     // Verify originals are still present and choices are available.
     const storyChoiceCount=await page.evaluate(id=>STORY[String(id)].c.length,id);
     const choicesOutside=await page.locator('button.choice').evaluateAll(nodes=>nodes.filter(n=>!n.closest('.pq-card')).length);
     assert(choicesOutside>=storyChoiceCount);
     await q.getByRole('button',{name:'Return to the story',exact:true}).click();
     const next=await page.evaluate(id=>String(STORY[id].c[0][1]),id);
     await page.locator('.sheet > .choices button.choice').first().click();
     assert.equal(await page.evaluate(()=>String(current)),next);
    });
   }
   await check(profile.name+' '+game+' reload persistence',async()=>{
    await page.reload();await page.evaluate(id=>go(String(id),false),ids[0]);
    await page.getByRole('button',{name:'Enter the 3D scene',exact:true}).click();
    assert.equal(await page.locator('.pq-note:visible').count(),3);
    assert.equal(errors.length,0,errors.join('\n'));
   });
   await check(profile.name+' '+game+' reduced motion and graphics loss',async()=>{
    await page.emulateMedia({reducedMotion:'reduce'});
    const q=page.locator('.pq-card');
    await q.locator('.pq-walk').click();
    for(let i=0;i<3;i++){
      await q.locator('.pq-targets button').nth(i).click();
      await page.waitForFunction(i=>document.querySelector('.pq-near').dataset.stop===String(i),i,{timeout:3000});
    }
    await page.keyboard.press('Escape');
    assert.equal(await q.locator('.pq-walk').getAttribute('aria-pressed'),'false');
    await q.locator('.pq-talk').click();
    await q.locator('.pq-ask').first().click();
    const reply=await q.locator('.pq-reply').innerText();
    await q.locator('canvas').evaluate(c=>c.getContext('webgl').getExtension('WEBGL_lose_context').loseContext());
    await q.locator('.pq-stage').waitFor({state:'hidden'});
    assert.equal(await q.locator('.pq-reply').innerText(),reply);
    await q.locator('.pq-follow').click();assert(await q.locator('.pq-think').isVisible());
    await q.locator('.pq-back').click();assert.equal(await q.locator('.pq-clues button:visible').count(),3);
    assert.equal(errors.length,0,errors.join('\n'));
   });
   // A fresh student reaches a quest through the original story UI, then resumes it.
   await check(profile.name+' '+game+' story choices, quest and saved place',async()=>{
    const isolated=await browser.newContext({viewport:{width:profile.width,height:profile.height},
     hasTouch:profile.touch,isMobile:profile.touch,deviceScaleFactor:1,serviceWorkers:'block'});
    try{
     isolated.setDefaultTimeout(9000);
     await isolated.route('**/*',r=>r.request().url().startsWith(base+'/')?r.continue():r.abort());
     const p=await isolated.newPage(),issues=[];
     p.on('pageerror',e=>issues.push(String(e.stack||e)));
     p.on('console',m=>{if(m.type()==='error'&&!/net::ERR_FAILED/.test(m.text()))issues.push(m.text());});
     const use=el=>profile.touch?el.tap():el.click();
     // Existing bookmark key, character, route ending at quest, next story passage.
     const [key,hero,route,after]={
      'day-the-soldiers-came':['soldiers-came-game-place','anne',[1,24,26,5],12],
      'milling-table':['milling-table-game-place','kirsty',[1,4,8,9,12,13,15,16,17,18,20,21,22,24],25],
      'words-we-carry':['word-for-word-game-place','lizzie',[1,6,7],46],
      'what-the-box-remembers':['box-remembers-game-place','ruth',[501,502,505,506,508,509],513],
      'world-war-one':['ww1-game-progress-place','vimy',[1,3],5]
     }[game];
     const id=route.at(-1),clueKey='storygames-perspective-discovery-v1:'+game+':'+id;
     const saved=k=>p.evaluate(k=>JSON.parse(localStorage.getItem(k)),k);
     const state=()=>p.evaluate(()=>({at:current,tr:trail,pk:[...PACK],rp:RUNPATH}));
     const follow=async target=>{
      const index=await p.evaluate(to=>{
       const s=STORY[current];
       return s.c?s.c.findIndex(row=>Number(row[1])===to):Number(s.next)===to?'next':-1;
      },target);
      assert.notEqual(index,-1,'no story route to '+target);
      await use(index==='next'?p.getByRole('button',{name:'Keep reading',exact:true}):
       p.locator('.sheet > .choices button.choice').nth(index));
      assert.equal(await p.evaluate(()=>Number(current)),target);
     };
     await p.goto(base+'/'+game+'/',{waitUntil:'domcontentloaded'});
     await use(p.locator('.hp-play'));
     const name=await p.evaluate(k=>HEROES[k].name,hero);
     await use(p.locator('.sheet button.primary').filter({hasText:'Play '+(hero==='vimy'?'':'as ')+name}));
     assert.equal(await p.evaluate(()=>Number(current)),route[0]);
     for(const target of route.slice(1))await follow(target);
     const before=await state(),bookmark=await saved(key);
     assert.equal(bookmark.last,hero);
     assert.deepEqual(before.tr,route.slice(0,-1).map(String));
     for(const field of Object.keys(before))assert.deepEqual(bookmark.h[hero][field],before[field],field);
     assert.equal(await saved(clueKey),null);
     const q=p.locator('.pq-card'),launch=q.locator('.pq-launch'),note=q.locator('.pq-note:visible');
     const leave=q.getByRole('button',{name:'Return to the story',exact:true});
     await use(launch);
     await use(q.locator('.pq-marker').nth(1));
     const title=await note.locator('h3').textContent();
     await use(note.locator('.pq-evidence'));
     assert.equal(await note.locator('.pq-evidence').getAttribute('aria-pressed'),'true');
     await use(leave);
     await q.locator('.pq-body').waitFor({state:'hidden'});
     assert.deepEqual(await state(),before);
     assert.deepEqual(await saved(key),bookmark,'quest changed the story bookmark');
     assert.deepEqual(await saved(clueKey),[1]);
     await p.reload({waitUntil:'domcontentloaded'});
     await use(p.locator('.place-go').filter({hasText:name}));
     assert.deepEqual(await state(),before,'Continue changed story history or inventory');
     await use(launch);
     // Only discovered clues persist. A student's evidence choices are private to that visit.
     assert.equal(await note.locator('h3').textContent(),title);
     assert.equal(await note.locator('.pq-evidence').getAttribute('aria-pressed'),'false');
     await use(leave);
     await follow(after);
     assert.equal((await saved(key)).h[hero].at,String(after));
     assert.deepEqual(await saved(clueKey),[1]);
     assert.deepEqual(issues,[]);
    }finally{await isolated.close();}
   });
   await page.close();
  }
  // One original adventure smoke test per game (not a complete playthrough).
  for(const [game,adv] of Object.entries({'milling-table':'angus-adventure','words-we-carry':'adventure','day-the-soldiers-came':'anne-adventure','what-the-box-remembers':'sam-adventure','world-war-one':'home-adventure'})){
   if(process.env.QA_GAME&&process.env.QA_GAME!==game)continue;
   const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e)));
   await check(profile.name+' '+game+' adventure opening',async()=>{
    await page.goto(base+'/'+game+'/'+adv+'/',{waitUntil:'domcontentloaded'});
    assert((await page.locator('body').innerText()).length>20);await page.locator('canvas').first().waitFor({state:'attached'});
    await page.locator('#bnew').click({timeout:20000});
    await page.waitForTimeout(500);
    assert(await page.locator('#cv').isVisible());
    await page.screenshot({timeout:25000,path:path.join(out,profile.name+'-'+game+'-adventure.png')});assert.equal(errors.length,0,errors.join('\n'));
   });await page.close();
  }
  // Also check the standalone preview with its real menus, deep links and
  // isolated local notes, keeping all requests on the local runner.
  for(const [game,ids] of Object.entries(games)){
   if(process.env.QA_GAME&&process.env.QA_GAME!==game)continue;
   const page=await context.newPage(),errs=[];
   page.on('pageerror',e=>errs.push(String(e.stack||e)));
   page.on('console',m=>{if(m.type()==='error')errs.push(m.text());});
   page.on('request',r=>{if(!r.url().startsWith(base)&&!r.url().startsWith('data:'))errs.push('external request');});
   await check(profile.name+' preview '+game,async()=>{
    const baseUrl=base+'/quest-preview/';
    await page.goto(baseUrl+'#'+game+'/'+ids.at(-1),{waitUntil:'domcontentloaded'});
    const sheet=page.locator('#sheet'),stage=sheet.locator('.pq-stage'),walk=sheet.locator('.pq-walk');
    const use=async el=>profile.touch?el.tap():el.click();
    await stage.waitFor({state:'visible'});
    assert.equal(await page.locator('#picker').inputValue(),String(ids.at(-1)));
    assert(await page.locator('#review').isVisible());
    assert.equal(await page.locator('#book option').count(),5);
    const num=Object.keys(games).indexOf(game);
    await page.locator('#book').selectOption(String((num+1)%5));
    await page.locator('#book').selectOption(String(num));
    for(const id of ids){
      if(profile.touch)await page.locator('#picker').selectOption(String(id));
      else await use(page.locator('#scenes button[data-scene="'+id+'"]'));
      assert.equal(new URL(page.url()).hash,'#'+game+'/'+id);
      assert.equal(await sheet.locator('h2').innerText(),await page.evaluate(id=>PERSPECTIVE_QUESTS[id].title,id));
      await use(walk);assert.equal(await walk.getAttribute('aria-pressed'),'true');
      assert(await stage.isVisible());
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      const arrow=sheet.locator('.pq-pad button[data-dir=up]');
      await use(arrow);
      assert(Number(await stage.getAttribute('data-z'))<110,'up button');
      await use(sheet.locator('.pq-home'));
      assert.equal(Number(await stage.getAttribute('data-z')),110);
      if(id===ids[0]){
       await stage.evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}));
       await page.screenshot({path:path.join(out,profile.name+'-'+game+'-web-preview.png')});
       await use(page.locator('#still'));
      }
      await use(sheet.locator('.pq-targets button').first());
      await page.waitForFunction(()=>document.querySelector('.pq-near').dataset.stop==='0');
      await use(sheet.locator('.pq-near'));
      assert.equal(await sheet.locator('.pq-note:visible').count(),1);
      await use(sheet.locator('.pq-talk'));
      await use(sheet.locator('.pq-ask').first());
      await use(sheet.locator('.pq-follow'));
      assert(await sheet.locator('.pq-think').isVisible());
    }
    await page.reload();
    await stage.waitFor({state:'visible'});
    assert.equal(await sheet.locator('.pq-note:visible').count(),1);
    assert.equal(await page.evaluate(()=>Object.keys(localStorage).filter(k=>k.startsWith('storygames-web-preview-5:')).length),ids.length);
    assert.deepEqual(errs,[]);
   });
   await page.close();
  }
  // Counts and first sheet titles from the original character, art and recipe lists.
  const teacherCases={
   "words-we-carry": {stories:5,art:[20,"How to make a split-scene painting"],recipe:[4,"Baked Lu’sknikn"]},
   "day-the-soldiers-came": {stories:4,art:[24,"How to make a split-scene painting"],recipe:[18,"Râpure"]},
   "milling-table": {stories:3,art:[15,"How to make a journey map"],recipe:[2,"Oatcakes"]},
   "what-the-box-remembers": {stories:3,art:[24,"How to make a split-scene painting"],recipe:[9,"Salt Cod Fish Cakes with Curry Mayonnaise"]},
   "world-war-one": {stories:4,art:[12,"How to make a journey map"],recipe:[6,"War Cake"]},
  };
  for(const [game,expected] of Object.entries(teacherCases)){
   if(process.env.QA_GAME&&process.env.QA_GAME!==game)continue;
   const page=await context.newPage(),errors=[];
   const label=profile.name+' '+game+' teachers ';
   const use=el=>profile.touch?el.tap():el.click();
   const shot=part=>page.screenshot({
    path:path.join(out,profile.name+'-'+game+'-teachers-'+part+'.png'),
    animations:'disabled',timeout:25000
   });
   const fits=async(root,part)=>{
    const [content,available]=await root.evaluate(el=>[el.scrollWidth,el.clientWidth]);
    assert(content<=available+1,part+' width '+content+' exceeds '+available);
   };
   const select=page.locator('select#game'),results=page.locator('#results');
   const showArea=async area=>{
    await use(page.locator('#area-'+area));
    assert.equal(await select.inputValue(),game);
    await fits(page.locator('html'),area);
   };
   page.on('pageerror',err=>errors.push(String(err.stack||err)));
   page.on('console',m=>{
    if(m.type()==='error'&&!/net::ERR_FAILED/.test(m.text()))errors.push(m.text());
   });
   await check(label+'home and character links',async()=>{
    await page.goto(base+'/',{waitUntil:'domcontentloaded'});
    await use(page.locator('a[href="#teachers"]').filter({hasText:'For teachers'}));
    await page.waitForURL(base+'/#teachers');
    await use(page.locator('#teachers a[href="teachers/"]'));
    await page.waitForURL(url=>url.origin===base&&url.pathname==='/teachers/');
    await select.selectOption(game);
    await showArea('characters');
    const stories=results.locator('.story');
    await stories.first().waitFor();
    assert.equal(await stories.count(),expected.stories);
    const scenes=[];
    for(const story of await stories.all()){
     const play=story.locator('a.play[href]');
     assert((await play.evaluate(el=>el.href)).startsWith(base+'/'+game+'/#character='));
     const previews=await story.locator('a.preview[href]').evaluateAll(links=>links.map(el=>el.href));
     assert(previews.length>0,'missing preview for a character');
     scenes.push(...previews);
    }
    assert.deepEqual(scenes.sort(),games[game].map(id=>base+'/quest-preview/#'+game+'/'+id).sort());
    await shot('characters');
   });
   for(const [kind,area] of [['art','art'],['recipe','recipes']]){
    const viewer=page.locator('dialog#viewer'),dismiss=viewer.locator('button#dismiss');
    await check(label+area+' and original sheet',async()=>{
     await showArea(area);
     const [count,title]=expected[kind],cards=results.locator('.resource[data-kind="'+kind+'"]');
     await cards.first().waitFor();
     assert.equal(await cards.count(),count);
     assert.equal(await cards.locator('button.open').count(),count);
     await use(cards.first().locator('button.open'));
     await viewer.waitFor();
     const source=page.frameLocator('iframe#source'),heading=source.locator('.sheet h1');
     await heading.waitFor();
     assert.equal((await heading.textContent()).trim(),title);
     assert.equal(await heading.evaluate(el=>el.ownerDocument.location.pathname),'/'+game+'/');
     await fits(viewer,kind+' dialog');
     await fits(source.locator('html'),kind+' sheet');
     if(kind==='recipe'){
      const versions=source.locator('.sheet .freerow');
      const gf=versions.getByRole('button',{name:'Gluten-free',exact:true});
      assert.equal(await versions.locator('button').count(),4);
      await use(gf);
      assert.equal(await source.locator('.sheet .freebox h2').innerText(),'Gluten-free version');
      assert.equal(await gf.getAttribute('aria-pressed'),'true');
      await fits(source.locator('html'),'recipe version');
     }
     await shot(kind);
     await use(dismiss);
     await viewer.waitFor({state:'hidden'});
     assert.equal(await cards.count(),count);
    });
    if(await viewer.isVisible())await page.keyboard.press('Escape');
   }
   await check(label+'handouts and errors',async()=>{
    await showArea('handouts');
    const links=results.locator('.handout a[href],a.handout[href]');
    await links.first().waitFor();
    const urls=await links.evaluateAll(items=>items.map(a=>a.href));
    assert.equal(urls.length,8);
    assert.equal(new Set(urls).size,urls.length);
    for(const href of urls)assert(href.startsWith(base+'/')||href.startsWith('https://docs.google.com/'),href);
    await shot('handouts');
    assert.equal(errors.length,0,errors.join('\n'));
   });
   await page.close();
  }
  // Follow the actual teacher links, isolated from earlier map and quest bookmarks.
  for(const game of Object.keys(games)){
   if(process.env.QA_GAME&&process.env.QA_GAME!==game)continue;
   const label=profile.name+' '+game+' character links ';
   const student=await browser.newContext({
    viewport:{width:profile.width,height:profile.height},hasTouch:profile.touch,
    isMobile:profile.touch,deviceScaleFactor:1,serviceWorkers:'block'
   });
   try{
    student.setDefaultTimeout(9000);
    await student.route('**/*',r=>r.request().url().startsWith(base+'/')?r.continue():r.abort());
    const use=el=>profile.touch?el.tap():el.click();
    const visit=async url=>{
     const page=await student.newPage();
     await page.goto(url,{waitUntil:'domcontentloaded'});
     return page;
    };
    const errors=[];
    student.on('page',page=>page.on('pageerror',e=>errors.push(String(e.stack||e))));
    const url=base+'/'+game+'/#character=';
    let roles=[],links=[];
    await check(label+'unknown role opens original home',async()=>{
     const home=await visit(url+'constructor');
     roles=await home.evaluate(()=>Object.entries(HEROES).map(([key,{name,start}])=>({key,name,start})));
     await home.locator('.hp-play').waitFor({state:'visible'});
     assert.equal(await home.locator('.class-start:visible').count(),0);
     await home.close();
    });
    await check(label+'one teacher card per role',async()=>{
     const teacher=await visit(base+'/teachers/');
     await teacher.locator('select#game').selectOption(game);
     await use(teacher.locator('#area-characters'));
     const cards=teacher.locator('#results .story');
     await cards.first().waitFor();
     links=await cards.evaluateAll(items=>items.map(card=>({
      heading:card.querySelector('h2').innerText,href:card.querySelector('a.play').href
     })));
     await teacher.close();
     assert.deepEqual(links.map(l=>l.href).sort(),roles.map(r=>url+r.key).sort());
    });
    // Start passage 1 last so the saved-place test cannot affect the other roles.
    roles.sort((a,b)=>Number(b.start)-Number(a.start));
    for(const {key,name,start} of roles){
     await check(label+key,async()=>{
      const link=links.find(l=>l.href===url+key);
      assert(link&&link.heading.includes(name),'wrong teacher card for '+name);
      const page=await visit(link.href);
      const button=page.locator('.class-start');
      await button.waitFor({state:'visible'});
      assert((await button.innerText()).includes(name),'wrong start button for '+name);
      await use(button);
      assert.equal(await page.evaluate(()=>current),start);
      if(start==='1'){
       const next=await page.evaluate(()=>String(STORY[current].c[0][1]));
       await use(page.locator('.sheet > .choices button.choice').first());
       assert.equal(await page.evaluate(()=>current),next);
       await page.close();
       const again=await visit(link.href);
       const resume=again.locator('.placebox button.primary');
       const begin=again.locator('.class-start');
       if(await begin.isVisible())await use(begin);
       await resume.waitFor({state:'visible'});
       assert((await again.locator('.sheet h1').innerText()).includes(name));
       assert.equal(await again.evaluate(k=>placeLive(k)?.at,key),next);
       await use(resume);
       assert.deepEqual(await again.evaluate(()=>[current,trail]),[next,[start]]);
       await again.close();
      }else await page.close();
     });
    }
    await check(label+'no page errors',async()=>assert.deepEqual(errors,[]));
   }finally{await student.close();}
  }
  for(const [game,ids] of Object.entries(games)){
   if(process.env.QA_GAME&&process.env.QA_GAME!==game)continue;
   const use=el=>profile.touch?el.tap():el.click();
   const label=profile.name+' '+game+' ';
   await check(label+'copy or select a public student link and print pair question',async()=>{
    const p=await context.newPage();
    await p.addInitScript(()=>{
     Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>{if(window.blockCopy)throw Error('blocked');window.copiedLink=s;}}});
    });
    await p.goto(base+'/teachers/');
    await p.locator('#game').selectOption(game);
    const card=p.locator('.story').first();
    const url=await card.locator('.play').evaluate(a=>a.href);
    await use(card.locator('.copy-link'));
    assert.equal(await p.evaluate(()=>window.copiedLink),url);
    await p.evaluate(()=>{window.blockCopy=true;});
    await use(card.locator('.copy-link'));
    const field=card.locator('.share-link');
    await field.waitFor({state:'visible'});
    assert.equal(await field.inputValue(),url);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    await use(p.locator('#pairbox summary'));
    await use(p.locator('#pairs button').first());
    await p.emulateMedia({media:'print'});
    await p.evaluate(()=>window.dispatchEvent(new Event('beforeprint')));
    const question=await p.locator('#printprompt').textContent();
    assert(question.length>20 && question===(await p.locator('#pairprompt').textContent()));
    assert(await p.locator('#printprompt').isVisible());
    assert.equal(await p.locator('.story').count(),2);
    await p.close();
   });
   await check(label+'blocked storage keeps clues this visit, original story still works',async()=>{
    const p=await context.newPage();
    await p.addInitScript(()=>Object.defineProperty(window,'localStorage',{get(){throw new DOMException('denied','SecurityError')}}));
    await p.goto(base+'/'+game+'/');
    await p.evaluate(i=>go(String(i),false),ids[0]);
    const q=p.locator('.pq-card');
    await q.scrollIntoViewIfNeeded();
    await p.screenshot({path:path.join(out,profile.name+'-'+game+'-in-story.png')});
    await use(q.locator('.pq-launch'));
    await use(q.locator('.pq-clues button').first());
    await use(q.getByRole('button',{name:'Return to the story',exact:true}));
    assert(await q.locator('.pq-launch').evaluate(x=>x===document.activeElement));
    await use(q.locator('.pq-launch'));
    assert.equal(await q.locator('.pq-note:visible').count(),1);
    await use(q.locator('.pq-launch'));
    assert.equal(await p.evaluate(()=>Number(current)),ids[0]);
    await p.close();
   });
  }
  await context.close();
 }
 await browser.close();
 fs.writeFileSync(path.join(out,'results-'+process.env.QA_GAME+'.json'),JSON.stringify({passed:count,failed:failures.length,failures},null,2));
 console.log('Browser checks: '+count+' passed, '+failures.length+' failed.');
 if(failures.length)process.exitCode=1;
})().catch(e=>{console.error(e);process.exit(1)});

