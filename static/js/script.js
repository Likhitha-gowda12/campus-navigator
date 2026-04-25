/* Campus Academic Navigator — script.js */

// ── Sidebar toggle (mobile) ──────────────────────────────────────────────────
const sidebar   = document.querySelector('.sidebar');
const hamBtn    = document.querySelector('.ham-btn');
const overlay   = document.createElement('div');
overlay.id      = 'sb-overlay';
overlay.style.cssText = 'display:none;position:fixed;inset:0;background:rgba(0,0,0,.4);z-index:99;transition:opacity .26s';
document.body.appendChild(overlay);

function openSidebar()  { sidebar?.classList.add('open');    overlay.style.display='block'; setTimeout(()=>overlay.style.opacity=1,10); }
function closeSidebar() { sidebar?.classList.remove('open'); overlay.style.opacity=0; setTimeout(()=>overlay.style.display='none',260); }
hamBtn?.addEventListener('click', openSidebar);
overlay.addEventListener('click', closeSidebar);

// ── Progress bar animated fill ────────────────────────────────────────────────
document.querySelectorAll('.prog-bar[data-pct]').forEach(el => {
  const pct = el.dataset.pct || 0;
  el.style.width = '0%';
  setTimeout(() => el.style.width = pct + '%', 120);
});

// ── Drag & drop PDF upload ────────────────────────────────────────────────────
const dz = document.getElementById('dropzone');
const fi = document.getElementById('pdf-input');

if (dz && fi) {
  dz.addEventListener('click', () => fi.click());
  dz.addEventListener('dragover',  e => { e.preventDefault(); dz.classList.add('dragover'); });
  dz.addEventListener('dragleave', ()  => dz.classList.remove('dragover'));
  dz.addEventListener('drop', e => {
    e.preventDefault(); dz.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length) { fi.files = files; updateDropzoneLabel(files[0].name); }
  });
  fi.addEventListener('change', () => { if (fi.files.length) updateDropzoneLabel(fi.files[0].name); });
}

function updateDropzoneLabel(name) {
  const dzt = document.querySelector('.dz-text');
  if (dzt) { dzt.textContent = `📄 ${name}`; dzt.style.color = '#66281f'; dzt.style.fontWeight = '500'; }
  const dzh = document.querySelector('.dz-hint');
  if (dzh) dzh.textContent = 'Ready to upload — click Upload PDF below.';
}

// ── Chat system ───────────────────────────────────────────────────────────────
const msgContainer = document.getElementById('messages');
const chatInput    = document.getElementById('chat-input');
const sendBtn      = document.getElementById('send-btn');

if (chatInput && sendBtn) {
  // Auto-resize textarea
  chatInput.addEventListener('input', () => {
    chatInput.style.height = 'auto';
    chatInput.style.height = Math.min(chatInput.scrollHeight, 90) + 'px';
  });

  // Send on Enter (Shift+Enter = newline)
  chatInput.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  });
  sendBtn.addEventListener('click', sendMessage);
}

// Suggestion chips
document.querySelectorAll('.chip').forEach(chip => {
  chip.addEventListener('click', () => {
    if (chatInput) { chatInput.value = chip.dataset.q || chip.textContent; chatInput.focus(); }
  });
});

function sendMessage() {
  if (!chatInput) return;
  const q = chatInput.value.trim();
  if (!q) return;

  appendMsg('user', q);
  chatInput.value = '';
  chatInput.style.height = 'auto';

  const typing = appendTyping();
  sendBtn.disabled = true;

  fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question: q })
  })
  .then(r => r.json())
  .then(d => {
    typing.remove();
    appendMsg('bot', d.answer || d.error || 'Something went wrong.');
    sendBtn.disabled = false;
  })
  .catch(() => {
    typing.remove();
    appendMsg('bot', '⚠️ Network error. Please try again.');
    sendBtn.disabled = false;
  });
}

function appendMsg(role, text) {
  if (!msgContainer) return;
  const div = document.createElement('div');
  div.className = `msg ${role}`;
  const av = role === 'bot' ? '🤖' : '👤';
  div.innerHTML = `
    <div class="msg-av">${av}</div>
    <div class="bubble">${formatText(text)}</div>`;
  msgContainer.appendChild(div);
  msgContainer.scrollTop = msgContainer.scrollHeight;
}

function appendTyping() {
  if (!msgContainer) return document.createElement('div');
  const div = document.createElement('div');
  div.className = 'msg bot';
  div.innerHTML = `<div class="msg-av">🤖</div><div class="typing"><div class="td"></div><div class="td"></div><div class="td"></div></div>`;
  msgContainer.appendChild(div);
  msgContainer.scrollTop = msgContainer.scrollHeight;
  return div;
}

function formatText(t) {
  // Bold **text**, bullet •, line breaks
  return t
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>');
}

// ── Credits: quick-set buttons ────────────────────────────────────────────────
document.querySelectorAll('[data-set-credits]').forEach(btn => {
  btn.addEventListener('click', () => {
    const inp = document.getElementById('credits-input');
    if (inp) inp.value = btn.dataset.setCredits;
  });
});

// ── Auto-dismiss alerts ───────────────────────────────────────────────────────
document.querySelectorAll('.alert').forEach(a => {
  setTimeout(() => { a.style.transition = 'opacity .5s'; a.style.opacity = '0'; setTimeout(() => a.remove(), 500); }, 4000);
});

// ── Progress counter animation ────────────────────────────────────────────────
document.querySelectorAll('[data-count]').forEach(el => {
  const target = parseInt(el.dataset.count) || 0;
  let current = 0;
  const step = Math.max(1, Math.floor(target / 40));
  const interval = setInterval(() => {
    current = Math.min(current + step, target);
    el.textContent = current;
    if (current >= target) clearInterval(interval);
  }, 30);
});

// ── Scroll animations ─────────────────────────────────────────────────────────
if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => {
    entries.forEach(e => { if (e.isIntersecting) { e.target.style.animationPlayState = 'running'; observer.unobserve(e.target); } });
  }, { threshold: 0.1 });
  document.querySelectorAll('.sc, .el-item, .card').forEach(el => {
    el.style.animationPlayState = 'paused';
    observer.observe(el);
  });
}
