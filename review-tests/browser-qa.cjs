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
     assert.equal(await play.evaluate(el=>el.href),base+'/'+game+'/');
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
   await check(label+'original game, map and adventure',async()=>{
    await page.goto(base+'/'+game+'/',{waitUntil:'domcontentloaded'});
    await page.locator('.hp-play').first().waitFor({state:'visible'});
    await page.evaluate(()=>go(Object.values(HEROES)[0].start,false));
    await page.locator('.art-wrap svg').first().waitFor({state:'visible'});
    await page.evaluate(()=>go(Object.keys(STORY).find(k=>STORY[k].end&&!STORY[k].death),false));
    await page.locator('.mapbox svg').first().waitFor({state:'visible'});
    const adv={'milling-table':'angus-adventure','words-we-carry':'adventure','day-the-soldiers-came':'anne-adventure','what-the-box-remembers':'sam-adventure','world-war-one':'home-adventure'}[game];
    await page.goto(base+'/'+game+'/'+adv+'/',{waitUntil:'domcontentloaded'});
    await page.locator('#bnew').click({timeout:20000});
    await page.locator('#cv').waitFor({state:'visible'});
    assert.equal(errors.length,0,errors.join('\n'));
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

