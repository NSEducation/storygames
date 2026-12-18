"""Build the private, offline review copy from the currently checked out story files."""
import base64, gzip, json, html, re
from pathlib import Path
root=Path('site') if Path('site/AGENTS.md').exists() else Path('.')
output=Path('Storygames-Sound-Review.html')
def b64(b):return base64.b64encode(b).decode('ascii')
def data(path,kind):return 'data:'+kind+';base64,'+b64(path.read_bytes())
def table(s,k):
    return json.JSONDecoder().raw_decode(s.split('const '+k,1)[1].split('=',1)[1].lstrip())[0]
def jsonjs(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
games=table((root/'teachers/index.html').read_text(),'books')
roles={};payloads={};cueids=set()
src=(root/'audio/recordings.js').read_text()
licensepath=root/'fonts/OFL.txt'
if not licensepath.exists():licensepath=Path('preview-temp/OFL.txt')
license=licensepath.read_text()
pilots=[('day-the-soldiers-came','501','Muin  ·  Night on the Gaspereau'),('what-the-box-remembers','509','Ruth  ·  Seaview church')]
# Only altered for the review copy. Keep data fetch and Web Audio decoding in the game.
head='''<meta http-equiv="Content-Security-Policy" content="default-src 'none';script-src 'unsafe-inline';style-src 'unsafe-inline';connect-src data:;img-src blob: data:;font-src data:;media-src data: blob: https://mikmaqonline.org;form-action 'none'">
<script>
(() => {
  const store=new Map();
  const temporary={getItem:k=>store.has(k)?store.get(k):null,setItem:(k,v)=>store.set(k,String(v)),removeItem:k=>store.delete(k),clear:()=>store.clear()};
  Object.defineProperty(window,'localStorage',{value:temporary});
  Object.defineProperty(window,'sessionStorage',{value:temporary});
})();
</script>'''
for book in games:
    g=book['slug']
    s=(root/g/'index.html').read_text()
    if 'const SCENE_RECORDINGS =' not in s:continue
    p=table(s,'SCENE_RECORDINGS')
    quests=table(s,'PERSPECTIVE_QUESTS')
    title=book['title'] if g!='world-war-one' else 'World War One'
    roles[g]={'title':title,'passages':[]}
    for c in book['characters']:
        for n in c['scenes']:
            sid=str(n)
            q=quests[sid]
            if sid not in p: continue
            roles[g]['passages'].append([sid,c['name'],q['title']])
    assert 'const CLASS_SAVE_ON = false' in s and "const COUNTER_URL = ''" in s
    for f in (root/'fonts').glob('*.woff2'):s=s.replace('../fonts/'+f.name,data(f,'font/woff2'))
    if g=='day-the-soldiers-came':
        s=re.sub(r"const IMG = [^\n]*\? FILE : SITE \+ FILE;", "const IMG = '"+data(root/g/'img/acadian-trade-routes.webp','image/webp')+"';",s)
    cues={id:data(root/'audio'/(id+'.ogg'),'audio/ogg') for id in {i for m in p.values() for i in m.values() if isinstance(i,str)}}
    cueids.update(cues)
    driver=src.replace("const root = new URL('.', document.currentScript.src);","const files = "+jsonjs(cues)+";").replace("new URL(id + '.ogg', root)",'files[id]')
    assert 'files[id]' in driver
    tag='<script src="../audio/recordings.js"></script>'
    assert s.count(tag)==1
    s=s.replace('<head>','<head>'+head,1).replace(tag,'<script>'+driver+'</script>',1)
    s=s.replace("const CLASS_SAVE_ON = true;","const CLASS_SAVE_ON = false;")
    assert head in s and "const files =" in s
    payloads[g]=b64(gzip.compress(s.encode(),compresslevel=6,mtime=0))
options=['<optgroup label="Pilot scenes">']
def option(g,sid,label):
    return '<option value="'+g+'/'+sid+'">'+html.escape(label)+'</option>'
for g,sid,l in pilots:options.append(option(g,sid,l+'  ·  '+sid))
options.append('</optgroup>')
for g,game in roles.items():
    options.append('<optgroup label="'+html.escape(game['title'])+'">')
    options.append(option(g,'',game['title']+'  ·  Opening'))
    for n,name,title in game['passages']:
        if not any(g==p and n==i for p,i,l in pilots):
            options.append(option(g,n,name+'  ·  '+n+'  ·  '+title))
    options.append('</optgroup>')
page='''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Storygames · Sound review</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#fff9ed;color:#173b39;display:flex;flex-direction:column;height:100vh;height:100dvh;font:16px system-ui,sans-serif}
header{background:#123e3a;color:#fff8eb;display:flex;align-items:center;flex-wrap:wrap;padding:10px 2vw;gap:9px 14px}
b{font:600 22px Georgia,serif;letter-spacing:-.3px}small{font-size:12px;text-transform:uppercase;letter-spacing:1.6px;color:#ffe4ac;font-weight:700}
select,button{font:inherit;border:1px solid transparent;min-height:41px;padding:6px 10px;border-radius:6px}
select{background:#fffcf4;color:#143934;flex:1;min-width:15em;max-width:44em;overflow:hidden;text-overflow:ellipsis}
button{cursor:pointer;background:#ffda98;color:#183d3a;font-weight:650}
button:hover{background:#ffe9c3}button:focus-visible,select:focus-visible{outline:3px solid #ffecba;outline-offset:3px}
aside{padding:7px 2vw;border-bottom:1px solid #cdbea1;line-height:1.45;font-size:14px}aside span{font-weight:600}
iframe{width:100%;flex:1;min-height:0;border:0;background:#fff}
dialog{background:#fffaf0;max-width:min(34em,92vw);color:#123e3a;border-radius:12px;border:1px solid #c5a674;line-height:1.55;padding:22px}dialog::backdrop{background:#0a2624a1}
dialog h2{font-family:Georgia,serif;margin:0}p{margin:.8em 0}pre{font:13px monospace;white-space:pre-wrap;max-height:140px;overflow:auto}
@media(max-width:700px){header{gap:7px;padding:7px 11px}b{font-size:19px}small{font-size:10px;flex:1}select{order:3;flex-basis:100%;max-width:100%;min-width:0}button{font-size:14px;min-height:36px}aside{padding:6px 12px;font-size:13px}}
</style></head>
<body>
<header><b>Storygames</b><small>Sound review</small>
<select id="scenes" aria-label="Choose a scene or a story opening">OPTIONS</select>
<button id="restart">Restart</button><button id="help">Guide</button></header>
<aside id="guidance" role="status">Opening the student story…</aside>
<iframe id="game" title="Student story" sandbox="allow-scripts" allow="autoplay"></iframe>
<dialog id="guide"><h2>Listening guide</h2>
<p>Choose a scene to jump straight to its story page, or select an opening to follow the usual choices. On small screens, open <strong>Menu</strong> to find <strong>Sound</strong>. Turn sound on, try Read aloud, then enter the 3D scene and return to the story.</p>
<p>At the river, listen for the water under Muin’s words. At Seaview, listen for the floorboard, then open the first clue in the quest to hear a page turn. Quiet gaps are intentional. The recordings illustrate the setting and do not document the events.</p>
<p>Switching scenes or restarting resets this private copy. Your classroom saves are untouched. The student stories and embedded quests are included. Separate adventures and online services are outside this review. Original linked pronunciations require internet access.</p>
<details><summary>Font licence</summary><pre>FONTLIC</pre></details>
<form method="dialog"><button autofocus>Return to the story</button></form></dialog>
<script>
const packed = PACKED;
const labels = LABELS;
const frame=document.querySelector('#game'), select=document.querySelector('#scenes'), statusLine=document.querySelector('#guidance');
let revision=0;
async function show(){
 const ticket=++revision, [slug,id]=select.value.split('/');
 frame.srcdoc='<!doctype html><html lang="en"><title>Loading</title><body></body></html>';
 statusLine.textContent='Opening '+labels[slug].title+'…';
 try{
    const bytes=Uint8Array.from(atob(packed[slug]),c=>c.charCodeAt(0));
    const input=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const markup=await new Response(input).text();
    if(ticket!==revision)return;
    const start=id&&/^\\d+$/.test(id) ? '<script>go('+JSON.stringify(id)+',false);<\\/script>' : '';
    frame.title=labels[slug].title+(id?' · '+id:'');
    frame.srcdoc=markup+start;
    let tip='Switch on Sound in the story. On a phone, open Menu first.';
    if(slug==='day-the-soldiers-came'&&id==='501')tip='Turn Sound on for the river, then try Read aloud. On a phone, open Menu first.';
    if(slug==='what-the-box-remembers'&&id==='509')tip='Turn Sound on for the floorboard. Open the first 3D clue to hear paper turn.';
    statusLine.textContent=tip;
 }catch(error){
    statusLine.textContent='Open the downloaded HTML file in an up-to-date Chrome browser to run this preview.';
 }
}
select.onchange=show;
document.querySelector('#restart').onclick=show;
document.querySelector('#help').onclick=()=>document.querySelector('#guide').showModal();
show();
</script></body></html>'''
page=page.replace('OPTIONS',''.join(options)).replace('FONTLIC',html.escape(license)).replace('LABELS',jsonjs(roles)).replace('PACKED',jsonjs(payloads))
output.write_text(page,encoding='utf-8')
print(len(roles),'games',sum(len(v['passages']) for v in roles.values()),'quests',len(cueids),'sounds',output.stat().st_size,'bytes')
