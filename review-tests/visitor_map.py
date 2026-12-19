"""Offline homepage checks. All network traffic is mocked or denied."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from urllib.parse import urlsplit
import re
import os
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name == "review-tests" else HERE / "storygames"
WORK = Path(os.environ.get("PICTURES", HERE)) if HERE.name != "review-tests" or "PICTURES" in os.environ else None
ORIGIN = "https://nseducation.github.io"
SITE = ORIGIN + "/storygames/"
COUNTER = "https://storygames-form.artfulmonkey64.chatgpt.site/visits"
REGIONS = "https://storygames-form.artfulmonkey64.chatgpt.site/ns-regions"
BOOKS = {"words-we-carry", "day-the-soldiers-came", "milling-table", "what-the-box-remembers", "world-war-one"}
BASE = subprocess.check_output(["git", "show", "537034c:index.html"], cwd=ROOT)
CURRENT = (ROOT / "index.html").read_bytes()
SAMPLE = {"1210":12, "1220":None, "1230":80, "1240":23, "1250":149}
UPDATED = {**SAMPLE, "1250":150, "1220":5}

def check(browser, width):
    mobile = width <= 640
    page = browser.new_page(viewport={"width": width, "height": 844 if mobile else 768},
                            is_mobile=mobile,has_touch=mobile,reduced_motion="reduce",
                            service_workers="block")
    page.set_default_timeout(5500)
    page.add_init_script("""window.geoCalls=0;
        if(navigator.geolocation)for(const fn of ['getCurrentPosition','watchPosition'])
          navigator.geolocation[fn]=()=>{window.geoCalls++;throw Error('Unexpected browser location request')};""")
    doc, mode = BASE, "good"
    events, errors, unexpected = [], [], []
    page.on("pageerror",lambda exc: errors.append(str(exc)[:145]))
    page.on("console",lambda event: errors.append(event.text[:145])
            if event.type=="error" and mode=="good" else None)
    def intercept(route):
        req = route.request
        u = req.url
        if u in (COUNTER, REGIONS):
            h={"Access-Control-Allow-Origin":ORIGIN, "Vary":"Origin"}
            if req.method == "OPTIONS":
                route.fulfill(status=204, headers={**h,"Access-Control-Allow-Headers":"Content-Type","Access-Control-Allow-Methods":"GET, POST"})
                return
            is_post = u == COUNTER
            events.append((u,req.method))
            if req.method!=("POST" if is_post else "GET") or req.post_data or req.headers.get("cookie") or req.headers.get("referer"):
                errors.append(("Unexpected method, body, cookie or referrer", u))
            if is_post:
                return route.fulfill(status=200,headers=h,json={"count":12345})
            if mode=="down":
                return route.fulfill(status=503,headers=h,json={"error":"unavailable"})
            if mode=="blocked":
                return route.abort("blockedbyclient")
            return route.fulfill(status=200,headers=h,json={"counts":counts})
        if req.method=="GET" and u.startswith(SITE):
            suffix=urlsplit(u).path.removeprefix("/storygames/")
            if not suffix or suffix=="index.html":
                return route.fulfill(content_type="text/html;charset=utf-8",body=doc)
            f=(ROOT/suffix).resolve()
            if ROOT in f.parents and f.is_file():
                return route.fulfill(path=f)
        unexpected.append((req.method, u[:100]))
        route.abort()
    page.route("**/*",intercept)
    toggle = page.locator("#visitorToggle")
    panel = page.locator("#visitorMap")
    refresh = page.locator("#refreshRegions")
    counter = page.locator("#visitCount")
    def common(gets):
        assert events==[(COUNTER,"POST")]+[(REGIONS,"GET")]*gets,events
        assert not errors and not unexpected,(errors,unexpected)
        assert page.evaluate("window.geoCalls===0 && document.documentElement.scrollWidth <= innerWidth+1"),width
        links=page.locator(".wheel a.pz")
        assert set(links.evaluate_all("els=>els.map(a=>a.getAttribute('href'))"))=={SITE+b+'/' for b in BOOKS}
        assert all(link.is_visible() for link in links.all())
        if panel.is_visible():
            assert panel.evaluate("el=>el.scrollWidth<=el.clientWidth+2"),("overflow",width)
    def screenshot(tag):
        if not WORK: return
        page.evaluate("document.fonts.ready")
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(360)
        page.screenshot(path=WORK/f"nsmap-{tag}-{width}.jpg",quality=90)
    def press(el):
        if mobile:
            el.tap()
        else:
            el.focus()
            el.press("Enter")
    def load():
        events.clear()
        page.reload(wait_until="load")
        expect(counter).to_have_text("12,345")
        expect(toggle).to_be_visible()
        expect(panel).to_be_hidden()
        common(0)
    def figures(values):
        svg=panel.locator("svg").filter(has_text="Halifax").first
        expect(svg).to_be_visible()
        for phrase in ("Cape Breton","North Shore","Annapolis","Southern","Halifax"):
            expect(panel).to_contain_text(phrase)
        for code,n in values.items():
            expect(panel.locator("#mapVisits"+code)).to_have_text(str(n) if n else "<5")
            expect(panel.locator("#region"+code)).to_have_text(str(n) if n else "Under 5")
        text=panel.evaluate("el=>Array.from(el.querySelectorAll('table,ul,ol,dl,[role=list]')).map(el=>el.innerText).join(' ')")
        if not text:
            text=panel.evaluate("""el=>{const c=el.cloneNode(true);c.querySelectorAll('svg').forEach(e=>e.remove());return c.textContent}""")
        for n in values.values():
            assert (str(n) if n else "Under 5") in text,(width,text[:310])
    counts=SAMPLE
    page.goto(SITE,wait_until="load")
    expect(counter).to_have_text("12,345")
    common(0)
    screenshot("before")
    doc=CURRENT
    load()
    press(toggle)
    expect(panel).to_be_visible()
    expect(panel).to_contain_text(re.compile("Thank you for visiting me",re.I))
    figures(SAMPLE)
    assert panel.bounding_box()["y"] >= toggle.bounding_box()["y"],width
    screenshot("after")
    common(1)
    counts=UPDATED
    press(refresh)
    figures(UPDATED)
    common(2)
    press(toggle)
    expect(panel).to_be_hidden()
    common(2)
    page.get_by_role("link",name="What’s new", exact=True).first.click()
    expect(page.locator("#whats-new")).to_be_in_viewport()
    common(2)
    page.evaluate("history.replaceState(null,'',location.pathname)")
    for fail in ("down","blocked"):
        mode=fail
        load()
        press(toggle)
        expect(panel).to_be_visible()
        page.wait_for_timeout(200)
        common(1)
        expect(refresh).to_be_enabled()
        expect(page.locator("#regionStatus")).to_contain_text(re.compile('unavailable',re.I))
        mode="good"
        press(refresh)
        figures(UPDATED)
        common(2)
        press(toggle)
        expect(panel).to_be_hidden()
        common(2)
    counts=SAMPLE
    page.clock.install()
    load()
    press(toggle)
    expect(toggle).to_have_attribute("aria-expanded","true")
    figures(SAMPLE)
    press(page.locator('#sgSuggest'))
    expect(page.locator('#sgFeedback')).to_be_visible()
    press(page.locator('#sgCancel'))
    expect(page.locator('#sgFeedback')).to_be_hidden()
    counts=UPDATED
    page.clock.fast_forward(61000)
    figures(UPDATED)
    common(2)
    mode="down"
    press(refresh)
    expect(page.locator("#regionStatus")).to_contain_text('earlier figures')
    figures(UPDATED)
    common(3)
    press(page.locator("#closeRegions"))
    expect(panel).to_be_hidden()
    expect(toggle).to_be_focused()
    page.clock.fast_forward(65000)
    common(3)
    mode="good"
    counts={code:None for code in SAMPLE}
    press(toggle)
    figures(counts)
    page.keyboard.press("Escape")
    expect(panel).to_be_hidden()
    expect(toggle).to_be_focused()
    common(4)
    page.close()
    print(width,"OK. Mocked map, region counts, small counts, refresh, keyboard/touch, reload, section links and 503/blocked recovery, one empty POST per load.",flush=True)

if __name__ == "__main__":
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or shutil.which("chromium"),
                                   args=["--disable-dev-shm-usage","--disable-background-networking"])
        for width in ([int(arg) for arg in sys.argv[1:]] or [390,1366]):
            check(browser,width)
        browser.close()
