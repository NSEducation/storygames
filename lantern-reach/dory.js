// A working Banks dory, lofted on the waterline. The side strakes run between
// two different curves, the short flat bottom and the longer rising sheer.
// Reference for proportions and materials: The Dory Shop in Lunenburg.
function buildDory(m) {
  const {sin,cos,PI,abs,max,min,hypot}=Math;
  const TAU=2*PI;
  let seed=2763;
  const rnd=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
  const wood=(c,s=.9,rough=.62)=>({c,t:'wood',s,rough});
  const paint=(c,s=1.18,rough=.49)=>({c,t:'paint',s,rough});
  const oak=wood('#98633c'), worn=wood('#bc8956',.65), endGrain=wood('#714530',.35);
  const seam=wood('#38251b'), green=paint('#23544b'), edge=paint('#397264');
  const iron={c:'#4d4440',t:'iron',s:.42,metal:.77,rough:.46};
  const copper={c:'#bc7954',t:'iron',s:.23,metal:.79,rough:.34};
  const hemp={c:'#c49f6b',t:'rope',s:.083,rough:.85};
  const tar={...hemp,c:'#574633'}, twine={...hemp,c:'#e2c799',s:.047};
  const side=[-1,1];

  // Slip a profile around a curve. Each profile point carries its own
  // position, shading and grain offset. The profile can vary with station.
  function loft(steps,section,mats) {
    let last;
    for(let i=0;i<=steps;i++){
      const ring=section(i/steps);
      if(i)for(let j=1;j<ring.length;j++){
        const mat=mats[(j-1)%mats.length];
        if(!mat)continue;
        const q=[last[j-1],ring[j-1],ring[j],last[j]];
        const uv=q.map(p=>p[1]);
        // A return edge (e.g. the underside of an overhang) has depth but
        // shares its two grain coordinates. Project its thickness across the grain.
        if(uv[1][0]===uv[2][0]&&uv[1][1]===uv[2][1]){
          const width=hypot(...q[1][0].slice(0,3).map((v,i)=>v-q[2][0][i]));
          const dx=uv[1][0]-uv[0][0], dy=uv[1][1]-uv[0][1];
          const s=width/(hypot(dx,dy)||1);
          for(let k=2;k<4;k++)uv[k]=[uv[k][0]-s*dy,uv[k][1]+s*dx];
        }
        m.quad(...q.map(p=>p[0]),mat,uv);
      }
      last=ring;
    }
  }
  const floor=t=>-.24+.096*t*t;
  const sheer=t=>.451+(t<0?.32:.229)*t*t;
  const beam=t=>.791-(t<0?.767:.546)*t*t;
  const bottom=t=>.414-(t<0?.393:.298)*t*t;
  const length=(t,h)=>2.75*h+(1-h)*(t<0?2.105:1.995);
  const w=(t,h)=>bottom(t)*(1-h)+beam(t)*h;
  const y=(t,h)=>floor(t)*(1-h)+sheer(t)*h;
  function shell(sign,t,h,dx=0,dy=0,shade=1) {
    return [sign*(w(t,h)+dx),y(t,h)+dy,t*length(t,h),shade];
  }
  function stud(p,n,r=.007,mat=copper) {
    const end=p.slice(0,3).map((x,i)=>x+n[i]*.003);
    m.cyl(p,end,r,mat,7,r*.77);
  }

  // Staggered plank tones, lapped boards and fastenings.
  for(const sign of side){
    for(let k=0;k<4;k++){
      const gold=paint(['#94612a','#bd8436','#c98e3a','#d9a54e'][k],1.47);
      const inside=paint(['#9b6d39','#b68748','#c49b61','#cca56b'][k],1.03,.69);
      const old=paint('#604126');
      const offset=rnd();
      loft(32,u=>{
        const t=u*2-1;
        const p=(a,d,ao)=>[shell(sign,t,(k+a)/4,d,0,ao),[t*2.76+offset,a*.2+offset]];
        return [
          p(-.065,.027,.87),p(.964,.008,.68),p(1,.005,.4),
          p(1,-.017,.41),p(.983,-.021,.75),p(.075,-.003,.88),
          p(.024,-.002,.51),p(.002,-.001,.36),p(-.065,.027,.87)
        ];
      },[gold,old,seam,worn,inside,old,seam,endGrain]);
      for(let i=1;i<28;i++){
        const t=2*i/28-1;
        if(k>0)stud(shell(sign,t,(k+.068)/4,.024),[sign,-.4,0],.005,iron);
        if(k<3)stud(shell(sign,t,(k+.92)/4,-.020),[-sign,.44,0],.005);
      }
    }
    // Raised rubbing band, capping timber and inwale.
    loft(40,u=>{
      const t=u*2-1;
      const a=(x,h,v,ao=1)=>{
        const taper=x<0?min(1,beam(t)/.083):1;
        return [shell(sign,t,1,x*taper,h,ao),[2.92*t,v]];
      };
      return [
        a(-.047,-.036,.15,.52),a(-.057,-.025,.16,.79),a(-.055,.008,.18),
        a(-.049,.016,.19),a(-.045,.018,.195),a(.027,.018,.267),
        a(.032,.016,.272),a(.037,.009,.28),a(.037,-.027,.315),
        a(.034,-.032,.32),a(.029,-.036,.327),a(.007,-.036,.35,.7),
        a(.007,-.042,.356,.72),a(.002,-.045,.36,.9),a(-.047,-.036,.41,.6)
      ];
    },[seam,green,edge,worn,green,worn,edge,green,edge,endGrain,seam,oak,paint('#ffe1ab'),oak]);
    // The long painted edges are worn through where the line runs.
    for(let i=0;i<68;i++){
      const t=rnd()*1.93-.95;
      const x=rnd()<.5?-.044:.024;
      const r=(.005+.032*rnd()**3)*(x<0?1:.8);
      const b=(u,v)=>shell(sign,u,1,x+v,.01835);
      m.quad(b(t-r,0),b(t,.001+rnd()*.005),b(t+r,0),b(t,-.001-rnd()*.004),rnd()<.65?worn:oak);
    }
    for(let k=0;k<16;k++){
      const t=-.94+.125*k;
      stud(shell(sign,t,1,-.01,.0173),[0,1,0],.0065,k%4?iron:copper);
    }
    // Long risers fixed inside the dory support the loose thwarts.
    loft(28,u=>{
      const z=-1.63+3.35*u;
      const h=(.296-floor(z/2.55))/(sheer(z/2.55)-floor(z/2.55));
      const t=z/length(z,h);
      const b=(x,d,v,shade=1)=>[[sign*(w(t,h)+x),.296+d,z,shade],[z,v]];
      return [b(-.061,0,0),b(-.019,0,.042),b(-.035,-.046,.09,.56),
        b(-.072,-.046,.127,.46),b(-.063,-.003,.175),b(-.061,0,.178)];
    },[oak,endGrain,seam,oak,worn]);
  }

  // Five long bottom boards with dark caulking between them.
  for(let k=0;k<5;k++){
    const floorboard=wood(['#865734','#7d502f','#95613e','#875c37','#765034'][k],1.5,.39);
    loft(24,u=>{
      const t=2*u-1;
      const b=(j,h,d,v,ao=1)=>[[(2*(k+j)/5-1)*bottom(t)+d,floor(t)+h,length(t,0)*t,ao],[2*t+k*.38,v+k*.158]];
      return [b(0,-.017,0,0),b(0,.012,0,.032,.55),b(0,.016,.003,.036,.75),
        b(1,.016,-.003,.195,.75),b(1,.012,0,.2,.55),b(1,-.017,0,.23),b(0,-.017,0,.39)];
    },[seam,endGrain,floorboard,seam,seam,paint('#632f21')]);
  }
  // Grown knees. Follow the flare of the hull and turn inward at the chine.
  for(const z of [-1.66,-1.207,-.477,.54,1.17,1.66]){
    const t=z/2.7;
    const floorLevel=floor(z/length(z,0))+.016;
    const fy=h=>w(z/length(z,h),h);
    const plank=wood(['#846037','#a57846','#926039'][Math.floor(rnd()*3)]);
    const c=fy(0);
    m.box([0,floorLevel+.023,z],[2*c,.057,.055],plank);
    for(const sign of side){
      const ring=[[fy(.979)-.018,sheer(t)-.015],[c-.005,floorLevel],
        [max(0,c-.176),floorLevel],[max(0,c-.176),floorLevel+.054],
        [c-.105,floorLevel+.061],[c-.084,floorLevel+.072],[c-.064,floorLevel+.092],
        [fy(.979)-.069,sheer(t)-.015]];
      loft(1,u=>[...ring,ring[0]].map(([x,h])=>[[x*sign,h,z-.026+.052*u],[h,u*.052]]),[plank,seam,plank,worn,plank]);
      for(const s of side){
        const p=ring.map(([x,h])=>[x*sign,h,z+s*.026]);
        for(let j=1;j<p.length-1;j++)m.tri(p[1],p[j+1],p[(j+2)%p.length],plank,
          [p[1],p[j+1],p[(j+2)%p.length]].map(([x,h])=>[h,x]));
      }
      for(const h of [.12,.51,.93]){
        const x=(fy(.979)-.069)*h+(c-.064)*(1-h);
        const top=sheer(t)-.015;
        stud([x*sign,(floorLevel+.092)*(1-h)+top*h,z],[-sign,.4,0],.008);
      }
    }
  }

  // A raked tombstone transom and a solid stem, bevelled across the end grain.
  loft(1,u=>{
    const x=beam(1),b=bottom(1),z=.012-u*.055;
    const r=(xx,yy,zz)=>[[xx,yy,zz+z],[z,yy]];
    return [r(-x,sheer(1),2.75),r(-b,floor(1),1.995),r(b,floor(1),1.995),
      r(x,sheer(1),2.75),r(-x,sheer(1),2.75)];
  },[oak]);
  for(const ofs of [.012,-.043]){
    const pts=[[-1,0],[1,0],[1,1],[-1,1]].map(([s,h])=>[s*w(1,h),y(1,h),length(1,h)+ofs]);
    m.quad(...pts,paint('#b88a47'),pts.map(([x,h])=>[x,h]));
  }
  m.box([0,sheer(1)+.002,2.731],[.539,.04,.086],green);
  const stem=h=>[0,y(-1,h),-length(-1,h)];
  m.cyl(stem(-.035),stem(1.067),.052,oak,8,.064);
  m.cyl(stem(1.05),stem(1.071),.065,green,8,.063);
  for(const s of side){
    for(let i=0;i<3;i++) stud([s*.171,.533-.043*i,2.56-.039*i],[0,.69,-.73],.009);
    // Crooks below the breast hook tie the stem to the rails.
    m.cyl([0,.712,-2.65],[s*.163,.555,-2.27],.029,oak,6,.033);
  }
  const knee=[[0,.777,-2.72],[-.186,.678,-2.354],[0,.687,-2.419],[.186,.678,-2.354]];
  for(const d of [0,-.038]){
    const pts=knee.map(([x,h,z])=>[x,h+d,z]);
    m.quad(...pts,wood('#a06c42'));
  }
  for(let i=0;i<4;i++){
    const a=knee[i], b=knee[(i+1)%4];
    m.quad(a,b,[b[0],b[1]-.038,b[2]],[a[0],a[1]-.038,a[2]],endGrain);
  }
  for(const x of [-.119,-.063,.063,.119]) stud([x,.706,-2.46],[0,.94,.27],.007);

  // Thwarts have softened edges and splits, and sit across the risers.
  for(const z of [-1.02,-.286,.967]){
    const halfWidth=z<-.5?.567:z>.5?.609:.686;
    const w0=halfWidth+(z<-.5?-.036:z>.5?.024:-.01);
    const w1=2*halfWidth-w0;
    const finish=wood(z<-.5?'#b98049':'#99683e',1.27,.45);
    loft(6,u=>{
      const b=(v,h,ao=1)=>{
        const x=(2*u-1)*((w1-w0)*(v+.146)/.292+w0);
        return [[x,.341+h,z+v,ao],[x+.57,z*.31+v]];
      };
      return [b(-.146,-.04),b(-.146,-.005),b(-.141,0),b(.141,0),b(.146,-.005),
              b(.146,-.04),b(.141,-.045,.54),b(-.141,-.045,.54),b(-.146,-.04)];
    },[oak,worn,finish,worn,oak,endGrain,endGrain,endGrain]);
    for(const sign of side){
      m.quad([sign*w0,.34,z-.146],[sign*w1,.34,z+.146],[sign*w1,.296,z+.146],[sign*w0,.296,z-.146],endGrain);
      for(const f of [-.1,.086]){
        const x=sign*(halfWidth-.055+(w1-w0)*f/.292);
        m.cyl([x,.34,z+f],[x,.34155,z+f],.011,endGrain,9);
        stud([x,.3414,z+f],[0,.8,0],.0058,iron);
      }
      for(let i=0;i<7;i++){
        const v=rnd()*.27-.135, x=sign*(halfWidth+(w1-w0)*v/.292);
        const p=(dx,dz)=>[x-sign*dx,.3414,z+v+dz];
        m.tri(p(.002,-.0015),p(.002,.0015),p(.035+rnd()*.124,rnd()*.009-.004),endGrain);
      }
    }
  }

  // Two close-set hardwood thole pins on a replaceable shoe at each oar.
  for(const sign of side){
    const x=sign*.79;
    m.box([x,.503,.3],[.118,.058,.359],oak,[0,sign*-.052,0]);
    for(const dz of [-.066,.066]){
      const z=.3+dz;
      const p=h=>[x,h,z+dz*(h-.55)*.3];
      m.cyl(p(.433),p(.531),.02,endGrain,12,.022);
      m.cyl(p(.531),p(.68),.021,worn,12,.018);
      m.cyl(p(.564),p(.585),.0209,oak,12,.0201);
      m.cyl(p(.675),p(.681),.0189,oak,12,.016);
      m.cyl(p(.681),p(.684),.016,endGrain,12,.0135);
      stud([x,.531,.3+dz*2.05],[0,1,0],.009);
      m.cyl(p(.530),p(.534),.025,iron,11);
    }
  }

  // Worn whipping holds the nearer thwart down to port.
  for (let k=0;k<5;k++){
    const x=-.538+.013*k;
    const pts=[[-.14,.352],[-.291,.348],[-.421,.351],[-.438,.341],
      [-.438,.302],[-.429,.289],[-.149,.289],[-.133,.298],[-.133,.342],[-.14,.352]];
    m.tube(pts.map(([z,h])=>[x+.004*sin(z*17+k),h,z]),.0071,k%2?hemp:tar,6);
  }
  // A wooden cleat, lashed painter and a trawl tub with coiled line.
  for(const x of [-.041,.041]){
    m.cyl([x,.717,-2.523],[x,.772,-2.523],.018,oak,9);
    stud([x,.731,-2.504],[0,1,0],.006,iron);
  }
  m.cyl([-.117,.789,-2.52],[0,.772,-2.52],.011,oak,9,.019);
  m.cyl([.117,.789,-2.52],[0,.772,-2.52],.011,oak,9,.019);

  function curve(points,r,mat=hemp,n=7) {
    // Catmull–Rom interpolation keeps the rope supple over the edge of a board.
    const out=[];
    for(let i=0;i<points.length-1;i++){
      const p=points[max(0,i-1)], a=points[i], b=points[i+1], q=points[min(i+2,points.length-1)];
      const count=min(8,2+Math.ceil(hypot(...b.map((x,j)=>x-a[j]))*12));
      for(let k=0;k<count;k++){
        const u=k/count;
        out.push(a.map((x,j)=>x+.5*u*(b[j]-p[j]+u*(2*p[j]-5*x+4*b[j]-q[j]+u*(3*(x-b[j])+q[j]-p[j])))));
      }
    }
    m.tube([...out,points.at(-1)],r,mat,n);
  }
  // A rope becket through the raked transom, stopped with a knot at each end.
  for(const sign of side){
    const x=.127*sign;
    m.cyl([x,.579,2.59],[x,.592,2.574],.022,iron,12);
    for(let i=0;i<4;i++){
      const loop=[];
      for(let k=0;k<=10;k++){
        const a=k*TAU/10;
        loop.push([x+.019*cos(a),.6+.015*sin(a)+.003*i,2.571-.008*i+.009*sin(a)]);
      }
      m.tube(loop,.0066,hemp,5);
    }
  }
  curve([[-.127,.61,2.573],[-.128,.609,2.526],[-.12,.587,2.481],
    [-.086,.531,2.419],[0,.505,2.383],[.086,.531,2.419],[.121,.587,2.481],
    [.128,.609,2.526],[.127,.61,2.573]],.013,hemp,8);
  const hitch=[];
  for(let k=0;k<65;k++){
    const a=k*.25;
    hitch.push([.079*cos(a),.744+k*.00046+.012*sin(2*a+.72),-2.52+.041*sin(a)]);
  }
  m.tube(hitch,.0105,hemp,6);
  curve([hitch[0],[.102,.739,-2.534],[.153,.73,-2.567],[.17,.677,-2.562],[.188,.5,-2.55],[.202,.431,-2.53]],.0105);

  // Rounded staves and a pair of dark iron hoops, with a rope bail.
  function tub(x,h,z,r,H,staves){
    const point=(angle,v,dr=0)=>{
      const rad=r*(.85+.15*v)+dr;
      return [x+rad*cos(angle),h+v*H,z+rad*sin(angle)];
    };
    for(let i=0;i<staves;i++){
      const t=TAU*i/staves, w=TAU/staves;
      const board=wood(['#996442','#a97e53','#855832','#996a49'][i%4],.75,.66);
      loft(1,v=>{
        const p=(dt,d)=>[point(t+w*dt,v,d),[v*H,(i+dt)*w*r]];
        return [p(0,-.002),p(.06,0),p(.94,0),p(1,-.002),p(1,-.012),p(0,-.012),p(0,-.002)];
      },[endGrain,board,endGrain,seam,oak,seam]);
      m.quad(point(t,1),point(t+w,1),point(t+w,1,-.012),point(t,1,-.012),worn);
    }
    m.cyl([x,h,z],[x,h+.019,z],r*.85,oak,staves);
    for(const v of [.195,.812])loft(staves,u=>{
      const p=(dt,d)=>[point(u*TAU,v+dt,d),[u*r*TAU,dt*H]];
      return [p(-.046,-.002),p(-.046,.003),p(.046,.003),p(.046,-.002)];
    },[iron]);
    for(const sign of side){
      const a=sign*1.3;
      m.cyl(point(a,.803),point(a,.803,.011),.016,iron,9);
      stud(point(a,.803,.011),[cos(a),0,sin(a)],.009);
    }
    curve([point(-1.3,.81,.01),point(-1.1,.66,.013),point(-.7,.52,.012),
      point(0,.44,.012),point(.7,.52,.012),point(1.1,.66,.013),point(1.3,.81,.01)],.008,tar);
  }
  const tx=-.082,tz=-1.438;
  tub(tx,-.125,tz,.192,.349,21);
  m.cyl([tx,.14,tz],[tx,.181,tz],.17,tar,24);
  const coil=[];
  for(let k=0;k<=460;k++){
    const a=k*PI/14;
    const u=k/460;
    const r=.036+(.13*(1-abs(1.93*u-1)))+.004*sin(3*a+.57)+.005*cos(a/3);
    coil.push([tx+r*cos(a),.194+.023*u+.016*(u>.528)+.004*sin(2*a+.4)+.002*cos(a/3),tz+r*sin(a)]);
  }
  m.tube(coil,.0103,hemp,7);
  curve([hitch.at(-1),[-.117,.757,-2.491],[-.172,.683,-2.381],[-.189,.629,-2.342],
    [-.206,.474,-2.28],[-.253,.182,-2.017],[-.254,.017,-1.828],[-.227,.006,-1.746],
    [-.191,.159,-1.681],[-.139,.236,-1.641],[-.09,.255,-1.561],coil.at(-1)],.0104);
  // A spare length of line is slipped in a hank over the port rail.
  const loops=[];
  for(let k=0;k<=160;k++){
    const a=k*PI/16;
    const dz=.077*cos(a), dy=.149*sin(a);
    const u=.5+.5*sin(a);
    const t=(-1.545+dz+.019*cos(a*.46))/2.75;
    const b=shell(-1,t,1,-.185+.156*u+.031*cos(a*.83),dy-.119+.012*sin(.36*a));
    loops.push(b.slice(0,3));
  }
  m.tube(loops,.012,hemp,7);
  curve([loops[0],[-.41,.525,-1.62],[-.51,.591,-1.605],[-.582,.586,-1.582],[-.59,.53,-1.57],[-.58,.43,-1.56]],.0115);
  curve([loops.at(-1),[-.338,.341,-1.427],[-.32,.193,-1.4],[-.323,.094,-1.347],[-.287,.032,-1.274]],.012);
  // Painted wooden fishing floats, turned on a spindle.
  function float(cx,cy,cz,R){
    m.group([cx,cy,cz],R,()=>{
      const p=v=>[0,v,0];
      m.cyl(p(-.198),p(.26),.0138,oak,10);
      const red=paint('#a3341e',.28);
      const cream=paint('#e8cf93',.28);
      const profile=[[-.137,.031,red],[-.12,.062,red],[-.098,.073,red],[-.027,.074,red],[.027,.073,cream],[.1,.071,red],[.126,.058,red],[.138,.038,red]];
      for(let i=1;i<profile.length;i++){
        const [a,r]=profile[i-1], [b,q,mat]=profile[i];
        m.cyl(p(a),p(b),r,mat,14,q);
      }
      m.cyl(p(.147),p(.18),.018,tar,10);
      for(let i=0;i<5;i++)m.cyl(p(.149+i*.006),p(.154+i*.006),.02,twine,10);
      curve([[0,.168,0],[.039,.173,0],[.036,.223,.009],[.013,.237,.032],[.004,.168,.01]],.0043,tar,5);
    });
  }
  float(.213,.056,-1.441,[.27,0,-.44]);
  tub(.023,-.14,1.428,.197,.31,20);
  float(-.069,.052,1.428,[-.049,0,-.26]);
  float(.082,.035,1.446,[.41,0,.06]);
  // A sheet of weathered blue canvas gathered at one side of the stern.
  loft(19,u=>{
    const x=-.21+u*.392;
    const pts=[];
    for(let k=0;k<=12;k++){
      const v=k/12;
      const z=1.634+.342*v+.032*sin(u*11+v*3);
      const height=.136*sin(u*PI)*(.75+.25*cos(v*4))+.025*sin(u*31+2*v)+.011*cos(v*11+6*u);
      pts.push([[x+.019*cos(v*9+u*3),-.05+height,z],[u*.64,v*.38]]);
    }
    return pts;
  },[{t:'fabric',s:.38,c:'#526363',rough:.89}]);
}

// Right oar. Local X runs from the grip at −.705 m to the blade tip at
// 1.99 m. The leather rests between the pins at the local origin.
function buildOar(m) {
  const ash={c:'#c99155',t:'wood',s:1.17,rough:.39};
  const end={...ash,c:'#9d6037'};
  const leather={c:'#683926',t:'fabric',s:.32,rough:.59};
  const stitch={...leather,t:'rope',s:.054,c:'#d7b980'};
  const green={c:'#265548',t:'paint',s:.62,rough:.43};
  const brass={c:'#c29450',t:'iron',s:.15,rough:.32,metal:.7};
  const pin=(x,r,x2,r2,mat,sides=14)=>m.cyl([x,0,0],[x2,0,0],r,mat,sides,r2);
  const shaft=[
    [-.705,.008,end],[-.703,.014,end],[-.697,.016,ash],[-.673,.0155,ash],[-.557,.0152,end],
    [-.549,.016,ash],[-.53,.026,ash],[-.503,.028,ash],[-.14,.029,ash],
    [.14,.027,ash],[.87,.022,ash],[1.2,.0225,ash],[1.33,.023,ash]
  ];
  for(let i=1;i<shaft.length;i++){
    const [x,r]=shaft[i-1], [x2,r2,mat]=shaft[i];
    pin(x,r,x2,r2,mat);
  }
  pin(-.159,.033,.146,.031,leather,18);
  pin(-.161,.038,-.154,.042,leather);
  pin(-.154,.042,-.129,.042,leather);
  pin(-.129,.042,-.124,.037,leather);
  for(const x of [-.109,.109]){
    for(let i=0;i<5;i++)pin(x+i*.004,.034,x+i*.004+.0033,.0343,stitch);
  }
  for(let k=-9;k<=9;k++){
    const x=k*.011;
    const y=.0287-x*.006;
    m.cyl([x,y,.0154],[x+.006,y+.0038,.0052],.0013,stitch,5);
    m.cyl([x,y+.0038,.0052],[x+.006,y,.0154],.00125,stitch,5);
  }
  // The blade flattens out of the loom and carries a low spine to the tip.
  const blade=[[1.33,.023,.023],[1.39,.032,.021],[1.48,.05,.017],
    [1.57,.061,.014],[1.66,.065,.011],[1.74,.066,.009],[1.765,.066,.009],
    [1.96,.063,.006],[1.981,.059,.005],[1.99,.048,.005]];
  let prev;
  for(let k=0;k<blade.length;k++){
    const [x,w,h]=blade[k];
    const ring=[];
    for(let j=0;j<=16;j++){
      const theta=Math.PI*j/8;
      const y=w*Math.cos(theta);
      const z=h*Math.sin(theta)*(1-.65*Math.abs(y/w)*Math.min(1,k/3));
      const a=[x,y,z], uv=[x,y];
      ring.push([a,uv]);
      if(j&&k){
        const [b,t]=ring[j-1], [c,v]=prev[j-1], [d,q]=prev[j];
        const mat=k===6?end:k===9?brass:k>=5?green:ash;
        m.quad(b,a,d,c,mat,[t,uv,q,v]);
        if(k===blade.length-1)m.tri([x,0,0],a,b,brass);
      }
    }
    prev=ring;
  }
}
