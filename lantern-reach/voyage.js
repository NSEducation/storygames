'use strict';
const byId=id=>document.getElementById(id)
const canvas=byId('sea'),settings=byId('settings'),reduced=byId('calm'),quality=byId('quality')
const angle=x=>atan2(sin(x),cos(x))
const step=(x,y,v)=>mix(x,y,1-Math.exp(-v))
const turn=(x,y,v)=>x+step(0,angle(y-x),v)
const ease=x=>clamp(x)**2*(3-2*clamp(x))
const held=new Set(), touch=new Map()
const gullSound=new Audio('../audio/inat-american-herring-gull-1595660.ogg')
gullSound.volume=.29
const wavesSound=new Audio('../audio/freesound-ns-411792.ogg'),rowSound=new Audio('../audio/bsb-1514.ogg')
wavesSound.loop=rowSound.loop=true
wavesSound.volume=.63;rowSound.volume=0
reduced.checked=matchMedia('(prefers-reduced-motion: reduce)').matches
let game,paintScene,gl,ready=false,sound=false,drag=null,lastTime=0,scale=1,average=0,frames=0
// Only a manual graphics choice is remembered. The classroom link always
// requests the school preset for this visit, even in a restricted embed.
const graphicsKey='lanternReach.graphics'
let schoolLevel=2,nextFrame=0,steadyWindows=0
function configureGraphics(save=false){
 if(save){
  try{localStorage.setItem(graphicsKey,quality.value)}catch{}
 }else{
  const chromeOS=/CrOS/.test(navigator.userAgent)||/^Chrome\s?OS$/i.test(navigator.userAgentData?.platform||'')
  let preference
  try{preference=localStorage.getItem(graphicsKey)}catch{}
  const saved=Array.from(quality.options).some(o=>o.value===preference)
  const shared=new URLSearchParams(location.search).get('graphics')==='school'
  quality.value=shared?'school':saved?preference:chromeOS?'school':'auto'
 }
 document.body.classList.toggle('school',quality.value==='school')
 scale=1;frames=average=nextFrame=lastTime=steadyWindows=0;schoolLevel=2
}
configureGraphics()
function fresh(){
 return {x:0,z:0,time:0,journey:0,shipTime:0,speed:0,thrust:0,heading:0,turnSpeed:0,stroke:0,follow:true,
  pan:0,tilt:0,look:0,down:.143,scope:false,zoom:0,tracked:false,external:false,
  timer:0,notice:0,answer:0,won:false,entered:false,brake:false,repeat:0}
}
function reset(){
 game=fresh()
 release()
 byId('message').hidden=true
 byId('glass').setAttribute('aria-pressed','false')
 byId('align').setAttribute('aria-pressed','true')
 byId('signal').classList.remove('ready')
 byId('goal').textContent='Row to the schooner'
 byId('row').querySelector('span').textContent='Hold to row'
 byId('camera').setAttribute('aria-pressed','false')
}
function vessel(){
 // The ship comes slowly across the mouth of the harbour, then heaves to.
 const target=-36+24*(1-Math.exp(-game.shipTime/56))
 return [target,0,-86]
}
function direction(){
 let [x,,z]=vessel(),a=x-game.x,b=z-game.z
 return {distance:hypot(a,b),bearing:atan2(a,-b)}
}
function notify(s,seconds=3){
 byId('message').textContent=s;byId('message').hidden=false;game.notice=seconds
}
function label(id,s){if(byId(id).textContent!==s)byId(id).textContent=s}
function guide(){
 game.follow=true;game.tracked=false;game.pan=game.tilt=0
 byId('align').setAttribute('aria-pressed','true')
}
function spy(on=!game.scope){
 if(game.timer>0)return
 game.scope=on;game.tracked=on;game.watchLight=false;game.pan=game.tilt=0
 byId('glass').setAttribute('aria-pressed',String(on))
}
function signal(){
 if(game.timer>0)return
 if(direction().distance>45){
  game.repeat=1.6
  notify('Too far for them to see you. Row within 45 m.')
  return
 }
 spy(false);guide();game.timer=.01;game.brake=true;game.answer=0
 game.external=false;byId('camera').setAttribute('aria-pressed','false')
 notify('Watch the small lamp at the stern.',3.4)
}
function swap(){
 if(game.timer>0)return
 spy(false);game.external=!game.external
 byId('camera').setAttribute('aria-pressed',String(game.external))
}
function simulate(dt){
 const g=game,calm=reduced.checked
 let {distance,bearing}=direction()
 g.journey+=dt
 // Heave to if the dory cuts in front of the bowsprit.
 const clearance=g.x-vessel()[0]
 if(abs(g.z+86)>9.6||clearance<0||clearance>22.5)g.shipTime+=dt
 if(!calm)g.time+=dt
 const turnKey=g.timer>0?0:Number(down('right'))-Number(down('left'))
 if(turnKey){
  g.follow=false;g.pan=0;g.tracked=false
  byId('align').setAttribute('aria-pressed','false')
 }
 let rowing=down('row')&&!g.brake
 let force=turnKey*.86
 if(g.follow&&(rowing||g.speed>.1||g.timer))force=clamp(angle(bearing-g.heading)*1.86,-.95,.95)
 g.turnSpeed=step(g.turnSpeed,force,dt*4.7)
 g.heading=angle(g.heading+g.turnSpeed*dt)
 if(!down('row')&&!g.timer)g.brake=false
 g.thrust=step(g.thrust,rowing?1:abs(turnKey)*.58,dt*5)
 g.stroke+=dt*3.56*(.42+.58*g.thrust)
 const strokeForce=.85+.47*cos(g.stroke)
 const stop=down('stop')||g.brake||g.timer>0
 g.speed=step(g.speed,stop?0:rowing?3.08*strokeForce:0,(stop?3.1:rowing?1.26:.74)*dt)
 let x=g.x+sin(g.heading)*dt*g.speed,z=g.z-cos(g.heading)*dt*g.speed
 const [sx,,sz]=vessel()
 let nearShip=abs(x-sx)<22&&abs(z-sz)<9
 if(nearShip||!clearOfShore(x,z,7)||z< -107||abs(x)>64||z>39){
  if(g.speed>.16&&g.notice<=0)notify(nearShip?'Leave room for the schooner.':'Shallow water. Turn back toward the channel.',2)
  g.speed=0
 }else{g.x=x;g.z=z}
 if(distance<=45&&!g.entered){
  g.entered=true
  if(!g.won){g.brake=true;notify('Close enough. Raise the lantern.',2.6)}
 }
 if(distance>46)g.entered=false
 if(g.notice>0){g.notice-=dt;if(g.notice<=0)byId('message').hidden=true}
 g.repeat=max(0,g.repeat-dt)
 if(g.timer>0){
  g.timer+=dt
  if(g.timer>=4.74&&!g.won){
   g.won=true;notify('Two lights in reply. They’ve seen you!',4.5)
  }
  if(g.timer>6.3)g.timer=0
 }
 const h=(Number(down('lookRight'))-Number(down('lookLeft'))),v=(Number(down('lookDown'))-Number(down('lookUp')))
 if(h||v)moveView(h*dt,v*dt)
 const k=calm?1:1-Math.exp(-dt*6.2)
 g.zoom=mix(g.zoom,g.scope?1:0,k)
 let aim=g.tracked||g.timer>0
 const lighthouse=g.scope&&g.tracked&&g.watchLight
 const lampBearing=atan2(sx-11.89-g.x,g.z-sz-.55)
 const panTarget=g.timer>0?turn(bearing,lampBearing,ease((g.timer-1.1)/1.25)*clamp((47-distance)/8)*3):lighthouse?atan2(beacon[0]-g.x,g.z-beacon[2]):aim?bearing:g.heading+g.pan
 const pitch=lighthouse?-atan2(13,hypot(beacon[0]-g.x,beacon[2]-g.z)):g.scope&&aim?-atan2(7,distance):g.timer?-atan2(2,hypot(sx-11.89-g.x,g.z-sz-.55)):.143+g.tilt-.28*ease((74-distance)/42)*(g.external?0:1)
 g.look+=angle(panTarget-g.look)*k
 g.down=mix(g.down,clamp(pitch,-1.28,1.28),k)
}
function scene(){
 const g=game,t=g.time,calm=reduced.checked
 const {distance,bearing}=direction(),[sx,,sz]=vessel()
 const T=[sin(g.heading),0,-cos(g.heading)],D=[cos(g.heading),0,sin(g.heading)]
 function wave(a,b){return heightAt(g.x+T[0]*a+D[0]*b,g.z+T[2]*a+D[2]*b,t,4)}
 let bow=wave(1.75,0),stern=wave(-1.75,0),port=wave(0,-.69),starboard=wave(0,.69)
 let y=(bow+stern+port+starboard+wave(0,0)*2)/6
 let pitch=(bow-stern)*.255,roll=(starboard-port)*.47-g.turnSpeed*.026
 if(calm){pitch=roll=0;y=.055}
 const boat=M(tr([g.x,y,g.z],[0,-g.heading,0]),tr(O,[pitch,0,roll]))
 const ship=M(tr([sx,calm?0:heightAt(sx,sz,t,2)*.48,sz],[0,-.115,0]),tr(O,[.015*sin(.96*t),0,.009*sin(.86*t)]))
 const oars=[-1,1].map(side=>{
  const amount=g.thrust, a=-.18+amount*(-.083-.167*cos(g.stroke)),b=-sin(g.stroke)*.64*amount
  return M(boat,M(tr([side*.79,.573,.30],[0,(side<0?Math.PI:0)+side*b,0]),tr(O,[0,0,a])))
 })
 const eye=pos(boat,g.external&&!g.scope?[0,2.42,5.85]:[0,1.21,1.18])
 const downAngle=g.down+(g.external&&!g.scope?.14:0)-pitch*.32*(1-g.zoom)+sin(g.stroke)*g.thrust*.009*(calm?0:1)
 const dir=[sin(g.look)*cos(downAngle),-sin(downAngle),-cos(g.look)*cos(downAngle)]
 const up=norm(add(Y,mul(D,-roll*.32*(1-g.zoom))))
 const aspect=canvas.width/canvas.height
 const baseFov=clamp(2*Math.atan(.728/aspect),.974,1.69)
 const targetRange=g.watchLight?hypot(beacon[0]-g.x,beacon[2]-g.z):distance
 const fov=mix(baseFov,clamp(25/targetRange,.26,.58)/min(1,aspect),g.zoom)
 g.camera=camera(eye,dir,up,fov,aspect)
 g.focusPoints=[pos(boat,flame),pos(boat,compassBase),pos(ship,[0,9,0]),add(station,[0,8,0])]
 const pulse=(p,w)=>ease((g.timer-p)*7)*(1-ease((g.timer-p-w)*7))
 const reply=(pulse(3.14,.66)+pulse(4.53,.66))*1.63
 const raise=ease(g.timer*1.7)*(1-ease((g.timer-2.06)*1.47))+.57*sin(g.repeat/1.6*Math.PI)
 const lampPower=.86+.064*sin(13*t)+.029*sin(17.7*t)+1.64*(pulse(.53,.48)+pulse(1.43,.48))
 const beaconPower=.29+pow(.5+.5*cos(t*.84),11)*.87
 byId('needle').style.transformOrigin='40px 40px'
 byId('needle').style.transform='rotate('+angle(bearing-g.heading)+'rad)'
 const close=distance<=45
 label('distance',(g.won?'Schooner':g.follow?'On course':'Steering')+' · '+Math.ceil(distance)+' m')
 label('goal',g.won?'Signal received':g.timer?'Watch the stern':close?'Raise the lantern':'Row to the schooner')
 byId('signal').classList.toggle('ready',close&&!g.timer&&!g.won)
 if(sound)rowSound.volume=clamp(g.thrust*.54)
 return {boat,ship,eye,dir,up,time:t,oars,zoom:g.zoom,speed:g.speed/3.1,heading:g.heading,reply,beaconPower,lampPower,raise,fov,school:quality.value==='school',aa:quality.value==='high'||quality.value==='auto'&&scale>=.84}
}
function sizeScene(){
 const q=quality.value,ratio=q==='high'?min(2,max(1.2,devicePixelRatio)):q==='light'?.65:min(1.55,devicePixelRatio)*scale
 const pixelLimit=q==='high'?4150000:q==='light'?520000:2000000
 // Cap by pixel count, not display density. Text and buttons stay native.
 const budgets=[300000,376000,466000,702000,1050000]
 const area=max(1,innerWidth*innerHeight)
 const k=q==='school'?min(1,sqrt(budgets[schoolLevel]/area)):min(ratio,sqrt(pixelLimit/area))
 let w=max(2,Math.round(innerWidth*k)),h=max(2,Math.round(innerHeight*k))
 if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
}
function adaptSchool(dt){
 // Respond quickly to sustained slow frames, but require three good
 // windows before increasing resolution. Ignore a single loading stall.
 average+=min(.15,dt)
 frames++
 if((frames>=6&&average/frames>.081)||frames===30){
  const interval=average/frames
  if(interval>.043){schoolLevel=max(0,schoolLevel-1);steadyWindows=0}
  else if(interval<.0355){
   if(++steadyWindows>=3){schoolLevel=min(4,schoolLevel+1);steadyWindows=0}
  }else steadyWindows=0
  frames=average=0
 }
}
function draw(now){
 if(!ready)return
 if(document.hidden||settings.open){lastTime=nextFrame=0;requestAnimationFrame(draw);return}
 const school=quality.value==='school'
 if(school){
  if(now<nextFrame-1){requestAnimationFrame(draw);return}
  // At most thirty frames a second. Simulation still uses elapsed time.
  const stepMs=1000/30
  nextFrame=(now-nextFrame>stepMs?now:nextFrame)+stepMs
 }
 const raw=lastTime?(now-lastTime)*.001:0
 lastTime=now
 if(raw>0&&school)adaptSchool(raw)
 if(raw>0&&quality.value==='auto'){
  if(raw>.16&&frames>=2)scale=.64
  average+=min(.6,raw)
  if(++frames===48){
   const fps=frames/average
   if(fps<24)scale=max(.64,scale-.18)
   else if(fps>50)scale=min(1,scale+.09)
   average=frames=0
  }
 }
 sizeScene()
 for(let dt=min(.6,raw);dt>0;dt-=1/60)simulate(min(dt,1/60))
 try{paintScene(scene())}
 catch(err){console.error(err);fail('The graphics could not reload. Try again or watch the short clip.');return}
 requestAnimationFrame(draw)
}
function down(name){return held.has(name)||Array.from(touch.values()).includes(name)}
function release(){
 held.clear();touch.clear();drag=null
 for(let b of document.querySelectorAll('.pressed'))b.classList.remove('pressed')
}
function moveView(x,y){
 if(game.timer>0)return
 const g=game
 if(g.tracked){g.pan=g.look-g.heading;g.tilt=g.down-.143+.28*ease((74-direction().distance)/42);g.tracked=false}
 g.pan=angle(g.pan+x*(g.scope?.35:1));g.tilt=clamp(g.tilt+y*(g.scope?.35:1),-1.37,1.12)
}
function hide(){
 settings.close();byId('hud').hidden=true;byId('reveal').hidden=false
}
function reveal(){
 byId('hud').hidden=false;byId('reveal').hidden=true
}
function audioState(){
 const active=sound&&!document.hidden&&!settings.open
 for(let a of [wavesSound,rowSound,gullSound]){if(active)a.play().catch(()=>{});else a.pause()}
 byId('audio').setAttribute('aria-pressed',String(sound))
 byId('audio').querySelector('use').setAttribute('href',sound?'#speaker':'#mute')
}
function openMenu(){
 release();settings.showModal();settings.scrollTop=0;audioState()
}
function fail(message){
 ready=false;document.body.className='failed'
 byId('failure').hidden=false;byId('why').textContent=message
 sound=false;audioState()
}
const keys={KeyW:'row',ArrowUp:'row',KeyS:'stop',ArrowDown:'stop',KeyA:'left',ArrowLeft:'left',KeyD:'right',ArrowRight:'right',
 KeyI:'lookUp',KeyK:'lookDown',KeyJ:'lookLeft',KeyL:'lookRight'}
function inspect(x,y){
 const g=game
 if(byId('hud').hidden){reveal();return}
 if(g.timer)return
 if(g.scope){spy(false);return}
 // Project the actual instruments and landmarks into the current view.
 const i=g.focusPoints.findIndex((p,j)=>{
  const v=pos(g.camera,p),w=dot([g.camera[3],g.camera[7],g.camera[11]],p)+g.camera[15]
  if(w<=0||g.external&&j<2)return false
  const dx=(v[0]/w+1)*innerWidth*.5-x,dy=(1-v[1]/w)*innerHeight*.5-y
  const radius=max(27,min(innerWidth,innerHeight)*[.065,.053,.198,.136][j])
  return hypot(dx,dy)<radius
 })
 if(i===0)signal()
 if(i===1)byId('align').click()
 if(i>1){spy(true);g.watchLight=i===3}
}
function controls(){
 byId('audio').onclick=()=>{sound=!sound;audioState()}
 byId('glass').onclick=()=>spy()
 byId('camera').onclick=swap;byId('signal').onclick=signal
 byId('align').onclick=()=>{if(game.timer)return;guide();spy(false);game.heading=direction().bearing;notify('Following the schooner',1.8)}
 byId('help').onclick=openMenu
 byId('resume').onclick=()=>settings.close()
 byId('hide').onclick=hide;byId('reveal').onclick=reveal
 byId('restart').onclick=()=>{reset();settings.close()}
 settings.addEventListener('close',()=>{audioState();lastTime=0;byId('help').blur()})
 quality.onchange=()=>configureGraphics(true)
 if(!document.fullscreenEnabled)byId('full').hidden=true
 byId('full').onclick=async()=>{
  try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}
  catch{notify('Full screen is unavailable here.')}
 }
 addEventListener('keydown',e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||settings.open||!ready)return
  if(e.code==='Space'&&e.target.matches('button:focus-visible'))return
  if(keys[e.code]){held.add(keys[e.code]);byId(keys[e.code])?.classList.add('pressed');e.preventDefault();return}
  if(e.repeat)return
  let command={Escape:()=>byId('hud').hidden?reveal():openMenu(),KeyF:signal,KeyC:swap,KeyR:()=>byId('align').click(),Space:()=>spy(),KeyM:()=>byId('audio').click(),KeyH:()=>byId('hud').hidden?reveal():hide()}[e.code]
  if(command){e.preventDefault();command()}
 })
 addEventListener('keyup',e=>{held.delete(keys[e.code]);byId(keys[e.code])?.classList.remove('pressed')})
 addEventListener('blur',release)
 document.addEventListener('visibilitychange',()=>{release();audioState();lastTime=0})
 for(let id of ['left','row','right']){
  let el=byId(id)
  el.onpointerdown=e=>{
   if(e.button!==0)return
   el.setPointerCapture(e.pointerId);touch.set(e.pointerId,id);el.classList.add('pressed')
  }
  el.onlostpointercapture=el.onpointercancel=el.onpointerup=e=>{touch.delete(e.pointerId);el.classList.remove('pressed')}
  el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){held.add(id);e.preventDefault()}}
  el.onkeyup=e=>{if(e.key==='Enter'||e.key===' ')held.delete(id)}
  el.onblur=()=>held.delete(id)
  el.oncontextmenu=e=>e.preventDefault()
 }
 canvas.onpointerdown=e=>{
  if(e.button||drag)return
  canvas.setPointerCapture(e.pointerId);drag={id:e.pointerId,x:e.clientX,y:e.clientY,moved:0}
 }
 canvas.onpointermove=e=>{
  if(!drag||drag.id!==e.pointerId)return
  let dx=drag.x-e.clientX,dy=drag.y-e.clientY
  drag.moved+=abs(dx)+abs(dy);drag.x=e.clientX;drag.y=e.clientY
  if(drag.moved>=6)moveView(dx*2/min(innerWidth,innerHeight),dy*2/min(innerWidth,innerHeight))
 }
 canvas.onpointerup=e=>{
  if(!drag||drag.id!==e.pointerId)return
  if(drag.moved<6)inspect(e.clientX,e.clientY)
  drag=null
 }
 canvas.onpointercancel=()=>drag=null
}
async function start(){
 reset()
 gl=canvas.getContext('webgl2',{alpha:false,antialias:false,depth:false,powerPreference:quality.value==='school'?'default':'high-performance'})
 if(!gl)return fail('This scene needs WebGL 2. Here is a still view of the harbour. Try a browser with hardware acceleration turned on.')
 canvas.addEventListener('webglcontextlost',()=>fail('The graphics connection was interrupted. Reload to return to the dory.'))
 try{
  paintScene=await renderer(gl);sizeScene();paintScene(scene())
  if(gl.getError()!==gl.NO_ERROR)throw Error('Unable to render the harbour')
  controls();ready=true;document.body.classList.remove('loading')
  requestAnimationFrame(draw)
 }catch(err){console.error(err);fail('The harbour could not finish loading. Please try again.')}
}
start()
