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
  context.setDefaultTimeout(3500);
  // No class records, analytics, or other external requests.
  await context.route('**/*',r=>r.request().url().startsWith(base)||r.request().url().startsWith('data:')?r.continue():r.abort());
  for(const [game,ids] of Object.entries(games)){
   const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e.stack||e)));
   await check(profile.name+' '+game+' initial page',async()=>{
    await page.goto(base+'/'+game+'/',{waitUntil:'domcontentloaded'});
    await page.locator('body').waitFor();assert((await page.locator('body').innerText()).length>100);
    await page.screenshot({path:path.join(out,profile.name+'-'+game+'-opening.png')});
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
     await stage.screenshot({path:path.join(out,profile.name+'-'+game+'-'+id+'.png')});
     // Ensure all three touch targets fit in the canvas and don't overlap.
     for(const angle of [0,1,2,-1,-2]){
      if(angle===0){}else if(angle>0){await q.getByRole('button',{name:'Look right',exact:true}).click();}
      else if(angle===-1){await q.getByRole('button',{name:'Centre view'}).click();await q.getByRole('button',{name:'Look left',exact:true}).click();}
      else await q.getByRole('button',{name:'Look left',exact:true}).click();
      const bounds=await q.locator('.pq-marker').evaluateAll(nodes=>nodes.map(n=>{const r=n.getBoundingClientRect();return{x:r.x,y:r.y,w:r.width,h:r.height};}));
      const sr=await stage.boundingBox();assert.equal(bounds.length,3);
      bounds.forEach(b=>assert(b.x>=sr.x-1&&b.y>=sr.y-1&&b.x+b.w<=sr.x+sr.width+1&&b.y+b.h<=sr.y+sr.height+1,'marker clipped'));
      for(let i=1;i<bounds.length;i++)assert(bounds[i-1].x+bounds[i-1].w<=bounds[i].x+1,'markers overlap');
     }
     await q.getByRole('button',{name:'Centre view'}).click();
     const markers=q.locator('.pq-marker');if(profile.touch)await markers.nth(0).tap();else await markers.nth(0).click();
     await q.getByRole('button',{name:'Text view',exact:true}).click();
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
    });
   }
   await check(profile.name+' '+game+' reload persistence',async()=>{
    await page.reload();await page.evaluate(id=>go(String(id),false),ids[0]);
    await page.getByRole('button',{name:'Enter the 3D scene',exact:true}).click();
    assert.equal(await page.locator('.pq-note:visible').count(),3);
    assert.equal(errors.length,0,errors.join('\n'));
   });
   await page.close();
  }
  // One original adventure smoke test per game (not a complete playthrough).
  for(const [game,adv] of Object.entries({'milling-table':'angus-adventure','words-we-carry':'adventure','day-the-soldiers-came':'anne-adventure','what-the-box-remembers':'sam-adventure','world-war-one':'home-adventure'})){
   const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e)));
   await check(profile.name+' '+game+' adventure opening',async()=>{
    await page.goto(base+'/'+game+'/'+adv+'/',{waitUntil:'domcontentloaded'});
    assert((await page.locator('body').innerText()).length>20);await page.locator('canvas').first().waitFor({state:'attached'});
    await page.screenshot({path:path.join(out,profile.name+'-'+game+'-adventure.png')});assert.equal(errors.length,0,errors.join('\n'));
   });await page.close();
  }
  await context.close();
 }
 await browser.close();
 fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({passed:count,failed:failures.length,failures},null,2));
 console.log('Browser checks: '+count+' passed, '+failures.length+' failed.');
 if(failures.length)process.exitCode=1;
})().catch(e=>{console.error(e);process.exit(1)});
