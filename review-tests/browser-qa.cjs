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
  await context.close();
 }
 await browser.close();
 fs.writeFileSync(path.join(out,'results-'+process.env.QA_GAME+'.json'),JSON.stringify({passed:count,failed:failures.length,failures},null,2));
 console.log('Browser checks: '+count+' passed, '+failures.length+' failed.');
 if(failures.length)process.exitCode=1;
})().catch(e=>{console.error(e);process.exit(1)});

