"""Open every packed Kirsty picture through the adventure's own reader.

Run python3 review-tests/kirsty_pictures.py from the site root.

Use --previous with the older, unpacked adventure HTML to check original bytes
and everything outside the reader, picture storage and version line.
"""
import argparse
from base64 import b64decode
from pathlib import Path
import re
import shutil

from playwright.sync_api import sync_playwright


PACKED = re.compile(rb"pictureURL\(([0-9]+),'([^']+)'\)")
READER = re.compile(rb"^// Selected WebPs use .*?^function pictureURL\(size,text\)\{.*?^}\n", re.M | re.S)
VERSION = re.compile(rb"^const VERSION='[^']+', VERSION_LABEL='[^']+';\n", re.M)
PREFIX = b'data:image/webp;base64,'


def check(page, source, previous):
    reader, = READER.findall(source)
    page.add_script_tag(content=reader.decode())
    assert page.evaluate("typeof Uint8Array.prototype.toBase64==='function'"), 'Use a current Chromium'
    matches = list(PACKED.finditer(source))
    assert matches and len(matches) == source.count(b"pictureURL(") - 1
    expanded, cursor, total = [], 0, 0
    for m in matches:
        size, text = int(m[1]), m[2]
        assert len(text) == 2*((size*8+12)//13)
        assert re.fullmatch(rb"[!-~]+", text) and not re.search(rb"[<'\\]", text)
        url = page.evaluate("""async ([size,text])=>{
            const native=pictureURL(size,text);
            const d=Object.getOwnPropertyDescriptor(Uint8Array.prototype,'toBase64');
            try {
                delete Uint8Array.prototype.toBase64;
                if (native!==pictureURL(size,text)) throw Error('Older browser URL mismatch');
            } finally {
                Object.defineProperty(Uint8Array.prototype,'toBase64',d);
            }
            const image=new Image();
            image.src=native;
            await image.decode();
            if(!image.naturalWidth || !image.naturalHeight) throw Error('Image did not open');
            return native;
        }""", [size, text.decode()]).encode()
        assert url.startswith(PREFIX)
        data = b64decode(url[len(PREFIX):], validate=True)
        assert data[:4] == b'RIFF' and data[8:12] == b'WEBP'
        assert int.from_bytes(data[4:8], 'little') + 8 == size == len(data)
        total += size
        expanded.extend([source[cursor:m.start()], b"'", url, b"'"])
        cursor = m.end()
    expanded.append(source[cursor:])
    print(len(matches), 'WebPs opened,', total, 'bytes. Both reader paths agree.')
    if previous:
        old = previous.read_bytes()
        unpacked = b''.join(expanded).replace(reader, b'', 1)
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
