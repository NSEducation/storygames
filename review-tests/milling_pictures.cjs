// Run from the site root with Node.js. No build step is needed to play.
//   node review-tests/milling_pictures.cjs check milling-table/index.html
//   node review-tests/milling_pictures.cjs unpack milling-table/index.html plain.html
// Edit the WebP data URLs in plain.html, keeping the reader in the page.
//   node review-tests/milling_pictures.cjs pack plain.html new.html
// Compare picture keys, order and original bytes with another copy of the book.
//   node review-tests/milling_pictures.cjs check new.html plain.html
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {createInterface} = require('node:readline');
const {createHash} = require('node:crypto');

const alphabet = Array.from({length:94}, (_,i) => String.fromCharCode(i+33))
  .filter(c => !"'<\\".includes(c)).join('');
const pairs = Array.from({length:8192}, (_,n) => alphabet[Math.floor(n/91)] + alphabet[n%91]);

function pack(bytes) {
  let bits=0, count=0, text='';
  for (const byte of bytes) {
    bits |= byte << count;
    count += 8;
    if (count >= 13) {
      text += pairs[bits & 8191];
      bits >>>= 13;
      count -= 13;
    }
  }
  return count ? text+pairs[bits] : text;
}

function unpack(text, size) {
  assert(text.length === 2*Math.ceil(size*8/13), 'Invalid packed length');
  const data = Buffer.alloc(size);
  let bits=0, count=0, out=0;
  for (let i=0; i<text.length; i+=2) {
    const a=alphabet.indexOf(text[i]), b=alphabet.indexOf(text[i+1]);
    assert(a>=0 && b>=0 && a*91+b<8192, 'Invalid symbol pair');
    bits |= (a*91+b) << count;
    count += 13;
    while (count>=8 && out<size) {
      data[out++] = bits & 255;
      bits >>>= 8;
      count -= 8;
    }
  }
  assert(bits===0 && out===size, 'Invalid padding');
  return data;
}

const plain = /^      src:'data:image\/webp;base64,([A-Za-z0-9+/]+=*)'/;
const packed = /^      get src\(\)\{return pictureURL\((\d+),'([^']+)'\)\}/;
async function pictures(path, mode, output) {
  const hashes = new Map();
  let collection, key, reader=false;
  const lines = createInterface({input:fs.createReadStream(path), crlfDelay:Infinity});
  for await (let line of lines) {
    if (line.startsWith('  function pictureURL(size,text)')) reader=true;
    const start = line.match(/^  const (spindlePictures|clachanPictures) = \{$/);
    if (start) collection=start[1];
    if (line==='  };') collection=null;
    if (collection) {
      const entry=line.match(/^    (\w+):\{$/);
      if (entry) {
        key=collection+'.'+entry[1];
        assert(!hashes.has(key), 'Duplicate '+key);
        hashes.set(key,null);
      }
      const url=line.match(plain), stored=line.match(packed);
      if (url || stored) {
        assert(hashes.get(key)===null, 'Unexpected picture at '+key);
        const bytes=url ? Buffer.from(url[1],'base64') : unpack(stored[2],Number(stored[1]));
        assert(bytes.toString('ascii',0,4)==='RIFF' && bytes.readUInt32LE(4)+8===bytes.length &&
               bytes.toString('ascii',8,12)==='WEBP', 'Invalid WebP at '+key);
        const data=bytes.toString('base64'), text=pack(bytes);
        assert(url ? data===url[1] && unpack(text,bytes.length).equals(bytes) : text===stored[2],
               'Round trip failed at '+key);
        hashes.set(key,createHash('sha256').update(bytes).digest('hex'));
        if (mode==='pack' && url) {
          assert(reader, 'Keep the pictureURL reader from the current book');
          line="      get src(){return pictureURL("+bytes.length+",'"+text+"')}"+line.slice(url[0].length);
        }
        if (mode==='unpack' && stored) {
          line="      src:'data:image/webp;base64,"+data+"'"+line.slice(stored[0].length);
        }
      }
    }
    if (output!==undefined) fs.writeSync(output,line+'\n');
  }
  for (const name of ['spindlePictures','clachanPictures'])
    assert([...hashes.keys()].some(key=>key.startsWith(name+'.')), 'Missing '+name);
  for (const [key,hash] of hashes) assert(hash, 'Missing picture at '+key);
  return [...hashes];
}

async function main() {
  const [, , mode='check', input='milling-table/index.html', other] = process.argv;
  assert(mode==='check' || (other && ['pack','unpack'].includes(mode)), 'See the commands above');
  // Never overwrite an existing file. Only use the result after the checks pass.
  const output = mode==='check' ? undefined : fs.openSync(other,'wx');
  const rows = await pictures(input,mode,output);
  if (output!==undefined) fs.closeSync(output);
  if (other) assert.deepEqual(rows,await pictures(other,'check'));
  console.log(rows.length+' pictures verified'+(other ? ' in the same order with matching bytes' : ''));
}
main().catch(error=>{ console.error(error.message); process.exitCode=1; });
