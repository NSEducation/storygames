'use strict';
async function renderer(gl){
 const image=async src=>{let im=new Image();im.src=src;await im.decode();return im}
 const [skydome,maps,bake]=await Promise.all([image('sunset.webp'),image('surfaces.webp'),fetch('daylight.bin').then(r=>r.arrayBuffer())])
 let stage
 return function paint(state){
  if(stage?.school!==state.school){
   stage?.free()
   stage=makeStage(gl,skydome,maps,bake,state.school)
  }
  stage.paint(state)
 }
}

// Keep only one set of GPU resources. Changing the preset never resets
// the crossing or holds both full and school models in graphics memory.
function makeStage(gl,skydome,maps,bake,school){
 const buffers=[],arrays=[],programs=[],textures=[]
 let current,offset=0
 const texture=()=>{const tex=gl.createTexture();textures.push(tex);return tex}
 const active=(i,texture,target=gl.TEXTURE_2D)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(target,texture)}
 function program(vs,fs){
  let p=gl.createProgram()
  for(let [code,type] of [[vs,gl.VERTEX_SHADER],[fs,gl.FRAGMENT_SHADER]]){
   const s=gl.createShader(type)
   gl.shaderSource(s,'#version 300 es\n'+(school?'#define SCHOOL\n':'')+code);gl.compileShader(s)
   if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s))
   gl.attachShader(p,s);gl.deleteShader(s)
  }
  gl.linkProgram(p)
  if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p))
  gl.useProgram(p)
  const loc={}
  for(let i=0;i<gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i++){
   let info=gl.getActiveUniform(p,i),k=info.name.split('[')[0]
   loc[k]=gl.getUniformLocation(p,k)
  }
  for(let [k,i] of Object.entries({sky:0,tex:1,reflection:2,shadow:3,scene:4,trees:6,sunMap:7}))if(loc[k])gl.uniform1i(loc[k],i)
  programs.push(p)
  return {p,loc}
 }
 const model=program(modelVS,modelFS),water=program(waterVS,waterFS),sky=program(screenVS,skyFS),
 depth=program(depthVS,'precision highp float;void main(){}'),film=program(screenVS,filmFS),glow=program(bloomVS,bloomFS)
 function set(vars){
  for(let name in vars){
   let loc=current.loc[name],v=vars[name]
   if(!loc)continue
   if(typeof v==='number')gl.uniform1f(loc,v)
   else if(v.length===16)gl.uniformMatrix4fv(loc,false,v)
   else if(v.length===3)gl.uniform3fv(loc,v)
   else gl.uniform2fv(loc,v)
  }
 }
 function use(shader,vars){current=shader;gl.useProgram(shader.p);set(vars)}
 function params(target,wrap,filter=gl.LINEAR){
  gl.texParameteri(target,gl.TEXTURE_WRAP_S,wrap)
  gl.texParameteri(target,gl.TEXTURE_WRAP_T,wrap)
  gl.texParameteri(target,gl.TEXTURE_MIN_FILTER,filter)
  gl.texParameteri(target,gl.TEXTURE_MAG_FILTER,gl.LINEAR)
 }
 const T=gl.TEXTURE_2D,A=gl.TEXTURE_2D_ARRAY,F=gl.FRAMEBUFFER,R=gl.RENDERBUFFER
 gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,gl.NONE)
 // Resize only the copy sent to WebGL. Keep the source maps intact for
 // switching back to Fine detail. A 512 px array layer uses 44% of the
 // GPU storage of the original 768 px layer, including its mipmaps.
 function reducedMap(source,width){
  if(!school)return source
  const c=document.createElement('canvas')
  c.width=width;c.height=Math.round(source.height*width/source.width)
  c.getContext('2d').drawImage(source,0,0,c.width,c.height)
  return c
 }
 active(0,texture())
 params(T,gl.CLAMP_TO_EDGE,gl.LINEAR_MIPMAP_LINEAR);gl.texParameteri(T,gl.TEXTURE_WRAP_S,gl.REPEAT)
 gl.texImage2D(T,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,reducedMap(skydome,2048));gl.generateMipmap(T)
 const materials=reducedMap(maps,512)
 active(1,texture(),A);params(A,gl.REPEAT,gl.LINEAR_MIPMAP_LINEAR)
 gl.texImage3D(A,0,gl.RGBA,materials.width,materials.width,10,0,gl.RGBA,gl.UNSIGNED_BYTE,materials);gl.generateMipmap(A)
 active(6,texture());params(T,gl.CLAMP_TO_EDGE,gl.LINEAR_MIPMAP_LINEAR)
 gl.texImage2D(T,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,reducedMap(woodland(),768));gl.generateMipmap(T)
 function target(w,h,shadows=false,samples=0,colorOnly=false){
  const fb=gl.createFramebuffer(),tex=gl.createTexture();gl.bindFramebuffer(F,fb)
  active(5,tex);params(T,gl.CLAMP_TO_EDGE)
  let db,rb
  if(shadows){
   gl.texImage2D(T,0,gl.DEPTH_COMPONENT24,w,h,0,gl.DEPTH_COMPONENT,gl.UNSIGNED_INT,null)
   gl.texParameteri(T,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE)
   gl.framebufferTexture2D(F,gl.DEPTH_ATTACHMENT,T,tex,0)
   gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE)
  }else{
   if(!colorOnly){
    db=gl.createRenderbuffer();gl.bindRenderbuffer(R,db)
    gl.renderbufferStorageMultisample(R,samples,gl.DEPTH_COMPONENT24,w,h)
    gl.framebufferRenderbuffer(F,gl.DEPTH_ATTACHMENT,R,db)
   }
   if(samples){
    rb=gl.createRenderbuffer();gl.bindRenderbuffer(R,rb)
    gl.renderbufferStorageMultisample(R,samples,gl.RGBA8,w,h)
    gl.framebufferRenderbuffer(F,gl.COLOR_ATTACHMENT0,R,rb)
   }else{
    gl.texImage2D(T,0,gl.RGBA8,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null)
    gl.framebufferTexture2D(F,gl.COLOR_ATTACHMENT0,T,tex,0)
   }
  }
  if(gl.checkFramebufferStatus(F)!==gl.FRAMEBUFFER_COMPLETE)throw Error('Frame buffer unavailable')
  return {w,h,fb,tex,free(){gl.deleteFramebuffer(fb);if(db)gl.deleteRenderbuffer(db);if(rb)gl.deleteRenderbuffer(rb);gl.deleteTexture(tex)}}
 }
 function start(dst){
  gl.bindFramebuffer(F,dst.fb);gl.viewport(0,0,dst.w,dst.h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
 }
 function buffer(data){
  let v=gl.createVertexArray(),buf=gl.createBuffer()
  arrays.push(v);buffers.push(buf);gl.bindVertexArray(v)
  gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW)
  return v
 }
 const lines=[]
 function mesh(build,baked=true){
  const m=new Mesh();build(m)
  if(baked){
   const count=new DataView(bake,offset,4).getUint32(0,true)
   if(count!==m.count)throw Error('Lighting needs rebuilding for '+build.name)
   const ao=new Uint8Array(bake,offset+4,count);offset+=count+4
   for(let i=0;i<count;i++)m.data[i*16+11]*=.25+.75*ao[i]/255
  }
  // Group nearby triangles in the harbour. Reject whole groups outside
  // the view rather than transforming the coast behind the player.
  let data=m.data.subarray(0,m.count*16),cells
  if(school)data=schoolMesh(build,data,lines)
  if(build===buildCoast||school&&build===buildDory){
   const width=build===buildCoast?30:.82
   const bins=new Map()
   for(let i=0;i<data.length;i+=48){
    const x=data[i]+data[i+16]+data[i+32],z=data[i+2]+data[i+18]+data[i+34]
    const key=Math.floor(x/(3*width))+','+Math.floor(z/(3*width))
    if(!bins.has(key))bins.set(key,[])
    bins.get(key).push(i)
   }
   const sorted=new Float32Array(data.length)
   let cursor=0;cells=[]
   for(let offsets of bins.values()){
    const first=cursor/16,lo=[1e6,1e6,1e6],hi=[-1e6,-1e6,-1e6]
    for(let i of offsets){
     sorted.set(data.subarray(i,i+48),cursor);cursor+=48
     for(let j=i;j<i+48;j+=16)for(let a=0;a<3;a++){
      lo[a]=min(lo[a],data[j+a]);hi[a]=max(hi[a],data[j+a])
     }
    }
    cells.push({first,count:cursor/16-first,lo,hi})
   }
   data=sorted
  }
  return upload(data,cells)
 }
 function upload(data,cells){
  let v=buffer(data)
  for(let [i,n,j] of [[0,3,0],[1,3,3],[2,2,6],[3,4,8],[4,4,12]]){
   gl.vertexAttribPointer(i,n,gl.FLOAT,false,64,j*4);gl.enableVertexAttribArray(i)
  }
  if(school&&!cells){
   const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity]
   for(let i=0;i<data.length;i+=16)for(let j=0;j<3;j++){
    lo[j]=min(lo[j],data[i+j]);hi[j]=max(hi[j],data[i+j])
   }
   // Allow for the gulls' wing motion and the width of thin stays.
   for(let j=0;j<3;j++){lo[j]-=.39;hi[j]+=.39}
   cells=[{first:0,count:data.length/16,lo,hi}]
  }
  return {v,count:data.length/16,cells}
 }
 const dory=mesh(buildDory),oar=mesh(buildOar),stationM=mesh(buildStation),schooner=mesh(buildSchooner),
 lamp=mesh(buildLamp),coast=mesh(buildCoast),glass=mesh(buildGlass,false),fire=mesh(buildFlame,false),compass=mesh(buildCompass,false),needle=mesh(buildNeedle,false),gull=mesh(buildGulls,false)
 const rigging=school?upload(new Float32Array(lines)):null
 const ropeProgram=school?program(ropeVS,ropeFS):null
 lines.length=0
 function waves(n){
  let verts=[],id=[]
  for(let j=0;j<=n;j++){
   let r=.31*j/n+19*pow(j/n,2.36)+1500*pow(j/n,16)
   for(let i=0;i<=n;i++){
    let a=tau*i/n,k=j*(n+1)+i;verts.push(r*sin(a),r*cos(a))
    if(i&&j)id.push(k,k-1,k-n-1,k-1,k-n-2,k-n-1)
   }
  }
  let v=buffer(new Float32Array(verts));gl.vertexAttribPointer(0,2,gl.FLOAT,false,8,0);gl.enableVertexAttribArray(0)
  const index=gl.createBuffer();buffers.push(index)
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,index);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(id),gl.STATIC_DRAW)
  return {v,count:id.length}
 }
 const detailed=school?null:waves(180),coarse=waves(school?85:98),maxAA=gl.getParameter(gl.MAX_SAMPLES)
 let worldClip=null
 const landSide=school?1024:2048
 const landMap=target(landSide,landSide,true)
 const shipMap=school?null:target(1024,1024,true),boatMap=school?null:target(1024,1024,true)
 let main,mirror,smooth
 const sun=norm([-.092,.0577,-1]),flip=basis(X,[0,-1,0],Z),ident=basis()
 function draw(mesh,world,mode=0){
  set({world,mode});gl.bindVertexArray(mesh.v)
  if(!mesh.cells||!worldClip){gl.drawArrays(gl.TRIANGLES,0,mesh.count);return}
  const clip=world===ident?worldClip:M(worldClip,world)
  const planes=[0,1].flatMap(i=>[1,-1].map(sign=>[0,4,8,12].map(j=>clip[j+3]+sign*clip[j+i])))
  for(let c of mesh.cells){
   if(planes.some(([x,y,z,w])=>x*(x>0?c.hi:c.lo)[0]+y*(y>0?c.hi:c.lo)[1]+z*(z>0?c.hi:c.lo)[2]+w<0))continue
   gl.drawArrays(gl.TRIANGLES,c.first,c.count)
  }
 }
 function makeShadow(map,centre,radius,drawWorld){
  let vp=M(basis([1/radius,0,0],[0,1/radius,0],[0,0,-.71/radius]),view(centre,mul(sun,-1),Y))
  start(map);use(depth,{vp});gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1.1,2)
  drawWorld();gl.disable(gl.POLYGON_OFFSET_FILL)
  return vp
 }
 gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL)
 const skyCache=school?target(512,512,false,0,true):null
 if(school){
  start(skyCache)
  use(program(screenVS,sunMapFS),{sun})
  gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3)
  gl.bindFramebuffer(F,null)
  active(7,skyCache.tex)
  gl.texParameteri(T,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR)
  gl.generateMipmap(T)
 }
 const land=()=>{draw(coast,ident,1);draw(stationM,tr(station),1)}
 const landLight=makeShadow(landMap,[33,9,-85],35,land)
 const shore=banks.flatMap(p=>p.slice(0,2)),shoreSize=banks.flatMap(p=>p.slice(2,4))
 function free(){
  for(const item of [main,mirror,smooth,landMap,shipMap,boatMap,skyCache])item?.free()
  for(const v of arrays)gl.deleteVertexArray(v)
  for(const b of buffers)gl.deleteBuffer(b)
  for(const t of textures)gl.deleteTexture(t)
  for(const p of programs)gl.deleteProgram(p)
 }
 function paint(state){
  const {time,ship,boat,oars,eye,dir,up,fov,zoom,speed,heading,reply,beaconPower,lampPower,raise,aa}=state
  let w=gl.canvas.width,h=gl.canvas.height,size=[w,h],aspect=w/h,msaa=aa&&maxAA>=4
  const ocean=aa?detailed:coarse
  if(!main||w!==main.w||h!==main.h||!!smooth!==msaa){
   for(let item of [main,mirror,smooth])if(item)item.free()
   main=target(w,h)
   const factor=school?.33:.5
   mirror=target(Math.ceil(w*factor),Math.ceil(h*factor),false,0,school)
   smooth=msaa?target(w,h,false,4):null
  }
  const vp=camera(eye,dir,up,fov,aspect),right=norm(cross(dir,up)),s=Math.tan(fov*.5)
  const boatPos=pos(boat,O),shipPos=pos(ship,O)
  const boatInv=view(boatPos,pos(boat,[0,0,-1],0),pos(boat,Y,0))
  const lampWorld=M(boat,tr(add(lampBase,[.13*raise,.42*raise,-.04*raise]),[0,.36,.05*sin(time*3)*raise]))
  const lantern=pos(lampWorld,[0,.164,0]),shipLight=pos(ship,[-11.75,3.23,1.91])
  const globals={vp,sun,eye,time,ship:shipPos,lantern,shipLight,stationLight:beacon,size,boatInv,reply,beaconPower,lampPower,mirrored:0}
  const deck=()=>{
   draw(dory,boat);draw(oar,oars[0]);draw(oar,oars[1]);draw(lamp,lampWorld)
   draw(compass,M(boat,tr(compassBase)));draw(needle,M(boat,tr(compassBase,[0,heading,0])))
  }
  const vessel=()=>draw(schooner,ship,2)
  const noShadow=tr([5,5,5])
  const boatLight=!aa?noShadow:makeShadow(boatMap,boatPos,3.45,deck)
  const shipShadow=!aa?noShadow:makeShadow(shipMap,add(shipPos,[0,10,0]),21,vessel)
  function solids(reflecting){
   worldClip=reflecting?M(vp,flip):vp
   active(3,landMap.tex);set({light:landLight});land()
   if(shipMap)active(3,shipMap.tex)
   set({light:shipShadow});vessel()
   if(reflecting&&!aa)return
   if(school){
    // The coast and schooner have just been drawn against transparent
    // black. Reuse this colour layer for reflections before adding the
    // dory and birds. No second pass through the scene is needed.
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,mirror.fb)
    gl.blitFramebuffer(0,0,w,h,0,0,mirror.w,mirror.h,gl.COLOR_BUFFER_BIT,gl.LINEAR)
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,main.fb)
   }
   if(boatMap)active(3,boatMap.tex)
   set({light:boatLight});deck()
   flock(time,boatPos).forEach((b,i)=>{set({bird:i});draw(gull,b,5)})
  }
  if(!school){
   start(mirror);use(model,{...globals,vp:M(vp,flip),eye:pos(flip,eye),mirrored:1});solids(true)
  }
  start(smooth||main);use(model,globals);solids()
  use(water,{...globals,shore,shoreSize,speed,oarL:pos(oars[0],[1.8,0,0]),oarR:pos(oars[1],[1.8,0,0])})
  active(2,mirror.tex);gl.bindVertexArray(ocean.v);gl.drawElements(gl.TRIANGLES,ocean.count,gl.UNSIGNED_SHORT,0)
  use(sky,{sun,forward:dir,right:mul(right,s*aspect),up:mul(cross(right,dir),s)})
  gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3)
  use(model,globals);draw(fire,tr(lantern),3)
  gl.enable(gl.BLEND);gl.depthMask(false);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
  if(school){
   use(ropeProgram,globals);draw(rigging,ship)
   use(model,globals)
  }
  draw(glass,lampWorld,4)
  gl.blendFunc(gl.ONE,gl.ONE);gl.bindVertexArray(null);use(glow,{vp,size})
  function shine(p,r,k){
   if(k<.01)return
   const v=sub(eye,p),src=add(p,mul(norm(v),min(r*.29,.7)))
   const radius=clamp(r*h/(s*hypot(...v)),17,h*.45)
   set({src,amount:k,radius});gl.drawArrays(gl.TRIANGLES,0,3)
  }
  shine(beacon,7,beaconPower);shine(lantern,.29,lampPower*.57);shine(shipLight,4.8,reply)
  gl.depthMask(true);gl.disable(gl.BLEND);gl.disable(gl.DEPTH_TEST)
  if(smooth){
   gl.bindFramebuffer(gl.READ_FRAMEBUFFER,smooth.fb);gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,main.fb)
   gl.blitFramebuffer(0,0,w,h,0,0,w,h,gl.COLOR_BUFFER_BIT,gl.NEAREST)
  }
  gl.bindFramebuffer(F,null);use(film,{size,zoom});active(4,main.tex)
  gl.drawArrays(gl.TRIANGLES,0,3);gl.enable(gl.DEPTH_TEST)
 }
 return {paint,free,school}
}
