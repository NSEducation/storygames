"""Offline tests of the counter on the GitHub Pages homepage. No real traffic."""
from pathlib import Path
import os, shutil, subprocess
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ['PICTURES']) if 'PICTURES' in os.environ else None
SITE = 'https://nseducation.github.io/storygames/'
ORIGIN = 'https://nseducation.github.io'
COUNTER = 'https://storygames-form.artfulmonkey64.chatgpt.site/visits'
BOOKS = {'words-we-carry','day-the-soldiers-came','milling-table','what-the-box-remembers','world-war-one'}
before = subprocess.check_output(['git','show','712d2ae:index.html'], cwd=ROOT)
after = (ROOT/'index.html').read_bytes()

def test(browser, width):
    phone = width == 390
    page = browser.new_page(viewport={'width':width,'height':844 if phone else 768},
                            has_touch=phone,is_mobile=phone,reduced_motion='reduce',
                            service_workers='block')
    page.set_default_timeout(5000)
    calls, errors, unexpected = [], [], []
    doc, mode = before, 'ok'
    page.on('pageerror',lambda exc: errors.append(str(exc)))
    page.on('console',lambda msg: errors.append(msg.text[:130]) if msg.type=='error' and mode=='ok' else None)
    def serve(route):
        req = route.request
        url = req.url
        if url == COUNTER:
            headers = {'Access-Control-Allow-Origin':ORIGIN,'Vary':'Origin'}
            if req.method == 'OPTIONS':
                route.fulfill(status=204,headers={**headers,'Access-Control-Allow-Methods':'POST','Access-Control-Allow-Headers':'content-type'})
                return
            calls.append((req.method,req.post_data))
            if mode=='blocked':
                route.abort('blockedbyclient')
                return
            if mode=='bad':
                route.fulfill(status=503,headers=headers,json={'error':'unavailable'})
                return
            route.fulfill(status=200,headers=headers,json={'count':12344+len(calls)})
            return
        if req.method=='GET' and url.startswith(SITE):
            suffix = urlsplit(url).path.removeprefix('/storygames/')
            if not suffix or suffix=='index.html':
                route.fulfill(status=200,content_type='text/html;charset=utf-8',body=doc)
                return
            path=(ROOT/suffix).resolve()
            if ROOT in path.parents and path.is_file():
                route.fulfill(path=path)
                return
        unexpected.append((req.method,url[:120]))
        route.abort()
    page.route('**/*',serve)
    def check(number):
        assert len(calls)==number and all(c[0]=='POST' and not c[1] for c in calls),calls
        assert not unexpected,unexpected
        assert not errors,errors
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
        links = page.locator('.wheel a.pz')
        assert {v for v in links.evaluate_all('links => links.map(a=>a.getAttribute("href"))')}=={SITE+b+'/' for b in BOOKS}
        assert all(a.is_visible() for a in links.all())
    def snap(tag):
        page.evaluate('document.fonts.ready')
        if WORK: page.screenshot(path=WORK/f'visits-{tag}-{width}.jpg',quality=87)
    page.goto(SITE,wait_until='load')
    check(0)
    snap('before')
    doc=after
    counter=page.locator('#visitCount')
    for i in (1,2):
        page.reload(wait_until='load')
        expect(counter).to_be_visible()
        expect(counter).to_have_text(f'{12344+i:,}')
        assert counter.evaluate("n=>/visit/i.test([n.parentElement.innerText,n.getAttribute('aria-label'),n.parentElement.getAttribute('aria-label')].join(' '))")
        if i==1:
            snap('after')
            for fragment in ('whats-new','teachers','support'):
                link=page.locator(f'a[href="#{fragment}"]').first
                link.tap() if phone else link.click()
                expect(page.locator('#'+fragment)).to_be_in_viewport()
        page.wait_for_timeout(170)
        check(i)
    for i,mode in enumerate(('bad','blocked'),3):
        page.reload(wait_until='networkidle')
        check(i)
        if counter.is_visible():
            assert counter.inner_text().strip().lower() in ('','—','–','unavailable','temporarily unavailable'),counter.inner_text()
        page.locator('#sgSuggest').click()
        expect(page.locator('#sgFeedback')).to_be_visible()
        page.locator('#sgCancel').click()
        check(i)
    print(width,'OK. One POST per load, no extra anchor counts, number grouped, all games and feedback survive blocked and error responses.',flush=True)
    page.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROME_PATH') or shutil.which('chromium'),
                                  args=['--disable-dev-shm-usage','--disable-background-networking'])
        for width in (390,1366):
            test(browser,width)
        browser.close()
