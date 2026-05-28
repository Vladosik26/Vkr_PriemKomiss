from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from .database import engine, Base
from .config import HOST, PORT, DEBUG
from .routers import auth, docs


app = FastAPI(title="PDF Crypto-Stego Service", version="2.1")


@app.on_event("startup")
async def startup_event():
    """Create database tables on startup"""
    Base.metadata.create_all(bind=engine)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(docs.router)


@app.get("/api/status")
async def get_status():
    """Get service status"""
    from sqlalchemy.orm import Session
    from .database import get_db
    from .models import User, Message
    
    db = next(get_db())
    try:
        users_count = db.query(User).count()
        messages_count = db.query(Message).count()
    finally:
        db.close()
    
    return {
        "service": "PDF Crypto-Stego v2.1",
        "users_count": users_count,
        "messages_count": messages_count,
        "ecc_curve": "secp256r1",
        "stego_method": "LSB-RGB",
        "pdf_encryption": "AES-256-CBC + ECDH",
        "max_payload_kb": 500000 // 1024
    }


# Web interface HTML
HTML_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>PDF Crypto-Stego Service</title>
    <style>
        body { font-family: system-ui, -apple-system, sans-serif; background: #f5f7fa; margin: 0; padding: 20px; }
        .container { max-width: 800px; margin: 0 auto; background: #fff; padding: 30px; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.08); }
        h1 { text-align: center; color: #2c3e50; margin-bottom: 10px; }
        .subtitle { text-align: center; color: #7f8c8d; margin-bottom: 25px; font-size: 14px; }
        .tabs { display: flex; gap: 10px; margin-bottom: 20px; border-bottom: 2px solid #eee; padding-bottom: 10px; }
        .tab { padding: 8px 16px; cursor: pointer; border-radius: 6px; background: #eee; transition: 0.2s; }
        .tab.active { background: #3498db; color: white; }
        .view { display: none; } .view.active { display: block; }
        input, button { width: 100%; padding: 10px; margin: 8px 0; border: 1px solid #ddd; border-radius: 6px; box-sizing: border-box; }
        button { background: #3498db; color: white; border: none; cursor: pointer; font-weight: bold; }
        button:hover { background: #2980b9; }
        button:disabled { background: #95a5a6; cursor: not-allowed; }
        .msg-card { border: 1px solid #eee; padding: 12px; margin: 8px 0; border-radius: 8px; display: flex; justify-content: space-between; align-items: center; background: #fafafa; }
        .btn-sm { width: auto; padding: 6px 12px; font-size: 14px; margin: 0 4px; }
        .res { padding: 12px; margin-top: 10px; border-radius: 6px; display: none; }
        .ok { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .err { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
        #user-badge { background: #ecf0f1; padding: 6px 12px; border-radius: 20px; font-size: 14px; display: inline-block; margin-bottom: 15px; }
        .hidden { display: none; }
        small { color: #666; }
        code { background: #f4f4f4; padding: 2px 6px; border-radius: 3px; font-family: monospace; }
        details { margin-top: 15px; }
        summary { cursor: pointer; color: #3498db; }
        .info-box { background: #e8f4fd; border-left: 4px solid #3498db; padding: 12px; margin: 10px 0; border-radius: 0 6px 6px 0; }
    </style>
</head>
<body>
<div class="container">
    <h1> Crypto-Stego</h1>
    <p class="subtitle">Защищённая передача документов с крипто-стеганографией</p>
    
    <div id="user-badge" class="hidden"> <span id="current-user"></span> | <a href="#" onclick="logout()" style="color:#e74c3c">Выйти</a></div>
    
    <div class="tabs">
        <div class="tab active" onclick="showView('auth', event)">Авторизация</div>
        <div class="tab" onclick="showView('send', event)" id="tab-send" style="opacity:0.5; pointer-events:none">Отправить PDF</div>
        <div class="tab" onclick="showView('inbox', event)" id="tab-inbox" style="opacity:0.5; pointer-events:none">Входящие</div>
    </div>

    <div id="auth" class="view active">
        <h3>Регистрация / Вход</h3>
        <input type="text" id="uid" placeholder="Имя пользователя">
        <input type="password" id="pwd" placeholder="Пароль">
        <div style="display:flex; gap:10px">
            <button onclick="login()">Войти</button>
            <button onclick="register()" style="background:#27ae60">Зарегистрироваться</button>
        </div>
        <div id="res-auth" class="res"></div>
    </div>

    <div id="send" class="view">
        <h3> Отправить защищённый PDF</h3>
        <input type="text" id="recipient" placeholder="Имя получателя">
        <input type="text" id="comment" placeholder="Комментарий (необязательно)">
        <input type="file" id="file-send" accept="application/pdf">
        <small>Поддерживаются только PDF-файлы</small>
        <button onclick="sendFile()">Отправить</button>
        <div id="res-send" class="res"></div>
        
        <details>
            <summary>ℹ </summary>
            <div class="info-box">
                <ol style="font-size:13px; color:#555; padding-left:20px; margin:0;">
                    <li>Ваш PDF хэшируется и подписывается вашей ЭЦП</li>
                    <li>Документ шифруется ключом получателя</li>
                    <li>Метаданные прячутся в изображении первой страницы</li>
                    <li>Получатель скачивает архив: <b>оригинальный PDF + сертификат</b></li>
                    <li>Сертификат используется для проверки подлинности</li>
                </ol>
            </div>
        </details>
    </div>

    <div id="inbox" class="view">
        <h3> Входящие сообщения</h3>
        <div id="msg-list">Загрузка...</div>
        <div id="res-verify" class="res"></div>
    </div>
</div>

<script>
let TOKEN = localStorage.getItem('stego_token') || null;
let USER = localStorage.getItem('stego_user') || null;

if (TOKEN && USER) setLoggedIn(USER);

function showView(id, evt) {
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.getElementById(id).classList.add('active');
    if (evt && evt.target) evt.target.classList.add('active');
    if (id === 'inbox' && TOKEN) loadInbox();
}

function setLoggedIn(uid) {
    USER = uid; TOKEN = localStorage.getItem('stego_token');
    document.getElementById('current-user').innerText = uid;
    document.getElementById('user-badge').classList.remove('hidden');
    document.getElementById('tab-send').style.opacity = '1';
    document.getElementById('tab-send').style.pointerEvents = 'auto';
    document.getElementById('tab-inbox').style.opacity = '1';
    document.getElementById('tab-inbox').style.pointerEvents = 'auto';
    showView('send');
    const tabs = document.querySelectorAll('.tab');
    if (tabs[1]) tabs[1].classList.add('active');
}

function logout() {
    localStorage.removeItem('stego_token');
    localStorage.removeItem('stego_user');
    TOKEN = null; USER = null;
    location.reload();
}

async function api(url, data, method='POST', isFile=false) {
    const headers = {};
    if (TOKEN) headers['X-Token'] = TOKEN;
    let body = null;
    if (method === 'POST') {
        if (isFile) body = data;
        else {
            const fd = new FormData();
            for (let k in data) if (data[k] !== undefined && data[k] !== null) fd.append(k, data[k]);
            body = fd;
        }
    }
    const res = await fetch(url, {method, headers, body});
    const ct = res.headers.get('content-type');
    if (ct && ct.includes('image')) return {ok: true, blob: await res.blob()};
    if (ct && ct.includes('zip')) return {ok: true, blob: await res.blob()};
    try { return await res.json(); } catch { return {status: 'error', message: 'Ошибка сервера'}; }
}

async function register() {
    const uid = document.getElementById('uid').value.trim();
    const pwd = document.getElementById('pwd').value.trim();
    if (!uid || !pwd) return alert('Введите имя пользователя и пароль');
    const r = await api('/api/register', {username: uid, password: pwd});
    const d = document.getElementById('res-auth'); d.style.display = 'block';
    if (r.status === 'success') { d.className = 'res ok'; d.innerText = ' Регистрация успешна! Теперь войдите.'; }
    else { d.className = 'res err'; d.innerText = ' ' + (r.detail || r.message || 'Ошибка'); }
}

async function login() {
    const uid = document.getElementById('uid').value.trim();
    const pwd = document.getElementById('pwd').value.trim();
    if (!uid || !pwd) return alert('Введите имя пользователя и пароль');
    const r = await api('/api/login', {username: uid, password: pwd});
    const d = document.getElementById('res-auth'); d.style.display = 'block';
    if (r.status === 'success') {
        localStorage.setItem('stego_token', r.token);
        localStorage.setItem('stego_user', r.username);
        setLoggedIn(r.username);
    } else { d.className = 'res err'; d.innerText = ' ' + (r.detail || r.message || 'Ошибка'); }
}

async function sendFile() {
    const recipient = document.getElementById('recipient').value.trim();
    const comment = document.getElementById('comment').value || '';
    const file = document.getElementById('file-send').files[0];
    
    if (!recipient || !file) return alert('Укажите получателя и выберите PDF-файл');
    if (file.type !== 'application/pdf' && !file.name.endsWith('.pdf')) return alert('Пожалуйста, выберите файл в формате PDF');
    
    const fd = new FormData();
    fd.append('recipient_username', recipient); 
    fd.append('comment', comment); 
    fd.append('file', file);
    
    const btn = event.target;
    const originalText = btn.innerText;
    btn.disabled = true;
    btn.innerText = 'Обработка...';
    
    try {
        const r = await api('/api/send', fd, 'POST', true);
        const d = document.getElementById('res-send'); 
        d.style.display = 'block';
        
        if (r.status === 'success') { 
            d.className = 'res ok'; 
            d.innerHTML = ` Файл отправлен!<br><b>ID:</b> ${r.message_id}<br><b>Файл:</b> ${r.pdf_info.filename}<br><b>Хеш:</b> <code>${r.pdf_info.hash}</code><br><small>Получатель скачает архив с документом и сертификатом</small>`;
        } else { 
            d.className = 'res err'; 
            d.innerText = ' ' + (r.detail || r.message || 'Ошибка'); 
        }
    } catch(e) {
        document.getElementById('res-send').className = 'res err';
        document.getElementById('res-send').innerText = ' Ошибка сети: ' + e.message;
    } finally {
        btn.disabled = false;
        btn.innerText = originalText;
    }
}

async function loadInbox() {
    if (!TOKEN) return;
    const headers = {'X-Token': TOKEN};
    try {
        const res = await fetch('/api/inbox', {method: 'GET', headers});
        const r = await res.json();
        const list = document.getElementById('msg-list');
        if (!r.messages || r.messages.length === 0) { list.innerHTML = '<p style="text-align:center;color:#777">Нет входящих сообщений</p>'; return; }
        list.innerHTML = r.messages.map(m => `
            <div class="msg-card">
                <div>
                    <b> ${m.filename}</b><br>
                    <small>От: ${m.from}</small><br>
                    <small>${m.timestamp ? new Date(m.timestamp*1000).toLocaleString() : '-'}</small><br>
                    ${m.comment ? `<small> ${m.comment}</small>` : ''}
                </div>
                <div style="text-align:right">
                    <button class="btn-sm" style="background:#27ae60" onclick="download(${m.id})">📦 Скачать архив</button><br>
                    <button class="btn-sm" style="background:#8e44ad;margin-top:5px" onclick="verify(${m.id})">🔍 Проверить</button>
                </div>
            </div>
        `).join('');
    } catch (e) { document.getElementById('msg-list').innerHTML = '<p style="color:red">Ошибка: ' + e.message + '</p>'; }
}

async function download(id) {
    window.location.href = '/api/download/' + id + '?token=' + TOKEN;
}

async function verify(id) {
    const headers = {'X-Token': TOKEN};
    try {
        const res = await fetch('/api/verify/' + id, {method: 'POST', headers});
        const r = await res.json();
        showVerifyResult(r, id);
    } catch (e) { 
        showVerifyResult({verified: false, reason: 'Ошибка сети: ' + e.message}, id); 
    }
}

function showVerifyResult(r, msgId) {
    const d = document.getElementById('res-verify'); 
    d.style.display = 'block';
    
    if (r.verified) {
        d.className = 'res ok';
        let statusText = r.file_integrity === 'OK - файл не изменялся' ? ' Полная проверка пройдена!' : ' Частичная проверка';
        let html = `<b>${statusText}</b><br>`;
        html += `Отправитель: <b>${r.sender}</b><br>`;
        html += `Файл: <b>${r.expected_filename || 'document.pdf'}</b><br>`;
        html += `Время: ${r.timestamp ? new Date(r.timestamp*1000).toLocaleString() : '-'}<br>`;
        html += `Комментарий: ${r.comment || '-'}<br>`;
        if (r.warning) html += `<br><small style="color:#856404"> ${r.warning}</small>`;
        if (r.file_integrity !== 'OK - файл не изменялся') {
            html += `<br><br><small> Для полной проверки: распакуйте архив, затем загрузите ${r.expected_filename || 'файл'} ниже:</small><br>`;
            html += `<input type="file" id="verify-pdf-${msgId}" accept="application/pdf" style="margin:5px 0"><br>`;
            html += `<button class="btn-sm" onclick="verifyWithFile(${msgId})">Проверить с файлом</button>`;
        }
        d.innerHTML = html;
    } else { 
        d.className = 'res err'; 
        d.innerText = ' ' + (r.reason || 'Ошибка проверки'); 
    }
}

async function verifyWithFile(msgId) {
    const pdfFile = document.getElementById('verify-pdf-' + msgId).files[0];
    if (!pdfFile) return alert('Выберите файл для проверки');
    
    const headers = {'X-Token': TOKEN};
    const fd = new FormData();
    fd.append('original_pdf', pdfFile);
    
    const btn = event.target;
    btn.disabled = true;
    btn.innerText = 'Проверка...';
    
    try {
        const res = await fetch('/api/verify/' + msgId, {
            method: 'POST', 
            headers: headers,
            body: fd
        });
        const r = await res.json();
        showVerifyResult(r, msgId);
    } catch (e) { 
        showVerifyResult({verified: false, reason: 'Ошибка сети: ' + e.message}, msgId); 
    } finally {
        btn.disabled = false;
        btn.innerText = 'Проверить с файлом';
    }
}
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def root():
    return HTML_PAGE


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
