'use strict';
// Small text-only PDF writer. All offsets refer to ASCII bytes, never raw user input.
function reviewPDF(report, labels, demo) {
  const pages=[];
  const navy='0.06 0.15 0.23', teal='0 0.41 0.34', ink='0.18 0.26 0.34';
  const clean=s=>String(s).normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/[^\x20-\x7e]/g,'?');
  const quote=s=>clean(s).replace(/[()\\]/g,'\\$&');
  const quick=report.engine==='browser';
  let y;
  const write=s=>{pages[pages.length-1]+=s+'\n';};
  const text=(x,top,value,size=10,bold=false,color=ink)=>
    write(`BT /${bold?'B':'R'} ${size} Tf ${color} rg ${x} ${842-top} Td (${quote(value)}) Tj ET`);
  function page() {
    pages.push('');
    text(40,44,'MEDIAGUARD AI    /    '+(demo?'SYNTHETIC DEMO':quick?'BROWSER QUICK SCAN':'IMPORTED REPORT'),10,true,teal);
    text(40,78,'Media quality review',23,true,navy);
    text(40,103,['review','pass','error'].map(s=>s.toUpperCase()+'   '+report.files.filter(f=>f.status===s).length).join('      /      '),11,true);
    text(40,126,quick?'Video sampled every 0.25 s. Audio checks depend on browser support.':'Review the source before changing an edit. Time ranges are in seconds.',10);
    text(40,795,'Automated screening only. Confirm findings manually. See JSON for the complete record.',9);
    text(508,795,'Page '+pages.length,9,true,teal);
    y=149;
    if(quick) {
      const p=report.policy;
      text(40,y,'Minimum duration (s)    /    Black '+p.black_s+'    /    Freeze '+p.freeze_s+'    /    Silence '+p.silence_s,10,true,teal);
      y+=20;
      for(const [key,title] of [['studio','Studio'],['project','Client / project']]) {
        if(report.brand?.[key]) {
          text(40,y,title+'    /    '+clean(report.brand[key]).slice(0,32),11,true,navy);
          y+=20;
        }
      }
    }
  }
  function line(value) {
    if(y>760){page();heading(true);}
    text(48,y,clean(value).slice(0,94),10);
    y+=16;
  }
  let current;
  function heading(cont=false) {
    write(`${navy} rg 40 ${842-y-22} 514 24 re f`);
    text(48,y+14,current.status.toUpperCase(),10,true,'0.51 0.94 0.81');
    text(113,y+14,(cont?'Continued / ':'')+clean(current.name).slice(0,56),10,true,'1 1 1');
    y+=40;
  }
  page();
  for(const f of report.files) {
    current=f;
    if(y>670) page();
    heading();
    const parts=[Number.isFinite(f.duration) && f.duration.toFixed(2)+' s',
      f.video && f.video.width+' x '+f.video.height,
      f.bit_rate && Math.round(f.bit_rate/1000)+' kb/s',
      f.audio && f.audio.channels+' ch',
      f.browser_samples && f.browser_samples+' video samples'].filter(Boolean);
    if(parts.length) line(parts.join('    /    '));
    if(!f.events.length && !f.flags.length) line('No issues detected by the checks performed.');
    for(const flag of f.flags) {
      const frame=f.video_metrics?.first_frame?.[flag];
      line((Number.isInteger(frame)?'Frame '+frame+'   /   ':'')+labels[flag]);
    }
    for(const e of f.events) line(e.start.toFixed(2)+' - '+(e.end===null?'EOF':e.end.toFixed(2))+' s     '+labels[e.kind]);
    const m=f.audio_metrics;
    if(m) {
      const levels=[[m.integrated_lufs,' LUFS'],[m.true_peak_dbtp,' dBTP'],
        [m.sample_peak_dbfs,' dBFS sample peak'],[m.left_minus_right_db,' dB L-R']]
        .filter(([v])=>Number.isFinite(v)).map(([v,u])=>v.toFixed(2)+u);
      if(levels.length) line(levels.join('    /    '));
      m.first_clip_s.forEach((v,i)=>{if(Number.isFinite(v)) line('Channel '+(i+1)+'   /   First possible clipping at '+v.toFixed(4)+' s from audio start');});
    }
    y+=10;
  }
  const objects=['<< /Type /Catalog /Pages 2 0 R >>','',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>'];
  const kids=[];
  for(const stream of pages) {
    const id=objects.length+1;
    kids.push(id+' 0 R');
    objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /R 3 0 R /B 4 0 R >> >> /Contents ${id+1} 0 R >>`,
      `<< /Length ${stream.length} >>\nstream\n${stream}endstream`);
  }
  objects[1]=`<< /Type /Pages /Count ${pages.length} /Kids [${kids.join(' ')}] >>`;
  let out='%PDF-1.4\n', index='0000000000 65535 f \n';
  objects.forEach((obj,i)=>{
    index+=String(out.length).padStart(10,'0')+' 00000 n \n';
    out+=(i+1)+' 0 obj\n'+obj+'\nendobj\n';
  });
  const start=out.length;
  return out+`xref\n0 ${objects.length+1}\n${index}trailer\n<< /Size ${objects.length+1} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`;
}
if(typeof module!=='undefined') module.exports=reviewPDF;
