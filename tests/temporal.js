'use strict';
const {analyze}=require('../web/temporal.js');
const assert=require('node:assert/strict');
// A moving bar keeps global brightness constant while the pixels change.
function frame(i,offset=0) {
  const data=new Uint8Array(64*36).fill(60+offset);
  for(let y=0;y<36;y++) data[64*y+i%64]+=50;
  return data;
}
const range=(start,end)=>Array.from({length:end-start},(_,i)=>start+i);
const cases=[
  ['motion',i=>frame(i),[],[]],
  ['cut',i=>frame(i,i>=12?65:0),[],[]],
  ['fade',i=>frame(i,4*i),[],[]],
  ['flash',i=>frame(i,i===12?50:0),[],[]],
  ['flicker',i=>frame(i,i>=6&&i<14&&i%2===0?32:0),range(6,14),[]],
  ['boundary',i=>frame(i,12*(i%2)),range(1,24),[]],
  ['below threshold',i=>frame(i,11*(i%2)),[],[]],
  ['one duplicate',i=>frame(i===8?7:i),[],[8]],
  ['hold',i=>frame(i>=8&&i<14?7:i),[],range(8,14)],
  ['mixed',i=>frame(i>=18?17:i,i<8&&i%2?38:0),range(1,9),range(18,24)],
  ['still',()=>frame(0),[],range(1,24)]
];
for(const [name,make,flicker,repeats] of cases) {
  const r=analyze(range(0,24).map(make));
  assert.deepEqual(r.flicker,flicker,name);
  assert.deepEqual(r.repeats,repeats,name);
  assert.equal(r.consistency,+(100*(1-(flicker.length+repeats.length)/23)).toFixed(1));
  console.log(name,flicker.length,repeats.length,r.consistency);
}
