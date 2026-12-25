'use strict';
const byId = id => document.getElementById(id);
const put = (id, value) => { byId(id).textContent = value; };
const node = (tag, text, css) => {
  const item = document.createElement(tag);
  if (text != null) item.textContent = text;
  if (css) item.className = css;
  return item;
};
const labels = {
  audio_limit: 'Audio skipped · exceeds 50 MB or 2 min',
  audio_unavailable: 'Audio absent or unsupported · verify manually',
  video_unavailable: 'Video track unavailable · check codec',
  short_clip: 'Too short for reliable freeze screening',
  duration_gap: 'Decoded audio and media durations differ by over 0.25 s',
  decode_error: 'Cannot read media · try another codec or use the full scanner',
  size_limit: 'File empty or above 100 MB',
  duration_limit: 'Duration unknown or above 5 min',
  blur: 'Possible blur', noise: 'High noise estimate', blocking: 'Block edges',
  duplicates: 'Repeated grayscale frames', resolution: 'Below minimum resolution',
  bitrate: 'Outside bitrate range', unknown_bitrate: 'Bitrate unavailable',
  clip_risk: 'Possible clipping', stereo_imbalance: 'Stereo imbalance',
  black: 'Black frames', silence: 'Silence', freeze: 'Frozen video',
  missing_audio: 'No audio stream', unknown_start: 'Timing unavailable',
  start_gap: 'Stream start gap', scan_error: 'Scan failed · check the terminal'
};
const selected = (el, value) => el.setAttribute('aria-pressed', String(value));
const time = t => Number.isFinite(t) ? t.toFixed(2) + ' s' : 'Unknown';
const video = byId('player');
let report, demo, filter, active, job;
let previews=new Map();
let revision=0;
function release(urls) {
  for (const url of urls.values()) URL.revokeObjectURL(url);
  urls.clear();
}

function validLevels(m) {
  if (m == null) return true;
  const value = x => x === null || Number.isFinite(x);
  return Array.isArray(m.rms_dbfs) && m.rms_dbfs.length > 0 &&
    [m.rms_dbfs, m.first_clip_s, m.clip_runs].every(a =>
      Array.isArray(a) && a.length === m.rms_dbfs.length && a.every(value)) &&
    m.clip_runs.every((n,i) => Number.isInteger(n) && n >= 0 && (!n || Number.isFinite(m.first_clip_s[i]))) &&
    [m.true_peak_dbtp,m.integrated_lufs,m.left_minus_right_db].every(value);
}

function drawAudio(m) {
  const box = byId('levels');
  box.replaceChildren();
  box.hidden = !m;
  if (!m) return;
  const fmt = (value, unit) => value === null ? 'Unavailable' : value.toFixed(2) + ' ' + unit;
  const head = node('div', null, 'flex');
  head.append(node('h3', 'Audio analysis'), node('small', 'Whole file'));
  box.append(head);
  const stats = node('div', null, 'stats');
  const readings=Object.hasOwn(m,'sample_peak_dbfs') ?
    [['Sample peak',fmt(m.sample_peak_dbfs,'dBFS')],['Channels',m.rms_dbfs.length]] :
    [['Integrated',fmt(m.integrated_lufs,'LUFS')],['True peak',fmt(m.true_peak_dbtp,'dBTP')]];
  readings.push(['Clipping runs',m.clip_runs.reduce((a,b)=>a+b,0)]);
  for (const [title,value] of readings) {
    const item = node('div');
    item.append(node('small', title),node('strong', value));
    stats.append(item);
  }
  box.append(stats);
  m.rms_dbfs.forEach((db,i) => {
    const name = m.rms_dbfs.length === 2 ? ['Left','Right'][i] : 'Ch ' + (i+1);
    const row = node('div', null, 'meter');
    const track = node('div');
    const bar = node('span');
    bar.style.width = (db === null ? 0 : Math.min(100,Math.max(0,(60+db)*100/60))) + '%';
    track.append(bar);
    row.append(node('span', name), track, node('span', db === null ? 'Silent' : fmt(db,'dBFS')));
    box.append(row);
    if (m.clip_runs[i]) box.append(node('small',name + ' · First suspected clip at ' +
      m.first_clip_s[i].toFixed(4) + ' s from audio start'));
  });
  box.append(node('small','RMS scale −60 to 0 dBFS' +
    (m.left_minus_right_db === null ? '' : ' · Left − right ' + fmt(m.left_minus_right_db,'dB'))));
}

const pictureKeys = ['blur', 'noise', 'blocking'];
function validPicture(m) {
  const count = n => Number.isSafeInteger(n) && n >= 0;
  return m == null || ([m.frames,m.usable,m.sampled,m.repeats,m.longest_run].every(count) &&
    pictureKeys.every(k => count(m.hits?.[k]) &&
      (m.worst?.[k] === null || Number.isFinite(m.worst?.[k]))) &&
    [...pictureKeys,'duplicates'].every(k => m.first_frame?.[k] === null || count(m.first_frame?.[k])));
}

const modes = {
  24: ['Blur','Inspect the edges of the rings and the narrow bars. The synthetic blur removes most of the fine lines.'],
  48: ['Noise','Inspect the smooth background. The test adds random changes to the brightness of individual pixels.'],
  72: ['Block edges','Look for the square grid in the background. The test varies brightness by 8 × 8 tile to simulate block artifacts.']
};

function chooseFrame(n) {
  for (const button of byId('modes').children) selected(button, button.dataset.frame === String(n));
  byId('fault').src = 'frame-' + n + '.png';
  byId('fault').alt = modes[n][0] + ' on the reference pattern';
  put('faultName',modes[n][0] + ' · frame ' + n);
  put('explain',modes[n][1]);
  put('position', (n/12).toFixed(2) + ' s / 10 s');
}
for (const button of byId('modes').children) button.onclick = () => chooseFrame(button.dataset.frame);

function drawPicture(f) {
  const box = byId('picture');
  const m = f?.video_metrics;
  box.replaceChildren();
  box.hidden = !m;
  const compare = demo && f?.name === 'visual-check.mkv';
  byId('compare').hidden = !compare;
  if (compare) chooseFrame(24);
  if (!m) return;
  box.append(node('h3','Video analysis'));
  box.append(node('small',m.usable + ' of ' + m.sampled + ' samples scored · ' + m.frames + ' frames'));
  const names = ['Sharpness · min','Noise · max','Grid step · max'];
  const grid = node('div',null,'stats');
  pictureKeys.forEach((k,i) => {
    const stat = node('div');
    stat.append(node('small', names[i]),node('strong',m.worst[k] === null ? '—' : m.worst[k].toFixed(2)),
      node('small',m.hits[k] + ' flagged'));
    grid.append(stat);
  });
  box.append(grid,node('small',m.repeats + ' repeated frames · Longest run ' + m.longest_run));
  if (m.usable < 2) box.append(node('p','Too few usable samples for spatial warnings.'));
}

function validFindings(f) {
  if (f.findings === undefined) return true;
  const text = x => x === null || typeof x === 'string';
  return ['pass','review','fail','error'].includes(f.verdict) && Array.isArray(f.findings) &&
    f.findings.every(x => ['review','fail','error'].includes(x?.severity) &&
      typeof x.title === 'string' && typeof x.fix === 'string' && text(x.measured) && text(x.expected) &&
      (x.waived === undefined || typeof x.waived?.reason === 'string' && typeof x.waived.approved_by === 'string') &&
      (x.start === null || Number.isFinite(x.start)) && (x.end === null || Number.isFinite(x.end)));
}

function valid(data) {
  const positive = x => Number.isFinite(x) && x > 0;
  const browser=['0.4.0','0.5.0'].includes(data?.version) && data.engine==='browser';
  if (data?.version==='0.5.0' && !['studio','project'].every(k =>
    typeof data.brand?.[k]==='string' && data.brand[k].length<=32)) return false;
  const list = x => Array.isArray(x) && x.every(k => typeof k === 'string');
  if (data?.spec !== undefined && !(typeof data.spec?.name === 'string' && list(data.spec.checked) && list(data.spec.not_checked))) return false;
  return (browser || ['0.1.0','0.2.0','0.3.0'].includes(data?.version)) &&
    ['black_s','freeze_s','silence_s',browser?'step_s':'max_start_gap_ms'].every(k => positive(data.policy?.[k])) &&
    Array.isArray(data.files) && data.files.length && data.files.length <= 1000 &&
    data.files.every(f => typeof f?.name === 'string' && ['pass','review','error'].includes(f.status) &&
      validLevels(f.audio_metrics) && validPicture(f.video_metrics) && validFindings(f) &&
      Array.isArray(f.flags) && f.flags.every(k => Object.hasOwn(labels,k)) &&
      Array.isArray(f.events) && f.events.every(e => ['black','silence','freeze'].includes(e.kind) &&
        Number.isFinite(e.start) && (e.end === null || Number.isFinite(e.end) && e.end > e.start)));
}

function load(data, isDemo, urls=new Map()) {
  if (!valid(data)) throw new Error('Choose a MediaGuard 0.1.0 to 0.5.0 report with 1–1,000 files.');
  release(previews);
  previews=urls;
  report = data;
  byId('pdf').disabled=false;
  demo = isDemo;
  filter = 'all';
  active = report.files[0];
  byId('notice').hidden = true;
  byId('reset').hidden = demo;
  byId('export').disabled = false;
  put('source', demo ? 'Synthetic demo' : data.engine==='browser' ? (data.sample?'Quick scan · sample':'Browser quick scan') : 'Local report');
  const count = state => data.files.filter(x => (x.verdict || x.status) === state).length;
  put('summary', data.files.length + (data.files.length===1 ? ' file' : ' files') + '  ·  ' +
    (count('fail') ? count('fail') + ' failed  ·  ' : '') + count('review') + ' for review  ·  ' + count('pass') + ' passed  ·  ' + count('error') +
    (count('error')===1 ? ' error' : ' errors'));
  const p = data.policy;
  put('pictureRules', p.repeat_run ? 'Two samples trigger review for sharpness below ' +
    p.blur_floor + ', noise above ' + p.noise_limit + ' or grid step above ' + p.block_limit +
    '. Repeated grayscale frames trigger review after ' + p.repeat_run +
    ' repeats. Spatial results are estimates from the center of every 12th frame. Minimum width ' +
    (p.min_width || 'off') + ', minimum height ' + (p.min_height || 'off') +
    ', minimum total kb/s ' + (p.min_kbps || 'off') + ', maximum total kb/s ' + (p.max_kbps || 'off') + '.' : '');
  put('rules', 'Black frames ≥ ' + p.black_s + ' s · Freeze ≥ ' + p.freeze_s +
    ' s at ' + p.freeze_db + ' dB · Silence ≥ ' + p.silence_s + ' s at ' +
    p.quiet_db + ' dB · Stream start gap > ' + p.max_start_gap_ms + ' ms.' +
    (p.imbalance_db ? ' Stereo difference above ' + p.imbalance_db +
      ' dB or one silent channel triggers review. Three consecutive same-sign samples at or above 99.99% of full scale suggest clipping.' : ''));
  if (data.spec) put('rules','Checked against ' + data.spec.name + ' · ' + data.spec.checked.join(', ') + (data.spec.not_checked.length ? ' · Not checked: ' + data.spec.not_checked.join(', ') : '') + ' · ' + byId('rules').textContent);
  if(data.engine==='browser') put('rules','Black ≥ '+p.black_s+' s · Low motion ≥ '+p.freeze_s+' s · Silence ≥ '+p.silence_s+' s. Video is sampled at 4 Hz. Audio is decoded at 48 kHz. The full scanner adds stream timing, loudness and picture metrics.');
  draw();
}

function draw() {
  const files = byId('files');
  files.replaceChildren();
  for (const b of byId('filters').children) selected(b, b.dataset.filter === filter);
  const rows = report.files.filter(f => filter === 'all' || f.status === filter);
  if (!rows.includes(active)) active = rows[0];
  for (const f of rows) {
    const b = node('button', null, 'file');
    selected(b, f === active);
    b.append(node('strong', f.name), node('small', (f.verdict || f.status).toUpperCase() + ' · ' + time(f.duration)));
    b.onclick = () => {
      active = f;
      for (const other of files.children) selected(other, other === b);
      inspect(f);
    };
    files.append(b);
  }
  if (!rows.length) files.append(node('p', 'No matching files.'));
  inspect(active);
}

function inspect(f) {
  video.pause();
  drawAudio(f?.audio_metrics);
  drawPicture(f);
  const local=previews.get(f);
  const preview=Boolean(local) || (demo && f?.name === 'ribbon.mp4');
  video.poster=local?'':'poster.jpg';
  video.setAttribute('aria-label',local ? 'Local preview of '+f.name : 'Sample video');
  video.hidden = !preview;
  if (preview) {
    video.src = local || 'ribbon.mp4';
    video.muted = true;
  } else {
    video.removeAttribute('src');
    video.load();
  }
  byId('placeholder').hidden = preview || Boolean(f?.audio_metrics || f?.video_metrics);
  put('placeholder', f ? 'Report only · No preview attached' : 'No matching files');
  put('hint', local ? 'Select a time range to play it. Unmute to check audio. Load demo clears previews.' : preview ? 'Select a finding to seek. Unmute for the test tone.' :
    'Saved reports contain measurements only.');
  put('name', f?.name ?? 'Preview');
  const verdict = f?.verdict || f?.status || '';
  put('status', verdict);
  byId('status').className = f ? 'flag ' + (verdict === 'fail' ? 'error' : verdict) : '';
  put('count', f ? f.findings?.length ?? f.events.length + f.flags.length : 0);
  for (const id of ['issues','tracks','metadata','details','end']) byId(id).replaceChildren();
  document.querySelector('.ticks').hidden = !f?.duration;
  if (!f) return;
  const v = f.video, a = f.audio;
  put('metadata', [v && (v.display_width ?? v.width) + ' × ' + (v.display_height ?? v.height), v?.codec_name, a?.codec_name,
    Number.isFinite(f.duration) && time(f.duration)].filter(Boolean).join('  /  '));
  put('end', time(f.duration));
  const info = report.engine==='browser' ?
    {'Video samples':f.browser_samples,'Decoded rate':a && a.sample_rate+' Hz',
     'Channels':a?.channels,'Avg. bitrate':f.bit_rate && Math.round(f.bit_rate/1000)+' kb/s',
     'Method':'Browser quick scan'} : {'Frame rate': v?.avg_frame_rate, 'Sample rate': a && a.sample_rate + ' Hz',
    'Channels': a?.channels, 'Bitrate': f.bit_rate && Math.round(f.bit_rate/1000) + ' kb/s',
    'Audio − video': Number.isFinite(f.start_gap_ms) ? f.start_gap_ms + ' ms' : '—'};
  for (const [key,value] of Object.entries(info)) {
    byId('details').append(node('dt',key),node('dd',value ?? '—'));
  }
  const issues = byId('issues');
  for (const x of f.findings || []) {
    const row = node('div', null, 'event');
    if (['black','silence','freeze'].includes(x.rule)) row.append(node('i',null,x.rule));
    row.append((x.waived ? 'Waived · ' : x.severity === 'fail' ? 'Fail · ' : '') + x.title,
      node('small', x.start === null ? 'Whole file' : (x.approximate ? '≈ ' : '') + time(x.start) + ' – ' +
        (x.end === null ? 'EOF' : time(x.end))));
    if (x.measured) row.append(node('small',x.expected ? 'Measured ' + x.measured + ' · Expected ' + x.expected : x.measured));
    row.append(node('small',x.waived ? 'Waived: ' + x.waived.reason + ' · Approved by ' + x.waived.approved_by : x.fix));
    issues.append(row);
  }
  for (const flag of f.findings ? [] : f.flags) {
    const number = f.video_metrics?.first_frame?.[flag];
    const jump = !byId('compare').hidden && pictureKeys.includes(flag);
    const item = node(jump ? 'button' : 'div',labels[flag],jump ? 'event compareLink' : 'event');
    if (Number.isInteger(number)) item.append(node('small','First hit · frame ' + number));
    if (jump) item.onclick = () => chooseFrame(number);
    issues.append(item);
  }
  for (const kind of ['black','silence','freeze']) {
    if (!f.duration) break;
    const line = node('div', null, 'track');
    line.title = labels[kind];
    for (const e of f.events.filter(x => x.kind === kind)) {
      const mark = node('span', null, kind);
      mark.style.left = Math.max(0,100*e.start/f.duration) + '%';
      mark.style.width = 100*((e.end ?? f.duration)-e.start)/f.duration + '%';
      line.append(mark);
    }
    byId('tracks').append(line);
  }
  for (const e of f.findings ? [] : f.events) {
    const row = node(preview ? 'button' : 'div', null, 'event');
    row.append(node('i',null,e.kind),labels[e.kind],
      node('small', time(e.start) + ' – ' + (e.end === null ? 'EOF' : time(e.end))));
    if (preview) row.onclick = () => {
      video.currentTime = e.start;
      video.play().catch(() => put('hint','Press play to review the selected interval.'));
    };
    issues.append(row);
  }
  if (!issues.childElementCount) issues.append(node('p','No findings in the checks performed.'));
}

function warn(message) {
  put('notice',message);
  byId('notice').hidden = false;
}
for (const button of byId('filters').children) button.onclick = () => {
  if (!report) return;
  filter = button.dataset.filter;
  draw();
};
byId('open').onclick = () => byId('upload').click();
byId('upload').onchange = async event => {
  const file = event.target.files[0];
  if (!file) return;
  event.target.value = '';
  if (file.size > 5_000_000) return warn('Choose a report smaller than 5 MB.');
  const id=++revision;
  try { const data=JSON.parse(await file.text()); if(id===revision) load(data,false); }
  catch { warn('Invalid report. Use JSON from MediaGuard 0.1.0 to 0.5.0 with 1–1,000 files.'); }
};
function download(contents,type,name) {
  const link=node('a');
  link.href=URL.createObjectURL(new Blob([contents],{type}));
  link.download=name;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
byId('export').onclick=()=>download(JSON.stringify(report,null,2),'application/json','mediaguard-report.json');
byId('pdf').onclick=()=>download(reviewPDF(report,labels,demo || report.sample),'application/pdf','mediaguard-review.pdf');

async function loadDemo() {
  const id=++revision;
  try {
    const data=await (await fetch('demo.json?v=040')).json();
    if(id===revision) load(data,true);
  } catch {
    if(id===revision) warn('Could not load the demo. Serve the web directory over HTTP or open a local JSON report.');
  }
}
byId('reset').onclick=loadDemo;

function busy(value) {
  byId('options').disabled=value;
  byId('running').hidden=!value;
  for(const id of ['pick','example','reset','open','pdf','export'])
    byId(id).disabled=value || (!report && ['pdf','export'].includes(id));
  byId('drop').setAttribute('aria-busy',String(value));
}

const durations=['black_s','freeze_s','silence_s'];
byId('defaults').onclick=()=>{
  for(const k of durations) byId(k).value=QuickScan.policy[k];
  byId('studio').value=byId('project').value='';
};

async function run(files, sample=false) {
  if(job || (!sample && !files.length)) return;
  if(files.length>10) return warn('Select up to 10 files at a time.');
  for(const k of durations) {
    if(!byId(k).checkValidity()) {
      byId('settings').open=true;
      byId(k).reportValidity();
      return;
    }
  }
  const scanner=QuickScan.create(Object.fromEntries(durations.map(k=>[k,byId(k).valueAsNumber])));
  const brand={studio:byId('studio').value.trim(),project:byId('project').value.trim()};
  revision++;
  job=new AbortController();
  const {signal}=job;
  const urls=new Map(), data={version:'0.5.0',engine:'browser',sample,brand,policy:scanner.policy,files:[]};
  byId('notice').hidden=true;
  byId('meter').value=0;
  put('work','Preparing scan…');
  busy(true);
  try {
    if(sample) {
      const response=await fetch('ribbon.mp4',{signal});
      if(!response.ok) throw new Error('Sample could not be loaded.');
      files=[new File([await response.blob()],'ribbon.mp4',{type:'video/mp4'})];
    }
    for (const [i,file] of files.entries()) {
      signal.throwIfAborted();
      const url=URL.createObjectURL(file);
      const update=fraction=>{
        const pct=Math.floor(100*(i+fraction)/files.length);
        byId('meter').value=pct;
        put('work',(i+1)+' / '+files.length+' · '+file.name+' · '+pct+'%');
      };
      update(0);
      try {
        const row=await scanner.scan(file,url,update,signal);
        data.files.push(row);
        if(row.status==='error') URL.revokeObjectURL(url);
        else urls.set(row,url);
        update(1);
      } catch(err) { URL.revokeObjectURL(url); throw err; }
    }
    signal.throwIfAborted();
    load(data,false,urls);
    byId('summary').scrollIntoView({block:'nearest'});
  } catch(err) {
    release(urls);
    warn(signal.aborted?'Scan cancelled. Previous results kept.':'Scan interrupted. Try a smaller file or the full scanner.');
  } finally {
    job=null;
    busy(false);
    if(!report) loadDemo();
  }
}

byId('cancel').onclick=()=>{job?.abort();put('work','Cancelling…');};
byId('example').onclick=()=>run([],true);
byId('pick').onclick=()=>byId('mediaFiles').click();
byId('mediaFiles').onchange=e=>{
  const files=Array.from(e.target.files);
  e.target.value='';
  run(files);
};
const drop=byId('drop');
for(const event of ['dragover','drop']) window.addEventListener(event,e=>e.preventDefault());
drop.ondragover=e=>{e.preventDefault();if(!job)drop.classList.add('over');};
drop.ondragleave=()=>drop.classList.remove('over');
drop.ondrop=e=>{
  e.preventDefault();
  drop.classList.remove('over');
  run(Array.from(e.dataTransfer.files));
};
loadDemo();
