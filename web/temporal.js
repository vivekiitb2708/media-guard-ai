'use strict';
// Each index refers to the transition ending at that sample.
const Temporal = (() => {
  const hz=12, limit=15, jump=12;
  function analyze(frames) {
    if(frames.length<4) throw new Error('At least four samples are required.');
    const nearRepeats=[], repeats=[], flicker=new Set(), changes=[];
    let previous=0, run=0;
    for(let i=1;i<frames.length;i++) {
      const a=frames[i-1], b=frames[i];
      if(!a.length || a.length!==b.length) throw new Error('Mismatched luma samples.');
      let sum=0, absolute=0, maximum=0;
      for(let p=0;p<a.length;p++) {
        sum+=b[p]-a[p];
        const distance=Math.abs(b[p]-a[p]);
        absolute+=distance;
        maximum=Math.max(maximum,distance);
      }
      if(!absolute) repeats.push(i);
      else if(absolute<=a.length*.25 && maximum<=3) nearRepeats.push(i);
      const delta=sum/a.length;
      changes.push(+delta.toFixed(2));
      run=Math.abs(delta)<jump ? 0 : previous*delta<0 ? run+1 : 1;
      if(run>=3) for(let j=i-2;j<=i;j++) flicker.add(j);
      previous=delta;
    }
    const flagged=new Set([...flicker,...repeats]);
    return {samples:frames.length, consistency:+(100*(1-flagged.size/changes.length)).toFixed(1),
      repeats, nearRepeats, flicker:[...flicker], meanLumaChanges:changes};
  }
  function luma(rgba) {
    const out=new Uint8Array(rgba.length/4);
    for(let i=0;i<out.length;i++){
      const p=4*i;
      out[i]=(54*rgba[p]+183*rgba[p+1]+19*rgba[p+2])>>8;
    }
    return out;
  }
  return {hz,limit,jump,analyze,luma};
})();
if(typeof module!=='undefined') module.exports=Temporal;
