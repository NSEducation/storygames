"""Check feedback, return to play and the teacher spreadsheet round trip without sending data."""
import json
import csv
import io
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from five_walks import GAMES
ROOT=Path(__file__).resolve().parents[1]
SITE='https://classroom.test/'
def test(br, width, short=False, images=None):
    errors=[]
    page=br.new_page(viewport={'width':width,'height':768 if width>500 else 844},
        has_touch=width<500,is_mobile=width<500,service_workers='block',reduced_motion='reduce')
    page.set_default_timeout(11000)
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    sent=[]
    def serve(r):
        url=r.request.url
        if url=='https://storygames-form.artfulmonkey64.chatgpt.site/suggest' and r.request.method=='POST':
            sent.append(json.loads(r.request.post_data))
            r.fulfill(status=201 if len(sent)>1 else 503,headers={'Access-Control-Allow-Origin':SITE.rstrip('/')},json={'ok':len(sent)>1})
            return
        if r.request.method!='GET':
            errors.append('unexpected submission')
            r.abort()
            return
        path=(ROOT/urlsplit(url).path.strip('/')).resolve()
        if path.is_dir():path=path/'index.html'
        if url.startswith(SITE) and path.is_file() and ROOT in path.parents:r.fulfill(path=path)
        else:r.abort()
    page.route('**/*',serve)
    page.add_init_script("""{
        const get=HTMLCanvasElement.prototype.getContext;
        HTMLCanvasElement.prototype.getContext=function(type,...args){
            return type.startsWith('webgl')?null:get.call(this,type,...args);
        };
    }""")
    def shot(name):
        if images:
            page.screenshot(path=images/(name+str(width)+'.jpg'),quality=82)
    def click(s):
        locator=page.locator(s)
        if width<500:locator.tap()
        else:locator.click()
    def form(where='',save=False):
        click('#sgSuggest')
        page.locator('#sgFeedback[open]').wait_for()
        if where:assert where in page.locator('#sgWhere').inner_text(),page.locator('#sgWhere').inner_text()
        page.locator('#sgCategory').select_option(index=3)
        page.locator('#sgMessage').fill('A "quoted", two-line\nidea for a map')
        if save:
            shot('suggest')
            assert not sent
            click('#sgSend')
            page.get_by_text('Delivery could not be confirmed',exact=False).wait_for()
            assert page.locator('#sgMessage').input_value().endswith('idea for a map')
            click('#sgSend')
            page.get_by_text('Your suggestion has been received.',exact=False).wait_for()
            assert len(sent)==2 and sent[0]==sent[1]
            assert set(sent[0])=={'game','character','page','screen','passage','version','category','message'}
            click('#sgCancel')
        else:page.keyboard.press('Escape')
        page.locator('#sgFeedback').wait_for(state='hidden')
        page.wait_for_function("document.getElementById('sgMessage').value===''")
        assert page.evaluate('document.activeElement.id')=='sgSuggest'
    urls=['','teachers/','quest-preview/']
    for slug in GAMES:
        urls.append(slug+'/')
        urls.extend(str(p.parent.relative_to(ROOT))+'/' for p in sorted((ROOT/slug).glob('*adventure/index.html')))
    assert len(urls)==27
    for path in urls:
        if short and path not in ['','teachers/','quest-preview/','milling-table/','milling-table/angus-adventure/']:continue
        print('checking',width,path,flush=True)
        page.goto(SITE+path,timeout=45000)
        page.evaluate('document.fonts.ready')
        if not path:
            assert page.locator('#whats-new').count()==1
            page.locator('a[href="#whats-new"]').click()
            shot('news')
        if path=='milling-table/angus-adventure/':shot('prototype')
        form()
        if path.strip('/') in GAMES:
            page.evaluate('()=>go("1",false)')
            if path=='milling-table/':shot('walk')
            form('Passage 1',path=='milling-table/')
            click('.pq-launch')
            form('Quest text')
            assert page.evaluate('String(current)')=='1'
            click('.pq-body > .secondary')
            page.evaluate('()=>go(Object.keys(STORY).find(k=>STORY[k].end),false)')
            form('Ending')
        elif path.endswith('adventure/'):
            click('#bnew')
            form('Adventure')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(path,width)
        assert not errors,(path,errors)
    page.goto(SITE+'teachers/suggestions/')
    data={**sent[0],'date':'2026-12-19T12:00:00Z'}
    assert data['game']=='The Milling Table' and data['passage']=='1' and data['character']=='Kirsty'
    payloads=[{'name':f'test{i}.json','mimeType':'application/json','buffer':json.dumps(row).encode()} for i,row in enumerate(
        [data,{**data,'message':'=1+2'},{**data,'game':'World War One','message':'<img src=invalid>'},data])]
    page.locator('#files').set_input_files(payloads)
    page.wait_for_function('document.querySelector("#total").textContent==="3"')
    assert page.locator('#review').inner_text()=='3'
    assert not page.locator('#entries img').count()
    page.locator('#topics button').first.click()
    assert page.locator('article').count()==2
    page.locator('article select').first.select_option('Addressed')
    assert page.locator('#fixed').inner_text()=='1'
    click('#reset')
    shot('dashboard')
    with page.expect_download() as download:click('#export')
    raw=download.value.path().read_bytes()
    rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    assert len(rows)==3 and rows[1]['Message']=="'=1+2" and rows[0]['Message']==data['message']
    click('#clear')
    page.locator('#files').set_input_files({'name':'test.csv','mimeType':'text/csv','buffer':raw})
    page.wait_for_function('document.querySelector("#total").textContent==="3"')
    assert page.locator('#fixed').inner_text()=='1'
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    assert not errors,errors
    print('OK',width,'screens and spreadsheet',flush=True)
    page.close()
if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or shutil.which('chromium'),args=['--disable-dev-shm-usage'])
        for width in [390,1366]:
            test(browser,width,'--short' in sys.argv,Path(os.environ['PICTURES']) if 'PICTURES' in os.environ else None)
        browser.close()
