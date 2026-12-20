"""Review targets for the in-story 3D quests, their separate preview and Lantern Reach.

The in-story game accepts links to characters, not arbitrary passage IDs.
The second component of each key is the story passage for use with walk_routes.py.
A conversation turn is one question and its visible answer. Its follow-up and
reply have a second row. These are display states, not unique illustrations.
Graphics settings are tested once per quest, without multiplying all its rows.
"""
import ast
import json
from pathlib import Path
import re
from textwrap import shorten


def table(text, name):
    marker = re.search(r'^const ' + name + r'\s*=\s*', text, re.M)
    if not marker:
        raise ValueError(f'Missing {name}')
    return json.JSONDecoder().raw_decode(text, marker.end())[0]


def site_data(text, preview=False):
    # nearbyPlace uses JS literals with unquoted keys. Read only the setting,
    # destination and sight labels. Wildlife combines defaults and local overrides.
    nearby = text.split('function nearbyPlace(', 1)[1]
    places = nearby.split('const places={', 1)[1].split('};', 1)[0]
    kinds = nearby.split('const kinds={', 1)[1].split('};', 1)[0]
    defaults = text.split('const visitor=!side&&', 1)[1].split('}[scene]', 1)[0]
    data = {name: table(text, name) for name in ('WALK_PEOPLE', 'FIELD_TASKS')}
    for name in ('WALK_LANDSCAPES', 'WALK_MEMORIES'):
        data[name] = {} if preview else table(text, name)
    data['places'] = dict(re.findall(r"""(\w+)\s*:\s*\[\s*["'](\w+)""", places))
    data['kinds'] = {k: ast.literal_eval(v) for k, v in
                     re.findall(r'(\w+)\s*:\s*(\[[^\]]+\])', kinds)}
    data['visitors'] = dict(re.findall(r"""(\w+)\s*:\s*\[\s*["'](\w+)""", defaults))
    if 'function classicToolbar()' in text:
        cat = text.split('const cat={', 1)[1].split('};', 1)[0]
        data['cat_turns'] = ast.literal_eval(cat.split('turns:', 1)[1].strip())
    data['shots'] = {}
    if 'function pubnicoPictures(' in text:
        shots = text.split('function pubnicoPictures(', 1)[1].split('const shots={', 1)[1].split('};', 1)[0]
        data['shots'] = {k: ast.literal_eval(v) for k, v in
                         re.findall(r'(\w+)\s*:\s*(\[[^\]]+\])', shots)}
    return data


def quest(slug, hero, page, q, data, preview=False):
    prefix = 'preview' if preview else 'quest'
    base = 'quest-preview/' if preview else slug + '/'
    anchor = f'#{slug}/{page}' if preview else f'#character={hero}'
    scene = q['setting']
    region = data['WALK_LANDSCAPES'].get(scene, {})
    task, people = data['FIELD_TASKS'][scene], data['WALK_PEOPLE'][scene]

    def row(area, key, label, quality=''):
        url = base + ('?graphics=' + quality if quality else '') + anchor
        if scene == 'pubnicoYard' and key.startswith('watch/'):
            url = base + '?graphics=high&view=' + key.split('/')[1] + '#quest=' + page
        if preview and scene == 'fishing':
            if key == 'self':
                url = base + '?graphics=high&view=emile' + anchor
            elif key.startswith('watch/'):
                url = base + '?graphics=high&view=' + key.split('/')[1] + anchor
            elif key.startswith('measure/'):
                url = base + '?graphics=high&view=gauge' + anchor
            elif key.startswith(('side', 'picture/fisher', 'picture/speaking')):
                url = base + '?graphics=high&view=shed' + anchor
            elif key.startswith(('interview', 'picture/')):
                url = base + '?graphics=high&view=talk' + anchor
        if scene == 'pubnicoYard' and key.startswith('cat/'):
            url = base + '?graphics=high&view=yard#quest=' + page
        if key.endswith('/turn') and (scene == 'pubnicoYard' or preview and scene == 'fishing'):
            room, _, item, _ = key.split('/')
            views = ('stove', 'table') if scene == 'pubnicoYard' and room == 'side' else ('shed-net', 'rope')
            url = base + '?graphics=high&view=' + views[int(item)-1] + (anchor if preview else '#quest=' + page)
        return (slug, hero, prefix + '-' + area, f'{prefix}/{page}/{key}',
                shorten(label, width=100, placeholder='…'), url)

    def dialogue(key, person, turns):
        for i, (ask, answer, follow, reply) in enumerate(turns, 1):
            if not all((ask, answer, follow, reply)):
                raise ValueError(f'Incomplete conversation {slug}/{page}/{key}/{i}')
            yield row('reply', f'{key}/reply/{i}', f'{person} · {ask}')
            yield row('followup', f'{key}/followup/{i}', f'{person} · {follow}')

    if preview:
        yield row('thumbnail', 'thumbnail', q['interview']['speaker'])
    else:
        yield row('still', 'invitation', q['title'])
        yield slug, hero, 'gallery-scene', 'gallery/' + page + '/still', q['title'], f'docs/plates/{scene}.webp'
        if 'interview' in q:
            yield (slug, hero, 'gallery-interview', 'gallery/' + page + '/interview',
                   q['interview']['speaker'], f'docs/plates/talk-{scene}.webp')
    yield row('scene', 'scene', scene + ' · ' + q['location'])
    for mode, name in [('high', 'High'), ('school', 'School Chromebook')]:
        yield row('graphics', mode, scene + ' · ' + name, mode)
    yield row('text', 'text', 'Text view and graphics fallback · ' + q['title'])
    yield row('walk', 'walk', 'Walk freely · ' + q['location'])
    yield row('camera', 'camera', 'Follow and look around · ' + scene)
    if hero == 'emile' and slug == 'day-the-soldiers-came':
        yield row('player', 'self', 'See Émile · ' + scene)
    if scene in ('pubnicoYard', 'fishingWalk704'):
        action = 'Bolt' if scene == 'fishingWalk704' and not preview else 'Hand'
        yield row('controls', 'controls', f'Walk, Look, {action} and Talk · ' + task['goal'])
    else:
        yield row('book', 'book', 'Field book · ' + task['goal'])
    yield row('hint', 'hint', 'Hint · ' + task['goal'])
    if len(q['clues']) != len(task['targets']):
        raise ValueError(f'Clue count mismatch {slug}/{page}')
    for i, ((clue, _), target) in enumerate(zip(q['clues'], task['targets']), 1):
        yield row('clue', f'clue/{i}', clue)
        yield row('target', f'target/{i}', target['verb'] + ' · ' + target['name'])
        yield row('action', f'action/{i}', target['action'])
    yield row('item', 'item', task['tool'] + ' · ' + task['use'])
    yield row('finish', 'finish', task['finish'])
    animal = region['visitor'][0] if region.get('visitor') else data['visitors'].get(scene)
    if animal:
        yield row('wildlife', 'wildlife', scene + ' · ' + animal)
    if scene == 'pubnicoYard':
        yield row('closeup', 'cat/look', 'Wharf cat · Look')
        yield row('closeup', 'cat/pet', 'Wharf cat · Hand')
        yield from dialogue('cat', 'Wharf cat', data['cat_turns'])

    for area, kind in [('side', data['places'][scene]), ('extra', region.get('extra'))]:
        if not kind:
            continue
        name, *sights = data['kinds'][kind]
        yield row('room', area, scene + ' · ' + name)
        for i, label in enumerate(sights, 1):
            yield row('sight', f'{area}/sight/{i}', name + ' · ' + label)
            if scene in ('pubnicoYard', 'fishingWalk704', 'fishing'):
                yield row('closeup', f'{area}/sight/{i}/turn', name + ' · Turn around the ' + label.lower())

    # Only the primary side room has a speaker. Extra rooms contain sights.
    for place, locals_ in [('main', people['main']), ('side', [people['side']])]:
        for i, person in enumerate(locals_, 1):
            key = f'{place}/person/{i}'
            name = person['name']
            yield row('person', key, place + ' · ' + name)
            yield from dialogue(key, name, person['turns'])

    if 'bench' in people:
        person = people['bench']
        yield row('person', 'bench', 'Crowded bench · ' + person['name'])
        yield from dialogue('bench', person['name'], person['turns'])

    for memory in data['WALK_MEMORIES'].get(page, []):
        key = f"memory/{memory['start']}/{memory['to']}"
        yield row('memory', key, memory['title'] + ' · ' + memory['object'])
        yield from dialogue(key, people['main'][0]['name'], [memory['turn']])

    if 'interview' in q:
        speaker = q['interview']['speaker']
        yield row('interview', 'interview', 'Talk with ' + speaker)
        yield from dialogue('interview', speaker, q['interview']['turns'])
        for i, (voice, _) in enumerate(q['voices'], 1):
            yield row('voice', f'voice/{i}', voice)
        for i, (idea, _) in enumerate(q['options'], 1):
            yield row('choice', f'choice/{i}', idea)
        yield row('reflection', 'reflection', q['reflect'])

    if scene == 'pubnicoYard':
        for view, label in [('shore', 'By the water'), ('face', 'See Mémère'),
                            ('hands', 'Watch her hands'), ('net', 'Fishing net'),
                            ('shoes', 'Snowshoes'), ('hands/pull', 'Pull the twine'),
                            ('net/trace', 'Trace the strand')]:
            yield row('closeup', 'watch/' + view, label)
    if scene == 'fishing':
        for role, name, tool in [('papa', 'Papa', 'carved gauge'), ('fisher', 'The fisher', 'coiled line')]:
            yield row('closeup', 'watch/' + role, name + ' · face and camera turns')
            yield row('closeup', 'watch/' + role + '/gear', name + ' · ' + tool)
            yield row("closeup", "watch/" + role + "/lift", name + " · lift and lower the " + tool)
        for key, label in [('stick', 'Line up the stick'), ('compare', 'Check the shell'),
                           ('release', 'Return the lobster to the harbour')]:
            yield row('activity', 'measure/' + key, label)
        for key, label in [('bow', 'Bow and horizon'), ('look', 'Pan across the harbour'),
                           ('row', 'Row closer along the shore'), ('trap', 'Raise and lower the trap'),
                           ('catch', 'Inspect the lobster'), ('store', 'Look ashore at the poster'),
                           ('return', 'Walk and talk with collected evidence')]:
            yield row('dory', 'dory/' + key, label)
        for key, (_, _, _, w, h) in data['shots'].items():
            yield row('illustration', 'picture/' + key, f'West Pubnico · {key} · {w} × {h}')


def lantern(root):
    path = root / 'lantern-reach'
    text = (path / 'index.html').read_text(encoding='utf-8')
    for key, label in [('opening', 'Sunset and schooner'), ('row', 'Oars and wake'),
                       ('helm', 'Manual steering and compass'), ('follow', 'Track the schooner'),
                       ('external', 'External camera'), ('ship', 'Spyglass · schooner'),
                       ('light', 'Spyglass · lighthouse'), ('gulls', 'Gulls in flight'),
                       ('shore', 'Shallow water warning'), ('approach', 'Approach the schooner'),
                       ('signal', 'Raise the lantern'), ('reply', 'Two lights in reply'),
                       ('menu', 'Menu and controls'), ('failure', 'Graphics fallback'),
                       ('movie', 'Recorded crossing')]:
        url = 'lantern-reach/' + ('crossing.mp4' if key == 'movie' else '')
        yield 'lantern-reach', 'dory', 'lantern-scene', 'lantern/' + key, label, url
    choices = text.split('<select id="quality"', 1)[1].split('</select>', 1)[0]
    for key, label in re.findall(r'<option value="(\w+)">([^<]+)</option>', choices):
        url = 'lantern-reach/' + ('?graphics=school' if key == 'school' else '')
        yield 'lantern-reach', 'dory', 'lantern-graphics', 'lantern/graphics/' + key, label, url


def items(root: Path):
    books = table((root / 'teachers/index.html').read_text(encoding='utf-8'), 'books')
    owners = {}
    for book in books:
        slug = book['slug']
        text = (root / slug / 'index.html').read_text(encoding='utf-8')
        data = site_data(text)
        owners[slug] = {str(page): role['key'] for role in book['characters']
                        for page in role['scenes']}
        for page, q in table(text, 'PERSPECTIVE_QUESTS').items():
            yield from quest(slug, owners[slug][page], page, q, data)
        for page, q in table(text, 'STORY_WALKS').items():
            yield from quest(slug, owners[slug][q['from']], page, q, data)
    text = (root / 'quest-preview/index.html').read_text(encoding='utf-8')
    data = site_data(text, preview=True)
    folders = ast.literal_eval(text.split('const folders=', 1)[1].split(';', 1)[0])
    for slug, game in zip(folders, table(text, 'games'), strict=True):
        for page, q in game['quests'].items():
            yield from quest(slug, owners[slug][page], page, q, data, preview=True)
    yield from lantern(root)
