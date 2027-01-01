"""Open every packed Kirsty picture through the adventure's own reader.

Run python3 review-tests/kirsty_pictures.py from the site root.
Use --previous with the adventure HTML before packing (e.g. #426 for
the AVIF change) to check the original URLs and the rest of the game.
"""
import argparse
from base64 import b64decode
from pathlib import Path
import re
import shutil

from playwright.sync_api import sync_playwright


PACKED = re.compile(rb"pictureURL\(([0-9]+),'([^']+)'(,'avif')?\)")
READER = re.compile(rb"^// Selected WebPs .*?^function pictureURL\(size,text(?:,type='webp')?\)\{.*?^}\n", re.M | re.S)
VERSION = re.compile(rb"^const VERSION='[^']+', VERSION_LABEL='[^']+';\n", re.M)
AVIF = rb"(?:'data:image/avif;base64,[^']+'|pictureURL\([0-9]+,'[^']+','avif'\))"


def avif_urls(page, source, section, prefix=b''):
    """Get the complete spare URLs before installing a delayed or failed image test."""
    expressions = re.findall(prefix + b'(' + AVIF + b')', section)
    if any(expr.startswith(b'pictureURL(') for expr in expressions):
        reader, = READER.findall(source)
        body = reader.decode()
    else:
        body = ''
    urls = page.evaluate('()=>{\n' + body + 'return [' + b','.join(expressions).decode() + ']}')
    assert all(url.startswith('data:image/avif;base64,') for url in urls)
    return urls


def check(page, source, previous):
    reader, = READER.findall(source)
    page.add_script_tag(content=reader.decode())
    assert page.evaluate("typeof Uint8Array.prototype.toBase64==='function'"), 'Use a current Chromium'
    matches = list(PACKED.finditer(source))
    assert matches and len(matches) == source.count(b"pictureURL(") - 1
    old = previous.read_bytes() if previous else b''
    # #426 already has packed WebPs. Require those calls to match byte for byte.
    old_reader = READER.findall(old)
    assert len(old_reader) <= 1
    expanded, cursor, total = [], 0, 0
    counts = {'webp': 0, 'avif': 0}
    for m in matches:
        size, text = int(m[1]), m[2]
        kind = 'avif' if m[3] else 'webp'
        counts[kind] += 1
        assert len(text) == 2*((size*8+12)//13)
        assert re.fullmatch(rb"[!-~]+", text) and not re.search(rb"[<'\\]", text)
        url = page.evaluate("""async args=>{
            const native=pictureURL(...args);
            const d=Object.getOwnPropertyDescriptor(Uint8Array.prototype,'toBase64');
            try {
                delete Uint8Array.prototype.toBase64;
                if (native!==pictureURL(...args)) throw Error('Older browser URL mismatch');
            } finally {
                Object.defineProperty(Uint8Array.prototype,'toBase64',d);
            }
            const image=new Image();
            image.src=native;
            await image.decode();
            if(!image.naturalWidth || !image.naturalHeight) throw Error('Image did not open');
            return native;
        }""", [size, text.decode()] + ([kind] if m[3] else [])).encode()
        prefix = f'data:image/{kind};base64,'.encode()
        assert url.startswith(prefix)
        data = b64decode(url[len(prefix):], validate=True)
        assert len(data) == size
        if kind == 'avif':
            assert data[4:12] == b'ftypavif'
        else:
            assert data[:4] == b'RIFF' and data[8:12] == b'WEBP'
            assert int.from_bytes(data[4:8], 'little') + 8 == size
        total += size
        original = m[0] if old_reader and kind == 'webp' else b"'" + url + b"'"
        expanded.extend([source[cursor:m.start()], original])
        cursor = m.end()
    expanded.append(source[cursor:])
    print(counts, 'opened,', total, 'bytes. Both reader paths agree.')
    if previous:
        unpacked = b''.join(expanded).replace(reader, old_reader[0] if old_reader else b'', 1)
        assert len(VERSION.findall(old)) == len(VERSION.findall(unpacked)) == 1
        assert VERSION.sub(b'', unpacked) == VERSION.sub(b'', old)
        print('Every original URL and the rest of the game match.', len(old)-len(source), 'bytes saved.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page', type=Path, default=Path('milling-table/kirsty-adventure/index.html'))
    parser.add_argument('--previous', type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        check(browser.new_page(offline=True), args.page.read_bytes(), args.previous)
        browser.close()
