const holdFrames=[
 [8,8,224,367,4,0,385,630,209,629,0.111,151,626,29,272,629,39],
 [244,8,227,364,4,630,390,624,211,1253,0.111,153,1251,27,275,1253,39],
 [483,8,248,359,426,0,433,628,652,626,0.109,610,626,26,712,625,31],
 [743,8,244,358,426,628,426,626,650,1250,0.109,610,1250,26,713,1250,31],
 [999,8,143,336,932,0,270,633,1063,630,0.101,1020,630,24,1116,629,42],
 [1154,8,147,329,927,633,277,621,1063,1253,0.101,1021,1253,24,1116,1253,42],
 [1313,8,102,269,79,3,246,648,201,646,0.079,150,646,26,252,644,42],
 [8,387,116,269,406,3,279,648,529,646,0.079,478,646,26,580,644,42],
 [136,387,96,269,88,651,215,603,200,1249,0.085,150,1249,26,248,1248,40],
 [244,387,182,269,362,651,408,603,477,1249,0.085,426,1249,26,523,1248,40],
 [438,387,165,366,856,0,294,651,1015,646,0.107,969,646,44,1063,644,45],
 [615,387,252,297,728,652,510,602,1028,1247,0.094,971,1246,44,1083,1247,36],
 [879,387,120,56,555,1038,336,157,731,1113,0.068]
];
// Playable 8 and 10. Coordinates on the two source sheets retain the points
// where each shoe bears weight and the joints that turn through each gesture.
function drawHoldPerson(c,atlas,who,x,y,dir,f,pose,fx,t=0){
 const ten=at(10),line=msgCur?.text,elapsed=motionOff||!line?10:Math.max(0,(performance.now()-shownAt)/1000);
 const reaching=ten&&line===QUEST[10].steps[0].say;
 const seen=ten&&!untold(10).includes(1);
 const joke=ten&&!untold(10).includes(2);
 const smooth=u=>u<0?0:u>1?1:u*u*(3-2*u);
 const span=(s,a,b,d,e)=>smooth((s-a)/(b-a))*smooth((e-s)/(e-d));
 const left=x<138?-1:1;
 const blink=fx===1&&!motionOff;
 c.save();c.translate(x,y);
 function shade(u,v,w,h,a,r=0){
  c.save();c.translate(u,v);c.rotate(r);c.scale(w,h);
  const g=c.createRadialGradient(0,0,0,0,0,1);
  g.addColorStop(0,'#120804');g.addColorStop(.55,'#120804ac');g.addColorStop(1,'#12080400');
  c.globalAlpha=a;c.fillStyle=g;c.fillRect(-1,-1,2,2);c.restore();
 }
 function soles(pts,rootX,rootY,z){
  shade(8*left,1.7,18,3.4,.43,.17*left);
  shade(-1,-.68,11.5,3.3,.5);
  for(let k=0;k<pts.length;k+=3){
   const u=(pts[k]-rootX)*z,v=(pts[k+1]-rootY)*z,r=pts[k+2]*z;
   shade(u+1.4*left,v,r+3,1.25,.65,.2*left);
   shade(u,v-.2,r+.83,1,.85);
  }
 }
 // Pivot a joint using its own painted sleeve, glove-free hand or collar.
 function clip(points,fn){
  c.save();c.beginPath();c.moveTo(points[0],points[1]);
  for(let j=2;j<points.length;j+=2)c.lineTo(points[j],points[j+1]);
  c.closePath();c.clip();fn();c.restore();
 }
 function turn(cx,cy,r){c.translate(cx,cy);c.rotate(r);c.translate(-cx,-cy)}
 function lid(u,v,r,w,col='#c0825c'){
  if(!blink)return;
  c.save();c.translate(u,v);c.rotate(r);c.scale(w/20,w/20);
  c.fillStyle=col;c.beginPath();c.ellipse(0,0,10,5,0,0,Math.PI*2);c.fill();
  c.strokeStyle='#5f321f';c.lineWidth=1.8;c.beginPath();c.moveTo(-10,.3);c.quadraticCurveTo(-1,5,9,-.6);c.stroke();c.restore();
 }
 function frame(i,fn){
  const [u,v,w,h,l,a,W,H,bx,by,z,...pts]=holdFrames[i];
  soles(pts,bx,by,z);c.save();c.scale(z,z);c.translate(-bx,-by);
  const paint=()=>c.drawImage(atlas,u,v,w,h,l,a,W,H);
  if(fn)fn(paint);else paint();
  c.restore();
 }
 if(who==='kmother'){
  // The lower bunk supports her at the hem of the blanket.
  shade(-3,-30,20,3,.79,-.066);
  const s=line==='Mother is folding the blanket into a pillow for Donald.'?elapsed:t;
  const lay=!motionOff&&s>1.72;
  frame(lay?3:2,paint=>{
   if(lay){
    paint();lid(647,723,-.41,17);lid(672,711,-.32,8);
   }else{
    // Looking up from the fold before laying it down.
    const a=motionOff?0:-.11*smooth((s-1.12)/.58);
    clip([415,112,557,112,586,129,614,156,637,177,652,175,715,175,885,179,885,640,415,640],paint);
    turn(618,143,a);
    clip([480,-4,732,-4,732,171,670,177,617,178,577,138,516,124,480,124],paint);
    lid(655,128,-.13,18);lid(678,117,-.23,8);
   }
  });
 }else if(who==='piper'){
  shade(-1,-28,19,3,.8,-.096);
  // Only a small acknowledgment on seeing him. Keep both drones clear
  // of his face, his hand off the holes and his mouth free of the pipes.
  const glance=line===ORIG[8].p[2]||line==='A young man who had no money for his passage.';
  const nod=glance&&!motionOff?span(elapsed,.12,.48,1.14,1.54):0;
  frame(nod>.83?1:0,paint=>{
   if(nod>.83){paint();lid(199,729,-.19,16);return}
   clip([0,119,113,119,165,146,182,158,212,148,234,136,249,39,385,39,385,635,0,635],paint);
   turn(181,141,.14*nod);
   clip([81,-8,254,-8,249,45,229,127,201,157,147,154,123,136,80,139],paint);
   lid(212,85,-.33,16);lid(235,74,-.38,7);
  });
 }else if(who==='annie'){
  const meet=ten||!untold(8).includes(1);
  const reply=line===ORIG[8].p[1]||line==='Annie grins at you.';
  const grin=meet&&(motionOff||!reply||elapsed>.24);
  frame(grin?5:4,paint=>{
   const a=motionOff?0:grin&&reply?.093*span(elapsed,.22,.51,.65,1.23):!grin?-.075*span(t,.38,.91,1.35,2.1):0;
   const dy=grin?629:0;
   clip([929,140+dy,1000,140+dy,1024,124+dy,1072,130+dy,1114,117+dy,1213,117+dy,1213,1270,929,1270],paint);
   turn(1058,116+dy,a);
   clip([940,dy-14,1170,dy-14,1170,133+dy,1105,132+dy,1091,139+dy,1057,146+dy,1003,124+dy,940,133+dy],paint);
   if(grin){lid(1017,704,.22,18);lid(994,711,.08,8)}
   else{lid(1015,77,.02,18);lid(995,78,.02,8)}
  });
 }else if(who==='donald'&&!ten){
  const s=line==='Donald says it is like being a loaf in an oven.'?elapsed:t;
  const up=motionOff?1:span(s,.44,.89,2.38,2.89);
  frame(up>.12?7:6,paint=>{
   if(up>.12){
    clip([399,4,589,4,589,168,578,175,567,220,569,268,693,268,693,660,399,660],paint);
    c.save();turn(568,185,.83*(1-up));
    clip([594,56,688,56,688,255,583,255,560,222,574,172],paint);c.restore();
    lid(545,78,-.47,15);
   }else{paint();lid(216,75,-.47,15)}
  });
 }else if(who==='donald'){
  if(seen){
   const [u,v,w,h,l,a,W,H,bx,by,z]=holdFrames[12];
   c.save();c.translate(20.7,-34.8);
   shade(.25,2.9,13,3,.81,-.09);
   c.drawImage(atlas,u,v,w,h,(l-bx)*z,(a-by)*z,W*z,H*z);
   c.restore();
  }
  if(!joke)frame(8,paint=>{paint();lid(203,746,-.08,17);lid(225,739,-.09,10)});
  else frame(9,paint=>{
   // The shoulder leads, then the fingertip touches the grey tufts.
   const u=motionOff?1:smooth((elapsed-.03)/.34)-.53*span(elapsed,.86,1.13,1.25,1.55);
   clip([341,636,555,636,550,770,536,780,530,821,540,845,577,868,577,1270,341,1270],paint);
   c.save();turn(546,807,-.21*(1-u));
   clip([521,776,555,764,784,765,783,868,578,868,532,842],paint);c.restore();
   lid(507,747,-.4,16);lid(529,734,-.4,9);
  });
 }else if(who===HERO){
  const s=1.87+(y-168)*.0035;
  if(!hero.moving&&dir==='left'&&(seen||reaching)&&Math.abs(x-104)<1&&Math.abs(y-156)<1){
   frame(11,paint=>{
    const release=motionOff?0:reaching?1-smooth(elapsed/.54):0;
    clip([725,643,1260,643,1260,1260,910,1260,919,952,878,903,867,874,724,847],paint);
    c.save();turn(873,901,-.49*release);
    clip([725,866,863,867,891,902,898,935,723,967],paint);c.restore();
    lid(891,756,.36,16);lid(868,744,.36,8);
   });
  }else if(!hero.moving&&dir==='right'&&!ten&&x<210){
   frame(10,paint=>{paint();lid(1015,83,-.31,18);lid(1041,72,-.34,8)});
  }else{
   const turn=['left','down','right','up'].indexOf(dir),reverse=hero.moving&&turn===0;
   let i=turn;
   if(hero.moving){
    if(turn===1||turn===3)i=(turn===1?4:8)+f;
    else{
     const step=Math.floor(hero.dist/(3.6*s))%8;
     i=12+(Math.min(x,320-x)<11.25*s?(step<4?2:6):step);
    }
   }
   const pts=lochKirstyFeet[i];
   soles(reverse?pts.map((v,k)=>k%3?v:-v):pts,0,0,s);
   c.scale(reverse?-s:s,s);
   c.drawImage(shore.girl,i%4*192,Math.floor(i/4)*312,192,312,-12,-37,24,39);
   if(!hero.moving&&turn!==3&&!motionOff&&fx)c.drawImage(shore.girl,i*192,1560+(fx===2?64:0),192,64,-12,-37,24,8);
  }
 }
 c.restore();
}
