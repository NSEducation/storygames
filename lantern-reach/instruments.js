const lampBase=[.408,.341,-1.02], flame=add(lampBase,[0,.164,0]), compassBase=[-.355,.341,-1.02];
const brass={c:'#c49551',t:'iron',metal:.8,rough:.26,s:.19}, bronze={...brass,c:'#73502d',rough:.42},tin={...brass,c:'#475053',rough:.38};
function buildLamp(m){
 function turned(profile,mat,sides=32){
  for(let j=1;j<profile.length;j++){
   const [y,r]=profile[j-1],[z,s]=profile[j]
   m.cyl([0,y,0],[0,z,0],r,profile[j][2]||mat,sides,s)
  }
 }
 function loop(h,r,thick,mat){
  m.tube(Array.from({length:41},(_,i)=>[r*cos(i*tau/40),h,r*sin(i*tau/40)]),thick,mat,7)
 }
 turned([[0,.107],[.009,.111],[.018,.111],[.055,.097],[.074,.068],[.082,.065],[.089,.077],[.093,.077],[.105,.068],[.112,.049]],bronze)
 for(let [y,r] of [[.011,.111],[.056,.096],[.094,.076],[.104,.071]])loop(y,r,.003,brass)
 turned([[.105,.037],[.129,.025],[.141,.026]],brass)
 turned([[.246,.057],[.255,.072],[.267,.064],[.273,.081],[.28,.079],[.29,.055],[.335,.046],[.343,.057],[.348,.057],[.365,.026],[.37,.011]],tin)
 loop(.251,.071,.003,bronze);loop(.277,.08,.0035,brass);loop(.344,.058,.002,brass)
 for(let i=0;i<20;i++)m.group(O,[0,i*tau/20,0],()=>{
  m.box([0,.306,.052],[.009,.019,.0015],'#17110c',[-.2,0,0])
  m.box([0,.088,.075],[.008,.006,.002],'#261c10')
 })
 m.cyl([.048,.045,.053],[.065,.063,.07],.02,brass,22)
 for(let s of [-1,1]){
  m.tube([[s*.072,.051,0],[s*.1,.066,0],[s*.115,.09,0],[s*.116,.254,0],[s*.109,.294,0],[s*.094,.312,0],[s*.047,.317,0]],.013,bronze,12)
  m.cyl([s*.11,.26,0],[s*.134,.26,0],.012,brass,12)
  m.tube([[s*.13,.26,0],[s*.141,.328,.005],[s*.132,.399,.009],[s*.11,.44,.01],[s*.065,.47,.011],[0,.487,.011]],.0033,tin,6)
  for(let z of [-1,1])m.tube([[s*.044,.1,z*.043],[s*.04,.155,z*.081],[-s*.046,.248,z*.056]],.0027,tin,6)
 }
 m.group([0,.135,0],[0,0,0],()=>loop(.024,.091,.0022,bronze))
}
function buildGlass(m){
 let profile=[[.105,.055],[.119,.072],[.138,.084],[.156,.088],[.178,.086],[.215,.071],[.252,.057]]
 for(let i=0;i<6;i++)for(let k=0;k<40;k++){
  const p=(a,b)=>[sin(b*tau/40)*profile[a][1],profile[a][0],cos(b*tau/40)*profile[a][1]]
  const n=(a,b)=>norm([sin(b*tau/40),-(profile[min(6,a+1)][1]-profile[max(0,a-1)][1])/(profile[min(6,a+1)][0]-profile[max(0,a-1)][0]),cos(b*tau/40)])
  m.quad(p(i,k),p(i,k+1),p(i+1,k+1),p(i+1,k),'#ffc977',null,[n(i,k),n(i,k+1),n(i+1,k+1),n(i+1,k)])
 }
}
function buildFlame(m){
 m.ball([0,.016,0],[.017,.04,.017],{c:'#ffac34',glow:17},14)
 m.ball([0,.005,.01],[.009,.022,.01],{c:'#ffed9f',glow:24},14)
}
function buildCompass(m){
 const cyl=(y,r,h,c)=>m.cyl([0,y,0],[0,y+h,0],r,c,48)
 cyl(0,.121,.031,bronze);cyl(.031,.13,.008,brass);cyl(.039,.126,.038,bronze);cyl(.077,.122,.005,brass)
 cyl(.082,.11,.002,'#d3c7a0')
 for(let i=0;i<60;i++)m.group(O,[0,i*tau/60,0],()=>{
  m.box([0,.084,.098],[i%5?.0015:.003,.001,i%5?.008:.018],'#2d2e2b')
  if(i%15===0)m.tri([-.01,.085,0],[0,.085,-.08],[.01,.085,0],'#796044')
 })
}
function buildNeedle(m){
 for(let d of [1,-1])m.tri([-.014,.088,0],[0,.09,-d*.092],[.014,.088,0],d===1?'#bd2415':'#223232')
 m.cyl([0,.09,0],[0,.099,0],.01,brass)
}
