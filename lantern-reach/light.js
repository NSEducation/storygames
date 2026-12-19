// The same moving wave field drives the oars, buoyancy and rendered surface.
const swells=[
 [.115,.41,.78,2.89,1.1],[.078,-.97,.61,3.24,3.42],[.054,.18,-1.68,3.88,2.23],
 [.037,2.23,1.58,4.79,6.15],[.018,-3.46,2.16,6.12,0],[.011,5.25,4.1,7.1,.82]
]
function heightAt(x,z,t,count=6){
 let h=0
 for(let i=0;i<count;i++){let [a,b,c,w,k]=swells[i];h+=a*sin(b*x+c*z-w*t+k)}
 return h
}
const waveField=swells.map(([a,x,z,w,k])=>'phase=dot(p,vec2('+x.toFixed(4)+','+z.toFixed(4)+'))-time*'+w.toFixed(3)+'+'+k.toFixed(3)+';h+='+a+'*sin(phase);slope+='+a+'*cos(phase)*vec2('+x.toFixed(4)+','+z.toFixed(4)+');').join('\n')
const lightGL=`
precision highp float;
precision highp sampler2DArray;
precision highp sampler2DShadow;
uniform mat4 world, vp, light, boatInv;
uniform vec3 eye, sun, lantern, ship, stationLight, shipLight;
uniform float time, lampPower, beaconPower, reply, mode, mirrored, bird;
uniform vec2 size;
uniform sampler2D sky,reflection,trees;
uniform sampler2DArray tex;
uniform sampler2DShadow shadow;
const float PI=3.14159265359;
const vec3 sunColor=vec3(3.64,1.61,.52);
const vec3 amber=vec3(1.,.38,.08);
float sat(float x){return clamp(x,0.,1.);}
vec3 unit(vec3 v){return v*inversesqrt(max(dot(v,v),1.e-15));}
vec3 encode(vec3 x){x=clamp(x,vec3(0.),vec3(120.));return sqrt(x/(x+1.));}
vec3 decode(vec3 x){return x*x/max(vec3(.001),1.-x*x);}
vec3 skyColor(vec3 dir,float spec){
 float az=atan(dir.x,-dir.z)+.092;
 float el=asin(clamp(dir.y,-1.,1.));
 float y=clamp(1.-max(el,0.)*.44,.001,.999);
 vec3 sampleSky=textureLod(sky,vec2(.5+az/(PI*2.),y),spec).rgb;
 vec3 raw=(exp2(sampleSky*9.)-1.)*.125;
 vec3 c=pow(max(vec3(.0001),raw),vec3(1.58))*vec3(.46,.59,.71);
 float h=exp(-max(el,0.)*6.);
 float dist=length(dir-sun);
 c*=mix(vec3(.59,.83,1.07),vec3(1.54,.65,.37),h);
 c+=vec3(1.,.4,.13)*(.052/(.046+dist)+.032/(.012+dist*dist*6.));
 c+=vec3(1.,.69,.29)*min(110.,pow(.0085/max(dist,.001),7.))*exp(-spec);
 return c;
}
#ifdef SCHOOL
uniform sampler2D sunMap;
vec3 reflectedSky(vec3 r,float mip){
 // Rotate a diamond projection of the upper hemisphere into a square.
 vec2 uv=(r.xz+vec2(r.z,-r.x))/dot(abs(r),vec3(1.));
 return decode(textureLod(sunMap,uv*.5+.5,mip).rgb);
}
#endif
vec3 atmosphere(vec3 c,vec3 ray,float d){
 float mist=1.-exp(-max(0.,d-4.)*.00165);
 float q=pow(sat(dot(ray,sun)),9.);
 return mix(c,vec3(.27,.38,.51)+q*vec3(.64,.24,.065),mist)+q*mist*vec3(.07,.027,.004);
}
`
const screenVS=`
precision highp float;
out vec2 st;
void main(){
 st=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
 gl_Position=vec4(st*2.-1.,.999999,1.);
}`
// Precompute the static sky's reflected radiance once. Both the sea
// and the metalwork can then look up highlights in any direction.
const sunMapFS=lightGL+`
in vec2 st;out vec4 outColor;
void main(){
 vec2 q=st*2.-1.;
 vec2 p=vec2(q.x-q.y,q.x+q.y)*.5;
 vec3 ray=normalize(vec3(p.x,1.-abs(p.x)-abs(p.y),p.y));
 outColor=vec4(encode(skyColor(ray,1.6)),1.);
}`
const skyFS=lightGL+`
uniform vec3 right,up,forward;
in vec2 st;out vec4 outColor;
void main(){
 vec3 d=normalize(forward+right*(st.x*2.-1.)+up*(st.y*2.-1.));
 outColor=vec4(encode(skyColor(d,0.)),1.);
}`
const modelVS=lightGL+`
layout(location=0) in vec3 p;
layout(location=1) in vec3 normal;
layout(location=2) in vec2 uv;
layout(location=3) in vec4 tint;
layout(location=4) in vec4 material;
out vec3 point,n;
out vec4 color;flat out vec4 params;
out vec2 coords;
void main(){
 vec3 q=p;
 if(mode==5.){
  float x=max(0.,abs(p.x)-.065), phase=time*19.+bird*4.;
  float a=(.08+.50*smoothstep(.35,.90,sin(.94*time+bird*4.)))*sin(phase-.98*x);
  q.y+=x*sin(a);q.x+=sign(q.x)*x*(cos(a)-1.);
 }
 point=(world*vec4(q,1.)).xyz;
 n=mat3(world)*normal;color=tint;params=material;coords=uv;
 gl_Position=vp*vec4(point,1.);
}`
const depthVS=`
precision highp float;
layout(location=0) in vec3 p;
uniform mat4 vp,world;
void main(){gl_Position=vp*world*vec4(p,1.);}`
const modelFS=lightGL+`
in vec3 point,n;
in vec2 coords;
in vec4 color;flat in vec4 params;
out vec4 outColor;
vec3 surfaceNormal(vec3 N,vec3 r,vec2 xy){
 vec3 a=cross(dFdy(r),N),b=cross(N,dFdx(r));
 vec2 u=dFdx(coords),v=dFdy(coords);
 vec3 T=a*u.x+b*v.x,B=a*u.y+b*v.y;
 float inv=inversesqrt(max(1.e-16,max(dot(T,T),dot(B,B))));
 return unit(N+(T*xy.x-B*xy.y)*inv);
}
float shade(vec3 P,vec3 N){
#ifdef SCHOOL
 // Only the coast casts a shadow map. The boats retain the precomputed
 // sky visibility of each surface and the live light from the lantern.
 if(mode!=1.)return 1.;
#else
 if(mode==5.||mode==4.)return 1.;
#endif
 vec3 v=(light*vec4(P,1.)).xyz*.5+.5;
 if(any(greaterThan(abs(v-.5),vec3(.497))))return 1.;
 v.z-=.00021+.00051*(1.-abs(dot(N,sun)));
#ifdef SCHOOL
 return texture(shadow,v-vec3(0.,0.,.00035));
#else
 vec2 d=.63/vec2(textureSize(shadow,0));
 return .25*(texture(shadow,v+vec3(d,0.))+texture(shadow,v-vec3(d,0.))+texture(shadow,v+vec3(d.x,-d.y,0.))+texture(shadow,v+vec3(-d.x,d.y,0.)));
#endif
}
float lobe(vec3 N,vec3 L,vec3 V,float rough){
 vec3 H=unit(V+L);
 float h=sat(dot(N,H));
 float a=max(.004,rough*rough);a*=a;
 float f=h*h*(a-1.)+1.;
 return min(36.,a/(4.*f*f+.00001));
}
void main(){
#ifndef SCHOOL
 if(mirrored>.5&&point.y<-.03)discard;
#endif
 vec3 dv=eye-point,V=unit(dv);
 float d=length(dv);
 vec3 N=unit(n);
 if(dot(N,V)<0.)N=-N;
 vec3 base=color.rgb;
 float t=params.x,rough=params.y,metal=params.z;
 vec3 data=texture(tex,vec3(coords,max(0.,t))).rgb;
#ifdef SCHOOL
 // At a distance the dark stitched edges fall between pixels. Mix them
 // into the canvas colour until the player raises the spyglass.
 if(t==3.&&base.r<.58){
  float across=length(vec3(vp[0].y,vp[1].y,vp[2].y))*.5*size.y;
  base=mix(base,vec3(.81,.72,.56),smoothstep(.018,.15,d/across)*.86);
 }
#endif
 float damp=(mode==1.||mode==2.)?1.-smoothstep(.05,.82,point.y+data.z*.29):0.;
 if(t==10.){
  vec4 leaves=texture(trees,coords);
  if(leaves.a<.32)discard;
  base*=.26+leaves.r*1.13;
  N=unit(vec3(.25,N.y+.61,N.z*.37+.17));
 }else if(t>=0.){
  float relief=t==4.?1.7:t==1.?1.:.75;
  N=surfaceNormal(N,point-eye,(data.xy-.5)*relief);
  base*=max(.19,1.+(data.z-.5)*(t==3.?.84:t==0.?2.36:1.8));
  rough=clamp(rough+(data.z-.5)*.39,.11,.97);
 }
 base*=1.-.53*damp;rough=mix(rough,.28,damp);
 vec3 R=reflect(-V,N);
 float vn=sat(dot(V,N)),ln=dot(N,sun),s=shade(point,N);
 float ao=color.a;
 vec3 ambient=mix(vec3(.063,.08,.116),vec3(.29,.385,.51),sat(N.y*.56+.5));
 vec3 diffuse=base*(1.-metal);
 vec3 fresnel=mix(vec3(.035),base,metal);
 fresnel+=(1.-fresnel)*pow(1.-vn,5.)*(1.-rough*.72);
 if(mode==0.){
  vec3 local=(boatInv*vec4(point,1.)).xyz;
  vec2 p=local.xz;
  float dist=min(length(p-vec2(-.355,-1.02)),length(point.xz-lantern.xz));
  ao*=1.-.76*(1.-smoothstep(.09,.182,dist))*(1.-smoothstep(.003,.017,abs(local.y-.341)));
 }
 vec3 indirect=ambient*diffuse*ao*(mode==1.?1.33:1.);
 // Skylight and warm light bounced by the wood of the hull.
 if(mode==0.)indirect+=diffuse*vec3(.135,.071,.03)*(.28+.72*ao);
 float lit=t==3.?max(ln,0.) +.24*max(-ln,0.)*(.7+.3*s):sat(ln);
 if(t==3.)s=.56+.44*s;
 vec3 col=indirect+sunColor*lit*s*(diffuse+fresnel*lobe(N,sun,V,rough));
 if(mode==0.||metal>.2){
#ifdef SCHOOL
  vec3 env=mix(vec3(.105,.062,.038),min(vec3(3.),reflectedSky(R,2.+rough*4.)),smoothstep(-.14,.22,R.y));
#else
  vec3 env=mix(vec3(.105,.062,.038),min(vec3(3.),skyColor(R,3.+rough*4.)),smoothstep(-.14,.22,R.y));
#endif
  col+=fresnel*env*ao*(1.-rough*.71);
 }
 vec3 ld=lantern-point,L=unit(ld);
 float attenuation=lampPower*.127/(.034+dot(ld,ld));
 col+=attenuation*amber*(diffuse*(.09+.91*sat(dot(N,L)))+fresnel*lobe(N,L,V,rough)*sat(dot(N,L)))*ao;
 col+=base*params.w;
 if(mode==3.)col=base*params.w*lampPower;
 if(mode==1.)col+=base*amber*beaconPower*.66/(.18+dot(stationLight-point,stationLight-point));
 if(mode==2.)col+=amber*reply*base*2.6/(.14+dot(shipLight-point,shipLight-point));
 if(mode==4.){
  float edge=pow(1.-vn,2.5);
  vec3 env=skyColor(R,1.);
  outColor=vec4(encode(env*.77+amber*lampPower*vec3(.68,.3,.08)),clamp(.10+edge*.71+env.r*.038,.12,.94));return;
 }
 outColor=vec4(encode(atmosphere(col,-V,d)),1.);
}`

// Resolve the width of each rope in pixels. A 0.3-pixel stay should
// show as a light, continuous line as the player or the vessel moves.
const ropeVS=lightGL+`
layout(location=0) in vec3 point;
layout(location=1) in vec3 axis;
layout(location=2) in vec2 radius;
layout(location=3) in vec4 tint;
out vec3 lineColor;
out vec2 widthAndEdge;
void main(){
 vec3 p=(world*vec4(point,1.)).xyz;
 vec4 q=vp*vec4(p,1.),v=vp*world*vec4(axis,0.);
 vec2 along=(v.xy*q.w-q.xy*v.w)*size;
 vec2 normal=vec2(-along.y,along.x)/max(.0001,length(along));
 float focal=.5*size.y*length(vec3(vp[0].y,vp[1].y,vp[2].y));
 float width=abs(radius.x)*focal/max(.1,q.w);
 float edge=(width+.75)*sign(radius.x);
 q.xy+=normal*(edge*2./size)*q.w;
 gl_Position=q;
 widthAndEdge=vec2(width,edge);
 lineColor=encode(atmosphere(tint.rgb*.35,unit(p-eye),length(p-eye)));
}`
const ropeFS=`
precision highp float;
in vec3 lineColor;
in vec2 widthAndEdge;
out vec4 outColor;
void main(){
 float w=widthAndEdge.x, x=abs(widthAndEdge.y);
 float coverage=clamp(w+.5-x,0.,1.)-clamp(.5-w-x,0.,1.);
 outColor=vec4(lineColor,coverage);
}`
