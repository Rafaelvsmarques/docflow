const $ = id => document.getElementById(id);
let selected = null;
const ids = ['reference','issuer','issue_date','total','currency'];
const field = key => $(key === 'total' ? 'total-field' : key);
async function request(path, options = {}) {
  const reply = await fetch(path, options);
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error || 'Unexpected API response');
  return data;
}
function message(text, error = false) {
  $('message').textContent = text;
  $('message').classList.toggle('error', error);
}
function element(tag, text, className) {
  const item = document.createElement(tag);
  item.textContent = text;
  if (className) item.className = className;
  return item;
}
async function refresh() {
  const [metrics, docs] = await Promise.all([request('/api/metrics'), request('/api/documents')]);
  ['total','pending','approved'].forEach(key => $(key).textContent = metrics[key]);
  $('avg').textContent = metrics.total ? metrics.avg_ms.toFixed(1) + ' ms' : '—';
  $('queue').replaceChildren();
  if (!docs.length) $('queue').append(element('p', 'No documents yet.', 'muted'));
  docs.forEach(doc => {
    const btn = document.createElement('button'); btn.type = 'button';
    btn.append(element('span', doc.filename), element('small', doc.status, doc.status));
    btn.setAttribute('aria-current', selected?.id === doc.id ? 'true' : 'false');
    btn.addEventListener('click', () => openDocument(doc.id).catch(err => message(err.message,true)));
    $('queue').append(btn);
  });
}
async function openDocument(id) {
  selected = await request('/api/documents/' + id);
  $('placeholder').hidden = true; $('document').hidden = false;
  $('detail-title').textContent = selected.filename;
  $('metadata').textContent = selected.method + ' · ' + selected.status + ' · revision ' + selected.revision + '\nSHA-256: ' + selected.sha256;
  $('kind').value = selected.kind;
  ids.forEach(key => field(key).value = selected.fields[key] || '');
  $('note').value = '';
  $('issues').replaceChildren(...selected.issues.map(issue => element('p', issue)));
  $('preview').textContent = selected.preview;
  $('history').replaceChildren(...selected.history.map(evt => element('li', evt.occurred_at + ' — ' + evt.action + (evt.note ? ': ' + evt.note : ''))));
  await refresh();
}
$('upload').addEventListener('submit', async event => {
  event.preventDefault();
  const file = $('file').files[0], btn = event.target.querySelector('button');
  if (!file || file.size < 1 || file.size > 2097152) return message('Choose a file up to 2 MiB.',true);
  btn.disabled = true; message('Extracting document…');
  try {
    const bytes = new Uint8Array(await file.arrayBuffer());
    let raw = ''; for (let i = 0; i < bytes.length; i += 8192) raw += String.fromCharCode(...bytes.subarray(i,i+8192));
    const doc = await request('/api/documents', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({filename:file.name, content_base64:btoa(raw)})});
    event.target.reset(); await openDocument(doc.id); message('Document received. Review the extracted fields.');
  } catch (err) { message(err.message,true); }
  finally { btn.disabled = false; }
});
$('review').addEventListener('submit', async event => {
  event.preventDefault();
  if (!selected || !event.submitter) return;
  const buttons = event.target.querySelectorAll('button');
  buttons.forEach(button => button.disabled = true);
  try {
    const fields = Object.fromEntries(ids.map(key => [key,field(key).value]));
    const doc = await request('/api/documents/' + selected.id, {method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:selected.revision,kind:$('kind').value,fields,decision:event.submitter.value,note:$('note').value})});
    await openDocument(doc.id); message('Review saved: ' + doc.status);
  } catch (err) { message(err.message,true); }
  finally { buttons.forEach(button => button.disabled = false); }
});
refresh().catch(err => message(err.message,true));
