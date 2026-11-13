'use strict';
const $ = id => document.getElementById(id);
let report = null, mode = 'results', page = 0;
const pageSize = 50;
function notice(message, error = false) { $('notice').textContent = message; $('notice').className = error ? 'error' : ''; }
async function api(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${response.status}). Check files and settings.`);
  }
  return response.status === 204 ? null : response.json();
}
function cell(tag, value) { const el = document.createElement(tag); el.textContent = value ?? '—'; return el; }
async function history() {
  const rows = await api('/api/runs');
  $('history').replaceChildren();
  if (!rows.length) $('history').textContent = 'No saved comparisons yet. Try the sample to get started.';
  for (const row of rows) {
    const div = document.createElement('div'); div.className = 'history-row';
    const button = cell('button', row.name); button.className = 'secondary';
    button.onclick = () => guarded(async () => { show(await api(`/api/runs/${row.id}`)); $('report').scrollIntoView({behavior:'smooth'}); });
    div.append(button, cell('small', new Date(row.created_at).toLocaleString())); $('history').append(div);
  }
}
function show(data) {
  report = data; page = 0; mode = 'results'; $('search').value = ''; $('filter').value = '';
  $('report').hidden = false; $('report-name').textContent = data.name;
  $('report-meta').textContent = `${new Date(data.created_at).toLocaleString()} · Tolerance ${data.config.tolerance ?? '0.01'} · ${data.id.slice(0,8)}`;
  for (const kind of ['results','findings','json']) $('export-' + kind).href = `/api/runs/${data.id}/export/${kind}`;
  const s = data.summary;
  $('stats').replaceChildren();
  for (const [value,label] of [[s.left_rows+s.right_rows,'Input records'],[s.counts.matched,'Matched IDs'],[s.outcomes-s.counts.matched,'Outcomes to review'],[s.findings,'Validation findings']]) {
    const div = document.createElement('div'); div.className = 'stat'; div.append(cell('strong',value),cell('span',label)); $('stats').append(div);
  }
  $('chart').replaceChildren();
  for (const [status,count] of Object.entries(s.counts)) {
    const row = document.createElement('div'); row.className = 'bar-row';
    const track = document.createElement('div'); track.className = 'track';
    const bar = document.createElement('div'); bar.className = 'bar ' + status; bar.style.width = `${100*count/Math.max(s.outcomes,1)}%`; track.append(bar);
    row.append(cell('span',status.replaceAll('_',' ')),track,cell('strong',count)); $('chart').append(row);
  }
  table();
}
function table() {
  if (!report) return;
  $('results-tab').setAttribute('aria-pressed',String(mode === 'results')); $('findings-tab').setAttribute('aria-pressed',String(mode === 'findings'));
  $('filter').disabled = mode !== 'results';
  const cols = mode === 'results' ? ['key','status','left_amount','right_amount','difference','detail'] : ['side','row','key','rule','message'];
  const query = $('search').value.toLowerCase();
  const rows = report[mode].filter(row => (mode !== 'results' || !$('filter').value || row.status === $('filter').value) && Object.values(row).some(v=>String(v??'').toLowerCase().includes(query)));
  page = Math.min(page, Math.max(0,Math.ceil(rows.length/pageSize)-1));
  const head = document.createElement('tr'); cols.forEach(c=>head.append(cell('th',c.replaceAll('_',' ')))); $('table-head').replaceChildren(head); $('table-body').replaceChildren();
  for (const row of rows.slice(page*pageSize,(page+1)*pageSize)) {
    const tr = document.createElement('tr'); cols.forEach(c=>tr.append(cell('td',row[c]))); $('table-body').append(tr);
  }
  if (!rows.length) { const tr = document.createElement('tr'); const td = cell('td', 'No records to display.'); td.colSpan = cols.length; tr.append(td); $('table-body').append(tr); }
  $('page-info').textContent = `${rows.length ? page*pageSize+1 : 0}–${Math.min((page+1)*pageSize,rows.length)} of ${rows.length}`;
  $('previous').disabled = page === 0; $('next').disabled = (page+1)*pageSize >= rows.length;
}
async function guarded(fn) { try { await fn(); } catch(error) { notice(error.message,true); } }
async function submit(files) {
  const config = {tolerance:$('tolerance').value};
  for (const side of ['left','right']) config[side] = {key:$(side+'-key').value.trim(),amount:$(side+'-amount').value.trim(),date:$(side+'-date').value.trim()};
  const form = new FormData(); form.append('name',$('name').value); form.append('config',JSON.stringify(config));
  form.append('left',files[0]); form.append('right',files[1]);
  $('submit').disabled = true; $('demo').disabled = true; notice('Reconciling your datasets…');
  try { show(await api('/api/runs',{method:'POST',body:form})); await history(); notice('Comparison saved. Review the results below.'); $('report').scrollIntoView({behavior:'smooth'}); }
  finally { $('submit').disabled = false; $('demo').disabled = false; }
}
$('run-form').onsubmit = event => { event.preventDefault(); guarded(()=>submit([$('left-file').files[0],$('right-file').files[0]])); };
$('demo').onclick = () => guarded(async () => {
  $('name').value = 'Sample · Orders vs payments'; $('tolerance').value = '0.01';
  for (const [id,value] of Object.entries({'left-key':'order_id','left-amount':'amount','left-date':'order_date','right-key':'reference','right-amount':'total','right-date':'paid_date'})) $(id).value=value;
  const files = await Promise.all(['orders','payments'].map(async side=> { const response=await fetch('/api/samples/'+side); if(!response.ok) throw new Error('Unable to load samples.'); return new File([await response.blob()],side+'.csv',{type:'text/csv'}); }));
  // Display the actual files submitted, replacing any previously selected files.
  ['left','right'].forEach((side,i)=>{const transfer=new DataTransfer();transfer.items.add(files[i]);$(side+'-file').files=transfer.files;});
  await submit(files);
});
$('results-tab').onclick=()=>{mode='results';page=0;table();}; $('findings-tab').onclick=()=>{mode='findings';page=0;table();};
$('search').oninput=$('filter').onchange=()=>{page=0;table();};
$('previous').onclick=()=>{page--;table();}; $('next').onclick=()=>{page++;table();};
$('refresh').onclick=()=>guarded(history);
$('delete').onclick=()=>guarded(async()=>{ if(!report || !confirm('Delete this saved report permanently?'))return; await api('/api/runs/'+report.id,{method:'DELETE'});report=null;$('report').hidden=true;await history();notice('Report deleted.'); });
guarded(history);
