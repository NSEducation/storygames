const waterVS=lightGL+`
layout(location=0) in vec2 vertex;
out vec3 point;
out vec2 grad;
void main(){
 vec2 p=eye.xz+vertex;
 float h=0.,phase;vec2 slope=vec2(0.);
 `+waveField+`
 grad=slope;
 point=vec3(p.x,h*(1.-smoothstep(80.,160.,length(vertex))),p.y);
 gl_Position=vp*vec4(point,1.);
}`
const waterFS=lightGL+`
in vec3 point;
in vec2 grad;
out vec4 outColor;
uniform float speed;
uniform vec3 oarL,oarR;
uniform vec2 shore[6],shoreSize[6];
vec3 layer(vec2 p,float k){
 return texture(tex,vec3(p,k)).xyz;
}
float ring(vec3 oar,vec2 p){
 float d=length(oar.xz-p);
 return (1.-smoothstep(.025,.43,d))*(1.-smoothstep(.03,.55,abs(oar.y)))*speed;
}
void main(){
 vec3 B=(boatInv*vec4(point,1.)).xyz;
 float f=B.z<0.?1.:0.;
 float h=sat((B.y+.24)/.69);
 float t=B.z/mix(mix(1.995,2.105,f),2.75,h);
 h=sat((B.y+.24-.096*t*t)/(.691+mix(.133,.224,f)*t*t));
 t=B.z/mix(mix(1.995,2.105,f),2.75,h);
 float w=mix(.414,.791,h)-mix(mix(.298,.393,f),mix(.546,.767,f),h)*t*t;
 if(abs(B.x)<w+.014&&abs(t)<1.007)discard;
 vec3 V=normalize(eye-point);float d=length(eye-point);
 vec2 p=point.xz;
 vec3 ripples=layer(p*.137+time*vec2(.038,-.051),8.);
 vec2 variation=layer(p*.086+time*vec2(-.012,.016),9.).xy;
 vec2 small=layer(p*.48+time*vec2(.062,.057),8.).xy-.5;
 vec2 fine=layer(p.yx*1.72+time*vec2(-.076,.121),8.).yx-.5;
 vec2 delta=((ripples.xy-.5)*.30+small*.23+fine*.167)*(.47+.87*variation.y);
 vec3 N=normalize(vec3(-grad.x+delta.x,1.,-grad.y+delta.y));
 float nv=clamp(dot(N,V),.0,1.);
 vec3 R=reflect(-V,N);R.y=abs(R.y);
 float fres=.028+.93*pow(1.-nv,4.4);
#ifdef SCHOOL
 vec3 env=reflectedSky(R,0.);
#else
 vec3 env=skyColor(R,1.6);
#endif
 // Project the mirror view back on the moving, wind-ruffled surface.
#ifdef SCHOOL
 // Look back above the horizon into the colour already rendered. Offset
 // the sightline for the observer's height above the water. The reflected
 // image fades to the real sky as an object goes off screen.
 vec2 ray=p-eye.xz;
 float range=max(12.,length(eye.xz-ship.xz));
 float rise=eye.y*(1.-2.*min(.5,length(ray)/range));
 vec4 clip=vp*vec4(ray.x,rise,ray.y,0.);
#else
 vec4 clip=vp*vec4(point.x,0.,point.z,1.);
#endif
 vec2 uv=clip.xy/clip.w*.5+.5;
 vec2 shift=(N.xz*.079+delta*.192)*(1.-smoothstep(0.,100.,d)*.54);
#ifdef SCHOOL
 uv+=vec2(shift.x,-shift.y-.045*grad.x);
#else
 uv+=vec2(shift.x,shift.y+.045*grad.x);
#endif
 vec4 reflected=texture(reflection,clamp(uv,vec2(.001),vec2(.999)));
 float edge=smoothstep(0.,.05,min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y)));
#ifdef SCHOOL
 edge*=smoothstep(.0,.5,clip.w);
#endif
 env=mix(env,decode(reflected.rgb),smoothstep(.25,1.,reflected.a)*edge);
 float shoreDist=1000.;
 for(int i=0;i<6;i++)shoreDist=min(shoreDist,length((p-shore[i])/shoreSize[i]));
 float coast=1.-smoothstep(.985,1.133,shoreDist);
 float shallow=1.-smoothstep(.96,1.34,shoreDist);
 float caustic=sat(.4+point.y*1.3+grad.x*.32);
 vec3 ocean=mix(vec3(.004,.046,.079),vec3(.023,.188,.183),.26*caustic+shallow*.69);
 float through=pow(sat(dot(-V,sun)),6.)*sat(grad.y*3.+.6)*caustic;
 ocean+=vec3(.015,.161,.132)*through;
 vec3 color=mix(ocean,env*.57,fres);
 float glint=dot(R,sun);
 color+=vec3(1.,.55,.17)*(7.2*pow(sat(glint),1750.)+.63*pow(sat(glint),110.))*(1.-reflected.a*.92);
 float distHull=abs(B.x)-w;
 float hull=sat(1.-max(distHull,abs(t)-.96)*1.45);
 color*=1.-.68*hull;
 float v=length((p-ship.xz)/vec2(14.,3.6));
 color*=.42+.58*smoothstep(.8,1.94,v);
 float side=abs(abs(B.x)-(.81+max(0.,B.z)*.23));
 float wake=exp(-side*4.-abs(B.z)*.31)*speed*smoothstep(-2.8,-.9,B.z);
 float oars=ring(oarL,p)+ring(oarR,p);
 float energy=max(coast*(.91+point.y*.97),max(wake*.95,oars*1.12));
#ifdef SCHOOL
 float bubble=ripples.z;
#else
 float bubble=layer(p*.51+delta*.115+vec2(0.,time*.024),9.).y;
#endif
 float foam=smoothstep(.88,1.25,energy*.83+variation.x*.23+bubble*.54);
 color=mix(color,vec3(.75,.79,.76),foam*(.49+bubble*.53));
 color+=amber*lampPower*.036*pow(sat(dot(normalize(lantern-point),R)),16.);
 outColor=vec4(encode(atmosphere(color,-V,d)),1.);
}`
const bloomVS=`
precision highp float;
uniform vec3 src;
uniform mat4 vp;
uniform vec2 size;
uniform float radius;
out vec2 tc;
void main(){
 tc=vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.;
 vec4 c=vp*vec4(src,1.);
 c.xy+=tc*radius*2./size*c.w;
 gl_Position=c;
}`
const bloomFS=`
precision highp float;
in vec2 tc;
uniform float amount;
out vec4 outColor;
void main(){
 float r=length(tc);
 float g=exp(-r*5.)*.52+exp(-r*17.)*.81+exp(-r*45.)*2.2;
 g+=.066*exp(-abs(tc.y)*73.-abs(tc.x)*3.5);
 outColor=vec4(amount*(1.-smoothstep(.72,1.,r))*g*vec3(1.,.66,.23),0.);
}`
const filmFS=`
precision highp float;
in vec2 st;
uniform sampler2D scene;
uniform vec2 size;
uniform float zoom;
out vec4 outColor;
float luma(vec3 c){return dot(c,vec3(.299,.587,.114));}
vec3 softEdges(vec2 uv){
 vec2 pixel=1./size;
 vec3 center=texture(scene,uv).rgb;
 float a=luma(texture(scene,uv+pixel*vec2(-1.,1.)).rgb);
 float b=luma(texture(scene,uv+pixel).rgb);
 float c=luma(texture(scene,uv-pixel).rgb);
 float d=luma(texture(scene,uv+pixel*vec2(1.,-1.)).rgb);
 float lo=min(luma(center),min(min(a,b),min(c,d))),hi=max(luma(center),max(max(a,b),max(c,d)));
 vec2 dir=vec2((a+b)-(c+d),c+a-b-d);
 vec2 walk=clamp(dir/(min(abs(dir.x),abs(dir.y))+.032),-5.,5.)*pixel;
 vec3 m=(texture(scene,uv+walk*.17).rgb+texture(scene,uv-walk*.17).rgb)*.5;
 return mix(center,m,.69*smoothstep(.065,.26,hi-lo));
}
void main(){
 vec2 uv=st-.5;
 vec3 x=softEdges(st);
 vec3 col=x*x/max(vec3(.001),1.-x*x);
 float r=length(uv*size/min(size.x,size.y));
 col*=.68-dot(uv,uv)*.86;
 col=col*(2.06*col+.062)/(col*(1.99*col+.74)+.15);
 col=mix(vec3(luma(col)),col,1.1);
 col=pow(clamp(col,0.,1.),vec3(.475));
 col=col*vec3(1.02,.99,.978)+vec3(.014,.018,.028);
 col*=mix(1.,.03,smoothstep(.428,.456,r)*zoom);
 col+=vec3(.93,.71,.38)*(.55*smoothstep(.453,.455,r)*(1.-smoothstep(.456,.459,r)))*zoom;
 col+=(fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))))-.5)*.009;
 outColor=vec4(col,1.);
}`
