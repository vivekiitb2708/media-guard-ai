'use strict';
// Browser quick scan. No network access or persistent storage.
function createScan(options={}) {
  const policy = {black_s:0.5, freeze_s:0.75, silence_s:0.5, quiet_db:-50,
    imbalance_db:6, step_s:0.25, width:160, height:90, still_delta:0.6};

  for (const key of ['black_s','freeze_s','silence_s']) {
    const value=options[key] ?? policy[key];
    if (!Number.isFinite(value) || value<0.25 || value>10 || !Number.isInteger(value*4))
      throw new RangeError('Use 0.25 to 10 seconds in steps of 0.25.');
    policy[key]=value;
  }
  Object.freeze(policy);

  function waitFor(el, event, signal) {
    signal.throwIfAborted();
    return new Promise((resolve,reject) => {
      const done = err => {
        clearTimeout(timer);
        el.removeEventListener(event,ready);
        el.removeEventListener('error',failed);
        signal.removeEventListener('abort',failed);
        err ? reject(err) : resolve();
      };
      const ready = () => done();
      const failed = () => done(new Error('decode_error'));
      const timer = setTimeout(failed,15000);
      el.addEventListener(event,ready);
      el.addEventListener('error',failed);
      signal.addEventListener('abort',failed);
    });
  }

  function interval(events,kind,start,end) {
    if (start !== null && end-start >= policy[kind+'_s']-1e-7) {
      events.push({kind,start:+start.toFixed(4),end:+end.toFixed(4)});
    }
  }

  function pictureTracker(events) {
    let prev, black = null, freeze = null, last = null;
    return {
      add(t,pixels) {
        let dark=0, diff=0;
        const y = new Uint8Array(pixels.length/4);
        for (let i=0;i<y.length;i++) {
          const j=4*i;
          y[i]=(54*pixels[j]+183*pixels[j+1]+19*pixels[j+2])>>8;
          if (y[i]<=25) dark++;
          if (prev) diff+=Math.abs(prev[i]-y[i]);
        }
        const isBlack=dark/y.length>=0.98;
        if (isBlack) black ??= t;
        else {interval(events,'black',black,t); black=null;}
        if (!isBlack && prev && diff/y.length<=policy.still_delta) freeze ??= last;
        else {interval(events,'freeze',freeze,last ?? 0); freeze=null;}
        prev=isBlack ? null : y;
        last=t;
      },
      finish(end) {
        interval(events,'black',black,end);
        interval(events,'freeze',freeze,end);
      }
    };
  }

  async function picture(media,row,progress,signal) {
    const canvas=document.createElement('canvas');
    canvas.width=policy.width;
    canvas.height=policy.height;
    const ctx=canvas.getContext('2d',{willReadFrequently:true});
    const tracker=pictureTracker(row.events);
    const n=Math.ceil(media.duration/policy.step_s);
    for(let i=0;i<n;i++) {
      signal.throwIfAborted();
      const t=i*policy.step_s;
      if(i) {
        const seek=waitFor(media,'seeked',signal);
        media.currentTime=t;
        await seek;
      }
      ctx.drawImage(media,0,0,canvas.width,canvas.height);
      tracker.add(t,ctx.getImageData(0,0,canvas.width,canvas.height).data);
      progress((i+1)/n);
    }
    tracker.finish(media.duration);
    row.browser_samples=n;
    if(n<4) row.flags.push('short_clip');
  }

  function audio(buffer,row) {
    const rate=buffer.sampleRate, length=buffer.length, count=buffer.numberOfChannels;
    if(!length || !count) throw new Error('empty');
    const window=Math.round(rate*.01);
    const audible=new Uint8Array(Math.ceil(length/window));
    const rms=[], runs=[], first=[];
    let peak=0;
    for(let ch=0;ch<count;ch++) {
      const data=buffer.getChannelData(ch);
      let run=0, clips=0, onset=null, energy=0;
      for(let i=0;i<length;i++) {
        const x=data[i], abs=Math.abs(x);
        energy+=x*x;
        if(abs>peak) peak=abs;
        if(abs>0.00316227766) audible[Math.floor(i/window)]=1;
        const sign=abs>=.9999 ? Math.sign(x) : 0;
        run=run*sign>0 ? run+sign : sign;
        if(Math.abs(run)===3) {
          clips++;
          onset ??= +((i-2)/rate).toFixed(6);
        }
      }
      rms.push(energy ? +(10*Math.log10(energy/length)).toFixed(3) : null);
      runs.push(clips);
      first.push(onset);
    }
    let start=null;
    for(let i=0;i<audible.length;i++) {
      if(!audible[i]) start ??= i*window/rate;
      else {interval(row.events,'silence',start,i*window/rate); start=null;}
    }
    interval(row.events,'silence',start,length/rate);
    const delta=count===2 && !rms.includes(null) ? +(rms[0]-rms[1]).toFixed(3) : null;
    if(count===2 && (Math.abs(delta)>policy.imbalance_db || rms.filter(x=>x===null).length===1))
      row.flags.push('stereo_imbalance');
    if(runs.some(Boolean)) row.flags.push('clip_risk');
    row.audio={sample_rate:rate,channels:count};
    row.audio_metrics={rms_dbfs:rms,left_minus_right_db:delta,clip_runs:runs,first_clip_s:first,
      sample_peak_dbfs:peak ? +(20*Math.log10(peak)).toFixed(3) : null,
      integrated_lufs:null,true_peak_dbtp:null};
  }

  async function scan(file,url,progress,signal) {
    const row={name:file.name,flags:[],events:[],status:'error'};
    if(file.size>100000000 || !file.size) return {...row,flags:['size_limit']};
    const media=document.createElement('video');
    media.muted=true;
    media.playsInline=true;
    media.preload='auto';
    try {
      const ready=waitFor(media,'loadeddata',signal);
      media.src=url;
      await ready;
      if(!Number.isFinite(media.duration) || media.duration<=0 || media.duration>300)
        return {...row,flags:['duration_limit']};
      row.duration=media.duration;
      row.bit_rate=Math.round(file.size*8/row.duration);
      if(media.videoWidth) {
        row.video={width:media.videoWidth,height:media.videoHeight};
        await picture(media,row,n=>progress(.85*n),signal);
      } else if(file.type.startsWith('video/') || /\.(mp4|webm|mov|mkv)$/i.test(file.name)) {
        row.flags.push('video_unavailable');
      }
      signal.throwIfAborted();
      progress(.88);
      try {
        // Bound decoding cost. Web Audio may resample or reject a video container.
        if(file.size>50000000 || media.duration>120) throw new Error('audio_limit');
        const ctx=new OfflineAudioContext(2,1,48000);
        const bytes=await file.arrayBuffer();
        signal.throwIfAborted();
        const buffer=await ctx.decodeAudioData(bytes);
        signal.throwIfAborted();
        if(Math.abs(buffer.duration-row.duration)>.25) row.flags.push('duration_gap');
        audio(buffer,row);
      } catch(err) {
        signal.throwIfAborted();
        row.flags.push(err.message==='audio_limit' ? 'audio_limit' : 'audio_unavailable');
      }
      row.events.sort((a,b)=>a.start-b.start);
      row.status=!row.video && !row.audio ? 'error' :
        (row.flags.length || row.events.length ? 'review' : 'pass');
      progress(1);
      return row;
    } catch {
      signal.throwIfAborted();
      return {name:file.name,status:'error',events:[],flags:['decode_error']};
    } finally {
      media.removeAttribute('src');
      media.load();
    }
  }
  return {waitFor,scan,policy,pictureTracker,audio,create:createScan};
}
const QuickScan=createScan();
if (typeof module !== 'undefined') module.exports=QuickScan;
