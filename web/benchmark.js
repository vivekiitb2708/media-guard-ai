'use strict';
const get=id=>document.getElementById(id);
function addRow(id,values) {
  const row=get(id).insertRow();
  for(const value of values) row.insertCell().textContent=value;
}
const pct=x=>x==null?'—':(x*100).toFixed(1)+'%';
function draw(data) {
  const key=get('metric').value;
  const keys=key==='overall'?['flicker','repeats']:[key];
  const profile=get('profile').value;
  get('coverage').textContent=data.cases+' cases · '+data.cases*23*keys.length+' transition labels · 12 Hz';
  get('ranking').replaceChildren();
  for(const record of [...data.leaderboard].sort((a,b)=>b[key].f1-a[key].f1)){
    const r=record[key];
    addRow('ranking',[record.profile+' (≥ '+record.jump+')',pct(r.f1),pct(r.precision),
      pct(r.recall),pct(r.accuracy),r.fn,r.fp]);
  }
  const totals=new Map();
  for(const row of data.rows){
    const count=totals.get(row.case)||[0,0,0];
    for(const signal of keys){
      const expected=row.expected[signal], actual=row.observed[profile][signal];
      const hits=expected.filter(i=>actual.includes(i)).length;
      count[0]+=hits;
      count[1]+=expected.length-hits;
      count[2]+=actual.length-hits;
    }
    totals.set(row.case,count);
  }
  get('cases').replaceChildren();
  for(const [name,count] of totals) addRow('cases',[name,...count]);
}
fetch('benchmark.json?v=070').then(res=>res.json()).then(data=>{
  get('profile').onchange=get('metric').onchange=()=>draw(data);
  draw(data);
}).catch(()=>{get('coverage').textContent='Unable to load results. Reload the page or open the technical report.';});
