"""Export the story illustration index from the five self-contained game pages.

The review tool reads only the small JSON snapshot. To refresh it with Chromium
and Python Playwright, run python3 review-tests/story_art.py --refresh.
"""
import argparse
import json
import re
import shutil
from pathlib import Path
from urllib.parse import unquote, urlsplit

GAMES = ('words-we-carry', 'day-the-soldiers-came', 'milling-table',
         'what-the-box-remembers', 'world-war-one')
SNAPSHOT = Path(__file__).with_suffix('.json')
SITE = 'https://story.test/'


def items(root: Path):
    """Use a character link for story pages. Direct passage links are unsupported."""
    yield 'home', '', 'home', 'share', 'Social sharing illustration', 'share.png'
    yield 'home', '', 'home', 'mark', 'School site emblem', 'index.html'
    yield 'home', '', 'home', 'wheel', 'Five-story selector', 'index.html'
    yield 'home', '', 'home', 'visits', 'Regional visitor map', 'index.html'
    yield 'home', '', 'home', 'invite', 'Teacher invitation map', 'index.html'
    data = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    # Teacher dialogs reuse each game's own illustrated project and recipe pages.
    teacher = (root / 'teachers/index.html').read_text(encoding='utf-8')
    books, _ = json.JSONDecoder().raw_decode(teacher.split('const books=', 1)[1].lstrip())
    by_slug = {book['slug']: book for book in books}
    for slug in GAMES:
        yield slug, '', 'home', 'sector', 'Story selector illustration', 'index.html'
        for hero, area, key, label in data[slug]:
            link = slug + '/'
            if hero:
                link += '#character=' + hero
            elif area == 'activity':
                link += '#game=' + key
            yield slug, hero, area, key, label, link
        projects = {k for _, area, k, _ in data[slug] if area == 'project'}
        for entry in by_slug[slug]['art']:
            key, title = entry['id'], entry['title']
            if key not in projects:
                title += ' · missing project icon'
                yield slug, '', 'project', key, title, slug + '/'
            yield slug, '', 'project-card', key, title, slug + '/'
            yield slug, '', 'teacher-project', key, title, 'teachers/#art'
        for entry in by_slug[slug]['recipes']:
            yield slug, '', 'teacher-recipe', entry['id'], entry['title'], 'teachers/#recipes'


# Use the same renderer as render(id), without saving progress, loading quests
# or submitting play counts. Count named interactions on the actual SVG.
INDEX = r"""() => {
  const rows = [];
  const add = (area, key, label, hero='') => {
    rows.push([hero,area,String(key),label.trim().replace(/\s+/g,' ')]);
  };
  const owner = id => Object.keys(HEROES).find(k => HEROES[k] === heroOf(id));
  const detail = wrap => {
    const svg = wrap.querySelector('svg');
    if (!svg) throw Error('Missing illustration');
    const tips = new Set(Array.from(svg.querySelectorAll('[data-tip]'), x=>x.dataset.tip));
    const extras = [...svg.querySelectorAll('.chick,.critter,.glint,[data-owl]')]
      .map(x => x.dataset.animal || x.dataset.crit || x.dataset.glint ||
           (x.hasAttribute('data-owl')?'owl':'bird'));
    if (tips.size) extras.push(tips.size + ' details');
    return extras.length ? ' · ' + extras.join(', ') : '';
  };
  add('cover', 'title', 'Title illustration' + detail(gamePicture(ART.cover(),'cover')));
  for (const [hero,h] of Object.entries(HEROES)){
    add('selector',hero,h.name + ' portrait',hero);
    add('chapter',hero,h.name + ' opening landscape ' + h.start,hero);
  }
  for (const [id,s] of Object.entries(STORY)){
    const hero=owner(id);
    if (!hero) throw Error('Unassigned passage ' + id);
    const wrap=gamePicture(SCENE_IMG[id]?sceneImgSVG(id):ART.forPassage(Number(id)),id);
    const title=wrap.querySelector('svg').getAttribute('aria-label') || s.place || 'Story picture';
    const prefix=s.end ? 'Ending · '+s.end+' · ' :
        String(HEROES[hero].start)===id ? 'Opening · ' : '';
    add('passage',id,prefix+title+detail(wrap),hero);
    const sitter=printSitter(hero,id);
    if(!sitter.getAttribute('src')?.startsWith('data:image/')) throw Error('Portrait '+id);
    add('portrait',id,sitter.dataset.sitting,hero);
    const pl=s.end && placeOfEnding(s.end);
    if (pl){
      add('ending-map',id,pl[1],hero);
      add('large-map',id,pl[1],hero);
    }
  }
  for (const [k,v] of Object.entries(GAME.secrets))
    add('secret',k,v.name,owner(v.from));
  if (ART.scenes.epilogue) add('cover','epilogue','Epilogue');
  for (const [k,v] of Object.entries(CROSS))
    for (const [ids] of v.m)
      for (const id of ids) add('glimpse',k+'-'+id,v.title+' · '+id,owner(id));
  for (const [id,v] of Object.entries(FOREST.scenes))
    add('search',id,'Search scene '+id,owner(id));
  TOUR.forEach((s,i)=>add('tour',i+1,s.t));
  VOY.forEach((s,i)=>add('voyage',i+1,s.title));
  const b=ARCHIVE_BOOK;
  add('archive','map',b.title);
  add('archive','photo',b.alt);
  add('archive','thumbnail',b.name);
  add('archive','illustration',b.scene+' · '+b.art);
  for (const [key,g] of Object.entries(GAMES)) add('activity',key,g.name);
  for (const p of ART_LIST) if (aiEl(p.m).querySelector('svg')) add('project',p.m,p.idea);
  for (const r of RECIPES){
    add('recipe',r.id,r.name);
    add('recipe-card',r.id,r.name);
  }
  return rows;
}"""


def openings(page):
    """Collect opening SVGs for a side-by-side rendering at a common width."""
    return page.evaluate("""() => Object.entries(HEROES).map(([hero,h])=>{
      const id=h.start;
      const svg=gamePicture(SCENE_IMG[id]?sceneImgSVG(id):ART.forPassage(Number(id)),id)
        .querySelector('svg');
      return [h.name,svg.outerHTML];
    })""")


def contact_sheet(browser, captures, sheet):
    page = browser.new_page(viewport={'width': 1440, 'height': 960}, reduced_motion='reduce')
    page.route('**/*', lambda route: route.abort())
    page.set_content("""<style>
      body{margin:0;height:max-content;display:grid;grid-template-columns:repeat(4,1fr);gap:6px;
        background:#153332;color:#fff;font:16px sans-serif}
      section{min-width:0}svg{display:block;width:100%;height:auto}
      p{margin:6px 8px}*{animation:none!important}
    </style><body></body>""")
    page.evaluate("""rows=>rows.forEach(([name,svg])=>{
      const card=document.createElement('section');
      card.innerHTML=svg;
      card.appendChild(document.createElement('p')).textContent=name;
      document.body.append(card);
    })""", captures)
    page.screenshot(path=str(sheet), type='jpeg', quality=94, full_page=True)
    page.close()


def refresh(root, sheet=None):
    from playwright.sync_api import sync_playwright

    def offline(route):
        request = route.request
        path = (root / unquote(urlsplit(request.url).path).lstrip('/')).resolve()
        if path.is_dir():
            path = path / 'index.html'
        if (request.method == 'GET' and request.url.startswith(SITE)
                and path.is_relative_to(root) and path.is_file()):
            route.fulfill(path=str(path))
        else:
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-dev-shm-usage'])
        data, captures = {}, []
        for slug in GAMES:
            page = browser.new_page(reduced_motion='reduce', service_workers='block')
            page.route('**/*', offline)
            page.goto(SITE + slug + '/', wait_until='domcontentloaded', timeout=90000)
            print(slug)
            rows = page.evaluate(INDEX)
            html = (root / slug / 'index.html').read_text(encoding='utf-8')
            for name, key in re.findall(r"nsCommunityMap\('([^']+)',\s*(\w+)", html):
                rows.append(['', 'community-map', key, name])
            for key in re.findall(r'd\.innerHTML = (\w+)_SVG;', html):
                rows.append(['', 'kitchen', key, key.title() + ' illustration'])
            seen = set()
            for hero, area, key, label in rows:
                if not key or not label or (area,key) in seen:
                    raise ValueError((slug,hero,area,key,label))
                seen.add((area,key))
            data[slug] = rows
            if sheet:
                captures.extend(openings(page))
            page.close()
        if sheet:
            contact_sheet(browser, captures, sheet)
        browser.close()
    # Keep one row per line for meaningful diffs when a scene changes.
    games = []
    for slug, rows in data.items():
        lines = ',\n'.join('    ' + json.dumps(row, ensure_ascii=False) for row in rows)
        games.append(f'  "{slug}": [\n{lines}\n  ]')
    SNAPSHOT.write_text('{\n' + ',\n'.join(games) + '\n}\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', required=True, action='store_true')
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--sheet', type=Path)
    args = parser.parse_args()
    refresh(args.root.resolve(), args.sheet)
