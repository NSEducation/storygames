// Run against the checked-out release files served only on localhost:8765.
// review-original/ is a second checkout of the baseline commit.
'use strict';
const {chromium}=require('playwright');
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const base='http://127.0.0.1:8765/',out='qa-output';
fs.mkdirSync(out,{recursive:true});
const games={
 'day-the-soldiers-came':['anne','pierre','muin','emile'],
 'milling-table':['kirsty','angus','mary'],
 'words-we-carry':['chickadee','lizzie','frank','theresa','muin'],
 'world-war-one':['vimy','somme','nurse','home'],
 'what-the-box-remembers':['sam','isaac','ruth']
};
const profiles={chromebook:{width:1366,height:768},phone:{width:390,height:844}};
const selected=process.env.QA_GAME?[process.env.QA_GAME]:Object.keys(games);
const compare=process.env.QA_COMPARE!=='0';
const reports=[],failures=[];
const save=(stem,data)=>fs.writeFileSync(path.join(out,stem),data);
const frame=page=>page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true)))));
const openURL=async(page,url)=>{
 assert(url.startsWith(base));
 const response=await page.goto(url,{waitUntil:'domcontentloaded'});
 assert.equal(response.status(),200,url);
 await page.waitForFunction(()=>window.__gp&&window.__gp.rooms().length>0);
};
async function newGame(page,touch){
 const play=page.locator('#bnew');
 await play.waitFor();
 await page.evaluate(()=>window.__gp.motion(false));
 if(touch)await play.tap();else await play.click();
 // Some title cards install the new room at 380ms. Finish the card only
 // after that point. Dismiss narrative paragraphs but never select an answer.
 await page.waitForTimeout(450);
 await page.waitForFunction(()=>{
  const gp=window.__gp;
  if(gp.carding()){gp.card();return false;}
  if(gp.msg()!==null){gp.dismiss();return false;}
  return document.querySelector('#title').style.display==='none' && gp.idle() && gp.S().f['st_'+gp.scene()];
 },null,{polling:55,timeout:22000});
 await frame(page);
 return page.evaluate(()=>{
  const g=window.__gp,s=g.S();
  return {scene:g.scene(),room:g.room(),score:s.score,inventory:[...s.inv],rooms:g.rooms()};
 });
}
// Sample browser screenshots, with no preserveDrawingBuffer override or fake GL.
async function pixels(page,shot){
 return page.evaluate(async png=>{
  const img=new Image();img.src='data:image/png;base64,'+png;await img.decode();
  const c=document.createElement('canvas');c.width=64;c.height=36;
  const g=c.getContext('2d');g.drawImage(img,0,0,64,36);
  const d=g.getImageData(0,0,64,36).data,values=[],tones=new Set();
  // Exclude the camera controls at the top.
  for(let i=4*64*7;i<d.length;i+=4){
   tones.add((d[i]>>3)*1024+(d[i+1]>>3)*32+(d[i+2]>>3));
   values.push(d[i],d[i+1],d[i+2]);
  }
  return {tones:tones.size,values};
 },shot.toString('base64'));
}
async function spatial(page){
 const data=await page.evaluate(()=>{
  const c=document.querySelector('#world'),gl=c?.getContext('webgl');
  if(!gl||gl.isContextLost())throw Error('WebGL context missing or lost');
  const rect=c.getBoundingClientRect(),style=getComputedStyle(c);
  return {width:c.width,height:c.height,cssW:rect.width,cssH:rect.height,
   shown:document.querySelector('#screen').classList.contains('spatial') &&
    style.display!=='none'&&style.visibility==='visible'&&+style.opacity>0,
   glError:gl.getError()};
 });
 assert(data.shown&&data.cssW>220&&data.cssH>110,'3D canvas is not visible '+JSON.stringify(data));
 assert(data.width>=320&&data.height>=185,'3D canvas too small');
 assert.equal(data.glError,0,'WebGL opening error');
 return data;
}
async function screenshot(page,selector,label){
 const shot=await page.locator(selector).screenshot({timeout:18000});
 save(label+'.png',shot);
 return shot;
}
// Runs solely inside a disposable test copy in memory, after the real page
// has passed the click and 3D camera checks. No hooks ship with the game.
function roomProbe(){
 const canvas=document.querySelector('#world'),gl=canvas.getContext('webgl');
 if(!gl||!world||!spatial)throw Error('3D disabled on room probe');
 const ids=Object.keys(ROOMS),rows=[],cols=4,tw=252,th=150,caption=21;
 const panel=document.createElement('canvas');
 panel.width=tw*cols;panel.height=Math.ceil(ids.length/cols)*(th+caption);
 const grid=panel.getContext('2d',{willReadFrequently:true});
 grid.fillStyle='#212734';grid.fillRect(0,0,panel.width,panel.height);
 grid.fillStyle='white';grid.font='13px sans-serif';
 mode='play';document.querySelector('#title').style.display='none';fit();
 window.__gp.motion(false);
 // Keep probe costs predictable under software WebGL. The normal opening
 // tests above use the real, uncapped desktop and phone canvas dimensions.
 canvas.style.width='500px';canvas.style.height='297px';
 for(const [n,id] of ids.entries()){
  const sc=Object.values(SCENES).find(scene=>scene.room===id);
  try{
   S=newState();
   S.scene=sc?.id||S.scene;S.room=id;
   if(sc?.setup)sc.setup();
   const pos=sc?.at||[160,168,'down'];
   enterRoom(id,pos[0],pos[1],pos[2]||'down');
   if(room.id!==id)throw Error('unexpected room '+room.id);
   world.center();tNow+=1;tAmb+=.5;
   world.paint();
   const err=gl.getError();
   if(err||gl.isContextLost())throw Error('GL error '+err);
   const x=n%cols*tw,y=Math.floor(n/cols)*(th+caption);
   grid.drawImage(canvas,x,y,tw,th);
   const pixels=grid.getImageData(x,y,tw,th).data;
   const colors=new Set();
   for(let i=0;i<pixels.length;i+=4*23)colors.add(pixels[i]*65536+pixels[i+1]*256+pixels[i+2]);
   if(colors.size<4)throw Error('blank frame ('+colors.size+' colors)');
   grid.fillText(id,x+5,y+th+15);
   rows.push({id,scene:sc?.id||null,colors:colors.size});
  }catch(e){throw Error(HERO+' / '+id+' / '+(sc?.id||'cutaway')+' '+(e.stack||e));}
 }
 mode='title';
 return {rows,sheet:panel.toDataURL('image/jpeg',.86).split(',')[1]};
}
async function allRooms(page,url,label,expected){
 await page.route(url,async route=>{
  const source=await route.fetch({maxRedirects:0});
  assert.equal(source.status(),200);
  const original=await source.text(),mark='window.__gp={';
  assert.equal(original.split(mark).length,2,'test entry not found');
  const html=original.replace(mark,()=> 'window.__testRooms='+roomProbe.toString()+';\n'+mark);
  await route.fulfill({response:source,body:html});
 });
 await openURL(page,url);
 const {rows,sheet}=await page.evaluate(()=>window.__testRooms());
 save(label+'-rooms.jpg',Buffer.from(sheet,'base64'));
 assert.deepEqual(rows.map(r=>r.id),expected);
 return rows;
}
async function run(browser,game,person,profile,baseline){
 const folder=person==='lizzie'?'adventure':person+'-adventure',touch=profile==='phone';
 const phase=baseline?'before':'after',label=[profile,game,person,phase].join('-');
 const url=base+(baseline?'review-original/':'')+game+'/'+folder+'/';
 const context=await browser.newContext({viewport:profiles[profile],hasTouch:touch,isMobile:touch,deviceScaleFactor:1,reducedMotion:'reduce',serviceWorkers:'block'});
 const events=[],blocked=new Set(),report={label,game,person,profile,phase};
 reports.push(report);
 await context.route('**/*',route=>{
  const url=route.request().url();
  if(url.startsWith(base)||/^(blob|data):/.test(url))return route.continue();
  blocked.add(url);return route.abort();
 });
 const page=await context.newPage();
 page.setDefaultTimeout(12000);
 const use=selector=>touch?page.locator(selector).tap():page.locator(selector).click();
 page.on('pageerror',e=>events.push(String(e.stack||e)));
 page.on('console',m=>{
  if(m.type()==='error'&&!blocked.has(m.location().url))events.push(m.text().slice(0,420));
 });
 const healthy=()=>assert.deepEqual(events,[],'page errors '+events.slice(0,2).join(' / '));
 try{
  await openURL(page,url);
  report.start=await newGame(page,touch);
  if(person==='sam')assert.equal(report.start.room,'tavern');
  const old=reports.find(r=>r.game===game&&r.person===person&&r.phase==='before');
  if(!baseline&&old)assert.deepEqual(report.start,old.start,'story start or rooms changed');
  healthy();
  if(!baseline)report.canvas=await spatial(page);
  const initial=await screenshot(page,baseline?'#screen':'#world',label+'-opening');
  if(baseline){healthy();return;}
  const first=await pixels(page,initial);
  assert(first.tones>14,'flat or blank 3D opening');
  report.tones=first.tones;
  await page.screenshot({path:path.join(out,label+'-game.png')});
  const progress=()=>page.evaluate(()=>{
   const g=window.__gp,s=g.S();
   return [g.scene(),g.room(),s.score,[...s.inv],g.hero()];
  });
  const original=await progress();
  await use('#camera [data-turn="1"]');await frame(page);
  const turned=await screenshot(page,'#world',label+'-turned');
  const second=await pixels(page,turned);
  const changed=first.values.filter((v,i)=>Math.abs(v-second.values[i])>9).length;
  report.rotatedFraction=changed/first.values.length;
  assert(report.rotatedFraction>.025&&second.tones>14,'camera did not change the 3D view');
  await use('#dimension');
  await page.locator('#screen:not(.spatial) #cv').waitFor();
  await use('#dimension');await frame(page);
  await spatial(page);
  assert.deepEqual(await progress(),original,'changed player state when toggling views');
  await use('#bar [data-v="inv"]');
  await page.locator('#ov.show #box :is([data-a="x"],[data-a="ok"])').waitFor();
  assert(await page.evaluate(()=>!!window.__gp.dlg()),'bag did not open');
  await use('#box :is([data-a="x"],[data-a="ok"])');
  await page.locator('#ov.show').waitFor({state:'hidden'});
  assert.deepEqual(await progress(),original,'changed player state when opening the bag');
  report.inventoryOK=true;
  if(person==='sam'){
   // Exercise the exact room from the report, using the projected 3D target.
   await use('#bar [data-v="look"]');
   const hit=await page.evaluate(()=>window.__aud.tapPoint('notice'));
   assert(hit?.pt,'notice unreachable '+JSON.stringify(hit));
   const b=await page.locator('#cv').boundingBox();
   const x=b.x+hit.pt[0]*b.width/320,y=b.y+hit.pt[1]*b.height/190;
   if(touch)await page.touchscreen.tap(x,y);else await page.mouse.click(x,y);
   await page.locator('#ov.show #box').waitFor();
   assert.match(await page.locator('#box').innerText(),/promise of freedom/i,'notice opened wrong detail');
   await page.screenshot({path:path.join(out,label+'-tavern-notice.png')});
   report.noticeOK=true;
  }
  healthy();
  if(!touch)report.roomFrames=await allRooms(page,url,label,report.start.rooms);
  healthy();
 }catch(e){
  try{await page.screenshot({path:path.join(out,label+'-error.png'),timeout:3000});}catch{}
  if(events.length)console.error('Page errors',events.slice(0,5));
  throw e;
 }finally{await context.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-webgl','--ignore-gpu-blocklist','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
  for(const game of selected){
   assert(Object.hasOwn(games,game),'Unknown game '+game);
   for(const person of games[game]){
    for(const [profile,baseline] of [...(compare?[['chromebook',true]]:[]),['chromebook',false],['phone',false]]){
     const label=[game,person,profile,baseline?'baseline':'candidate'].join(' ');
     console.log('Testing',label);
     try{await run(browser,game,person,profile,baseline);}
     catch(e){failures.push({label,error:String(e.stack||e)});console.error('FAIL',label,e);throw e;}
     console.log('PASS',label);
    }
   }
  }
 }finally{
  const starts=reports.filter(r=>r.inventoryOK).length;
  const rooms=reports.reduce((n,r)=>n+(r.roomFrames?.length||0),0);
  save('results-'+selected.join('-')+'.json',JSON.stringify({failures,starts,rooms,reports},null,2));
  console.log('Adventure checks:',starts,'playable 3D openings,',rooms,'WebGL room renders,',failures.length,'failed.');
  await browser.close();
 }
})().catch(e=>{console.error(String(e.message||e));process.exitCode=1;});
