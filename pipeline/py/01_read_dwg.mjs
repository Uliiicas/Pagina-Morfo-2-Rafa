import { Dwg_File_Type, LibreDwg } from '@mlightcad/libredwg-web';
import fs from 'fs';
const lib = await LibreDwg.create('./node_modules/@mlightcad/libredwg-web/wasm/');
const buf = fs.readFileSync('/tmp/w/f.dwg');
const dwg = lib.dwg_read_data(buf, Dwg_File_Type.DWG);
const db = lib.convert(dwg);
fs.writeFileSync('/tmp/w/db.json', JSON.stringify(db));
const ents = db.entities;
console.log('entities', ents.length);
const c={}; for(const e of ents){const k=e.type+'|'+e.layer; c[k]=(c[k]||0)+1}
console.log(Object.entries(c).sort((a,b)=>b[1]-a[1]).slice(0,80));
console.log('layers', db.tables?.LAYER?.entries?.map(l=>l.name));
console.log('blocks', Object.keys(db.tables?.BLOCK_RECORD?.entries||{}).length);
console.log(JSON.stringify(db.header).slice(0,1500));
