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
  black: 'Black frames', silence: 'Silence', freeze: 'Frozen video',
  missing_audio: 'No audio stream', unknown_start: 'Timing unavailable',
  start_gap: 'Stream start gap', scan_error: 'Scan failed · check the terminal'
};
const selected = (el, value) => el.setAttribute('aria-pressed', String(value));
const time = t => Number.isFinite(t) ? t.toFixed(2) + ' s' : 'Unknown';
const video = byId('player');
let report, demo, filter, active;

function valid(data) {
  const positive = x => Number.isFinite(x) && x > 0;
  return data?.version === '0.1.0' &&
    ['black_s','freeze_s','silence_s','max_start_gap_ms'].every(k => positive(data.policy?.[k])) &&
    Array.isArray(data.files) && data.files.length && data.files.length <= 1000 &&
    data.files.every(f => typeof f?.name === 'string' && ['pass','review','error'].includes(f.status) &&
      Array.isArray(f.flags) && f.flags.every(k => Object.hasOwn(labels,k)) &&
      Array.isArray(f.events) && f.events.every(e => ['black','silence','freeze'].includes(e.kind) &&
        Number.isFinite(e.start) && (e.end === null || Number.isFinite(e.end) && e.end > e.start)));
}

function load(data, isDemo) {
  if (!valid(data)) throw new Error('Choose a MediaGuard 0.1.0 report with 1–1,000 files.');
  report = data;
  demo = isDemo;
  filter = 'all';
  active = report.files[0];
  byId('notice').hidden = true;
  byId('reset').hidden = demo;
  byId('export').disabled = false;
  put('source', demo ? 'Synthetic demo' : 'Local report');
  const count = state => data.files.filter(x => x.status === state).length;
  put('summary', data.files.length + ' files  ·  ' + count('review') + ' for review  ·  ' +
    count('pass') + ' passed  ·  ' + count('error') + ' errors');
  const p = data.policy;
  put('rules', 'Black frames ≥ ' + p.black_s + ' s · Freeze ≥ ' + p.freeze_s +
    ' s at ' + p.freeze_db + ' dB · Silence ≥ ' + p.silence_s + ' s at ' +
    p.quiet_db + ' dB · Stream start gap > ' + p.max_start_gap_ms + ' ms.');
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
    b.append(node('strong', f.name), node('small', f.status.toUpperCase() + ' · ' + time(f.duration)));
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
  const preview = demo && f?.name === 'ribbon.mp4';
  video.hidden = !preview;
  if (preview) {
    video.src = 'ribbon.mp4';
    video.muted = true;
  } else {
    video.removeAttribute('src');
    video.load();
  }
  byId('placeholder').hidden = preview;
  put('placeholder', f ? 'Report only · No preview attached' : 'No matching files');
  put('hint', preview ? 'Select a finding to seek. Unmute for the test tone.' :
    'Playback is available for the ribbon demo only.');
  put('name', f?.name ?? 'Preview');
  put('status', f?.status || '');
  byId('status').className = f ? 'flag ' + f.status : '';
  put('count', f ? f.events.length + f.flags.length : 0);
  for (const id of ['issues','tracks','metadata','details','end']) byId(id).replaceChildren();
  document.querySelector('.ticks').hidden = !f?.duration;
  if (!f) return;
  const v = f.video, a = f.audio;
  put('metadata', [v && v.width + ' × ' + v.height, v?.codec_name, a?.codec_name,
    Number.isFinite(f.duration) && time(f.duration)].filter(Boolean).join('  /  '));
  put('end', time(f.duration));
  const info = {'Frame rate': v?.avg_frame_rate, 'Sample rate': a && a.sample_rate + ' Hz',
    'Channels': a?.channels, 'Bitrate': f.bit_rate && Math.round(f.bit_rate/1000) + ' kb/s',
    'Audio − video': Number.isFinite(f.start_gap_ms) ? f.start_gap_ms + ' ms' : '—'};
  for (const [key,value] of Object.entries(info)) {
    byId('details').append(node('dt',key),node('dd',value ?? '—'));
  }
  const issues = byId('issues');
  for (const flag of f.flags) issues.append(node('div',labels[flag],'event'));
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
  for (const e of f.events) {
    const row = node(preview ? 'button' : 'div', null, 'event');
    row.append(node('i',null,e.kind),labels[e.kind],
      node('small', time(e.start) + ' – ' + (e.end === null ? 'EOF' : time(e.end))));
    if (preview) row.onclick = () => {
      video.currentTime = e.start;
      video.play().catch(() => put('hint','Press play to review the selected interval.'));
    };
    issues.append(row);
  }
  if (!issues.childElementCount) issues.append(node('p','No findings under this policy.'));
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
  try { load(JSON.parse(await file.text()),false); }
  catch { warn('Invalid report. Use JSON from MediaGuard 0.1.0 with 1–1,000 files.'); }
};
byId('export').onclick = () => {
  const link = node('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
  link.download = 'mediaguard-report.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),1000);
};
async function loadDemo() {
  try { load(await (await fetch('demo.json')).json(),true); }
  catch { warn('Could not load the demo. Serve the web directory over HTTP or open a local JSON report.'); }
}
byId('reset').onclick = loadDemo;
loadDemo();
