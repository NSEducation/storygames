"""Check the sound review checkout without network access or a browser.

python review-tests/audit.py
python review-tests/audit.py --base main
python review-tests/audit.py --base 9ed0d5d --inventory path/to/Storygames-Asset-Inventory.csv --web path/to/unpacked-packs

The optional base must be available in the local git checkout. Put the four
extracted web/ trees together or under separate subfolders of --web. Keep
the full library and audit files outside the repository.
"""
import argparse
import ast
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

from walk_routes import QUESTS_PER_CHARACTER, QUESTS_PER_GAME

ROOT = Path(__file__).resolve().parents[1]
CREDIT = ('original_title', 'creator', 'source_url', 'license', 'license_url',
          'attribution', 'web_changes', 'category')
# Number of story records, ending records, heroes and perspective quests at review.
EXPECTED = {
    'day-the-soldiers-came': (454, 89, 4, 4),
    'milling-table': (117, 20, 3, 4),
    'what-the-box-remembers': (145, 48, 3, 3),
    'words-we-carry': (292, 75, 5, 5),
    'world-war-one': (200, 26, 4, 4),
}
QUIET_QUESTS = {'milling-table': {'522'}, 'world-war-one': {'313'}}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def table(text, name):
    marker = re.search(r'^' + re.escape(name) + r'\s*=\s*', text, re.M)
    check(marker, f'Missing {name}')
    return json.JSONDecoder().raw_decode(text, marker.end())[0]


def verify_ogg(path, size, digest, duration=None):
    data = path.read_bytes()
    check(data.startswith(b'OggS') and data[28:36] == b'OpusHead', f'{path}: expected Ogg Opus')
    check(len(data) == size and hashlib.sha256(data).hexdigest() == digest,
          f'{path}: incorrect size or SHA-256')
    if duration is not None:
        # The CSV lists container duration, including Opus pre-skip, to 1 ms.
        last = data.rfind(b'OggS')
        seconds = int.from_bytes(data[last+6:last+14], 'little') / 48000
        check(abs(seconds - duration) <= .00051, f'{path}: wrong duration')


def assets(inventory, web):
    audio = ROOT / 'audio'
    library = table((audio / 'library.js').read_text(encoding='utf-8'), 'window.STORY_LIBRARY')
    check(len(library) == len({x['sha256'] for x in library.values()}) == 18
          and set(library) == {p.stem for p in audio.glob('*.ogg')},
          'Expected exactly the 18 reviewed clips and matching library keys')
    credits = (audio / 'credits.html').read_text(encoding='utf-8')
    check('src="library.js"' in credits and all('sound.' + k in credits for k in
          ('original_title', 'creator', 'source_url', 'license', 'license_url', 'web_changes')),
          'Check the shared credits page')
    for key, item in library.items():
        verify_ogg(audio / (key + '.ogg'), item['bytes'], item['sha256'])
        check(all(item.get(k) for k in CREDIT), f'{key}: incomplete credit')
        check(0 < item['seconds'] <= 45 and item['db'] < 0, f'{key}: duration cap or gain')
    print('Selected recordings:', len(library), 'bytes:', sum(x['bytes'] for x in library.values()),
          'licences:', dict(Counter(x['license'] for x in library.values())))
    if inventory:
        with inventory.open(encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        by_id = {r['id']: r for r in rows}
        check(len(rows) == len(by_id) == len({r['sha256'] for r in rows}) == 243,
              'Expected 243 different recordings')
        for key, item in library.items():
            r = by_id[key]
            for field in CREDIT + ('sha256',):
                check(item[field] == r[field], f'{key}: {field} disagrees with inventory')
            check(int(r['file_size']) == item['bytes'], f'{key}: wrong byte count')
        print('Inventory verified for all selected credits and hashes')
        if web:
            paths = list(web.rglob('*.ogg'))
            # Inventory names are relative to web/, regardless of extraction folder.
            files = {('/' + p.relative_to(web).as_posix()).rsplit('/web/', 1)[-1].lstrip('/'): p
                     for p in paths}
            check(len(paths) == len(files) == len(rows) and set(files) == {r['filename'] for r in rows},
                  'Missing, extra or duplicate paths under the extracted web/ folders')
            for r in rows:
                verify_ogg(files[r['filename']], int(r['file_size']), r['sha256'], float(r['duration']))
            print('All Web paths, hashes, byte counts and durations match:', dict(Counter(r['web_archive'] for r in rows)))
    return library


def check_source(path, base, multiline, single):
    text = (ROOT / path).read_text(encoding='utf-8')
    if base:
        before = subprocess.check_output(['git', 'show', f'{base}:{path}'], cwd=ROOT, encoding='utf-8')
        for name in multiline:
            pattern = rf'^const {name}\s*=\s*\{{.*?^\}};'
            old = re.search(pattern, before, re.M | re.S)
            check(old and old[0] in text, f'{path}: changed {name}')
        # These declarations contain complete one-line source tables and save keys.
        pattern = rf'^[ \t]*const (?:{single})\s*=.*$'
        old = re.findall(pattern, before, re.M)
        check(old and old == re.findall(pattern, text, re.M), f'{path}: changed source table or key')
    prefix = '../' * path.count('/') + 'audio/'
    for name in ('library.js', 'recordings.js'):
        check(f'src="{prefix}{name}"' in text, f'{path}: check {name}')
    return text


def stories(library, base):
    teachers = table((ROOT / 'teachers/index.html').read_text(encoding='utf-8'), 'const books')
    preview = table((ROOT / 'quest-preview/index.html').read_text(encoding='utf-8'), 'const games')
    check(len(teachers) == len(preview) == 5 and {b['slug'] for b in teachers} == EXPECTED.keys(),
          'Teacher guide or quest selector coverage changed')
    used = set()
    totals = Counter()
    protected_by_game = {}
    for book in teachers:
        game = book['slug']
        text = check_source(game + '/index.html', base, ['GAME', 'HEROES', 'CLOUD', 'PERSPECTIVE_QUESTS'],
                            r'STORY|ENDINGS|HEAR|QUIET|KEY_\w+|discoveryKey|CLASS_SAVE_ON|PLACE|PROG|RUN_KEYS')
        story = table(text, 'const STORY')
        quests = table(text, 'const PERSPECTIVE_QUESTS')
        walks = table(text, 'const STORY_WALKS')
        stills = table(text, 'const stillviews')
        settings = {q['setting'] for q in [*quests.values(), *walks.values()]}
        check(not set(quests).intersection(walks) and set(walks) <= story.keys(), f'{game}: invalid walk placement')
        check(len(settings) == len(quests) + len(walks) == len(set(stills.values())) and set(stills) == settings
              and all(src.startswith('data:image/webp;base64,') for src in stills.values()),
              f'{game}: missing or duplicate 3D art')
        check(len(walks) + len(quests) == QUESTS_PER_GAME[game], f'{game}: unexpected quest total')
        for page, walk in walks.items():
            check(walk['from'] in quests and not (story[page].get('end') or story[page].get('death')),
                  f'{game}/{page}: invalid walk source or ending passage')
        for role in book['characters']:
            count = len(role['scenes']) + sum(int(q['from']) in role['scenes'] for q in walks.values())
            check(count == QUESTS_PER_CHARACTER,
                  f"{game}/{role['key']}: expected {QUESTS_PER_CHARACTER} quests, got {count}")
        check(all(len(q['walk']['stops'])==len(q['clues'])==3 for q in walks.values()), f'{game}: missing objects')
        tasks = table(text, 'const FIELD_TASKS')
        people = table(text, 'const WALK_PEOPLE')
        check(settings == tasks.keys() == people.keys(), f'{game}: check tasks and conversations')
        for setting, task in tasks.items():
            check(len(task['targets']) == 3 and len(task['pair']) == len(set(task['pair'])) == 2
                  and set(task['pair']) <= {0, 1, 2}, f'{game}/{setting}: invalid task targets')
            group = people[setting]
            check(group['main'] and group['side'], f'{game}/{setting}: missing speaker')
            for speaker in [*group['main'], group['side']]:
                turns = speaker['turns']
                check(all(len(turn) == 4 and all(line.strip() for line in turn) for turn in turns)
                      and len({turn[0] for turn in turns}) >= 2,
                      f'{game}/{setting}: missing conversation choices or replies')
        check('hp-adv' not in text and 'quest-preview/' not in text, f'{game}: standalone launcher')
        scenes = table(text, 'const SCENE_RECORDINGS')
        birds = table(text, 'const BIRD_RECORDINGS')
        empty = {k for k, v in story.items() if v.get('snd') == []}
        quiet = set(re.findall(r'\d+', next((s for s in text.splitlines() if s.startswith('const QUIET =')), '')))
        endings = {k for k, v in story.items() if v.get('end')}
        deaths = {k for k, v in story.items() if v.get('death')}
        protected = empty | quiet | endings | deaths
        check('window.soundCredits?.(SCENE_RECORDINGS, BIRD_RECORDINGS)' in text
              and 'window.createStoryAudio?.(SCENE_RECORDINGS, BIRD_RECORDINGS, quietPassage)' in text,
              f'{game}: check audio and credits connections')
        heroes = dict(re.findall(r"^  (\w+): \{ name: .*?start: '(\d+)'", text, re.M))
        check((len(story), len(endings), len(heroes), len(quests)) == EXPECTED[game], f'{game}: changed totals')
        check(set(heroes) == {c['key'] for c in book['characters']} and set(heroes.values()) <= story.keys(),
              f'{game}: check hero starts')
        check(all(c['scenes'] for c in book['characters']) and
              set(quests) == {str(s) for c in book['characters'] for s in c['scenes']} and
              any(b['quests'] == quests for b in preview), f'{game}: check teacher and preview quests')
        check(quests.keys() <= scenes.keys() <= story.keys(), f'{game}: missing quest or unknown scene')
        check({k for k in quests if scenes[k] == {}} == QUIET_QUESTS.get(game, set()),
              f'{game}: check silent ward scenes')
        protected_by_game[game] = protected | QUIET_QUESTS.get(game, set())
        for key, events in scenes.items():
            check(not events or key not in protected, f'{game}/{key}: cue on protected passage')
            allowed = {'entry'}
            if key in quests:
                allowed.add('step')
                allowed.update(f'clue{i}' for i in range(len(quests[key]['clues'])))
            check(events.keys() <= allowed, f'{game}/{key}: check event names')
            for clip in events.values():
                check(clip in library, f'{game}/{key}: missing {clip}')
                used.add(clip)
        for clip in birds.values():
            check(library[clip]['kind'] == 'call', f'{game}: check bird {clip}')
            used.add(clip)
        counts = Counter(passages=len(story), endings=len(endings), heroes=len(heroes),
                         walks=len(walks), quests=len(quests), quiet_quests=sum(not scenes[k] for k in quests),
                         empty=len(empty), quiet=len(quiet), protected_quiet=len(empty | quiet),
                         cued=sum(bool(events) for events in scenes.values()),
                         events=sum(map(len, scenes.values())), bird_links=len(birds))
        print(game, dict(counts))
        totals.update(counts)
    check((totals['empty'], totals['quiet'], totals['protected_quiet']) == (44, 43, 46),
          'Check quiet passage coverage')
    print('All games', dict(totals))
    return used, protected_by_game


def adventures(library, base, protected_by_game):
    js = (ROOT / 'audio/adventures.js').read_text(encoding='utf-8')
    entries = js.split('const entries = ', 1)[1].split(';', 1)[0]
    # Quote the short unquoted scene keys before reading the plain JS object.
    routes = ast.literal_eval(re.sub(r'\b(\w+):', r"'\1':", entries))
    expected = {p.parent.relative_to(ROOT).as_posix() for g in EXPECTED
                for p in (ROOT / g).glob('*adventure/index.html')}
    check(len(routes) == 19 and set(routes) == expected, 'Check adventure coverage')
    for route, entries in routes.items():
        text = check_source(route + '/index.html', base, [],
                            r'ORIG|SK|QUIZ|DOCS|GAME|GLOSS|GLALL|ANIM|HERO|STORYGAMES|NEXTNODE|KEY_\w+')
        check(f"adventureAudio?.('{route}')" in text and 'src="../../audio/adventures.js"' in text
              and '../../audio/credits.html' in text, f'{route}: check player and credits')
        original = table(text, 'const ORIG')
        for key, clip in entries.items():
            if key.startswith('p'):
                record = original[key[1:]]
                check(key[1:] not in protected_by_game[route.split('/')[0]]
                      and not record.get('end') and not record.get('death') and record.get('snd') != [],
                      f'{route}/{key}: protected scene')
            else:
                check(f"scene('{key}'," in text, f'{route}/{key}: unknown scene')
            check(clip in library, f'{route}: missing {clip}')
    print('Standalone routes:', len(routes), 'scene entries:', sum(map(len, routes.values())))
    return set(re.findall(r"'([-a-z0-9]+-\d+)'", js))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--base', nargs='?', const='main', help='Check source tables against main or this local revision')
    parser.add_argument('--inventory', type=Path)
    parser.add_argument('--web', type=Path)
    args = parser.parse_args()
    if args.web and not args.inventory:
        parser.error('--web needs --inventory')
    if args.base:
        args.base = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options', args.base + '^{commit}'],
                                            cwd=ROOT, encoding='utf-8').strip()
    library = assets(args.inventory, args.web.resolve() if args.web else None)
    used, protected = stories(library, args.base)
    used.update(adventures(library, args.base, protected))
    check(used == library.keys(), f'Unused or unknown recordings: {used ^ library.keys()}')
    if args.base:
        print('Source tables and save keys unchanged from', args.base)


if __name__ == '__main__':
    main()
