// A fictional harbour in Mi'kma'ki. Distances are in metres.
const station=[27,6,-86], beacon=add(station,[0,16,0]);
const banks=[[48,-90,39,26,6],[110,-115,50,48,12],[-105,-44,55,33,8],[-76,33,42,32,7],[62,53,57,25,9],[96,0,42,53,14]];
function clearOfShore(x,z,border){
 return banks.every(([px,pz,w,d])=>hypot((x-px)/(w+border),(z-pz)/(d+border))>1.03)
}
function buildCoast(m){
 const rng=rand(7354),pick=a=>a[Math.floor(rng()*a.length)]
 function spruce(x,y,z,h,far){
  const radius=h*(.20+.102*rng()),lean=h*(rng()-.5)*.14
  const mat={t:'spruce',c:pick(['#274435','#354b36','#254436','#41553c','#2b4436'])}
  const variety=Math.floor(rng()*4),u=.25*variety
  const count=far?2:3,rotation=rng()*tau
  for(let i=0;i<count;i++){
   const a=rotation+i*Math.PI/count
   const r=sin(a)*radius,f=cos(a)*radius
   m.quad([x-r,y,z-f,.57],[x+r,y,z+f,.57],[x+r+lean,y+h,z+f],[x-r+lean,y+h,z-f],mat,[[u,1],[u+.25,1],[u+.25,0],[u,0]])
  }
 }
 const granite=['#827b73','#827a70','#645e59','#968c80','#7e776e','#686461'].map(c=>({t:'rock',c,s:3.8,rough:.75}))
 function outcrop(x,y,z,r,h,d){
  const c=pick(granite),a=rng()*tau,bias=(rng()-.5)*.47
  let prev
  for(let j=0;j<3;j++){
   let row=[]
   for(let i=0;i<7;i++){
    const t=i*tau/7+a+j*.11,v=(j===0?1.1:j===1?.86:.54)*(.76+.42*rng())
    let f=sin(t)*v,g=cos(t)*v
    row.push([x+r*(f+.09*j),y+h*([-1,.19,.64][j]+rng()*.23+f*bias),z+g*d,j===0?.25:j===1?.76:1])
   }
   if(j)for(let i=0;i<7;i++){
    const k=(i+1)%7;m.quad(prev[i],prev[k],row[k],row[i],c)
    if(j===2)m.tri(row[i],row[k],[x+r*.15,y+h*.82,z],c)
   }
   prev=row
  }
 }
 // Distant islands in overlapping layers, with a narrow sea passage to the sunset
 for(let layer=0;layer<3;layer++){
  const count=440,distance=[200,350,690][layer]
  const c=['#344746','#405258','#64737a'][layer]
  let prev
  for(let i=0;i<=count;i++){
   let t=tau*i/count-.065
   const dist=distance*(1+.125*sin(t*9+layer)), x=sin(t)*dist,z=-cos(t)*dist
   const space=clamp((1-cos(t+.065)-[.072,.028,.008][layer])*18)
   let h=space*distance*(.047+.024*layer+.025*sin(t*4+layer*11)+.018*cos(t*10+layer)+.009*sin(24*t)+.009*rng())-1.1
   let p=[x,h,z]
   if(prev)m.quad([prev[0],-3,prev[2]],[x,-3,z],p,prev,c)
   if(h>.5&&layer<2)for(let j=0;j<5;j++)spruce(x+rng()*6,h-3,z,3.4+4.3*rng(),true)
   prev=p
  }
 }
 for(let k=0;k<banks.length;k++){
  const [cx,cz,w,d,h]=banks[k],detail=k===0||k===2
  function height(f,a){
   const v=f+.026*sin(a*8)+.02*cos(a*15)
   const slope=k===0?clamp((v-.685)/.33):clamp((v-.21)/.83)
   return h-(h+2.4)*slope*slope+(k===0?.05:1.4)*sin(a*7+f*3)*f+.45*max(0,v-.64)*sin(32*a)
  }
  const turf={t:'grass',s:3.6,c:k===0?'#8d8446':'#6c733e'}
  const n=detail?83:52
  let prev
  for(let l=0;l<=12;l++){
   const row=[]
   for(let i=0;i<n;i++){
    const a=i*tau/n+sin(l*4+i)*.008,f=l*.09
    const y=height(f,a)
    const p=[cx+w*f*sin(a),y,cz+d*f*cos(a),.89+rng()*.11]
    row.push(p)
   }
   if(prev)for(let i=0;i<n;i++){
    let j=(i+1)%n
    m.quad(prev[i],row[i],row[j],prev[j],row[i][1]<h*.63?granite[0]:turf)
   }prev=row
  }
  for(let i=0;i<(detail?536:135);i++){
   let a=rng()*tau, f=.82+.205*rng(),x=cx+w*f*sin(a),z=cz+d*f*cos(a)
   const s=(detail?.18:.73)+rng()**2.55*3.45
   outcrop(x,max(-.32,height(f,a)-s*.16),z,s,s*(.44+.66*rng()),s*(.62+.5*rng()))
  }
  for(let i=0;i<175;i++){
   let a=rng()*tau,f=sqrt(rng())*.79,x=cx+w*f*sin(a),z=cz+d*f*cos(a)
   if(k===0&&x<57)continue
   let y=height(f,a)-.43
   spruce(x,y,z,(k===0?2:3)+rng()*6,i>66)
  }
  if(k===0)for(let i=0;i<1480;i++){
   const a=rng()*tau,f=.38+.424*rng(),x=cx+w*f*sin(a),z=cz+d*f*cos(a)
   if(z<-81&&z>-97&&x>22&&x<55)continue
   const y=height(f,a)-.13,s=.14+rng()*.38
   for(let j=0;j<3;j++){
    const u=x+.2*rng()
    m.tri([u-s*.13,y,z,.5],[u+s*.13,y,z,.56],[u+s*(rng()-.15),y+s*(.7+.8*rng()),z+s*.28],pick(['#c8ac65','#a79546','#bfad66','#7a813e']))
   }
  }
 }
}
