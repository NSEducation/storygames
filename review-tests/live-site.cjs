// Compare the public Pages response to the exact local files tested in Chrome.
// Only public pages on the Storygames site, with no tracking or sign-in.
const fs=require('node:fs');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const base='https://nseducation.github.io/storygames/';
const pages=['day-the-soldiers-came','milling-table','words-we-carry','world-war-one','what-the-box-remembers','quest-preview','teachers','slides-and-cue-cards'];
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');
async function verify(path,file){
 const expected=fs.readFileSync(file);
 const url=new URL(path,base);
 url.searchParams.set('check',digest(expected).slice(0,12));
 const response=await fetch(url,{redirect:'error',credentials:'omit',signal:AbortSignal.timeout(20000)});
 assert.equal(response.status,200,path);
 const body=Buffer.from(await response.arrayBuffer());
 assert.equal(digest(body),digest(expected),path+' has a different version');
 console.log('LIVE',path,'200',body.length,'bytes, verified');
}
(async()=>{
 for(const slug of pages)await verify(slug+'/',slug+'/index.html');
 const pdf='day-the-soldiers-came/aboiteau-build-guide.pdf';
 await verify(pdf,pdf);
})().catch(e=>{console.error(e.message);process.exitCode=1});
