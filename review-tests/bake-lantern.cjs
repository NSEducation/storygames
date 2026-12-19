// Run with Node from review-tests after building lantern-ao.cpp as ./lantern-ao
const fs=require("node:fs"),vm=require("node:vm"),cp=require("node:child_process"),path=require("node:path")
const dir=path.resolve(__dirname,'../lantern-reach')
const context=vm.createContext({})
for (let file of ['mesh','coast','station','instruments','dory','schooner']) {
 vm.runInContext(fs.readFileSync(path.join(dir,file+'.js'),'utf8'),context)
}
const buffer=[]
for (let [key,radius] of Object.entries({Dory:.58,Oar:.34,Station:3,Schooner:2.25,Lamp:.12,Coast:4})){
 const mesh=vm.runInContext('(()=>{const m=new Mesh();build'+key+'(m);return m})()',context)
 const verts=new Float32Array(mesh.count*6)
 for(let i=0;i<mesh.count;i++)for(let j=0;j<6;j++)verts[i*6+j]=mesh.data[i*16+j]
 if (!verts.every(Number.isFinite))throw Error(key)
 const base=path.resolve('lighting-'+key)
 fs.writeFileSync(base+'.f32',Buffer.from(verts.buffer))
 cp.execFileSync(process.argv[2]||'./lantern-ao',[base+'.f32',base+'.ao',String(radius)],{stdio:'inherit'})
 const b=fs.readFileSync(base+'.ao')
 if(b.length!==mesh.count)throw Error('short bake')
 const header=Buffer.alloc(4);header.writeUInt32LE(b.length)
 buffer.push(header,b)
 fs.unlinkSync(base+'.f32');fs.unlinkSync(base+'.ao')
}
fs.writeFileSync(path.join(dir,'daylight.bin'),Buffer.concat(buffer))
