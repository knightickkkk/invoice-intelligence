const $ = (selector) => document.querySelector(selector);
const fileInput = $('#file-input');
const dropzone = $('#dropzone');
const analyzeButton = $('#analyze-button');
const requestedFields = $('#requested-fields');
const instructions = $('#instructions');
const globalStatus = $('#global-status');
const resultsPanel = $('#results-panel');
const chatForm = $('#chat-form');
const chatInput = $('#chat-input');
const sendButton = $('#send-button');
const chatLog = $('#chat-log');
let documentId = null;
let documentFilename = null;
let analysis = null;
let busy = false;

function setStatus(message, isError = false) {
  globalStatus.textContent = message;
  globalStatus.style.color = isError ? '#ef9d9d' : '';
}

function setBusy(value) {
  busy = value;
  analyzeButton.disabled = value || !fileInput.files?.[0] && !documentId;
  sendButton.disabled = value || !documentId || !chatInput.value.trim();
  fileInput.disabled = value;
  analyzeButton.querySelector('span:first-child').textContent = value ? 'Working…' : 'Analyze invoice';
}

function parseFields() {
  return requestedFields.value.split(/[,;\n]/).map((value) => value.trim()).filter(Boolean);
}

async function request(url, options = {}) {
  const response = await fetch(url, options);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || 'The request failed.');
  return body;
}

function resetChat() {
  chatLog.replaceChildren();
  const empty = document.createElement('div');
  empty.className = 'empty-chat';
  empty.innerHTML = '<span>✳</span><strong>Ask anything about this invoice</strong><p>Try asking about payment terms, tax calculations, or missing information.</p>';
  chatLog.append(empty);
  chatInput.disabled = !documentId;
  sendButton.disabled = !documentId;
}

function addMessage(role, text, error = false) {
  const node = document.createElement('div');
  node.className = `message ${role}${error ? ' error' : ''}`;
  node.textContent = text;
  if (chatLog.querySelector('.empty-chat')) chatLog.replaceChildren();
  chatLog.append(node);
  chatLog.scrollTop = chatLog.scrollHeight;
  return node;
}

function renderAnalysis(result) {
  analysis = result;
  resultsPanel.hidden = false;
  $('#summary').textContent = result.summary || 'No summary was returned.';
  const fields = $('#fields-list');
  fields.replaceChildren();
  for (const item of result.extracted_fields || []) {
    const card = document.createElement('article');
    card.className = 'field-card';
    const head = document.createElement('div'); head.className = 'field-head';
    const name = document.createElement('span'); name.className = 'field-name'; name.textContent = item.name;
    const confidence = document.createElement('span');
    const score = Number(item.confidence || 0);
    confidence.className = `confidence ${score < .55 ? 'low' : score < .8 ? 'medium' : ''}`;
    confidence.textContent = `${Math.round(score * 100)}% model confidence`;
    head.append(name, confidence);
    const value = document.createElement('div');
    value.className = `field-value${item.value == null ? ' missing' : ''}`;
    value.textContent = item.value == null ? 'Not found' : item.value;
    card.append(head, value);
    if (item.evidence) { const evidence = document.createElement('div'); evidence.className = 'evidence'; evidence.textContent = `“${item.evidence}”`; card.append(evidence); }
    if (item.page) { const page = document.createElement('div'); page.className = 'page-tag'; page.textContent = `Page ${item.page}`; card.append(page); }
    if (item.note) { const note = document.createElement('div'); note.className = 'field-note'; note.textContent = item.note; card.append(note); }
    fields.append(card);
  }

  const lineItems = result.line_items || [];
  $('#line-items-section').hidden = !lineItems.length;
  const tbody = $('#line-items'); tbody.replaceChildren();
  for (const item of lineItems) {
    const tr = document.createElement('tr');
    for (const value of [item.description, item.quantity, item.unit_price, item.tax, item.line_total]) {
      const td = document.createElement('td'); td.textContent = value ?? '—'; tr.append(td);
    }
    const source = document.createElement('td');
    source.textContent = [item.page ? `p. ${item.page}` : '', item.evidence || ''].filter(Boolean).join(' · ') || '—';
    source.title = item.evidence || '';
    tr.append(source);
    tbody.append(tr);
  }

  const checks = $('#checks-section'); checks.replaceChildren();
  const title = document.createElement('h3'); title.textContent = 'Validation notes'; checks.append(title);
  const total = document.createElement('div'); total.className = 'check-item'; total.textContent = result.totals_check || 'No totals check returned.'; checks.append(total);
  for (const warning of result.warnings || []) { const item = document.createElement('div'); item.className = 'check-item'; item.textContent = warning; checks.append(item); }
  $('#export-csv').disabled = $('#export-json').disabled = false;
  setStatus('Analysis complete. Review the evidence before relying on extracted values.');
}

async function uploadAndAnalyze() {
  const file = fileInput.files?.[0];
  if (!file && !documentId) return;
  if (busy) return;
  const fields = parseFields();
  if (!fields.length) { setStatus('Enter at least one field to extract.', true); return; }
  if (fields.length > 40) { setStatus('Request no more than 40 fields at once.', true); return; }
  setBusy(true); setStatus('Preparing your invoice…');
  resultsPanel.hidden = true;
  try {
    if (file) {
      if (documentId) await request(`/api/documents/${documentId}`, { method: 'DELETE' }).catch(() => {});
      documentId = null; analysis = null;
      const form = new FormData(); form.append('file', file);
      const uploaded = await request('/api/documents', { method: 'POST', body: form });
      documentId = uploaded.id; documentFilename = uploaded.filename;
      resetChat();
      setBusy(true);
    }
    setStatus('Reading the document and extracting the requested fields…');
    const result = await request(`/api/documents/${documentId}/analyze`, {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ fields, instructions: instructions.value.trim() }),
    });
    renderAnalysis(result.analysis);
    $('#file-title').textContent = documentFilename;
    $('#file-subtitle').textContent = 'Document loaded · You can ask follow-up questions';
    chatInput.disabled = false; sendButton.disabled = !chatInput.value.trim();
  } catch (error) {
    setStatus(error.message, true);
  } finally { setBusy(false); }
}

analyzeButton.addEventListener('click', uploadAndAnalyze);
fileInput.addEventListener('change', () => {
  const file = fileInput.files?.[0];
  $('#file-title').textContent = file ? file.name : 'Drop your invoice PDF here';
  $('#file-subtitle').textContent = file ? `${(file.size / 1024 / 1024).toFixed(2)} MiB · Ready to upload` : 'or browse files · PDF · up to 15 MiB';
  analyzeButton.disabled = !file || busy;
});

for (const eventName of ['dragenter', 'dragover']) dropzone.addEventListener(eventName, (event) => { event.preventDefault(); dropzone.classList.add('dragover'); });
for (const eventName of ['dragleave', 'drop']) dropzone.addEventListener(eventName, (event) => { event.preventDefault(); dropzone.classList.remove('dragover'); });
dropzone.addEventListener('drop', (event) => {
  const file = event.dataTransfer.files?.[0];
  if (!file) return;
  const transfer = new DataTransfer(); transfer.items.add(file); fileInput.files = transfer.files;
  fileInput.dispatchEvent(new Event('change'));
});

chatInput.addEventListener('input', () => { sendButton.disabled = busy || !documentId || !chatInput.value.trim(); });
chatForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const message = chatInput.value.trim();
  if (!message || !documentId || busy) return;
  addMessage('user', message); chatInput.value = ''; setBusy(true);
  const pending = addMessage('assistant', 'Thinking…');
  try {
    const result = await request(`/api/documents/${documentId}/chat`, {
      method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({message}),
    });
    pending.textContent = result.answer;
  } catch (error) { pending.classList.add('error'); pending.textContent = error.message; }
  finally { setBusy(false); sendButton.disabled = !chatInput.value.trim(); chatInput.focus(); }
});

$('#suggestions').addEventListener('click', (event) => {
  const button = event.target.closest('button[data-question]');
  if (!button || !documentId || busy) return;
  chatInput.value = button.dataset.question; chatInput.focus(); sendButton.disabled = false;
});

function downloadFile(filename, content, type) {
  const blob = new Blob([content], {type}); const url = URL.createObjectURL(blob);
  const link = document.createElement('a'); link.href = url; link.download = filename; link.click();
  URL.revokeObjectURL(url);
}
$('#export-json').addEventListener('click', () => {
  if (!analysis) return;
  downloadFile('invoice-analysis.json', JSON.stringify({filename: documentFilename, ...analysis}, null, 2), 'application/json');
});
$('#export-csv').addEventListener('click', () => {
  if (!analysis) return;
  const rows = [['field','value','confidence','page','evidence','note'], ...(analysis.extracted_fields || []).map(x => [x.name,x.value ?? '',x.confidence,x.page ?? '',x.evidence,x.note])];
  const csv = rows.map(row => row.map(value => `"${String(value ?? '').replaceAll('"','""')}"`).join(',')).join('\r\n');
  downloadFile('invoice-analysis.csv', csv, 'text/csv;charset=utf-8');
});

resetChat();
