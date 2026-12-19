// An imagined timber light station. Seal Island inspired the octagonal shaft,
// Gabarus the white walls, red lantern, gallery and projecting gable entrance.
// Coordinates in metres, measured from the centre of the tower at ground level.
function buildStation(m) {
  const paint = c => ({c,t:'paint',s:1.6,rough:.64});
  const iron = c => ({c,t:'iron',s:1.2,rough:.43,metal:.36});
  const white = paint('#eee9d9'), trim = paint('#fffbed'), shade = paint('#bdb9a9');
  const siding = {t:'roof',s:1.35,c:'#e5e3d9',rough:.79};
  const roof = {t:'roof',s:1.8,c:'#99422e',rough:.73};
  const door = paint('#9e3124'), red = iron('#c03821'), lip = iron('#84251d');
  const rail = iron('#322e2a'), copper = iron('#a97536');
  const masonry = {t:'rock',c:'#847e74',s:1.35,rough:.91};
  const spruce = {t:'wood',s:1.4,c:'#97846c',rough:.87};
  const panes = {c:'#284048',metal:.25,rough:.08};
  const lit = {c:'#ffbb6f',glow:1.45,rough:.18};
  const box = (x,y,z,w,h,d,mat,rot) => m.box([x,y,z],[w,h,d],mat,rot);
  const group = (x,y,z,angle,draw) => m.group([x,y,z],[0,angle,0],draw);
  const pi = Math.PI;
  const cos = Math.cos, sin = Math.sin;
  const corner = Math.tan(pi/8);
  function beam(a,b,width,depth,mat) {
    const [x,y,z]=a, dx=b[0]-x, dy=b[1]-y, dz=b[2]-z;
    const length=Math.hypot(dx,dy,dz);
    group(x+dx/2,y+dy/2,z+dz/2,Math.atan2(dx,dz),()=>{
      box(0,0,0,width,depth,length,mat,[-Math.asin(dy/length),0,0]);
    });
  }
  // Local forward is out through the sash. One raised frame casts the
  // shadows on the glass, including the meeting rail of the two sashes.
  function windowFrame(x,y,z,w,h,light=false,outer=trim) {
    box(x,y,z,w+.2,h+.2,.13,outer);
    box(x,y,z+.071,w+.025,h+.025,.02,rail);
    box(x,y,z+.087,w,h,.014,light ? lit : panes);
    for (const a of [-1,1]) {
      box(x+a*w*.5,y,z+.099,.046,h,.055,white);
      box(x+a*w/6,y,z+.099,.026,h,.03,white);
      box(x,y+a*h*.25,z+.099,w,.024,.03,white);
    }
    box(x,y,z+.104,w,.058,.054,trim);
    box(x,y-h/2-.092,z+.04,w+.32,.094,.27,shade);
    box(x,y+h/2+.105,z+.01,w+.29,.09,.22,trim);
  }
  function entrance(x,y,z,w,h,colour) {
    box(x,y+h/2,z,w+.28,h+.08,.15,trim);
    box(x,y+h/2,z+.079,w+.024,h+.023,.026,rail);
    box(x,y+h/2,z+.1,w,h,.03,colour);
    for(let i=-1;i<=1;i+=2) {
      for(const k of [.26,.73]) {
        box(x+i*.218*w,y+h*k,z+.118,w*.363,h*.39,.02,lip);
        box(x+i*.218*w,y+h*k,z+.137,w*.307,h*.362,.018,colour);
      }
    }
    box(x,y+h+.1,z,w+.42,.13,.26,trim);
    box(x,y-.017,z+.12,w+.29,.083,.32,spruce);
    box(x+.375*w,y+h*.49,z+.14,.052,.22,.03,rail);
    m.ball([x+.375*w,y+h*.52,z+.188],[.048,.048,.05],copper,7);
  }
  // A gable faces +Z, with the ridge running in the Z direction.
  function gable(w,d,wall,rise,cladding,top,base=true) {
    const half=w/2, end=d/2, pitch=rise/half;
    if(base) {
      box(0,-.42,0,w+.09,1.68,d+.07,masonry);
      box(0,.426,0,w+.15,.129,d+.16,shade);
    }
    const low=base ? .48 : 0;
    box(0,(wall+low)/2,0,w,wall-low,d,cladding);
    const eave=Math.min(.265,w*.07);
    const l=Math.hypot(eave+half,rise+eave*pitch);
    for(const s of [-1,1]) {
      const z=s*end;
      m.tri([-s*half,wall,z],[s*half,wall,z],[0,wall+rise,z],cladding,
        [[0,0],[w,0],[half,rise]]);
      for(const a of [-1,1]) {
        box(a*(half-.046),(wall+low)/2,z,.14,wall-low,.08,trim);
        box(a*half,(wall+low)/2,z-s*.06,.072,wall-low,.166,trim);
        const f=s*(end+eave);
        beam([0,wall+rise,f],[a*(half+eave),wall-eave*pitch,f],.105,.18,white);
      }
      box(s*(half+eave)/2,wall+(rise-pitch*eave)/2+.049,0,l,.14,d+2*eave,top,[0,0,-s*Math.atan(pitch)]);
      box(s*(half+eave),wall-eave*pitch,0,.097,.18,d+2*eave+.07,white);
    }
    box(0,wall+rise+.112,0,.179,.113,d+2*eave+.085,lip);
  }

  // Polygonal rings with a face, not a corner, towards the sea. The
  // supplied radius reaches the flat of each face (the apothem).
  function p(a,r,y) { return [sin(a)*r,y,cos(a)*r]; }
  function course(y,r,upper,t,finish,n=8) {
    const norm=1/cos(pi/n);
    for(let k=0;k<n;k++) {
      const a=(2*k-1)*pi/n, b=(2*k+1)*pi/n;
      m.quad(p(a,r*norm,y),p(b,r*norm,y),p(b,t*norm,upper),p(a,t*norm,upper),finish);
    }
  }
  function cap(y,r,finish,n=8) {
    for(let k=0;k<n;k++) {
      const j=r/cos(pi/n);
      m.tri([0,y,0],p((2*k-1)*pi/n,j,y),p((2*k+1)*pi/n,j,y),finish);
    }
  }
  course(-1.4,3,.43,3,masonry);
  course(.43,3,.52,2.95,shade);
  // Paint the lap shadow into each course. Thin projecting edges shimmer
  // when viewed from a moving boat, especially through the spyglass.
  const radius = y => 2.94-.092*(y-.52);
  const faces = ['#e5e3da','#eeeade','#eae8df','#e9e7dd','#e5e2d7'].map(c=>({...siding,c}));
  for(let i=0;i<8;i++) group(0,0,0,i*pi/4,()=>{
    const count=79, step=(12.98-.52)/count;
    for(let n=0;n<count;n++) {
      const y=.52+n*step, h=y+step;
      const a=radius(y)+.012,b=radius(h)+.012;
      const shadow=n<3 ? .86 : n>74 ? .68 : 1;
      const u=(n*7+i*13)%17*.094;
      m.quad([-a*corner,y,a,shadow],[a*corner,y,a,shadow],
        [b*corner,h,b,shadow*.78],[-b*corner,h,b,shadow*.78],
        faces[(i+n*n+3*n)%5],[[u-a*corner,y],[u+a*corner,y],[u+b*corner,h],[u-b*corner,h]]);
    }
    for(const side of [-1,1]) {
      beam([side*(radius(.48)*corner-.038),.48,radius(.48)+.037],
        [side*(radius(13)*corner-.038),13,radius(13)+.037],.068,.112,trim);
    }
    // Little upright window boxes project out from the sloping walls.
    for(const h of (i===0?[5.11,9.11]:i===6?[3.31,7.06,10.71]:i===2?[6.5]:i===4?[4.53,8.68]:[])) {
      box(0,h,radius(h),.99,1.52,.27,shade);
      windowFrame(0,h,radius(h)+.143,.77,1.18,false,door);
    }
  });
  group(0,0,3.32,0,()=>{
    gable(2.17,1.94,2.91,.94,siding,roof);
    entrance(0,.51,.978,1.105,2.08,door);
    for(let i=0;i<3;i++) box(0,.37-i*.17,1.24+i*.29,1.54,.18,.31,spruce);
    for(const x of [-.638,.638]) beam([x,.33,1.1],[x,-.22,1.93],.11,.227,shade);
  });

  // Gallery, knees and projecting timber cornice.
  course(12.89,1.83,13.03,1.89,white);
  course(13.03,1.875,13.56,2.32,shade);
  course(13.56,2.32,13.56,2.58,shade);
  course(13.56,2.58,13.73,2.58,white);
  course(13.73,2.58,13.77,2.64,shade);
  course(13.77,2.64,13.865,2.64,rail);
  cap(13.865,2.64,rail);
  for(let i=0;i<8;i++) group(0,0,0,i*pi/4,()=>{
    for(const x of [-.53,.53]) {
      beam([x,12.46,1.83],[x,13.59,2.504],.143,.173,white);
      box(x,12.57,1.87,.187,.28,.19,white);
    }
    const a=2.52*corner;
    for(const x of [-a,0]) {
      m.cyl([x,13.83,2.52],[x,14.86,2.52],.037,rail,6);
      box(x,13.92,2.52,.118,.16,.107,rail);
      m.ball([x,14.841,2.52],[.06,.061,.06],rail,6);
    }
    for(const y of [14.31,14.831]) m.cyl([-a,y,2.52],[a,y,2.52],y>14.4 ? .044 : .025,rail,6);
  });

  // Lantern and concentric glass prisms. Leave the outer panes open so
  // that the light can be seen within the cast iron posts from any angle.
  course(13.865,1.55,14.02,1.55,lip);
  course(14.02,1.45,15.015,1.45,red);
  course(15.015,1.45,15.055,1.53,lip);
  course(15.055,1.53,15.16,1.53,red);
  cap(15.16,1.53,rail);
  const lens = {c:'#ffe49d',rough:.12,glow:8};
  const lensEdge = {c:'#ffab42',rough:.14,glow:2.8};
  m.cyl([0,15.12,0],[0,15.43,0],.485,copper,16,.36);
  for(let i=-7;i<=7;i++) {
    const y=16+i*.101, r=.709-i*i*.0047;
    course(y-.051,r-.062,y-.028,r,lensEdge,16);
    course(y-.028,r,y+.051,r-.065,lens,16);
  }
  cap(16.76,.505,copper,16);
  for(let i=0;i<8;i++) group(0,0,0,(i+.5)*pi/4,()=>{
    box(0,15.98,1.54,.086,1.865,.115,lip);
    for(const h of [15.212,16.79]) box(0,h,1.54,.138,.167,.132,red);
    beam([0,16.974,1.816],[0,17.902,.317],.047,.066,lip);
  });
  cap(16.83,1.452,lip);
  course(16.83,1.452,16.915,1.668,lip);
  course(16.915,1.668,17.061,1.668,red);
  course(17.061,1.668,17.871,.319,red);
  course(17.867,.331,17.94,.331,lip);
  m.cyl([0,17.94,0],[0,18.146,0],.185,rail,12);
  m.ball([0,18.193,0],[.285,.24,.285],red,12);
  m.cyl([0,18.365,0],[0,18.989,0],.092,lip,8,.018);
  m.ball([0,18.559,0],[.084,.093,.084],copper,8);

  // White keeper's dwelling. Double-hung sashes, two dormers on the sea
  // side, a brick stack at each end and a small gabled storm porch.
  group(14,0,-5,0,()=>{
    group(0,0,0,pi/2,()=>gable(7.1,10.24,3.56,3.06,siding,roof));
    for(const side of [-1,1]) {
      group(side*5.13,0,0,side*pi/2,()=>{
        windowFrame(0,4.557,0,.914,1.153);
        for(const x of [-1.741,1.741]) windowFrame(x,1.989,0,1,1.485,x<0);
      });
      group(0,0,side*3.565,side<0?pi:0,()=>{
        for(const x of [-3.956,-2.228,2.228,3.956]) {
          windowFrame(x,1.989,0,.899,1.474,(x>0)===(side>0));
        }
      });
      group(side*2.867,3.89,2.114,0,()=>{
        gable(1.796,1.79,1.566,.695,white,roof,false);
        windowFrame(0,.724,.903,.803,1.073);
      });
      const brick={t:'rock',c:'#9a5240',rough:.933,s:.702};
      const x=side*4.087;
      box(x,6.547,-.275,.748,2.75,.704,brick);
      for(const y of [7.655,7.845]) box(x,y,-.275,.862,.135,.828,brick);
      box(x,7.93,-.275,.682,.059,.667,rail);
      for(const s of [-1,1]) m.cyl([x+s*.167,7.946,-.275],[x+s*.167,8.21,-.275],.114,brick,8);
    }
    group(0,0,4.274,0,()=>{
      gable(2.423,1.712,2.938,1.069,white,roof);
      entrance(0,.50,.856,1.098,2.14,door);
      for(let i=0;i<3;i++) box(0,.379-i*.17,1.134+i*.293,1.827,.184,.301,spruce);
    });
  });
  group(23,0,-5,-.132,()=>{
    gable(3.526,3.796,2.927,1.265,door,roof);
    entrance(0,.485,1.918,1.193,2.02,spruce);
    for(const s of [-1,1]) group(1.768*s,0,0,s*pi/2,()=>windowFrame(0,1.924,0,.712,.681));
    box(0,.223,2.087,1.675,.33,.413,masonry);
  });
  // Short, open rail fence. The gaps are paths to the entrances.
  const segments=[[[3.69,2.2],[11.966,2.121]],[[16.004,2.11],[20.778,1.773]],[[20.778,1.773],[24.521,.817]]];
  let lastPost;
  for(const [start,end] of segments) {
    const [x,z]=start,[endX,endZ]=end;
    const bays=Math.ceil(Math.hypot(x-endX,z-endZ)/2.2);
    let prev=null;
    for(let i=0;i<=bays;i++) {
      const a=x+(endX-x)*i/bays,b=z+(endZ-z)*i/bays;
      const top=1.011+.024*sin(13*a);
      if(i || !lastPost || x!==lastPost[0] || z!==lastPost[1])
        box(a,(top-1.41)/2,b,.127,top+1.41,.126,shade);
      if(prev) for(const h of [.434,.859]) {
        beam([prev[0],h,prev[1]+.074],[a,h,b+.074],.062,.133,white);
      }
      prev=[a,b];
    }
    lastPost=end;
  }
}
