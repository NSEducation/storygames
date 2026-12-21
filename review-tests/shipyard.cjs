// Run with node review-tests/shipyard.cjs. Exercise the published logic directly.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname,'../docs/shipyard.html'),'utf8');
const logic = html.match(/<script>([\s\S]*?)const page = document.querySelector/);
assert.ok(logic, 'Could not find Shipyard logic');
let value = 'not JSON', denied = false;
const localStorage = {
  block() { denied=true; },
  getItem(key) {
    assert.equal(key,'sg-shipyard-sample-v1');
    if (denied) throw Error('Storage blocked');
    return value;
  },
  setItem(key,s) {
    assert.equal(key,'sg-shipyard-sample-v1');
    if (denied) throw Error('Storage blocked');
    value=s;
  }
};
const run = new Function('localStorage', 'assert', logic[1]+'\n;('+checks.toString()+')()');
run(localStorage,assert);

function checks(){
 let n=0;
 function sync(){
   n++;
   assert.deepEqual(state,loadState());
   state=loadState();
 }
 function act(fn,...args){fn(...args);sync()}
 function finish(fail=0){
   while(['ask','feedback','retry'].includes(state.mode)){
     if(state.mode==='ask')act(answer,question().answers[fail-->0?1:0]);
     if(state.mode==='feedback')act(advance);
     if(state.mode==='retry')act(retry);
   }
   assert.equal(state.mode,'earned');
   act(fit);
   act(fit);
   assert.equal(state.mode,'placed');
   act(resume);
 }
 function routes(id=1,path=[]){
   if(!scenes[id].choices.length)return [path];
   return scenes[id].choices.flatMap(([,to])=>routes(to,[...path,to]));
 }
 // Each question must have story evidence available on the path that triggers it.
 const all=routes();
 const reached = new Set();
 for (const path of all) {
   const trail = [];
   let count = 0;
   for (const page of [1,...path]) {
     if (bank[page]?.length === 3) {
       const v = {page,variant:variant(page,trail)};
       for (let i = 0; i < 3; i++) {
         const q = promptFor(v,i);
         const source = Object.keys(bank).find(k => bank[k].includes(q));
         assert.ok([...trail,page].includes(Number(source)));
         assert.equal(new Set(q.answers).size,3);
         assert.ok(q.ask && q.why);
         reached.add(q);
         count++;
       }
     }
     trail.push(page);
   }
   assert.equal(count,9);
 }
 assert.equal(reached.size,Object.values(bank).flat().length);
 assert.equal(all.length,24);
 for(const route of all)for(let fail=0;fail<=9;fail++){
   act(reset);
   for(const to of route){
     act(choose,to);
     if(state.mode==='ask')finish(fail);
   }
   assert.equal(state.built,3);
   assert.equal(state.mode,'end');
 }
 for(const route of all)for(const wanted of ['ask','feedback','earned','retry']){
   act(reset);
   for(const to of route){
     act(choose,to);
     if(state.mode==='ask'){
       while(state.mode!==wanted){
         if(state.mode==='ask')act(answer,question().answers[+(wanted==='retry')]);
         else act(advance);
       }
       act(skip);
     }
     act(openModel);act(closeModel);
   }
   const before=state.trail;
   assert.equal(state.built,0);
   for(const i of [2,0,1]){
     act(openModel);act(revisit,i);
     assert.equal(state.mode,wanted);
     act(skip);
     act(openModel);act(revisit,i);
     finish(2);
     assert.deepEqual(state.trail,before);
     assert.equal(state.mode,'end');
     act(openModel);act(revisit,i);assert.equal(state.mode,'model');act(closeModel);
   }
   assert.equal(state.built,3);
 }
 act(reset);act(choose,4);act(skip);act(openModel);act(revisit,0);finish(3);
 assert.equal(state.mode,'story');assert.equal(state.p,4);
 for (const corrupt of ['','{','null','{}',JSON.stringify({...state,built:3})]){
   localStorage.setItem(SAVE,corrupt);assert.deepEqual(loadState(),fresh());
 }
 localStorage.block();
 assert.deepEqual(loadState(),fresh());
 reset();choose(3);assert.equal(storageOK,false);assert.equal(state.mode,'ask');
 console.log(n,'reload comparisons passed across all 24 routes, including retries, skip, resume, revisit, repeat prevention, and storage failure');
}
