'use strict';
// Simplify once, before uploading to WebGL. All retained vertices come from
// the original mesh and keep its material and sky exposure. Rock facets
// that change shape are given new normals and texture coordinates below.
// Indices here are vertex offsets into Mesh's unindexed triangle list.
function schoolMesh(build,data,rigging){
 const coast=build===buildCoast,ship=build===buildSchooner,station=build===buildStation
 const dory=build===buildDory,oar=build===buildOar,lamp=build===buildLamp
 if(!coast&&!ship&&!station&&!dory&&!oar&&!lamp&&build!==buildCompass)return data
 const count=data.length/16,out=new Float32Array(data.length)
 let src=0,dst=0
 function copy(at,n){
  let i=at*16,end=i+n*16
  while(i<end)out[dst++]=data[i++]
 }
 function tri(a,b,c){copy(a,1);copy(b,1);copy(c,1)}
 function quad(a,b,c,d){tri(a,b,c);tri(a,c,d)}
 function keep(n){copy(src,n);src+=n}

 if(coast){
  // The rock builder uses seven sections. For each, it forms the foot,
  // shoulder and crown. Keep the full-size rocks' profile and let smaller
  // stones use fewer sections. Do not change the ground or waterline.
  const same=(a,b)=>data[a*16]===data[b*16]&&data[a*16+1]===data[b*16+1]&&data[a*16+2]===data[b*16+2]
  const trunk=(a,b)=>Math.abs(data[a]+data[a+16]-data[b]-data[b+16])<.001
  const facing=k=>Math.abs(data[k+3]*data[k]+data[k+5]*data[k+2])
  const large=[0,1,3,4,6,7],small=[0,2,4,6,7],tiny=[0,2,5,7]
  // The rock builder projects texture coordinates onto the dominant
  // face axis. Repeat that projection where we have joined two facets.
  function facet(a,b,c){
   const first=dst
   tri(a,b,c)
   const ax=out[first+16]-out[first],ay=out[first+17]-out[first+1],az=out[first+18]-out[first+2]
   const bx=out[first+32]-out[first],by=out[first+33]-out[first+1],bz=out[first+34]-out[first+2]
   const x=ay*bz-az*by,y=az*bx-ax*bz,z=ax*by-ay*bx
   const r=1/(Math.sqrt(x*x+y*y+z*z)||1)
   const u=Math.abs(x*r)>.7?2:0,v=Math.abs(y*r)>.7?2:1
   for(let j=first;j<dst;j+=16){
    out[j+3]=x*r;out[j+4]=y*r;out[j+5]=z*r
    out[j+6]=out[j+u]/3.8;out[j+7]=out[j+v]/3.8
   }
  }
  let blade=0
  while(src<count){
   const i=src*16,t=data[i+12]
   // Check the closed lower and upper rings, so the same material on
   // the ground underneath cannot be mistaken for an outcrop.
   if(t===4&&src+105<=count&&same(src,src+37)&&same(src+42,src+97)&&same(src+48,src+103)){
    const span=Math.abs(data[i]-data[i+18*16])+Math.abs(data[i+2]-data[i+18*16+2])
    const sections=span>5.4?large:span>1.55?small:tiny
    for(let j=1;j<sections.length;j++){
     const a=sections[j-1],b=sections[j]-1
     const x=src+a*6,y=src+b*6,u=src+42+a*9,v=src+42+b*9
     if(span>4.1){
      facet(x,y+1,y+2);facet(x,y+2,x+5)
      facet(u,v+1,v+2);facet(u,v+2,u+5)
     }else{facet(x,y+1,v+2);facet(x,v+2,u+5)}
     facet(u+6,v+7,u+8)
    }
    src+=105
   }else if(t===10){
    // Only combine cutouts with a common trunk. Keep the one facing
    // the water on distant hills, and every plane on nearby trees.
    if(src+12<=count&&data[i+108]===10&&data[i]*data[i]+data[i+2]*data[i+2]>155*155&&
       trunk(i,i+96)&&trunk(i+2,i+98)){
     copy(src+(facing(i)>facing(i+96)?0:6),6);src+=12
    }else keep(6)
   }else if(t===-1&&data[i+1]>0&&data[i+17]>0&&data[i+33]>0){
    if(blade++%3===0)copy(src,3)
    src+=3
   }else keep(3)
  }
  return out.subarray(0,dst)
 }

 // Replay only the primitive boundaries of the deterministic builder.
 // No transforms or shading are repeated. A tube has one fan at the start,
 // a strip for each segment, and an end fan interleaved with its last strip.
 function tube(n,r,s){
  const start=src,finish=start+(6*n-9)*s
  src+=6*n*s
  // Draw sub-pixel rope segments as soft-edged strips. Recover each
  // centre from a cap fan or by stepping in from a ring along its normal.
  if(ship&&rigging&&data[start*16+12]===6&&r<.05){
   const rgb=data.subarray(start*16+8,start*16+11)
   let from=data.subarray(start*16,start*16+3)
   for(let j=1;j<n;j++){
    const last=j===n-1,i=16*(last?finish+6:start+s*(6*j-3)+2)
    const to=last?data.subarray(i,i+3):[0,1,2].map(k=>data[i+k]-r*data[i+3+k])
    const axis=sub(to,from)
    for(const [p,side] of [[from,-1],[from,1],[to,1],[from,-1],[to,1],[to,-1]])
     rigging.push(...p,...axis,r*side,0,...rgb,1,0,0,0,0)
    from=to
   }
   return
  }
  if(dory&&r<=.009&&s===7&&n===2){
   // Low copper and iron stud heads. Only their outer discs show.
   quad(finish+7,finish+25,finish+43,finish+61)
   return
  }
  let sides=ship||station?(r<.05?3:r<.13?5:7):r<.004?3:r<.015?4:r<.05?7:Math.ceil(s/2)
  sides=Math.min(s,sides)
  const caps=!(ship&&r<.06||station&&r<.05||oar&&r<.002||n>2)
  const stride=n>19&&!ship?2:1
  for(let j=0;j<sides;j++){
   let a=Math.round(s*j/sides),b=Math.round(s*(j+1)/sides)-1
   if(caps){
    tri(start+3*a,start+3*b+1,start+3*a+2)
    tri(finish+9*a+6,finish+9*a+7,finish+9*b+8)
   }
   for(let k=1;k<n;k+=stride){
    const end=Math.min(k+stride-1,n-1)
    const i=start+s*(6*k-3),f=start+s*(6*end-3)
    const step=k===n-1?9:6,next=end===n-1?9:6
    quad(i+step*a,i+step*b+1,f+next*b+2,f+next*a+5)
   }
  }
 }
 build({
  group(p,r,fn){fn()},
  quad(){keep(6)},
  tri(){keep(3)},
  cyl(a,b,r,m,s=10){tube(2,r,s)},
  tube(pts,r,m,s=6){tube(pts.length,r,s)},
  box(c,size){
   // Window bars, compass ticks and lamp vents have one exposed face.
   if(station&&size[2]<=.055||lamp&&size[2]<.004){copy(src+30,6);src+=36}
   else if(build===buildCompass){copy(src+18,6);src+=36}
   else keep(36)
  },
  ball(c,r,m,s=10){
   const rows=Math.ceil(s*.55)
   if(!station||r[0]>.1){keep(6*rows*s);return}
   for(let j=0;j<4;j++){
    const i=src+Math.round(j*s/4)*6
    const k=src+(Math.round((j+1)*s/4)-1)*6
    const mid=6*s*(Math.round(rows/2)-1)
    tri(i,k+mid+2,i+mid+5)
    tri(i+mid+5,k+mid+2,k+6*s*(rows-1)+2)
   }
   src+=6*rows*s
  }
 })
 return src===count?out.subarray(0,dst):data
}
