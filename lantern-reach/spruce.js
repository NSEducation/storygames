// Crossed planes carry needles and cones. Generate four different silhouettes
// with branching, drooping boughs extending out from one tapered trunk.
function woodland(){
 const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d')
 canvas.width=1536;canvas.height=768
 const random=rand(1743)
 function line(x,y,u,v,r,g){
  ctx.strokeStyle='rgb('+g+','+g+','+g+')'
  ctx.lineWidth=r
  ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.stroke()
 }
 for(let i=0;i<4;i++){
  const mid=i*384+192
  line(mid,25,mid,768,4,62)
  line(mid,408,mid,768,8,55)
  for(let j=0;j<270;j++){
   const z=j/270,y=17+662*z,side=random()<.5?1:-1
   const l=(.35+.64*random())*(7+165*pow(z,.75))*(1-.13*i/4)
   const lift=-.52+.51*random()+.5*z
   const g=66+random()*94
   let x=mid,h=y
   for(let k=1;k<=12;k++){
    const t=k/12,u=mid+side*l*t,v=y+l*(t*lift-t*t*.33)
    line(x,h,u,v,4-2*t,g)
    x=u;h=v
    for(let q=0;q<6;q++){
     const b=1+random()*16*(1.26-t*.74)
     line(x,h,u+side*b*(random()*1.4-.3),v+b*(random()*1.82-1.48),1+random()*3,g+random()*64)
    }
   }
  }
 }
 return canvas
}
