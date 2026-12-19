"""Rebuild the illustrated quest views from their original WebGL scenes.
Run with Python Playwright and Chromium. Nothing leaves the browser.
"""
import ast
import json
import argparse
import os
from pathlib import Path
import re
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = ROOT / 'quest-preview/index.html'
RENDER = """q => {
    const scene = document.createElement('canvas');
    scene.width = 640;
    scene.height = 360;
    const world = pqWorld(scene, q.setting, q.profile);
    if (!world) throw new Error('WebGL is required to render the plates');
    const copy = document.createElement('canvas');
    const context = copy.getContext('2d');
    function capture(portrait) {
        world.paint(portrait ? 1 : 0);
        copy.width = portrait ? 144 : 640;
        copy.height = portrait ? 144 : 360;
        const width = portrait ? scene.height : scene.width;
        context.imageSmoothingQuality = 'high';
        context.drawImage(scene, (scene.width-width)/2, 0, width, scene.height, 0, 0, copy.width, copy.height);
        if (!context.getImageData(0,0,copy.width,copy.height).data.some((v,i)=>i%4!==3 && v>60))
            throw new Error('Blank rendering: '+q.setting);
        return copy.toDataURL('image/webp', portrait ? .90 : .84);
    }
    try {
        return [capture(false), capture(true)];
    } finally {
        world.dispose();
        scene.getContext('webgl').getExtension('WEBGL_lose_context')?.loseContext();
    }
}"""


def replace_table(source, prefix, data):
    start = source.index(prefix) + len(prefix)
    _, size = json.JSONDecoder().raw_decode(source[start:])
    return source[:start] + json.dumps(data, separators=(',', ':')) + source[start+size:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--walks-only', action='store_true')
    parser.add_argument('--game', action='append')
    args = parser.parse_args()
    source = PREVIEW.read_text(encoding='utf-8')
    books, _ = json.JSONDecoder().raw_decode(source.split('const games=')[1])
    folders = ast.literal_eval(re.search('const folders=(.*?);', source)[1])
    assert len(books) == len(folders)
    portraits, views, updates = {}, {}, {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get('CHROME_PATH') or shutil.which('chromium'),
            args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        page = browser.new_page(reduced_motion='reduce')
        page.route('https://**/*', lambda route: route.abort())
        for name, book in zip(folders, books):
            if args.game and name not in args.game:
                continue
            path = ROOT / name / 'index.html'
            html = path.read_text(encoding='utf-8')
            table, _ = json.JSONDecoder().raw_decode(html.split('const PERSPECTIVE_QUESTS = ')[1])
            assert table == book['quests'], name
            # Supply each game's own scene data without starting navigation or sound.
            data = {}
            for key in ('WALK_LANDSCAPES', 'FIELD_TASKS', 'WALK_PEOPLE'):
                data[key], _ = json.JSONDecoder().raw_decode(html.split('const ' + key + ' = ')[1])
            page.evaluate('data => {Object.assign(window, data)}', data)
            start = html.index('function pqWorld(')
            end = html.index('\n}', html.index('}catch(e){dispose();throw e;}', start))+2
            page.add_script_tag(content=html[start:end])
            walks, _ = json.JSONDecoder().raw_decode(html.split('const STORY_WALKS = ')[1])
            previous, _ = json.JSONDecoder().raw_decode(html.split('const stillviews=')[1])
            local = {}
            for quest in table.values():
                key = quest['setting']
                if args.walks_only:
                    local[key] = previous[key]
                    continue
                assert key not in views
                views[key], portraits[key] = page.evaluate(RENDER, quest)
                local[key] = views[key]
                print(name, key, len(views[key]))
            for walk in walks.values():
                key = walk['setting']
                role = table[walk['from']]
                profile = {**role['profile'], 'likeness': role['setting'], **walk.get('profile', {})}
                local[key], _ = page.evaluate(RENDER, dict(setting=key,profile=profile))
                print(name, key, len(local[key]))
            updates[path] = replace_table(html, 'const stillviews=', local)
        browser.close()
    if not args.walks_only:
        for prefix, table in [('const portraits=', portraits), (',stillviews=', views)]:
            previous, _ = json.JSONDecoder().raw_decode(source.split(prefix)[1])
            source = replace_table(source, prefix, {**previous, **table})
        updates[PREVIEW] = source
    for path, html in updates.items():
        path.write_text(html, encoding='utf-8')


if __name__ == '__main__':
    main()
