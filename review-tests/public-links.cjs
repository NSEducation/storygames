// Anonymous public link smoke check, separate from students' local story tests.
// Never follow a sign-in redirect. Do not store or print any document contents.
const fs=require('node:fs');
const src=fs.readFileSync('teachers/index.html','utf8');
const list=JSON.parse(src.split('const handouts=')[1].split('];')[0]+']');
(async()=>{
 for(const h of list){
  if(!/^https:\/\/docs\.google\.com\/document\/d\/[\w-]+\/edit\?usp=sharing$/.test(h.url))continue;
  try{
   const r=await fetch(h.url,{redirect:'manual',credentials:'omit',signal:AbortSignal.timeout(10000)});
   const html=(await r.text()).slice(0,500000);
   const isDoc=/<title[^>]*>[^<]+Google Docs<\/title>/i.test(html);
   const denied=/(Access denied|Request access|You need access|Sign in - Google Accounts)/i.test(html.match(/<title[^>]*>[^<]+/i)?.[0]||'');
   console.log('HANDOUT',h.id,r.status,denied?'restricted':r.ok&&isDoc?'document opens':'needs verification');
  }catch(e){console.log('HANDOUT',h.id,'could not confirm');}
 }
})();
