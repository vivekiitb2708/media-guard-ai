'use strict';
const el=id=>document.getElementById(id);
const put=(id,value)=>{el(id).textContent=value;};
const {hz,limit,analyze,luma}=Temporal;
const views=[...document.querySelectorAll('canvas')].map(c=>c.getContext('2d'));
let report, images, job;

function seek(index) {
  el('seek').value=index;
  put('clock',(index/hz).toFixed(3)+' s');
  put('detail',report.clips.map((r,k)=>{
    views[k].putImageData(images[k][index],0,0);
    return (k?'After':'Before')+' · '+(r.flicker.includes(index)?'Flicker':
      r.repeats.includes(index)?'Repeat':r.nearRepeats.includes(index)?'Near repeat':index?'No flag':'First sample');
  }).join('   /   '));
}
el('seek').oninput=()=>seek(el('seek').valueAsNumber);

function render() {
  const [a,b]=report.clips;
  const delta=+(b.consistency-a.consistency).toFixed(1);
  put('summary','Consistency change · '+(delta>0?'+':'')+delta+' percentage points');
  el('seek').max=a.samples-1;
  el('jumps').replaceChildren();
  report.clips.forEach((r,k)=>{
    put('name'+k,r.name);
    put('metrics'+k,r.consistency+'% consistency · '+r.flicker.length+' flicker transitions · '+r.repeats.length+' repeats · '+r.nearRepeats.length+' near repeats');
    const bar=el('bar'+k);
    bar.replaceChildren();
    let last='';
    for(let i=1;i<r.samples;i++){
      const type=r.flicker.includes(i)?'Flicker':r.repeats.includes(i)?'Repeat':r.nearRepeats.includes(i)?'Near repeat':'';
      const mark=document.createElement('i');
      mark.className=type==='Flicker'?'pulse':type?'repeat':'';
      if(type==='Near repeat') mark.style.background='#007f93';
      bar.append(mark);
      if(type && type!==last){
        const btn=document.createElement('button');
        btn.textContent=(k?'After':'Before')+' · '+type+' '+(i/hz).toFixed(2)+' s';
        btn.onclick=()=>seek(i);
        el('jumps').append(btn);
      }
      last=type;
    }
  });
  seek(b.flicker[0]??0);
  el('result').hidden=false;
}
function inject(frames,i) {
  if(i>=48 && i<60) return frames[47];
  const src=images[0][i];
  if(i<12 || i>=24 || i%2) return src;
  const copy=new ImageData(src.data.slice(),320,180);
  for(let j=0;j<copy.data.length;j+=4)
    for(let c=0;c<3;c++) copy.data[j+c]+=70;
  return copy;
}
// Independent browser seeks can land on different frames near a boundary.
// Share one decode only when the complete input bytes match.
async function sameBytes(a,b,signal) {
  if(a.size!==b.size) return false;
  const block=1024*1024;
  for(let pos=0;pos<a.size;pos+=block) {
    signal.throwIfAborted();
    const [x,y]=await Promise.all([a,b].map(async f=>
      new Uint8Array(await f.slice(pos,pos+block).arrayBuffer())));
    if(x.length!==y.length || x.some((byte,i)=>byte!==y[i])) return false;
  }
  return true;
}
async function run(sample) {
  if(job) return;
  const files=['before','after'].map(id=>el(id).files[0]);
  if(!sample && files.some(f=>!f || !f.size || f.size>100000000))
    return put('state','Choose two nonempty videos of up to 100 MB each.');
  job=new AbortController();
  const {signal}=job;
  const videos=[], urls=[];
  images=[[],[]];
  report=null;
  el('result').hidden=true;
  el('stop').hidden=false;
  const controls=['run','demo','before','after'];
  controls.forEach(id=>el(id).disabled=true);
  put('state','Opening videos…');
  try {
    const identical=!sample && await sameBytes(...files,signal);
    for(const file of sample?[null]:identical?[files[0]]:files) {
      const video=document.createElement('video');
      videos.push(video);
      video.muted=true;
      video.playsInline=true;
      video.preload='auto';
      const ready=QuickScan.waitFor(video,'loadeddata',signal);
      const url=file?URL.createObjectURL(file):'ribbon.mp4';
      if(file) urls.push(url);
      video.src=url;
      await ready;
      if(!video.videoWidth || !Number.isFinite(video.duration)) throw Error('video');
    }
    const n=Math.floor(hz*Math.min(limit,...videos.map(v=>v.duration)));
    if(n<4) throw Error('short');
    const canvas=document.createElement('canvas');
    canvas.width=320;
    canvas.height=180;
    const ctx=canvas.getContext('2d',{willReadFrequently:true});
    for(let i=0;i<n;i++){
      for(const [k,v] of videos.entries()) {
        signal.throwIfAborted();
        if(i){
          const done=QuickScan.waitFor(v,'seeked',signal);
          v.currentTime=i/hz;
          await done;
        }
        ctx.drawImage(v,0,0,320,180);
        images[k].push(ctx.getImageData(0,0,320,180));
      }
      if(sample) images[1].push(inject(images[1],i));
      if(identical) images[1].push(images[0][i]);
      put('state','Sampling '+(i+1)+' / '+n);
    }
    report={version:'0.8.0',sample,identical,hz,width:320,height:180,jump:Temporal.jump,
      clips:images.map((frames,k)=>({
        name:sample?(k?'Ribbon + injected faults':'Ribbon reference'):files[k].name,
        duration:videos[(sample||identical)?0:k].duration,...analyze(frames.map(f=>luma(f.data)))
      }))};
    render();
    put('state',(sample?'Synthetic example':identical?'Local comparison · identical files':'Local comparison')+' · '+n+' samples per clip · '+(n/hz).toFixed(2)+' s analyzed from the start.');
  } catch(err) {
    images=report=null;
    put('state',signal.aborted?'Comparison cancelled.':err.message==='short'?
      'Choose clips at least one third of a second long.':'Cannot read a video. Try a browser-compatible MP4 or WebM.');
  } finally {
    for(const v of videos){v.removeAttribute('src');v.load();}
    urls.forEach(url=>URL.revokeObjectURL(url));
    controls.forEach(id=>el(id).disabled=false);
    el('stop').hidden=true;
    job=null;
  }
}
el('run').onclick=()=>run(false);
el('demo').onclick=()=>run(true);
el('stop').onclick=()=>job?.abort();
el('save').onclick=()=>{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
  a.download='mediaguard-comparison.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),5000);
};
