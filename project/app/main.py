# -*- coding: utf-8 -*-
"""
Точка входа FastAPI приложения
PDF Crypto-Stego Service v2.1
Ключевая особенность: гибридное шифрование ECC + ChaCha20 (без AES!)
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from app.config import get_settings
from app.database import init_db, engine
from app.routers import auth, docs

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    # Startup: инициализация БД
    await init_db()
    yield
    # Shutdown: закрытие соединений
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## PDF Crypto-Stego Service 🔐

Защищённая передача документов с использованием:

### Криптография
- **ECC (secp256r1)** - эллиптическая криптография для асимметричного шифрования
- **ChaCha20** - современный потоковый шифр для симметричного шифрования
- **ECDH** - обмен ключами Диффи-Хеллмана на эллиптических кривых
- **ECDSA** - цифровая подпись на эллиптических кривых
- **HKDF-SHA256** - деривация ключей

### Стеганография
- **LSB (Least Significant Bit)** - внедрение данных в младшие биты изображения

### Особенности
- Гибридное шифрование: ECC + ChaCha20 (НЕ AES!)
- Оригинал PDF шифруется для получателя
- Метаданные и подпись прячутся в стего-сертификате
- Проверка целостности файла по SHA-256 хешу
    """,
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В production укажите конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключаем роутеры
app.include_router(auth.router)
app.include_router(docs.router)


@app.get("/", response_class=HTMLResponse)
async def root():
    """Веб-интерфейс сервиса"""
    return HTMLResponse(content=get_html_page())


def get_html_page() -> str:
    """Возвращает HTML страницу веб-интерфейса"""
    return """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>PDF Crypto-Stego Service</title>
    <style>
        body { font-family: system-ui, -apple-system, sans-serif; background: #f5f7fa; margin: 0; padding: 20px; }
        .container { max-width: 900px; margin: 0 auto; background: #fff; padding: 30px; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.08); }
        h1 { text-align: center; color: #2c3e50; margin-bottom: 10px; }
        .subtitle { text-align: center; color: #7f8c8d; margin-bottom: 25px; font-size: 14px; }
        .crypto-badge { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 8px 16px; border-radius: 20px; display: inline-block; margin: 10px auto; font-size: 13px; }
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
        .algo-list { list-style: none; padding: 0; }
        .algo-list li { padding: 4px 0; }
        .algo-list li:before { content: "✓ "; color: #27ae60; font-weight: bold; }
    </style>
</head>
<body>
<div class="container">
    <h1>🔐 PDF Crypto-Stego</h1>
    <p class="subtitle">Защищённая передача документов с крипто-стеганографией</p>
    
    <div style="text-align:center">
        <span class="crypto-badge">🔑 ECC secp256r1 + ChaCha20 (гибридное шифрование)</span>
    </div>
    
    <div id="user-badge" class="hidden">👤 <span id="current-user"></span> | <a href="#" onclick="logout()" style="color:#e74c3c">Выйти</a></div>
    
    <div class="tabs">
        <div class="tab active" onclick="showView('auth', event)">Авторизация</div>
        <div class="tab" onclick="showView('send', event)" id="tab-send" style="opacity:0.5; pointer-events:none">Отправить PDF</div>
        <div class="tab" onclick="showView('inbox', event)" id="tab-inbox" style="opacity:0.5; pointer-events:none">Входящие</div>
        <div class="tab" onclick="showView('about', event)">О технологии</div>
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
        <h3>📄 Отправить защищённый PDF</h3>
        <input type="text" id="recipient" placeholder="Имя получателя">
        <input type="text" id="comment" placeholder="Комментарий (необязательно)">
        <input type="file" id="file-send" accept="application/pdf">
        <small>Поддерживаются только PDF-файлы</small>
        <button onclick="sendFile()">Отправить</button>
        <div id="res-send" class="res"></div>
        
        <details>
            <summary>ℹ️ Как это работает?</summary>
            <div class="info-box">
                <ol style="font-size:13px; color:#555; padding-left:20px; margin:0;">
                    <li>Ваш PDF хэшируется (SHA-256) и подписывается вашей ЭЦП (ECDSA)</li>
                    <li>Документ шифруется <b>ECC + ChaCha20</b> ключом получателя</li>
                    <li>Метаданные прячутся в изображении первой страницы (LSB стеганография)</li>
                    <li>Получатель скачивает архив: <b>оригинальный PDF + сертификат</b></li>
                    <li>Сертификат используется для проверки подлинности</li>
                </ol>
            </div>
        </details>
    </div>

    <div id="inbox" class="view">
        <h3>📥 Входящие сообщения</h3>
        <div id="msg-list">Загрузка...</div>
        <div id="res-verify" class="res"></div>
    </div>
    
    <div id="about" class="view">
        <h3>🔐 О технологии шифрования</h3>
        <div class="info-box">
            <h4>Гибридное шифрование ECC + ChaCha20</h4>
            <p>В отличие от традиционных схем с AES, этот сервис использует современную комбинацию:</p>
            <ul class="algo-list">
                <li><b>ECDH (secp256r1)</b> - обмен ключами на эллиптических кривых</li>
                <li><b>HKDF-SHA256</b> - безопасная деривация симметричного ключа</li>
                <li><b>ChaCha20</b> - быстрый потоковый шифр (альтернатива AES-256)</li>
                <li><b>ECDSA</b> - цифровая подпись для аутентификации</li>
            </ul>
            <p style="margin-top:10px"><small>⚠️ Никакого AES! Только ECC + ChaCha20.</small></p>
        </div>
        
        <h4>Статус сервиса</h4>
        <div id="status-info">Загрузка...</div>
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
    if (id === 'about') loadStatus();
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
    const headers = {'Content-Type': isFile ? undefined : 'application/json'};
    if (TOKEN) headers['Authorization'] = 'Bearer ' + TOKEN;
    let body = null;
    if (method === 'POST') {
        if (isFile) { 
            delete headers['Content-Type'];
            body = data; 
        }
        else {
            body = JSON.stringify(data);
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
    const r = await api('/api/register', {user_id: uid, password: pwd});
    const d = document.getElementById('res-auth'); d.style.display = 'block';
    if (r.status === 'success') { d.className = 'res ok'; d.innerText = '✅ Регистрация успешна! Теперь войдите.'; }
    else { d.className = 'res err'; d.innerText = '❌ ' + (r.detail || r.message || 'Ошибка'); }
}

async function login() {
    const uid = document.getElementById('uid').value.trim();
    const pwd = document.getElementById('pwd').value.trim();
    if (!uid || !pwd) return alert('Введите имя пользователя и пароль');
    const r = await api('/api/login', {user_id: uid, password: pwd});
    const d = document.getElementById('res-auth'); d.style.display = 'block';
    if (r.status === 'success') {
        localStorage.setItem('stego_token', r.token);
        localStorage.setItem('stego_user', r.user_id);
        setLoggedIn(r.user_id);
    } else { d.className = 'res err'; d.innerText = '❌ ' + (r.detail || r.message || 'Ошибка'); }
}

async function sendFile() {
    const recipient = document.getElementById('recipient').value.trim();
    const comment = document.getElementById('comment').value || '';
    const file = document.getElementById('file-send').files[0];
    
    if (!recipient || !file) return alert('Укажите получателя и выберите PDF-файл');
    if (file.type !== 'application/pdf' && !file.name.endsWith('.pdf')) return alert('Пожалуйста, выберите файл в формате PDF');
    
    const fd = new FormData();
    fd.append('recipient', recipient); 
    fd.append('comment', comment); 
    fd.append('file', file);
    
    const btn = event.target;
    const originalText = btn.innerText;
    btn.disabled = true;
    btn.innerText = 'Обработка...';
    
    try {
        const headers = {'Authorization': 'Bearer ' + TOKEN};
        const res = await fetch('/api/send', {method: 'POST', headers, body: fd});
        const r = await res.json();
        const d = document.getElementById('res-send'); 
        d.style.display = 'block';
        
        if (r.status === 'success') { 
            d.className = 'res ok'; 
            d.innerHTML = `✅ Файл отправлен!<br><b>ID:</b> ${r.message_id}<br><b>Файл:</b> ${r.pdf_info.filename}<br><b>Хеш:</b> <code>${r.pdf_info.hash}</code><br><small>Получатель скачает архив с документом и сертификатом</small>`;
        } else { 
            d.className = 'res err'; 
            d.innerText = '❌ ' + (r.detail || r.message || 'Ошибка'); 
        }
    } catch(e) {
        document.getElementById('res-send').className = 'res err';
        document.getElementById('res-send').innerText = '❌ Ошибка сети: ' + e.message;
    } finally {
        btn.disabled = false;
        btn.innerText = originalText;
    }
}

async function loadInbox() {
    if (!TOKEN) return;
    const headers = {'Authorization': 'Bearer ' + TOKEN};
    try {
        const res = await fetch('/api/inbox', {method: 'GET', headers});
        const r = await res.json();
        const list = document.getElementById('msg-list');
        if (!r.messages || r.messages.length === 0) { list.innerHTML = '<p style="text-align:center;color:#777">Нет входящих сообщений</p>'; return; }
        list.innerHTML = r.messages.map(m => `
            <div class="msg-card">
                <div>
                    <b>📄 ${m.filename}</b><br>
                    <small>От: ${m.from}</small><br>
                    <small>${m.timestamp ? new Date(m.timestamp*1000).toLocaleString() : '-'}</small><br>
                    ${m.comment ? `<small>💬 ${m.comment}</small>` : ''}
                </div>
                <div style="text-align:right">
                    <button class="btn-sm" style="background:#8e44ad;margin-top:5px" onclick="verify(${m.id})">🔍 Проверить</button>
                </div>
            </div>
        `).join('');
    } catch (e) { document.getElementById('msg-list').innerHTML = '<p style="color:red">Ошибка: ' + e.message + '</p>'; }
}

async function verify(id) {
    const headers = {'Authorization': 'Bearer ' + TOKEN};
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
    
    if (r.file_integrity === 'OK - файл не изменялся') {
        d.className = 'res ok';
        d.innerHTML = `<b>✅ Файл прошёл проверку!</b><br>Файл: <b>${r.filename}</b><br>Хеш совпадает.`;
    } else if (r.file_integrity === 'FAIL - хеш файла не совпадает') {
        d.className = 'res err';
        d.innerText = '❌ ' + (r.reason || 'Хеш файла не совпадает');
    } else {
        d.className = 'res ok';
        d.innerHTML = `<b>ℹ️ Информация о сообщении</b><br>ID: ${r.message_id}<br>Файл: ${r.filename}<br>Хеш: <code>${r.original_hash}</code><br><br><small>${r.warning || 'Загрузите оригинальный PDF для проверки целостности'}</small>`;
        if (!r.file_integrity) {
            d.innerHTML += `<br><br><input type="file" id="verify-pdf-${msgId}" accept="application/pdf" style="margin:5px 0"><br><button class="btn-sm" onclick="verifyWithFile(${msgId})">Проверить с файлом</button>`;
        }
    }
}

async function verifyWithFile(msgId) {
    const pdfFile = document.getElementById('verify-pdf-' + msgId).files[0];
    if (!pdfFile) return alert('Выберите файл для проверки');
    
    const headers = {'Authorization': 'Bearer ' + TOKEN};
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

async function loadStatus() {
    try {
        const res = await fetch('/api/status');
        const r = await res.json();
        document.getElementById('status-info').innerHTML = `
            <div style="background:#f8f9fa; padding:15px; border-radius:8px; font-size:14px">
                <p><b>Сервис:</b> ${r.service}</p>
                <p><b>Пользователей:</b> ${r.users}</p>
                <p><b>Сообщений:</b> ${r.messages}</p>
                <p><b>ECC кривая:</b> <code>${r.ecc_curve}</code></p>
                <p><b>Стеганография:</b> ${r.stego_method}</p>
                <p><b>Шифрование:</b> <code>${r.pdf_encryption}</code></p>
                <p><b>Макс. размер данных:</b> ${r.max_payload_kb} KB</p>
            </div>
        `;
    } catch (e) {
        document.getElementById('status-info').innerHTML = '<p style="color:red">Ошибка загрузки статуса</p>';
    }
}
</script>
</body>
</html>
"""


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
