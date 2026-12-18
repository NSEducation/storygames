// Serve the repository on 127.0.0.1:8765. QA_GAME selects one game.
// QA_COMPARE=1 requires /review-original/<game>/. Default auto-detects it.
// QA_FOLIO=1 requires the magnifier in every opening. The candidate also needs
// a distinct portrait per character in the chooser, introduction and dialog.
// No game files are written.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const base='http://127.0.0.1:8765',out='qa-output';
fs.mkdirSync(out,{recursive:true});
const games={
 'day-the-soldiers-came':{heroes:['anne','pierre','qalipu','emile'],adventure:'anne-adventure',ending:42,scenes:454},
 'milling-table':{heroes:['kirsty','angus','mary'],adventure:'angus-adventure',ending:51,scenes:117},
 'words-we-carry':{heroes:['chickadee','lizzie','frank','theresa','muin'],adventure:'adventure',ending:100,scenes:292},
 'world-war-one':{heroes:['vimy','somme','nurse','home'],adventure:'home-adventure',ending:49,scenes:200},
 'what-the-box-remembers':{heroes:['sam','isaac','ruth'],adventure:'sam-adventure',ending:21,scenes:145}
};
const profiles=[{name:'chromebook',width:1366,height:768,touch:false},{name:'phone',width:390,height:844,touch:true}];
const selected=process.env.QA_GAME?[process.env.QA_GAME]:Object.keys(games);
const failures=[],reports=[];
let count=0;
async function check(label,fn){
 try{const result=await fn();count++;console.log('PASS',label);return result;}
 catch(e){failures.push({label,error:String(e.stack||e)});console.error('FAIL',label,e);}
}
async function exists(url){
 assert(url.startsWith(base+'/'));
 const response=await fetch(url+'index.html',{method:'HEAD',redirect:'manual'});
 if(response.status===404)return false;
 assert.equal(response.status,200,url);
 return true;
}
const frames=page=>page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))));
const use=(el,touch)=>touch?el.tap():el.click();
const activate=(el,touch)=>touch?el.tap():el.press('Enter');
const center=el=>el.evaluate(e=>e.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'}));

// Draw the same SVG as the renderer, including the painted alternatives and its
// existing clothing-label filter. Keep both the full and the active multisets.
// Run this last on a disposable page so it cannot seed any student bookmarks.
function inventory(){
 const rows={},saved=document.createDocumentFragment();
 while(sheet.firstChild)saved.append(sheet.firstChild);
 try{
  for(const id of Object.keys(STORY)){
   const source=SCENE_IMG[id]?sceneImgSVG(id):ART.forPassage(Number(id));
   const picture=gamePicture(source,id);
   sheet.replaceChildren(picture);
   window.thinTips29(id);
   const svg=picture.querySelector('svg.art');
   if(!svg?.getAttribute('aria-label')?.trim()||!svg.querySelector('path,rect,image,polygon,circle'))
    throw Error('Missing illustration or description in passage '+id);
   if(/\b(?:NaN|Infinity)\b/.test(source))throw Error('Invalid SVG coordinates in passage '+id);
   const labels=attr=>Array.from(svg.querySelectorAll('['+attr+']'),el=>el.getAttribute(attr)).sort();
   const active=labels('data-tip'),off=labels('data-tip-off');
   if([...active,...off].some(t=>!t.split('|')[0].trim()))throw Error('Empty label in passage '+id);
   rows[id]={active,off,figures:svg.querySelectorAll('[data-art-cast]').length};
  }
 }finally{sheet.replaceChildren(saved);}
 return rows;
}
function missing(original,candidate){
 const available=new Map();
 for(const name of candidate)available.set(name,1+(available.get(name)||0));
 return original.filter(name=>{
  const n=available.get(name);
  if(!n)return true;
  available.set(name,n-1);return false;
 });
}
function compareScenes(before,after,report){
 const changes=[],totals={scenes:Object.keys(after).length,active:0,all:0,added:0,removed:0,figures:0,withFigures:0};
 report.sceneTotals=totals;report.changes=changes;
 if(before)assert.deepEqual(Object.keys(after).sort(),Object.keys(before).sort(),'story passage IDs changed');
 for(const [id,next] of Object.entries(after)){
  const allNext=[...next.active,...next.off];
  totals.active+=next.active.length;totals.all+=allNext.length;
  if(next.figures){totals.figures+=next.figures;totals.withFigures++;}
  if(!before)continue;
  const prev=before[id],allPrev=[...prev.active,...prev.off];
  const removed=missing(allPrev,allNext),lostActive=missing(prev.active,next.active);
  const added=missing(allNext,allPrev),newActive=missing(next.active,prev.active);
  totals.added+=added.length;totals.removed+=removed.length;
  if(removed.length||lostActive.length||added.length||newActive.length)
   changes.push({id,removed,lostActive,added,newActive});
 }
 const lost=changes.filter(c=>c.removed.length||c.lostActive.length);
 assert.equal(lost.length,0,'Original labels lost or disabled in passages '+lost.map(c=>c.id).join(', '));
}

// Hit test actual painted points. A group's bounding-box centre can be transparent,
// hidden by another person, or an unrelated tappable bird.
function labelPoint(svg){
 const box=svg.getBoundingClientRect();
 const hit=(x,y)=>{
  const node=document.elementFromPoint(x,y);
  return !node||node.closest('.chick,.glint,.critter')?null:node.closest('.art [data-tip]');
 };
 let best=null;
 const spots=[[0,0],[3,0],[-3,0],[0,3],[0,-3],[6,0],[-6,0],[0,6],[0,-6]];
 for(const item of svg.querySelectorAll('[data-tip]')){
  const r=item.getBoundingClientRect();
  const x1=Math.max(box.left,r.left,1),x2=Math.min(box.right,r.right,innerWidth-1);
  const y1=Math.max(box.top,r.top,1),y2=Math.min(box.bottom,r.bottom,innerHeight-1);
  if(x1>=x2||y1>=y2)continue;
  for(const fx of [.5,.25,.75,.1,.9])for(const fy of [.5,.25,.75,.1,.9]){
   const x=Math.round(x1+fx*(x2-x1)),y=Math.round(y1+fy*(y2-y1));
   if(hit(x,y)!==item)continue;
   const score=spots.filter(([dx,dy])=>hit(x+dx,y+dy)===item).length;
   if(!best||score>best.score)best={x,y,score,label:item.getAttribute('data-tip')};
   if(score===spots.length)return best;
  }
 }
 return best;
}
async function tryLabel(page,svg,touch){
 if(!touch)await page.mouse.move(1,1);
 await center(svg);await frames(page);
 const point=await svg.evaluate(labelPoint);
 if(!point)return null;
 const {x,y,label}=point;
 if(touch)await page.touchscreen.tap(x,y);else await page.mouse.move(x,y);
 const tip=page.locator('#looktip[role=tooltip]');
 await tip.waitFor({state:'visible',timeout:2500});
 const [name,note='']=label.split('|');
 assert.deepEqual(await tip.evaluate(el=>[el.querySelector('strong')?.textContent,el.querySelector('span')?.textContent||'']),[name,note]);
 const rect=await tip.boundingBox();
 assert(rect.x>=0&&rect.x+rect.width<=page.viewportSize().width+1,'label clipped horizontally');
 if(touch)await page.touchscreen.tap(x,y);else await page.mouse.move(1,1);
 await tip.waitFor({state:'hidden',timeout:2500});
 return name;
}

const storyState=page=>page.evaluate(()=>({
  at:current,history:trail,bookmark:localStorage.getItem(PLACE.key),
  story:document.querySelector('.sheet > .story').textContent,
  choices:[...document.querySelectorAll('.sheet > .choices button')].map(b=>b.textContent)
}));
async function checkFolio(page,svg,touch,shot,required){
 const open=page.locator('.folio-open');
 if(!await open.count()){assert(!required,'missing magnifier control');return false;}
 const original=await storyState(page);
 const labels=await svg.locator('[data-tip],[data-tip-off]').evaluateAll(items=>
  [...new Set(items.map(e=>e.getAttribute('data-tip')||e.getAttribute('data-tip-off')))]);
 await activate(open,touch);
 const dialog=page.locator('dialog.folio[open]'),art=dialog.locator('.folio-canvas svg.art');
 await art.waitFor();
 const width=()=>art.evaluate(el=>el.getBoundingClientRect().width);
 const start=await width();
 assert(start>100,'magnified scene has no visible width');
 assert.equal(await art.getAttribute('aria-label'),await svg.getAttribute('aria-label'));
 const board=dialog.locator('.folio-canvas');
 await activate(dialog.locator('.folio-zoom-in'),touch);await frames(page);
 const enlarged=await width();
 assert(enlarged>start+1,'Zoom in did not enlarge the illustration');
 await activate(dialog.locator('.folio-zoom-out'),touch);await frames(page);
 assert(await width()<enlarged-1,'Zoom out did not shrink the illustration');
 if(!touch){
  await board.press('=');await frames(page);
  assert(await width()>start+1,'keyboard zoom in');
  await board.press('-');await frames(page);
  assert(Math.abs(await width()-start)<2,'keyboard zoom out');
 }
 const buttons=dialog.locator('.folio-tip');
 if(labels.length||await buttons.count()){
  await buttons.first().waitFor();
  const listed=await buttons.allTextContents();
  assert.deepEqual(missing(labels.map(t=>t.split('|')[0]),listed),[],'missing magnifier labels');
  await activate(buttons.first(),touch);
  assert.equal(await buttons.first().getAttribute('aria-pressed'),'true');
  assert.equal(await dialog.locator('.folio-text p strong').textContent(),listed[0]);
  assert(await art.locator('.folio-hit').count()>0,'no highlighted artwork for selected label');
 }
 await shot('folio');
 await activate(dialog.locator('.folio-fit'),touch);
 assert.equal(await dialog.locator('.folio-level').textContent(),'100%');
 assert.equal(await dialog.locator('.folio-tip[aria-pressed=true]').count(),0);
 await activate(dialog.locator('.folio-close'),touch);
 await dialog.waitFor({state:'hidden'});
 await page.waitForFunction(()=>document.activeElement?.classList.contains('folio-open'));
 assert.deepEqual(await storyState(page),original,'magnifier changed story progress');
 assert(await svg.isVisible(),'original illustration did not return');
 return true;
}

// Sample decoded pixels, rather than hashing the markup or the character's name.
// This catches a blank image, repeated artwork, and swapped button/image keys.
async function portrait(parent,key){
 const img=parent.locator('img.cast-print');
 await img.waitFor();
 assert.equal(await img.getAttribute('data-character'),key,'wrong portrait key');
 const result=await img.evaluate(async el=>{
  await el.decode();
  const rect=el.getBoundingClientRect();
  const cv=document.createElement('canvas');
  cv.width=cv.height=24;
  const ctx=cv.getContext('2d');
  ctx.drawImage(el,0,0,24,24);
  const rgba=ctx.getImageData(0,0,24,24).data;
  const digest=await crypto.subtle.digest('SHA-256',rgba);
  return {
   width:rect.width,height:rect.height,
   fits:rect.left>=-1&&rect.right<=innerWidth+1,
   local:el.currentSrc.startsWith('data:image/'),
   colours:new Set(new Uint32Array(rgba.buffer)).size,
   hash:Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('')
  };
 });
 assert(result.local,'portrait has a new file dependency');
 assert(result.width>24&&result.height>24&&result.fits,'missing or clipped portrait');
 assert(result.colours>12,'blank portrait');
 return result;
}

async function checkPortrait(page,key,intro,touch,shot){
 const before=await storyState(page);
 const trigger=intro.locator('button:has(img.cast-print)');
 const preview=await portrait(trigger,key);
 await activate(trigger,touch);
 const modal=page.locator('dialog.cast-view[open]');
 await modal.waitFor();await frames(page);
 const large=await portrait(modal,key);
 const close=modal.locator('button.cast-close');
 await close.waitFor();
 await shot(key+'-portrait');
 assert.equal(large.hash,preview.hash,'dialog changed the character image');
 assert(large.width>preview.width&&large.height>preview.height,'portrait did not enlarge');
 assert(await modal.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'portrait dialog overflow');
 if(touch)await close.tap();else await page.keyboard.press('Escape');
 await modal.waitFor({state:'hidden'});
 if(!touch)await page.waitForFunction(()=>document.activeElement?.closest('.hero-intro button'));
 assert.deepEqual(await storyState(page),before,'portrait changed story progress');
 return {preview,large};
}

// Compare the full-size crops as well as the in-page screenshots. Run on a
// temporary sheet without navigating, which keeps the player's bookmark intact.
async function millingPicture(svg,id,phase,shot){
 await svg.waitFor({state:'visible'});
 await center(svg);await frames(svg.page());
 const box=await svg.boundingBox();
 assert(box&&box.width>200&&box.x>=-1&&box.x+box.width<=svg.page().viewportSize().width+1,id+' picture clipped');
 assert(Math.abs(box.width/box.height-12/5)<.02,id+' picture ratio');
 assert((await svg.getAttribute('aria-label'))?.trim(),id+' missing image description');
 await shot('mill-'+id,svg);
 const facts=await svg.evaluate(el=>{
  const labels=name=>Array.from(el.querySelectorAll('['+name+']'),n=>n.getAttribute(name)).sort();
  const visible=sel=>{
   const bounds=el.getBoundingClientRect();
   return Array.from(el.querySelectorAll(sel)).filter(n=>{
    const b=n.getBoundingClientRect();
    const style=getComputedStyle(n);
    return style.visibility==='visible'&&Number(style.opacity)>0&&
      Math.min(b.right,bounds.right)-Math.max(b.left,bounds.left)>1&&
      Math.min(b.bottom,bounds.bottom)-Math.max(b.top,bounds.top)>1;
   }).length;
  };
  return {active:labels('data-tip'),off:labels('data-tip-off'),
   seats:visible('g[data-mill-seat]'),hands:visible('g[data-mill-hand]')};
 });
 if(phase==='after'&&id==='cover'){
  const image=svg.locator('image[href^="data:image/webp;base64,"]');
  assert.equal(await image.count(),1,'missing embedded cover painting');
  const art=await image.evaluate(async el=>{
   const source=new Image();
   source.src=el.href.baseVal;
   await source.decode();
   if(typeof el.decode==='function')await el.decode();
   const b=el.getBoundingClientRect(),style=getComputedStyle(el);
   return {width:source.naturalWidth,height:source.naturalHeight,w:b.width,h:b.height,
    visible:style.visibility==='visible'&&Number(style.opacity)>0};
  });
  assert(art.visible&&art.w>=box.width-2&&art.h>=box.height-2,'cover not filling the frame');
  assert(art.width>=600&&Math.abs(art.width/art.height-12/5)<.02,'cover image size or proportions');
  facts.image=art;
 }else if(phase==='after'){
  assert.equal(facts.seats,7,id+' people at the board');
  assert.equal(facts.hands,14,id+' hands at the board');
 }
 return facts;
}

async function runVersion(browser,profile,game,phase,url,hasAdventure,report){
 const spec=games[game],{width,height,touch}=profile;
 const context=await browser.newContext({viewport:{width,height},hasTouch:touch,isMobile:touch,
  deviceScaleFactor:1,reducedMotion:'reduce',serviceWorkers:'block'});
 const prefix=[profile.name,game,phase].join('-');
 const test=(name,fn)=>check(prefix+' '+name,fn);
 const issues=[],blocked=new Set(),maps={},openings={};
 report[phase]={openings,maps,adventure:hasAdventure};
 try{
  context.setDefaultTimeout(9000);
  await context.route('**/*',r=>{
   const url=r.request().url();
   if(url.startsWith(base+'/')||url.startsWith('data:')||url.startsWith('blob:'))return r.continue();
   blocked.add(url);return r.abort();
  });
  context.on('page',page=>{
   page.on('pageerror',e=>issues.push(String(e.stack||e)));
   page.on('console',m=>{
    if(m.type()!=='error')return;
    if(/net::ERR_FAILED/.test(m.text())&&(blocked.has(m.location().url)||!m.location().url&&blocked.size))return;
    issues.push(m.text().slice(0,500));
   });
  });
  const page=await context.newPage();
  const shot=async(name,target=page)=>{
   const file=path.join(out,prefix+'-'+name+'.png');
   await target.screenshot({path:file,animations:'disabled',timeout:20000});
  };
  const roles=await test('start page',async()=>{
   const response=await page.goto(url,{waitUntil:'domcontentloaded'});
   assert.equal(response.status(),200);
   await page.locator('.hp-play').waitFor();
   const data=await page.evaluate(()=>Object.entries(HEROES).map(([key,{name,start}])=>({key,name,start})));
   assert.deepEqual(data.map(d=>d.key).sort(),spec.heroes.slice().sort());
   await shot('cover');
   return data;
  });
  if(game==='milling-table'){
   const scenes=report[phase].milling={};
   await test('landing illustration',async()=>{
    scenes.cover=await millingPicture(page.locator('.hp-pic svg.art'),'cover',phase,shot);
   });
   const progress=()=>page.evaluate(()=>[current,trail,localStorage.getItem(PLACE.key)]);
   const initial=await progress();
   const previous=await page.evaluateHandle(()=>{
    const fragment=document.createDocumentFragment();
    while(sheet.firstChild)fragment.append(sheet.firstChild);
    return fragment;
   });
   try{
    for(const id of ['215','248','epilogue'])await test('milling scene '+id,async()=>{
     await page.evaluate(k=>{
      const source=k==='epilogue'?ART.scenes.epilogue():ART.forPassage(Number(k));
      sheet.replaceChildren(gamePicture(source,k));
      if(k!=='epilogue')window.thinTips29(k);
     },id);
     scenes[id]=await millingPicture(page.locator('.sheet .art-wrap svg.art'),id,phase,shot);
    });
   }finally{
    await page.evaluate(fragment=>sheet.replaceChildren(fragment),previous);
    await previous.dispose();
   }
   await test('milling pictures preserve progress',async()=>assert.deepEqual(await progress(),initial));
  }
  if(roles)for(const {key,name,start} of roles){
   const svg=page.locator('.sheet .art-wrap svg.art').first();
   const intro=page.locator('.sheet .hero-intro');
   const label='Play '+(game==='world-war-one'?'':'as ')+name;
   const play=page.locator('.sheet button.primary').filter({hasText:label});
   const ready=await test(key+' character selection',async()=>{
    await page.evaluate(()=>homePage());
    await use(page.locator('.hp-play:not(.place-go)'),touch);
    await play.waitFor();
    // Shared class links still identify the existing Play button by this prefix.
    assert((await play.textContent()).startsWith(label+(game==='world-war-one'?' ·':',')));
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'chooser overflow');
    const thumbnail=phase==='after'?await portrait(play,key):null;
    if(key===roles[0].key)await shot('chooser',play.locator('..'));
    return {thumbnail};
   });
   const opened=await test(key+' opening',async()=>{
    await use(play,touch);
    assert.equal(await page.evaluate(()=>current),start);
    await svg.waitFor();
    const box=await svg.boundingBox();
    assert(box.width>200&&box.height>80&&box.x>=0&&box.x+box.width<=width+1,'opening illustration clipped');
    assert((await svg.getAttribute('aria-label'))?.trim(),'no image description');
    assert((await page.locator('.sheet > .story').innerText()).length>10);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'story overflow');
    openings[key]={id:start,labels:await svg.locator('[data-tip]').count(),thumbnail:ready?.thumbnail};
    await center(svg);await frames(page);
    await shot(key,page.locator('.sheet .art-wrap').first());
    return true;
   });
   if(!opened)continue;
   await test(key+' character introduction',async()=>{
    await intro.waitFor();
    assert(await intro.evaluate((el,id)=>el.textContent.includes(HERO_INTRO[id]),start),'opening text missing');
    await center(intro);await frames(page);
    await shot(key+'-intro',intro);
    if(phase==='after')openings[key].portrait=await checkPortrait(page,key,intro,touch,shot);
   });
   if(await page.locator('dialog.cast-view[open]').count())await page.keyboard.press('Escape');
   if(openings[key].labels)await test(key+' picture label',async()=>{
    openings[key].hit=await tryLabel(page,svg,touch);
    if(!openings[key].hit)console.log('No exposed label sampled on',prefix,key);
   });
   const required=process.env.QA_FOLIO==='1';
   if(required||await page.locator('.folio-open').count()){
    await test(key+' picture magnifier',async()=>{
     openings[key].folio=await checkFolio(page,svg,touch,suffix=>shot(key+'-'+suffix),required);
    });
    if(await page.locator('dialog.folio[open]').count())await page.keyboard.press('Escape');
   }
  }
  if(phase==='after')await test('distinct character portraits',async()=>{
   const opened=Object.values(openings);
   assert.equal(opened.length,spec.heroes.length);
   const hashes=opened.map(o=>o.thumbnail?.hash);
   assert(hashes.every(Boolean),'missing chooser portrait');
   assert.equal(new Set(hashes).size,spec.heroes.length,'repeated portrait');
   assert.deepEqual(opened.map(o=>o.portrait?.preview.hash),hashes,'intro differs from chooser');
  });
  if(phase==='after')await test('every portrait and scene assignment',async()=>{
   const loaded=await page.evaluate(async()=>{
    const seats=await Promise.all(Object.entries(castPlates).map(async([k,src])=>{
      const i=new Image();i.src=src;await i.decode();
      if(i.naturalWidth<300||i.naturalWidth!==i.naturalHeight)throw Error('Bad art '+k);
      return k;
    }));
    for(const n of Object.keys(STORY)){
      const who=Object.keys(HEROES).find(k=>HEROES[k]===heroOf(n));
      const plate=castMoments[n]||who;
      const alternate=who==='chickadee'?/^(chick|elder)/.test(plate):plate.startsWith(who);
      if(!alternate||!seats.includes(plate)||!sceneActing8[n])throw Error('Portrait mismatch in '+n);
    }
    return seats;
   });
   assert(loaded.length>=spec.heroes.length*2);
   console.log('Cast sheets',game,loaded.length);
  });
  if(phase==='after')await test('later portrait and return',async()=>{
    const [n,key]=({'milling-table':[217,'angusAdult'],'day-the-soldiers-came':[710,'emileArmy'],'world-war-one':[21,'vimyArmy'],'what-the-box-remembers':[2,null],'words-we-carry':[737,'elderQuiet']})[game];
    await page.evaluate(k=>go(String(k),false),n);
    const btn=page.locator('.art-wrap .cast-zoom').first();
    await btn.waitFor({timeout:3500});
    if(key)assert.equal(await btn.locator('img').getAttribute('data-sitting'),key);
    const before=await storyState(page);
    await center(btn);await frames(page);await activate(btn,touch);
    const win=page.locator('dialog.cast-view[open]');await win.waitFor({timeout:3500});
    if(key)assert.equal(await win.locator('img').getAttribute('data-sitting'),key);
    await shot('later-portrait',win);
    await use(win.locator('.cast-close'),touch);
    assert.deepEqual(await storyState(page),before);
  });
  await test('picture interaction coverage',async()=>{
   assert(Object.values(openings).some(d=>d.hit),'no active illustration label tested in this game');
  });
  await test('ending and large map',async()=>{
   await page.evaluate(id=>go(String(id),false),spec.ending);
   await page.locator('.the-end').waitFor();
   assert.equal(await page.evaluate(()=>Number(current)),spec.ending);
   const map=page.locator('.mapbox svg.amap').first();
   const readMap=async type=>{
    await map.waitFor();await center(map);await frames(page);
    const rect=await map.boundingBox();
    assert(rect.width>180&&rect.height>80,'missing or undersized map');
    const data=await map.evaluate(svg=>({
     name:svg.getAttribute('aria-label'),paths:svg.querySelectorAll('path').length,
     text:[...svg.querySelectorAll('text')].map(e=>e.textContent.trim()).filter(Boolean),
     pins:[...svg.querySelectorAll('.pin')].map(e=>e.dataset.place+'|'+e.getAttribute('aria-label'))
    }));
    assert(data.name&&data.paths>0&&data.text.length>0,'incomplete map');
    maps[type]=data;
    await shot(type,map);
   };
   await readMap('ending-map');
   await use(page.getByRole('button',{name:/show me on the big map/i}),touch);
   await map.locator('.pin.found').first().waitFor();
   await readMap('large-map');
   assert.equal(maps['large-map'].pins.length,await page.evaluate(()=>LEARN.places.length));
   const pin=map.locator('.pin[aria-label="Unexplored place"]').first();
   await pin.press('Enter');
   assert.equal(await page.locator('.mapbox .placeinfo strong').first().textContent(),'Unexplored place');
  });
  const rows=await test('all story illustrations',async()=>{
   const data=await page.evaluate(inventory);
   assert.equal(Object.keys(data).length,spec.scenes);
   assert(Object.values(data).some(d=>d.active.length),'no active labels');
   return data;
  });
  await page.close();
  if(hasAdventure)await test('adventure opening',async()=>{
   const adv=await context.newPage();
   try{
    const response=await adv.goto(url+spec.adventure+'/',{waitUntil:'domcontentloaded'});
    assert.equal(response.status(),200);
    await adv.locator('#bnew').waitFor({timeout:20000});
    await use(adv.locator('#bnew'),touch);
    const canvas=adv.locator('#cv');
    await canvas.waitFor({state:'visible'});
    await adv.waitForTimeout(500);
    const rect=await canvas.boundingBox();
    assert(rect.width>100&&rect.height>70,'adventure canvas collapsed');
    await shot('adventure',adv);
   }finally{await adv.close();}
  });
  await test('no console or page errors',()=>assert.deepEqual(issues,[]));
  return rows;
 }finally{await context.close();}
}

(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
  for(const game of selected){
   assert(Object.hasOwn(games,game),'unknown QA_GAME '+game);
   const original=base+'/review-original/'+game+'/',candidate=base+'/'+game+'/';
   const beforeAvailable=process.env.QA_COMPARE!=='0'&&await exists(original);
   const beforeAdventure=beforeAvailable&&await exists(original+games[game].adventure+'/');
   if(!beforeAvailable)console.log('No baseline selected for',game);
   if(process.env.QA_COMPARE==='1')await check(game+' baseline available',()=>{
    assert(beforeAvailable,'missing original story at '+original);
    assert(beforeAdventure,'missing original adventure at '+original+games[game].adventure+'/');
   });
   for(const profile of profiles){
    const id=profile.name+' '+game,report={game,profile:profile.name};
    reports.push(report);
    const before=beforeAvailable?await runVersion(browser,profile,game,'before',original,beforeAdventure,report):null;
    const after=await runVersion(browser,profile,game,'after',candidate,true,report);
    await check(id+' per-passage picture labels',()=>{
     assert(after&&(!beforeAvailable||before),'missing picture inventory');
     compareScenes(before,after,report);
     console.log(id,report.sceneTotals);
    });
    if(beforeAvailable&&game==='milling-table')await check(id+' retained milling details',()=>{
     for(const scene of ['cover','215','248','epilogue']){
      const original=report.before.milling[scene],now=report.after.milling[scene];
      assert(original&&now,'missing illustration '+scene);
      assert.deepEqual(missing(original.active,now.active),[],scene+' active labels lost');
      assert.deepEqual(missing([...original.active,...original.off],[...now.active,...now.off]),[],scene+' labels lost');
     }
    });
    if(beforeAvailable)await check(id+' retained interactive labels and map markers',()=>{
     for(const [role,old] of Object.entries(report.before.openings)){
      const now=report.after.openings[role];
      assert.equal(now.id,old.id);
      if(old.hit)assert(now.hit,'no reachable label remains for '+role);
     }
     for(const [type,old] of Object.entries(report.before.maps)){
      const now=report.after.maps[type];
      assert.deepEqual(missing(old.text,now.text),[],type+' labels removed');
      assert.deepEqual(missing(old.pins,now.pins),[],type+' pins removed');
     }
    });
   }
  }
 }finally{
  await browser.close();
  const result={passed:count,failed:failures.length,failures,reports};
  fs.writeFileSync(path.join(out,'results-'+(process.env.QA_GAME||'all')+'.json'),JSON.stringify(result,null,2));
  console.log('Browser checks: '+count+' passed, '+failures.length+' failed.');
  if(failures.length)process.exitCode=1;
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
