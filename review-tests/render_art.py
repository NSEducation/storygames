"""Rebuild the illustrated quest views from their original WebGL scenes.
Refresh the game stills, full gallery pictures and quest-preview thumbnails
together. Run with Python Playwright and Chromium. All rendering is offline.
"""
import ast
import base64
import json
import argparse
import os
from pathlib import Path
import re
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = ROOT / 'quest-preview/index.html'
RENDER = """async q => {
    // Reuse a context so the browser can retain the compiled shaders.
    // Downsample the detailed scenery to 640 by 360 in a single step.
    const scene = window.plateCanvas ||= document.createElement('canvas');
    scene.getContext('webgl',{alpha:false,antialias:false,powerPreference:'low-power'});
    Object.defineProperty(scene,'clientWidth',{configurable:true,value:534});
    scene.width = 640;
    scene.height = 360;
    const world = pqWorld(scene, q.setting, q.profile);
    if (!world) throw new Error('WebGL is required to render the plates');
    const copy = document.createElement('canvas');
    const context = copy.getContext('2d');
    // On object walks start on the opposite side from the nearest speaker,
    // using the same position and camera as the walkthrough.
    const player=q.objectWalk ? {
        x:q.setting==='pubnicoYard'?29:WALK_PEOPLE[q.setting].main[0].at[0]<0?56:-56, z:110, yaw:.26,
        phase:0, moving:false, follow:false, orbit:0, pins:false,
        objects:[], projected:[], inspect:null, ambient:null
    } : null;
    function capture(portrait) {
        copy.width = portrait ? 144 : 640;
        copy.height = portrait ? 144 : 360;
        const width = portrait ? scene.height : scene.width;
        context.imageSmoothingQuality = 'high';
        context.drawImage(scene, (scene.width-width)/2, 0, width, scene.height, 0, 0, copy.width, copy.height);
        if (!context.getImageData(0,0,copy.width,copy.height).data.some((v,i)=>i%4!==3 && v>60))
            throw new Error('Blank rendering: '+q.setting);
        const gl = scene.getContext('webgl');
        if (gl.isContextLost() || gl.getError() !== gl.NO_ERROR)
            throw new Error('WebGL error in '+q.setting);
        return copy.toDataURL('image/webp', portrait ? .92 : .87);
    }
    try {
        await world.ready;
        world.paint(0,0,player);
        const view=capture(false);
        if(player)return [view,null,null];
        world.paint(1,0);
        return [view,capture(true),capture(false)];
    } finally {
        world.dispose();
    }
}"""


def replace_table(source, prefix, data):
    start = source.index(prefix) + len(prefix)
    _, size = json.JSONDecoder().raw_decode(source[start:])
    # Preserve the line breaks and order of the existing in-page image tables.
    def update(match):
        return match[1] + json.dumps(data[match[2]])
    rewritten, count = re.subn(r'("([^"]+)":\s*)"data:image/webp;base64,[^"]+"',
                               update, source[start:start+size])
    assert count == len(data) and json.loads(rewritten) == data
    return source[:start] + rewritten + source[start+size:]


def pubnico_plates(page, html):
    """Use the actual interview art for the thumbnail and the review gallery."""
    start = html.index('function pubnicoPictures(')
    page.add_script_tag(content=html[start:html.index('function perspectiveQuest(', start)])
    return page.evaluate("""async () => {
        const scene = document.createElement('canvas');
        scene.width = 1672;
        scene.height = 941;
        await pubnicoPictures()(scene, 'emile');
        if (!scene.dataset.shown) throw Error('Missing interview artwork');
        const small = document.createElement('canvas');
        const ctx = small.getContext('2d');
        function copy(badge) {
            small.width = badge ? 144 : 640;
            small.height = badge ? 144 : 360;
            ctx.imageSmoothingQuality = 'high';
            ctx.drawImage(scene, badge ? 628 : 0, 0, badge ? scene.height : scene.width,
                          scene.height, 0, 0, small.width, small.height);
            return small.toDataURL('image/webp', .92);
        }
        return [copy(true), copy(false)];
    }""")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--walks-only', action='store_true')
    parser.add_argument('--game', action='append')
    args = parser.parse_args()
    source = PREVIEW.read_text(encoding='utf-8')
    books, _ = json.JSONDecoder().raw_decode(source.split('const games=')[1])
    folders = ast.literal_eval(re.search('const folders=(.*?);', source)[1])
    assert len(books) == len(folders)
    portraits, views, updates, plates = {}, {}, {}, {}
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
            if 'function pubnicoImages(' in html:
                page.add_script_tag(content=html[html.index('function pubnicoImages('):html.index('function pubnico(')])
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
                if key == 'fishing' and 'function pubnicoPictures(' in html:
                    # The first-person cover is captured by pubnico.py.
                    views[key] = previous[key]
                    portraits[key], plates['talk-'+key] = pubnico_plates(page, html)
                else:
                    views[key], portraits[key], plates['talk-'+key] = page.evaluate(RENDER, quest)
                plates[key] = views[key]
                local[key] = views[key]
                print(name, key, len(views[key]))
            for walk in walks.values():
                key = walk['setting']
                role = table[walk['from']]
                profile = {**role['profile'], 'likeness': role['setting'], **walk.get('profile', {})}
                local[key], _, _ = page.evaluate(RENDER, dict(setting=key, profile=profile, objectWalk=True))
                plates[key] = local[key]
                print(name, key, len(local[key]))
            updates[path] = replace_table(html, 'const stillviews=', local)
        browser.close()
    if not args.walks_only:
        for prefix, table in [('const portraits=', portraits), (',stillviews=', views)]:
            previous, _ = json.JSONDecoder().raw_decode(source.split(prefix)[1])
            source = replace_table(source, prefix, {**previous, **table})
        updates[PREVIEW] = source
    for key, image in plates.items():
        (ROOT / 'docs' / 'plates' / (key+'.webp')).write_bytes(base64.b64decode(image.split(',', 1)[1]))
    for path, html in updates.items():
        path.write_text(html, encoding='utf-8')


if __name__ == '__main__':
    main()
