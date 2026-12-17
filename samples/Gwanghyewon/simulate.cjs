// Headless Haeon flight route. Uses the exact wasm and coarse colliders shipped to WebGL.
'use strict';
const fs=require('node:fs'), z=require('node:zlib'), path=require('node:path');
const get=name=>fs.readFileSync(path.join(__dirname,'gen',name));
const route=JSON.parse(fs.readFileSync(0,'utf8'));
const e=new WebAssembly.Instance(new WebAssembly.Module(get('flight.wasm'))).exports;
e._initialize();
const memory=new Uint8Array(e.memory.buffer);
memory.set(z.gunzipSync(get('relief.gz')),e.height_buffer());
const solids=Buffer.concat([get('school.hit'),get('village.hit')]);
if(solids.length%28 || solids.length/28>4096)throw Error('Bad solid count');
memory.set(solids,e.body_buffer());
const st=new Float32Array(memory.buffer,e.aircraft(),14);
const frames=[];
let seconds=0;
for(const v of route){
 if(v.place)e.reset(v.place-1,solids.length/28);
 for(let i=0;i<v.frames;i++)e.tick(1/60,...v.controls);
 seconds+=v.frames/60;
 if(!st.every(Number.isFinite))throw Error('Invalid flight state');
 frames.push({seconds,position:[...st.slice(0,3)],velocity:[...st.slice(3,6)],yaw:st[6],pitch:st[7],roll:st[8],speed:st[9],agl:st[10],contact:st[11]>0,tour:st[12]>0});
}
process.stdout.write(JSON.stringify({frames,solids:solids.length/28}));
