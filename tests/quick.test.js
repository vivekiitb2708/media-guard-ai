const test=require('node:test');
const assert=require('node:assert/strict');
const scan=require('../web/scanner.js');
const pdf=require('../web/pdf.js');

test('blackout and hold remain distinct',()=>{
  const events=[], tracker=scan.pictureTracker(events);
  [0,0,80,80,80,80,100].forEach((v,i)=>tracker.add(i/4,new Uint8Array(64).fill(v)));
  tracker.finish(1.75);
  assert.deepEqual(events,[{kind:'black',start:0,end:.5},{kind:'freeze',start:.5,end:1.25}]);
});
test('one silent channel, clipping and trailing silence',()=>{
  const row={events:[],flags:[]},ch=new Float32Array(48000);
  ch.fill(1,0,5);
  scan.audio({sampleRate:48000,length:48000,numberOfChannels:2,
    getChannelData:i=>i?new Float32Array(ch.length):ch},row);
  assert.deepEqual(row.flags,['stereo_imbalance','clip_risk']);
  assert.deepEqual(row.events,[{kind:'silence',start:.01,end:1}]);
  assert.deepEqual(row.audio_metrics.clip_runs,[1,0]);
});
test('empty input is reported without decoding',async()=>{
  const row=await scan.scan({size:0,name:'empty'},null);
  assert.equal(row.status,'error');
});
test('PDF cross reference survives escaped names and multiple pages',()=>{
  const report={files:Array(20).fill({name:'(test) / 文件',status:'pass',flags:[],events:[]})};
  const data=pdf(report,{},false);
  const offset=Number(data.split('startxref\n')[1].split('\n')[0]);
  assert.equal(data.slice(offset,offset+4),'xref');
  assert.ok(data.includes('Page 2'));
});
