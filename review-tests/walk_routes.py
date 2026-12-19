"""Read every story as data. Report distinct quest offers on paths to endings.

Run python3 -B review-tests/walk_routes.py [--json]
Use --json for complete examples and the shortest route to each quest.
The first search starts empty and takes standard buttons, automatic items
and any door unlocked solely by a passage already read in this run.
A second, deliberately generous search allows every hidden
door and every possible item rescue, so it can bound the effect of unlocks.
Neither search counts replay, Undo, or side visits as new quest opportunities.
"""
from argparse import ArgumentParser
from collections import deque
import json
from pathlib import Path
import re


# Keep the release target independent of the game data under test.
QUESTS_PER_CHARACTER = 11
QUESTS_PER_GAME = {
    'words-we-carry': 5 * QUESTS_PER_CHARACTER,
    'day-the-soldiers-came': 4 * QUESTS_PER_CHARACTER,
    'milling-table': 3 * QUESTS_PER_CHARACTER,
    'what-the-box-remembers': 3 * QUESTS_PER_CHARACTER,
    'world-war-one': 4 * QUESTS_PER_CHARACTER,
}
TOTAL_QUESTS = sum(QUESTS_PER_GAME.values())

# These story paths split before rejoining. All offers must still appear on
# complete routes, even when one playthrough cannot include every branch.
BRANCH_GAPS = {
    ('day-the-soldiers-came', 'anne'): 1,
    ('day-the-soldiers-came', 'qalipu'): 1,
    ('day-the-soldiers-came', 'emile'): 1,
    ('milling-table', 'mary'): 2,
}


def table(text, name):
    match = re.search(r'^const ' + name + r'\s*=\s*', text, re.M)
    return json.JSONDecoder().raw_decode(text, match.end())[0]


def search(story, start, offers, automatic, saves, doors, generous):
    queue = deque([(start, frozenset(), frozenset(), [start])])
    seen = set()
    first = {}
    endings = {}
    while queue:
        page, found, pack, path = queue.popleft()
        if page in offers:
            found = found | {page}
            first.setdefault(page, path)
        if page in automatic:
            pack = pack | {automatic[page]}
        seen_for_doors = frozenset(i for _, need in doors.values() for i in need if i in path)
        state = page, found, pack, seen_for_doors
        if state in seen:
            continue
        seen.add(state)
        row = story[page]
        if row.get('end'):
            endings.setdefault(found, path)
            continue
        targets = [str(target) for label, target in row.get('c', [])]
        if row.get('next'):
            targets.append(str(row['next']))
        if page in doors and row.get('c'):
            target, need = doors[page]
            if generous or seen_for_doors.intersection(need):
                targets.append(target)
        for target in targets:
            for item, rescue in saves.get(target, ()):
                if generous or item in pack:
                    queue.append((rescue, found, pack - {item}, path + [rescue]))
                    if not generous:
                        break
            else:
                queue.append((target, found, pack, path + [target]))
    assert endings, start
    counts = sorted({len(k) for k in endings})
    return dict(minimum=counts[0], maximum=counts[-1], counts=counts,
                routes=first, endings=[dict(quests=[i for i in path if i in found], path=path)
                                       for found, path in endings.items()])


def review(root):
    records = []
    books = table((root / 'teachers/index.html').read_text(), 'books')
    assert {b['slug'] for b in books} == QUESTS_PER_GAME.keys()
    for book in books:
        slug = book['slug']
        text = (root / slug / 'index.html').read_text()
        story = table(text, 'STORY')
        walks = table(text, 'STORY_WALKS')
        quests = table(text, 'PERSPECTIVE_QUESTS')
        starts = dict(re.findall(r"^  (\w+): \{ name: .*?start: '(\d+)'", text, re.M))
        auto = re.search(r'^  auto: \{(.*?)\}', text, re.M)[1]
        automatic = dict(re.findall(r"(\d+): '(\w+)'", auto))
        block = re.search(r'^  saves: (.*?)^  secrets:', text, re.M | re.S)[1]
        saves = {page: re.findall(r"\['(\w+)', (\d+)\]", values)
                 for page, values in re.findall(r'(\d+): (\[\[.*?\]\])', block)}
        if 'if (saves && STORY[id].death)' in text:
            saves = {k: v for k, v in saves.items() if story[k].get('death')}
        block = re.search(r'^const DOORS = (.*?)^\};', text, re.M | re.S)[1]
        doors = {}
        for i, to, condition in re.findall(r'(\d+): \{ to: (\d+), .*?need: \(\) => (.*?), lock:', block):
            test = re.fullmatch(r'seenAny\(([\d, ]+)\)', condition)
            doors[i] = (to, re.findall(r'\d+', test[1]) if test else [])
        assert len(doors) == block.count(' to: ')
        offers = set(walks) | set(quests)
        assert len(offers) == QUESTS_PER_GAME[slug], (slug, len(offers))
        for role in book['characters']:
            key = role['key']
            expected = set(map(str, role['scenes']))
            expected |= {i for i, w in walks.items() if w['from'] in expected}
            args = story, starts[key], offers, automatic, saves, doors
            ordinary = search(*args, False)
            upper = search(*args, True)
            assert set(ordinary['routes']) == expected == set(upper['routes']), (slug, key, expected, ordinary['routes'].keys())
            assert len(expected) == QUESTS_PER_CHARACTER, (slug, key, expected)
            complete = set().union(*(set(t['quests']) for t in ordinary['endings']))
            assert complete == expected, (slug, key, expected - complete)
            maximum = QUESTS_PER_CHARACTER - BRANCH_GAPS.get((slug, key), 0)
            assert ordinary['maximum'] == maximum, (slug, key, ordinary['maximum'], maximum)
            # Sam can leave early through the vocabulary door at 9 after learning welalin.
            minimum = 1 if (slug, key) == ('what-the-box-remembers', 'sam') else ordinary['minimum']
            bounds = (upper['minimum'], upper['maximum'])
            assert bounds == (minimum, maximum), (slug, key, bounds)
            records.append(dict(game=slug, character=key, start=starts[key],
                                expanded_bounds=[upper['minimum'], upper['maximum']], **ordinary))
    assert len(records) == 19
    return records


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    rows = review(args.root)
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        print('Game | character | reachable quest IDs | fresh run min–max | bounds allowing every door and rescue')
        for row in rows:
            low, high = row['expanded_bounds']
            print(row['game'], row['character'], ', '.join(row['routes']),
                  f"{row['minimum']}–{row['maximum']}", f'{low}–{high}', sep=' | ')
        print(f"{sum(len(row['routes']) for row in rows)} quests reachable on complete routes for {len(rows)} roles")
