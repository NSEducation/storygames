"""Enumerate the offline point-and-click adventures for the graphics review.

items() uses just the standard library and the adjacent browser inventory. Rebuild
that inventory with python3 review-tests/adventure_art.py --refresh after editing
adventure content. --check compares the snapshot to the running engines. Both
commands require Playwright with Chromium. No network connection is used.

Records are review targets, not unique images. They include scripted entry states,
rooms, cards, ending backdrops, cast, interactions, conditional scenery and props.
A conversation is one room interaction, not every reply or possible flag combination.
Script-only events may need manual verification during play. Only chapters have
direct links in these engines. All other records link to their adventure's start.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
from urllib.parse import quote

INDEX = Path(__file__).with_suffix('.json')
PATTERN = '*/*adventure/index.html'


def paths(root):
    return {p.parent.relative_to(root).as_posix() + '/': p for p in sorted(root.glob(PATTERN))}


def items(root: Path):
    data = json.loads(INDEX.read_text(encoding='utf-8'))
    if data.keys() != paths(root).keys():
        raise ValueError('Adventure list changed. Refresh the adventure inventory.')
    for url, game in data.items():
        slug, directory, _ = url.split('/')
        hero = 'lizzie' if directory == 'adventure' else directory.removesuffix('-adventure')
        seen = set()
        for area, name, label, *chapter in game['rows']:
            key = f'{hero}/{area}/{name}'
            if key in seen:
                raise ValueError(f'Duplicate adventure target {slug}/{key}')
            seen.add(key)
            link = url + ('?scene=' + quote(chapter[0], safe='') if chapter else '')
            yield slug, hero, 'adventure-' + area, key, label, link


# Read the engine's initialized tables after generated rooms, interactions and
# cards have been installed. Never invoke callbacks to guess the player's flags.
COLLECT = r"""
window.adventureArt = () => {
  const rows = [], ids = new Map();
  const text = (x, fallback='') => typeof x === 'string' && x.trim() ? x.trim() : fallback;
  function add(area, key, label, chapter) {
    const id = area + '/' + key;
    const n = (ids.get(id) || 0) + 1;
    ids.set(id, n);
    const row = [area, String(key) + (n > 1 ? '~'+n : ''), label.replace(/\s+/g,' ').trim()];
    if (chapter) row.push(chapter);
    rows.push(row);
  }
  add('title', 'title', document.title);
  const world = document.getElementById('world');
  if (world) {
    add('spatial', 'cover', '3D cover');
    for (const [id,r] of Object.entries(ROOMS)) add('spatial',id,'3D · '+text(r.desc,id));
  }
  if (typeof finds !== 'undefined') {
    for (const [room,id,place,,name] of finds) add('fieldbook',room+'/'+id,place+' · '+name);
  }
  const chapters = {};
  for (const [id,s] of Object.entries(SCENES)) {
    if (!ROOMS[s.room]) throw Error('Unknown room for ' + id);
    const chapter = s.chap ? id : null;
    if (s.page && chapter) chapters[s.page] = chapter;
    const label = s.chap || (s.page && ORIG[s.page]?.place) || id;
    add('scene', id, s.room + ' · ' + label, chapter);
    if (s.card) add('card', id, s.card.filter(Boolean).join(' · '), chapter);
  }
  for (const [id,o] of Object.entries(ORIG)) {
    if (!o.end) continue;
    const [room,variant] = ENDBG[id] || ['current room'];
    if (ENDBG[id] && !ROOMS[room]) throw Error('Unknown ending room for ' + id);
    add('ending', id, [room,text(variant),o.end].filter(Boolean).join(' · '));
    add('card', 'ending/'+id, o.end);
  }
  for (const [id,r] of Object.entries(ROOMS)) {
    add('room', id, text(r.desc,id));
    for (const [i,h] of (r.spots || []).entries()) {
      const name = text(h.name,text(h.who,h.id || ('spot '+(i+1))));
      const key = id + '/' + (h.id || i+1);
      const label = id + ' · ' + name + (h.when ? ' (conditional)' : '');
      add(h.talk ? 'conversation' : h.who ? 'person' : 'spot', key, label);
      for (const [j,action] of (h.life || []).entries()) {
        add('movement', key+'/'+(action.id || j+1), label+' · '+(action.id || action.pose || j+1));
      }
    }
    for (const [kind,list] of [['exit',r.exits],['wildlife',r.crit],['prop',r.props]]) {
      for (const [i,a] of (list || []).entries()) {
        const name = text(a.name,text(a.id,kind+' '+(i+1)));
        add(kind, id+'/'+(a.id || i+1), id+' · '+name+(a.when ? ' (conditional)' : ''));
      }
    }
  }
  for (const [id,a] of Object.entries(CAST)) {
    add('sprite',id,text(a.name,id));
    add('portrait',id,text(a.name,id));
  }
  for (const [id,item] of Object.entries(ITEMS)) add('item',id,text(item.name,id));
  if (typeof DOCS !== 'undefined') {
    for (const [id,doc] of Object.entries(DOCS)) add('document',id,text(doc.title,id));
  }
  if (typeof QUEST !== 'undefined') {
    for (const [page,q] of Object.entries(QUEST)) {
      for (const kind of ['steps','extra']) {
        for (const [i,a] of (q[kind] || []).entries()) {
          const action = ['talk','look','touch','use'].find(k => a[k]);
          const name = action ? [action,a[action],a.on].filter(Boolean).join(' ') : 'step '+(i+1);
          add('action',page+'/'+kind+'/'+(i+1),page+' · '+name,chapters[page]);
        }
      }
    }
  }
  if (typeof HERE !== 'undefined') {
    for (const [place,games] of Object.entries(HERE)) {
      for (const game of games) add('activity',place+'/'+game,place+' · '+game,SCENES[place]?.chap ? place : null);
    }
  }
  if (typeof GRUN !== 'undefined') {
    for (const id of Object.keys(GRUN)) add('activity',id,text(GNAME[id],id));
  }
  for (const [id,station] of Object.entries(STATIONS)) add('station',id,text(station.name,id));
  return {size:[W,H], rows};
};
"""


def collect(root):
    from playwright.sync_api import sync_playwright
    from urllib.parse import urlsplit

    data = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
                                     args=['--disable-dev-shm-usage'])
        for url, source in paths(root).items():
            html = source.read_text(encoding='utf-8')
            hook = 'window.__gp={'
            if html.count(hook) != 1:
                raise ValueError(f'No unique engine test hook in {url}')
            html = html.replace(hook, COLLECT + hook)
            address = 'https://adventure.test/' + url
            page = browser.new_page(service_workers='block', reduced_motion='reduce')

            def serve(route):
                request = route.request.url
                path = urlsplit(request).path
                if request == address:
                    route.fulfill(content_type='text/html', body=html)
                elif path.startswith('/fonts/') and (root / path[1:]).is_file():
                    route.fulfill(path=root / path[1:])
                else:
                    route.fulfill(status=204)

            page.route('**/*', serve)
            page.goto(address)
            data[url] = page.evaluate('window.adventureArt()')
            print(url, data[url]['size'], len(data[url]['rows']), flush=True)
            page.close()
        browser.close()
    return data


def encode(data):
    """Keep one display state per line so a changed scene has a small diff."""
    records = []
    for path, game in data.items():
        rows = ',\n'.join('    ' + json.dumps(row, ensure_ascii=False) for row in game['rows'])
        records.append(f'  "{path}": {{"size": {game["size"]}, "rows": [\n{rows}\n  ]}}')
    return '{\n' + ',\n'.join(records) + '\n}\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=INDEX.parent.parent)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    data = collect(args.root)
    if not data:
        raise SystemExit('No adventures found')
    if args.refresh:
        INDEX.write_text(encode(data), encoding='utf-8')
    elif data != json.loads(INDEX.read_text(encoding='utf-8')):
        raise SystemExit('Adventure inventory changed. Run with --refresh.')
    print(Counter(row[2] for row in items(args.root)))


if __name__ == '__main__':
    main()
