// Adult herring gull in summer plumage. One shared mesh, facing down -Z.
function buildGulls(m) {
  const white='#f6f4ee', grey='#adb6be', black='#252833';
  // z, centre height, radius across, radius up, from face to tail coverts
  const body=[
    [-.264,.060,.017,.020],[-.241,.059,.044,.045],[-.201,.056,.051,.055],
    [-.151,.030,.050,.060],[-.101,.006,.069,.074],[-.032,.000,.079,.079],
    [.052,.002,.074,.065],[.126,.006,.057,.043],[.196,.006,.036,.014]
  ];
  function skin([z,h,w,b],i) {
    const a=i*tau/10;
    return [w*sin(a), h+b*cos(a),z];
  }
  for(let j=1;j<body.length;j++){
    for(let i=0;i<10;i++){
      const ring=body[j-1], next=body[j];
      const mantle=j>=5 && (i<2 || i>7);
      m.quad(skin(ring,i),skin(next,i),skin(next,i+1),skin(ring,i+1),mantle?grey:white);
      if(j===body.length-1)m.tri(skin(next,i),[0,.006,.197],skin(next,i+1),white);
    }
  }
  m.cyl([0,.058,-.253],[0,.052,-.314],.019,'#dea235',7,.011);
  m.cyl([0,.052,-.314],[0,.044,-.326],.011,'#c38327',6,.002);
  m.ball([0,.042,-.307],[.009,.005,.011],'#b54222',4);
  // Spaced, slightly fanned tail tips.
  for(let i=-5;i<5;i++){
    const feather=(j)=>[j*.018,.004-abs(j)*.002,.286-j*j*.00094];
    m.quad([i*.009,.006,.114],feather(i),feather(i+1),[(i+1)*.009,.006,.114],white);
  }
  // x, leading edge elevation, leading and trailing z, back edge drop
  // The inner wing climbs to the wrist. The long dark primaries sweep back.
  const spans=[
    [.047,.032,-.110,.146,.011],[.136,.047,-.094,.155,.010],
    [.231,.075,-.104,.146,.015],[.343,.096,-.149,.129,.028],
    [.424,.088,-.134,.124,.026],[.503,.066,-.105,.129,.019],
    [.578,.041,-.059,.129,.015],[.633,.016,-.008,.127,.011],
    [.678,-.003,.045,.118,.009],[.707,-.017,.094,.100,.004]
  ];
  for(const s of [-1,1]){
    m.ball([s*.046,.068,-.224],[.006,.008,.008],'#302923',5);
    const section=([x,y,f,b,h],k)=>{
      const t=[0,.22,.66,.895,1][k];
      const camber=[0,.016,.010,.003,0][k]*(b-f)/.24;
      return [s*x,y+camber-t*h,mix(f,b,t)];
    };
    for(let j=1;j<spans.length;j++){
      const prev=spans[j-1],next=spans[j];
      for(let k=0;k<4;k++){
        const a=section(prev,k), b=section(prev,k+1);
        const c=section(next,k+1), d=section(next,k);
        const dark=j>6 || (j===6 && k>0) || (j===5 && k===2);
        const shade=dark?black:k===3?white:k===0?'#c4cdd3':grey;
        if(k===3 && j>4){
          // White mirrors and separated tips on the black primary feathers.
          const notch=[(b[0]+c[0])/2,(b[1]+c[1])/2-.006,(b[2]+c[2])/2+.008];
          m.tri(a,b,notch,shade);m.tri(a,notch,d,shade);m.tri(d,notch,c,white);
        } else m.quad(a,b,c,d,shade);
        if(k<3){
          const under=([x,y,z])=>[x,y-.005*(1-x*s),z];
          m.quad(under(a),under(d),under(c),under(b),dark?'#464952':'#e5e5df');
          if(!k)m.quad(a,d,under(d),under(a),white);
        }
      }
    }
  }
}

// Overlapping, world-space orbits. A gull keeps its course when the dory turns.
function flock(t,boat) {
  const paths=[
    // centre X and Z, height, radii, initial angle, radians/sec
    [-18,-20,6.3,15,16,1.43,.55],
    [-22,-19,9.3,17,19,1.06,.54],
    [  8,-15,12.3,26,23,-.15,.39],
    [-19,-38,15.3,24,16,.57,.44],
    [  5,-31,7.3,22,17,4.87,-.45],
    [-19,-30,3.3,26,25,3.96,.36]
  ];
  return paths.map(([x,z,h,rx,rz,start,w],i)=>{
    const a=start+w*t, b=1.74*a+2*i;
    const p=[x+rx*sin(a),h+.72*sin(b),z-rz*cos(a)];
    const vx=rx*w*cos(a), vz=rz*w*sin(a), vy=.72*1.74*w*cos(b);
    const speed=hypot(vx,vz);
    const bank=-Math.atan(rx*rz*w*w*w/(9.81*speed));
    const back=norm([-vx,-vy,-vz]), right=norm(cross(Y,back));
    return M(basis(right,cross(back,right),back,p),tr(O,[0,0,bank]));
  });
}
