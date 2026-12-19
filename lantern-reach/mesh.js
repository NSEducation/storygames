'use strict';
// All positions in metres. The dory points down the negative Z axis.
const tau=Math.PI*2, {cos,sin,sqrt,abs,min,max,atan2,hypot,pow}=Math;
const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]], sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],
 mul=(a,s)=>[a[0]*s,a[1]*s,a[2]*s], dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],
 cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x],
 norm=a=>mul(a,1/(sqrt(dot(a,a))||1)), clamp=(x,a=0,b=1)=>min(b,max(a,x)), mix=(a,b,t)=>a+(b-a)*t;
const O=[0,0,0],X=[1,0,0],Y=[0,1,0],Z=[0,0,1];
function basis(x=X,y=Y,z=Z,p=O){return [x[0],x[1],x[2],0,y[0],y[1],y[2],0,z[0],z[1],z[2],0,p[0],p[1],p[2],1]}
function M(a,b){
 const r=[];
 for(let j=0;j<16;j+=4)for(let i=0;i<4;i++)r.push(a[i]*b[j]+a[i+4]*b[j+1]+a[i+8]*b[j+2]+a[i+12]*b[j+3]);return r
}
function tr(p=O,[x,y,z]=O){
 const i=cos(x),j=sin(x),k=cos(y),l=sin(y),s=sin(z),c=cos(z);
 return basis([c*k,s*k,-l],[c*l*j-s*i,s*l*j+c*i,k*j],[c*l*i+s*j,s*l*i-c*j,k*i],p)
}
function pos(m,[x,y,z],w=1){return [0,1,2].map(i=>m[i]*x+m[4+i]*y+m[8+i]*z+m[12+i]*w)}
function view(p,dir,up){
 let z=norm(mul(dir,-1)), x=norm(cross(up,z)),y=cross(z,x)
 return [x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(p,x),-dot(p,y),-dot(p,z),1]
}
function camera(p,dir,up,fov,aspect){
 const f=1/Math.tan(fov*.5),a=.043,b=2700;
 return M([f/aspect,0,0,0,0,f,0,0,0,0,(b+a)/(a-b),-1,0,0,2*a*b/(a-b),0],view(p,dir,up))
}
function rand(seed){return ()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)}
const textures=['wood','paint','iron','fabric','rock','grass','rope','roof','ripple','foam','spruce'];
class Mesh{
 constructor(){this.data=new Float32Array(1024*16);this.count=0;this.matrix=basis()}
 group(p,r,fn){const prev=this.matrix;this.matrix=M(prev,tr(p,r));fn();this.matrix=prev}
 material(mat){
  if(mat===this.mat)return
  this.mat=mat
  const m=typeof mat==='string'?{c:mat}:mat, v=parseInt((m.c||'#ffffff').slice(1),16)
  this.rgb=[v>>16,v>>8&255,v&255].map(x=>pow(x/255,2.2))
  this.s=1/(m.s||1);this.tx=textures.indexOf(m.t);this.rough=m.rough??.68;this.metal=m.metal||0;this.glow=m.glow||0
 }
 vertex(p,n,uv){
  let i=this.count++*16,d=this.data
  if(i>=d.length){this.data=new Float32Array(d.length*2);this.data.set(d);d=this.data}
  const m=this.matrix
  for(let j=0;j<3;j++){
   d[i+j]=m[j]*p[0]+m[4+j]*p[1]+m[8+j]*p[2]+m[12+j]
   d[i+3+j]=m[j]*n[0]+m[4+j]*n[1]+m[8+j]*n[2]
   d[i+8+j]=this.rgb[j]
  }
  d[i+6]=uv[0]*this.s;d[i+7]=uv[1]*this.s
  d[i+11]=p[3]??1;d[i+12]=this.tx;d[i+13]=this.rough;d[i+14]=this.metal;d[i+15]=this.glow
 }
 tri(a,b,c,m,uv,ns){
  this.material(m)
  let n=ns?ns[0]:norm(cross(sub(b,a),sub(c,a)))
  if(!uv){const i=abs(n[0])>.7?2:0,j=abs(n[1])>.7?2:1;uv=[[a[i],a[j]],[b[i],b[j]],[c[i],c[j]]]}
  this.vertex(a,n,uv[0]);this.vertex(b,ns?ns[1]:n,uv[1]);this.vertex(c,ns?ns[2]:n,uv[2])
 }
 quad(a,b,c,d,m,uv,n){
  this.tri(a,b,c,m,uv,n);this.tri(a,c,d,m,uv&&[uv[0],uv[2],uv[3]],n&&[n[0],n[2],n[3]])
 }
 box(center,size,mat,rot=O){
  this.group(center,rot,()=>{
   for(let k=0;k<3;k++)for(let sign of [-1,1]){
    let i=(k+1)%3,j=(k+2)%3, flip=size[i]<size[j]
    if(flip)[i,j]=[j,i]
    let s=sign*(flip?-1:1)
    const u=center[i]+center[k]*.23,v=center[j]+center[k]*.137
    let pts=[],uv=[]
    for(let [x,y] of [[-1,-1],[1,-1],[1,1],[-1,1]]){
     let p=[];p[k]=size[k]*.5*sign;p[i]=size[i]*.5*x;p[j]=size[j]*.5*y*s
     pts.push(p);uv.push([p[i]+u,p[j]+v])
    }
    this.quad(...pts,mat,uv)
   }
  })
 }
 cyl(a,b,r,mat,sides=10,rEnd=r){this.tube([a,b],r,mat,sides,rEnd)}
 tube(pts,r,m,sides=6,rEnd=r){
  let prev,u=0,axis
  for(let j=0;j<pts.length;j++){
   const a=pts[j], b=pts[min(pts.length-1,j+1)],c=pts[max(j-1,0)],t=norm(sub(b,c))
   if(j)u+=hypot(...sub(a,c))
   if(!axis)axis=abs(t[1])<.91?Y:X
   const v=norm(cross(t,axis));axis=cross(v,t)
   const R=mix(r,rEnd,j/(pts.length-1)), ring=[]
   for(let i=0;i<=sides;i++){
    const l=i/sides*tau,n=add(mul(axis,cos(l)),mul(v,sin(l))),p=add(a,mul(n,R))
    ring.push([p,n,[u,l*r]])
    if(!i)continue
    const [d,nd,vd]=ring[i-1]
    if(!j)this.tri(a,p,d,m)
    else{
     const [e,ne,ve]=prev[i-1],[f,nf,vf]=prev[i]
     this.quad(e,f,p,d,m,[ve,vf,ring[i][2],vd],[ne,nf,n,nd])
     if(j===pts.length-1)this.tri(a,d,p,m)
    }
   }prev=ring
  }
 }
 ball(center,radii,m,sides=10,rot=O){
  this.group(center,rot,()=>{
   let prev;const rows=Math.ceil(sides*.55)
   for(let j=0;j<=rows;j++){
    const lat=(j/rows-.5)*Math.PI,ring=[]
    for(let i=0;i<=sides;i++){
     const l=i*tau/sides,d=[sin(l)*cos(lat),sin(lat),cos(l)*cos(lat)]
     const p=d.map((x,k)=>x*radii[k]),n=norm(d.map((x,k)=>x/radii[k])),uv=[l*radii[0],lat*radii[1]]
     ring.push([p,n,uv])
     if(i&&j){const [a,b,c]=prev[i-1],[e,f,g]=prev[i],[h,k,w]=ring[i-1];this.quad(a,e,p,h,m,[c,g,uv,w],[b,f,n,k])}
    }prev=ring
   }
  })
 }
}
