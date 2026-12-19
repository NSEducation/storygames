// Fictional Banks schooner, metres, bow towards +X. Spar and hull proportions
// informed by the 1908 Mahone Bay vessel recorded in Harry Piers' ledger.
// https://archives.novascotia.ca/piers/book/?ID=16
function buildSchooner(m) {
  const {sin,cos,PI}=Math, sides=[-1,1];
  const paint=c=>({c,t:'paint',rough:.49,s:1.5});
  const oak={c:'#ad7141',t:'wood',rough:.39,s:1.25};
  const walnut={...oak,c:'#603923'}, brass={c:'#bc8746',t:'iron',metal:.74,rough:.31};
  const black={c:'#22232a',t:'iron',metal:.35,rough:.48};
  const rope={c:'#b1956d',t:'rope',s:.15}, tar={...rope,c:'#3c3027'};
  const cream=paint('#ede1c6'), gold=paint('#e0af58'), red=paint('#86362a');
  const planks=['#19252e','#1d2a34','#202e37','#192833'].map(paint);
  const add=([a,b,c],x=0,y=0,z=0)=>[a+x,b+y,c+z];
  const mix=(a,b,f)=>a.map((v,i)=>v+(b[i]-v)*f);
  const line=(a,b,r=.021,mat=tar)=>m.cyl(a,b,r,mat,5);
  const hoop=(a,b,f,r,w=.04,mat=black)=>m.cyl(mix(a,b,f-w/2),mix(a,b,f+w/2),r,mat,10);
  const chain=(pts,r=.02,mat=tar,n=5)=>m.tube(pts,r,mat,n);

  // Loft the hull through separate waterline and sheer offsets. The stern
  // overhang narrows underneath the counter, and the stem curves forwards.
  const beam=[1.42,2.18,2.71,3.02,3.2,3.25,3.2,3,2.64,2.13,1.47,.73,.018];
  function breadth(t){
    const x=t*12,i=Math.max(0,Math.min(11,Math.floor(x))),u=x-i;
    const a=beam[i-1]??.6,b=beam[i],c=beam[i+1],d=beam[i+2]??-.6;
    return b+.5*u*((c-a)+u*(2*a-5*b+4*c-d+u*(3*(b-c)-a+d)));
  }
  const sheer=t=>1.57+3.15*(t-.456)**2+.08*t;
  const deck=x=>sheer((x+13)/26)-.36;
  const rim=(t,s,dy=0,dz=0)=>[26*t-13,sheer(t)+dy,s*(breadth(t)+dz)];
  function station(t,s){
    const h=sheer(t),w=breadth(t),x=26*t-13;
    const wx=x+3.15*(1-t)**3-2.18*t**4;
    const wz=s*w*(.96-.94*((1-t)**7+.36*t**4));
    const water=[wx,.015,wz],top=[x,h,w*s];
    function plank(d){
      const u=1-d/h,p=mix(water,top,u);
      p[0]-=.46*t**7*sin(PI*u);
      p[2]+=s*.04*w*sin(PI*u);
      return p;
    }
    return [[wx*.84,-2,.02*s],[wx*.97,-.77,.82*wz],water,
      plank(h-.099),plank(h-.185),plank(h*.59),plank(h*.4),
      plank(.41),plank(.35),plank(.175),plank(.127),plank(.065),top,
      rim(t,s,0,-Math.min(.13,w*.9)),rim(t,s,-.43,-Math.min(.13,w*.9)),
      [x,h-.365,0]];
  }
  const hull=[red,red,red,cream,planks[0],planks[1],planks[2],
    gold,planks[1],cream,planks[0],cream,cream,cream,oak];
  for(const s of sides){
    let prev=station(0,s);
    for(let i=1;i<=42;i++){
      const p=station(i/42,s);
      for(let k=0;k<hull.length;k++) {
        const uv=q=>[q[0]+q[2]*.18,q[1]-(k===14?q[2]:0)];
        const row=[prev[k],p[k],p[k+1],prev[k+1]];
        if(s<0) row.reverse();
        m.quad(...row,hull[k],row.map(uv));
      }
      prev=p;
    }
    const rail=Array.from({length:39},(_,i)=>rim(i/38,s,.025,-.035));
    chain(rail,.063,oak,7);
    chain(Array.from({length:39},(_,i)=>station(i/38,s)[9]),.038,planks[3],6);
    for(let i=1;i<36;i++){
      const t=i/36;
      line(rim(t,s,-.41,-.15),rim(t,s,-.015,-.15),.055,cream);
      if(i%2===0) {
        const p=station(t,s);
        m.box(mix(p[8],p[9],.25),[.235,.068,.035],black,
          [0,-s*(breadth(t+.01)-breadth(t-.01))/.52,0]);
      }
    }
  }
  for(const t of [0,1]){
    const a=station(t,1),b=station(t,-1);
    for(let i=0;i<12;i++)m.quad(a[i],a[i+1],b[i+1],b[i],hull[i]);
    line(a[12],b[12],.074,oak);
  }
  // Stern rail, wheel, companionway, glazed deckhouse and smoke pipe.
  const wheel=[-10.43,2.13,0];
  m.box([-10.32,1.86,0],[.56,.73,.64],walnut);
  const ring=[];
  for(let i=0;i<=24;i++){
    const u=PI*i/12;
    ring.push(add(wheel,-.07,.5*cos(u),.5*sin(u)));
    if(i%3===0 && i<24) line(add(wheel,-.07),add(wheel,-.07,.648*cos(u),.648*sin(u)),.03,oak);
  }
  chain(ring,.036,walnut,7);
  m.cyl(add(wheel,-.18),add(wheel,.07),.1,brass);
  m.box([-6.89,1.69,0],[4.45,.97,2.65],paint('#cab68f'));
  for(const s of sides){
    m.box([-6.9,1.6,1.33*s],[4.32,.27,.035],walnut);
    for(let j=0;j<5;j++){
      const a=[-8.45+j*.782,1.876,s*1.32];
      m.cyl(a,add(a,0,0,.06*s),.167,brass,12);
      m.cyl(add(a,0,0,.06*s),add(a,0,0,.07*s),.13,black,12);
    }
    for(const x of [-8.81,-7.27,-5.73,-4.99])
      m.box([x,2.295,s*1.13],[.062,.17,.062],oak);
    line([-8.81,2.38,s*1.13],[-4.99,2.38,s*1.13],.039,oak);
  }
  m.box([-6.89,2.136,0],[4.61,.116,2.78],walnut);
  m.box([-6.89,2.215,0],[4.69,.089,2.86],cream);
  m.box([-8.5,2.37,0],[1.4,.25,1.25],oak);
  m.box([-8.5,2.52,0],[1.48,.075,1.35],cream);
  m.cyl([-5.33,2.25,-.72],[-5.33,3.43,-.72],.132,black);
  m.cyl([-5.33,3.19,-.99],[-5.33,3.19,-.45],.153,black);
  m.box([2.32,1.36,0],[3.67,.41,1.65],walnut);
  for(let j=0;j<11;j++)m.box([.69+j*.328,1.59,0],[.318,.074,1.77],oak);
  // Two stacks of nested yellow dories, with contrasting gunwales and lashings.
  for(const s of sides) {
    const edge=(j,i,k)=>{
      const u=i/12,v=2*u-1;
      return [2.44+v*(2.25+.31*k),1.38+.204*j+.51*k+.225*v*v,
        1.834*s+(.39+.28*k)*(1-.89*v*v)];
    };
    for(let j=0;j<3;j++){
      const port=[],starboard=[];
      for(let i=0;i<=12;i++){
        const stem=edge(j,i,1),keel=edge(j,i,0);
        const mirror=p=>[p[0],p[1],3.668*s-p[2]];
        port.push(stem);
        starboard.push(mirror(stem));
        if(i){
          const prev=edge(j,i-1,0);
          m.quad(prev,keel,stem,port[i-1],gold);
          m.quad(mirror(keel),mirror(prev),starboard[i-1],mirror(stem),gold);
          if(j===2)m.quad(prev,mirror(prev),mirror(keel),keel,oak);
        }
        if(i===0||i===12)m.quad(stem,mirror(stem),mirror(keel),keel,gold);
      }
      chain(port,.042,planks[3]);
      chain(starboard,.042,planks[3]);
    }
    for(const x of [1.04,3.87])chain([[x,1.25,2.66*s],[x,2.41,2.39*s],[x,2.41,1.25*s],[x,1.25,1.014*s]],.034,rope);
  }

  // A working foredeck, with a windlass between the bitts, a chain through
  // the hawse and an iron anchor lashed along the starboard rail.
  const axle=[8.74,2.025,0];
  m.cyl(add(axle,0,0,-1.42),add(axle,0,0,1.42),.168,walnut,12);
  for(const s of sides){
    m.box([8.74,1.88,.872*s],[.28,.891,.25],oak);
    for(const z of [.388,1.07,1.392]){
      m.cyl(add(axle,0,0,(z-.04)*s),add(axle,0,0,(z+.04)*s),.232,black,12);
    }
    for(let i=0;i<7;i++){
      const z=(.365+.064*i)*s;
      m.cyl(add(axle,0,0,z),add(axle,0,0,z+.059*s),.21,tar,12);
    }
    m.box([10.592,2.365,1.28*s],[.21,.21,1.7],oak,[0,-.21*s,0]);
    const hawse=rim(.902,s,-.652,.045);
    chain([add(axle,0,.2,.544*s),[10.23,2.177,.746*s],
      [10.39,2.099,.802*s],[10.452,1.819,.845*s],hawse],.044,tar);
  }
  const ringEnd=[10.699,1.943,2.072],crown=[8.873,1.941,2.426];
  line(ringEnd,crown,.065,black);
  line(add(ringEnd,0,.536),add(ringEnd,0,-.54),.066,walnut);
  for(const s of sides){
    const arm=add(crown,.28,s*.62);
    chain([crown,add(crown,-.027,.379*s),arm],.057,black,7);
    m.cyl(arm,add(arm,.302,-.054*s),.163,black,4,.016);
    const p=mix(crown,ringEnd,.5+s*.32);
    chain([add(p,.042,.01,.087),add(p,-.031,.46,-.063),add(p,-.034,.271,-.842)],.033,rope);
  }
  // Stitched cotton. Each piece is cut on its own curved surface. The dark
  // joins and reef bands use the same vertices as the cloth, avoiding decals
  // that would flicker or detach as the ship heels.
  const fabric=c=>({c,t:'fabric',s:1.8,rough:.91});
  const linen=['#f8ecd3','#ede1c8','#efe6cd','#f4e8ce','#e8ddc5','#f1e2c3'].map(fabric);
  const seam=fabric('#bdaa8d'),patch=fabric('#d7c4a5');
  function sail(tack,clew,head,peak,n,depth,seed) {
    const triangle=!peak;
    if(triangle)peak=head;
    const span=Math.hypot(...clew.map((x,i)=>x-tack[i]));
    const height=head[1]-tack[1];
    const rows=triangle?14:18;
    const reef=[.133,.268];
    const U=Array.from({length:n},(_,i)=>[i/n,(i+.936)/n]).flat().concat(1);
    const V=Array.from({length:rows+1},(_,i)=>i/rows);
    if(!triangle) V.push(...reef.flatMap(r=>[r,r+.007]),.02,.97);
    V.sort((a,b)=>a-b);
    function point(u,v) {
      const p=mix(mix(tack,head,v),mix(clew,peak,v),u);
      const a=sin(PI*u),b=sin(PI*v),width=triangle?1-v:1;
      const fullness=a*(1.2-.44*u)*width;
      const fold=sin(u*43+v*4+seed)*.054+cos(v*49+u*9)*.03;
      p[0]+=.32*b*u;
      p[1]-=a*(triangle?.23*width:.122*(1-v));
      p[2]+=depth*(fullness*(triangle?.57+.79*b:.18+.82*b)+b*u*.24)
        +width*(a+b)*(1-.92*a*b)*fold;
      return p;
    }
    function normal(u,v){
      const a=point(u-.0001,v),b=point(u+.0001,v);
      const c=point(u,v-.0001),d=point(u,v+.0001);
      const [x,y,z]=b.map((f,i)=>f-a[i]),[r,q,t]=d.map((f,i)=>f-c[i]);
      const w=[z*q-y*t,x*t-z*r,y*r-x*q],l=Math.hypot(...w);
      return w.map(f=>f/l);
    }
    function sample(u,v){
      return {p:point(u,v),normal:normal(u,triangle?Math.min(v,.998):v),
        uv:[u*span*(triangle?1-v:1),height*v]};
    }
    let prev=U.map(u=>sample(u,0));
    for(let j=1;j<V.length;j++){
      const row=U.map(u=>sample(u,V[j]));
      for(let i=0;i<U.length-1;i++){
        const u=U[i],v=V[j-1];
        const corner=Math.min(u,1-u)+Math.min(v,1-v)<.098;
        const trim=(!triangle && (reef.includes(v)||v===0||v===.97))||corner;
        const mat=(i%2)?seam:trim?patch:linen[(i*7/2+seed)%linen.length];
        const vs=[prev[i+1],prev[i],row[i]];
        if(!triangle||j!==V.length-1)vs.push(row[i+1]);
        const uv=vs.map(k=>k.uv),normals=vs.map(k=>k.normal);
        if(vs.length===4)m.quad(...vs.map(k=>k.p),mat,uv,normals);
        else m.tri(...vs.map(k=>k.p),mat,uv,normals);
      }
      prev=row;
    }
    for(const u of [0,1])chain(V.filter((_,i)=>i%2===0 || i===V.length-1).map(v=>point(u,v)),.027,rope);
    chain(U.filter((_,i)=>i%2===0).map(u=>point(u,0)),.026,rope);
    if(!triangle){
      for(const r of reef)for(let i=1;i<n;i++){
        const u=i/n,f=point(u,r);
        const e=point(u-.006,r-.031);
        chain([add(f,0,0,.015),add(mix(f,e,.5),-.027,0,.095),add(e,0,0,.082)],.018,walnut,4);
      }
    }
  }

  // Lower masts, topmasts, cross trees and ratlines. Topmasts overlap the
  // lower spars forward of their caps.
  function step(x,low,high,main){
    const h=deck(x),foot=[x,h-.1,0],cap=[x-.048*low,h+low,0];
    const top=[x+.194-.048*high,h+high,0];
    const hounds=add(cap,.063,-1.33),heel=add(hounds,.225,-.43);
    m.cyl(foot,cap,.236,oak,14,.146);
    m.cyl(heel,top,.124,oak,10,.068);
    m.cyl(add(hounds,0,-.025),cap,.158,cream,12);
    m.box(add(hounds,.105),[.91,.173,1.01],cream);
    m.box(add(cap,.103),[.614,.173,.398],black);
    line(add(hounds,0,0,-1.42),add(hounds,0,0,1.42),.097,oak);
    hoop(heel,top,.95,.084,.086,cream);
    hoop(heel,top,.99,.125,.02,brass);
    for(const u of [.032,.46,.58,.69,.79,.865,.911])hoop(foot,cap,u,.256-.09*u,.006);
    for(const s of sides){
      const tree=add(hounds,0,0,s*1.42);
      line(tree,top,.016);
      const stays=[];
      for(let i=0;i<4;i++){
        const t=(x+13.04-i*.616)/26;
        const plate=rim(t,s,-.41,.036),post=rim(t,s,.139,.06),deadeye=add(post,.015,.31,-.07*s);
        line(plate,post,.046,black);
        line(post,deadeye,.038,rope);
        for(const p of [post,deadeye])m.cyl(add(p,0,0,-.065),add(p,0,0,.065),.119,walnut,8);
        const end=add(hounds,-i*.05,0,.165*s);
        line(deadeye,end,.028);
        stays.push([deadeye,end]);
      }
      for(let i=1;i<29;i++)line(mix(...stays[0],i/31),mix(...stays[3],i/31),.016,tar);
      line(tree,stays[3][0],.021);
      // Bring the lee runner forward, clear of the bellied canvas.
      const lead=s>0?1.86:(main?5.54:4.46);
      line(add(cap,0,0,.18*s),rim((x+13-lead)/26,s,0,0));
    }
    return {foot,cap,top,hounds};
  }
  const main=step(-1.56,16.9,23.92,true),fore=step(6.5,15.86,21.19,false);
  line(main.top,fore.top,.02);
  line(main.cap,fore.hounds,.038);
  line(main.top,fore.hounds,.023);
  function rig(mast,boom,gaff,peak,large){
    const {foot,cap,top}=mast;
    const onMast=y=>[foot[0]-.048*(y-foot[1]),y,0];
    const a=onMast(boom),b=onMast(gaff);
    const out=add(a,...(large?[-15.45,.95,4.45]:[-6.98,.56,1.97]));
    m.cyl(a,out,large?.188:.13,oak,12,large?.126:.099);
    m.cyl(b,peak,.134,oak,10,.078);
    for(const u of [.034,.608,.826,.957]){
      hoop(a,out,u,(large?.202:.147)-u*(large?.054:.026),.012);
      hoop(b,peak,u,.143-.048*u,.012);
    }
    hoop(a,out,.98,large?.132:.108,.04,cream);
    hoop(b,peak,.98,.087,.04,cream);
    const tack=add(a,-.31,.214,.088),clew=add(mix(a,out,.964),0,.213);
    const throat=add(b,-.242,-.033,.052),outer=add(mix(b,peak,.975),0,-.118);
    sail(tack,clew,throat,outer,large?18:10,large?1.53:1.08,large?3:5);
    for(let i=0;i<13;i++){
      const p=mix(a,b,i/13+.028);
      m.cyl(add(p,0,-.036),add(p,0,.036),.26-.058*i/13,walnut);
      line(p,mix(tack,throat,i/13+.028),.03,rope);
    }
    // Gaff bridle, peak and throat halyards, topping lift and sheet tackle.
    const bridle=add(mix(b,peak,.63),.32,.9,-.15);
    chain([mix(b,peak,.36),bridle,mix(b,peak,.895)],.024,tar);
    line(cap,bridle,.031);
    line(cap,b,.04,rope);
    line(cap,add(foot,.39,0,-.42),.021,rope);
    line(add(cap,0,0,-.25),out,.027);
    const sheet=mix(a,out,large?.67:.856);
    const horse=large?[-12.01,2.07,.72]:[-.36,1.86,.51];
    const traveller=horse[1]-deck(horse[0]),span=large?1.16:.85;
    const crossBar=add(horse,0,-.148,-horse[2]);
    line(add(crossBar,0,0,-span),add(crossBar,0,0,span),.046,black);
    for(const s of sides)line(add(crossBar,0,-traveller,s*span),add(crossBar,0,0,s*span),.046,black);
    for(let i=-1;i<2;i++)line(add(horse,.049*i),add(sheet,.056*i),.024,rope);
    for(const p of [sheet,horse]){
      m.cyl(add(p,-.12),add(p,.12),.127,walnut,9);
      m.cyl(add(p,-.138),add(p,.138),.052,black,7);
      m.cyl(add(p,-.022),add(p,.022),.129,brass,9);
    }
    if(large){
      const head=add(top,-.206,-.21,.112);
      sail(add(b,-.23,.34,.191),add(mix(b,peak,.956),.125,.322,.14),head,null,10,.915,4);
      line(peak,top,.017,rope);
    }
  }
  rig(main,3.7,14.98,[-9.52,19.82,1.99],true);
  rig(fore,3.31,13.04,[.65,16.95,1.47],false);

  // Staysail, jib and the braced bowsprit.
  const start=[9.68,1.876,0],end=[19.24,3.88,0],stem=[12.9,2.56,0];
  m.cyl(start,end,.213,oak,12,.098);
  m.box([10.29,1.859,0],[.61,.85,1.05],cream);
  m.box([10.29,2.311,0],[.79,.115,1.19],walnut);
  for(const u of [.12,.32,.38,.6,.81,.97])hoop(start,end,u,.229-u*.112,.021);
  line(end,[10.99,.46,0],.042,black);
  line(mix(start,end,.8),[10.74,.268,0],.036,black);
  for(const s of sides){
    line(rim(.82,s,-.29),end,.031);
    chain([rim(.88,s,-.185),[14,2.3,s*.6],end],.024);
    const hawse=rim(.902,s,-.652,.045);
    m.cyl(add(hawse,0,0,-.1*s),add(hawse,0,0,.08*s),.172,brass);
    m.cyl(add(hawse,0,0,.06*s),add(hawse,0,0,.098*s),.12,black);
  }
  line(stem,fore.hounds,.039);
  line(end,fore.cap,.036);
  line(end,fore.top,.024);
  const jib=[9.94,4.53,2.62],stay=[6.83,3.33,1.35];
  sail(add(stem,-.181,.235),stay,add(fore.hounds,.21,-.58),null,9,1.025,5);
  sail(add(end,-.36,.117),jib,add(fore.cap,.478,-.557),null,13,1.375,1);
  line(jib,[6.03,2.035,2.699],.024,rope);
  line(stay,[4.42,1.724,2.95],.025,rope);

  // Signal lantern aft. The game switches the signal at this local point.
  const lamp=[-11.75,3.23,1.91];
  line([-11.75,1.663,1.727],add(lamp,0,.43),.058,walnut);
  line([-12.36,2.134,1.34],add(lamp,0,-.316),.035,black);
  m.cyl(add(lamp,0,-.167),add(lamp,0,.167),.151,{c:'#e8b064',rough:.2,metal:.23},14);
  for(const s of sides)m.cyl(add(lamp,0,.164*s),add(lamp,0,.217*s),.194,brass,14);
  m.cyl(add(lamp,0,.215),add(lamp,0,.335),.214,black,14,.093);
  for(let i=0;i<6;i++){
    const p=add(lamp,.168*cos(i*PI/3),0,.168*sin(i*PI/3));
    line(add(p,0,-.166),add(p,0,.166),.014,black);
  }
}
