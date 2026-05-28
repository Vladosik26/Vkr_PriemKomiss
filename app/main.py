from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from .database import engine, Base
from .config import HOST, PORT, DEBUG
from .routers import auth, docs, admin


app = FastAPI(title="Приёмная комиссия - Загрузка документов", version="1.0")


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
app.include_router(admin.router)


@app.get("/api/status")
async def get_status():
    """Get service status"""
    from sqlalchemy.orm import Session
    from .database import get_db
    from .models import User, Document
    
    db = next(get_db())
    try:
        users_count = db.query(User).count()
        documents_count = db.query(Document).count()
    finally:
        db.close()
    
    return {
        "service": "Приёмная комиссия v1.0",
        "users_count": users_count,
        "documents_count": documents_count
    }


# Web interface HTML - Minimalistic design for admissions office
HTML_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Приёмная комиссия | Личный кабинет абитуриента</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
            background: #f8f9fa; 
            color: #333;
            line-height: 1.6;
        }
        .header {
            background: #2c3e50;
            color: white;
            padding: 20px 0;
            border-bottom: 3px solid #3498db;
        }
        .header-content {
            max-width: 900px;
            margin: 0 auto;
            padding: 0 20px;
        }
        .header h1 {
            font-size: 24px;
            font-weight: 500;
            margin-bottom: 5px;
        }
        .header p {
            font-size: 14px;
            opacity: 0.8;
        }
        .container { 
            max-width: 900px; 
            margin: 30px auto; 
            background: #fff; 
            padding: 40px; 
            border-radius: 4px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        .user-info {
            background: #ecf0f1;
            padding: 12px 20px;
            border-radius: 4px;
            margin-bottom: 25px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 14px;
        }
        .user-info a { color: #e74c3c; text-decoration: none; }
        .user-info a:hover { text-decoration: underline; }
        .tabs { 
            display: flex; 
            gap: 0;
            margin-bottom: 30px;
            border-bottom: 2px solid #e0e0e0;
        }
        .tab { 
            padding: 12px 24px; 
            cursor: pointer; 
            background: transparent;
            color: #666;
            border: none;
            font-size: 14px;
            font-weight: 500;
            transition: all 0.2s;
            border-bottom: 2px solid transparent;
            margin-bottom: -2px;
        }
        .tab:hover { color: #2c3e50; }
        .tab.active { 
            color: #3498db;
            border-bottom-color: #3498db;
        }
        .tab.disabled { 
            opacity: 0.5; 
            pointer-events: none;
        }
        .view { display: none; } 
        .view.active { display: block; }
        
        /* Form styles */
        .form-group { margin-bottom: 20px; }
        .form-group label {
            display: block;
            margin-bottom: 6px;
            font-size: 14px;
            font-weight: 500;
            color: #2c3e50;
        }
        .form-row {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
        }
        input[type="text"],
        input[type="password"],
        input[type="file"] { 
            width: 100%; 
            padding: 10px 12px; 
            border: 1px solid #ddd; 
            border-radius: 3px; 
            font-size: 14px;
            transition: border-color 0.2s;
        }
        input:focus {
            outline: none;
            border-color: #3498db;
        }
        .checkbox-group {
            display: flex;
            align-items: flex-start;
            gap: 10px;
            margin: 20px 0;
            padding: 15px;
            background: #f8f9fa;
            border: 1px solid #e0e0e0;
            border-radius: 3px;
        }
        .checkbox-group input[type="checkbox"] {
            margin-top: 3px;
            width: 18px;
            height: 18px;
        }
        .checkbox-group label {
            font-size: 13px;
            color: #555;
            line-height: 1.5;
            cursor: pointer;
        }
        .btn { 
            background: #3498db; 
            color: white; 
            border: none; 
            padding: 12px 24px;
            cursor: pointer; 
            font-weight: 500;
            font-size: 14px;
            border-radius: 3px;
            transition: background 0.2s;
        }
        .btn:hover { background: #2980b9; }
        .btn:disabled { 
            background: #bdc3c7; 
            cursor: not-allowed; 
        }
        .btn-secondary {
            background: #95a5a6;
        }
        .btn-secondary:hover { background: #7f8c8d; }
        .btn-success {
            background: #27ae60;
        }
        .btn-success:hover { background: #219a52; }
        .btn-danger {
            background: #e74c3c;
        }
        .btn-danger:hover { background: #c0392b; }
        .btn-group {
            display: flex;
            gap: 10px;
            margin-top: 20px;
        }
        
        /* Messages */
        .message { 
            padding: 12px 15px; 
            margin-top: 15px; 
            border-radius: 3px; 
            display: none; 
            font-size: 14px;
        }
        .message.success { 
            background: #d4edda; 
            color: #155724; 
            border: 1px solid #c3e6cb; 
        }
        .message.error { 
            background: #f8d7da; 
            color: #721c24; 
            border: 1px solid #f5c6cb; 
        }
        .message.info {
            background: #d1ecf1;
            color: #0c5460;
            border: 1px solid #bee5eb;
        }
        
        /* Document list */
        .doc-list {
            margin-top: 20px;
        }
        .doc-item {
            border: 1px solid #e0e0e0;
            padding: 15px;
            margin-bottom: 10px;
            border-radius: 3px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: #fafafa;
        }
        .doc-info h4 {
            font-size: 14px;
            font-weight: 500;
            margin-bottom: 5px;
            color: #2c3e50;
        }
        .doc-info p {
            font-size: 12px;
            color: #666;
            margin: 2px 0;
        }
        .doc-actions {
            display: flex;
            gap: 8px;
        }
        .btn-sm {
            padding: 6px 12px;
            font-size: 12px;
        }
        
        /* Status badge */
        .status-badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 500;
        }
        .status-pending {
            background: #fff3cd;
            color: #856404;
        }
        .status-active {
            background: #d4edda;
            color: #155724;
        }
        .status-blocked {
            background: #f8d7da;
            color: #721c24;
        }
        
        /* Info box */
        .info-box {
            background: #e8f4fd;
            border-left: 3px solid #3498db;
            padding: 15px;
            margin: 20px 0;
            border-radius: 0 3px 3px 0;
            font-size: 13px;
            color: #555;
        }
        
        /* File upload area */
        .upload-area {
            border: 2px dashed #ddd;
            padding: 30px;
            text-align: center;
            border-radius: 3px;
            margin: 20px 0;
            transition: border-color 0.2s;
        }
        .upload-area:hover {
            border-color: #3498db;
        }
        .upload-area p {
            color: #666;
            margin-bottom: 15px;
        }
        
        /* Hidden class */
        .hidden { display: none !important; }
        
        /* Section title */
        h2 {
            font-size: 18px;
            font-weight: 500;
            color: #2c3e50;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 1px solid #e0e0e0;
        }
        h3 {
            font-size: 16px;
            font-weight: 500;
            color: #2c3e50;
            margin-bottom: 15px;
        }
        
        /* Small text */
        small {
            color: #666;
            font-size: 12px;
        }
        
        /* Consent info */
        .consent-info {
            font-size: 12px;
            color: #666;
            margin-top: 10px;
            padding-left: 28px;
        }
    </style>
</head>
<body>
    <div class="header">
        <div class="header-content">
            <h1>Приёмная комиссия</h1>
            <p>Личный кабинет абитуриента</p>
        </div>
    </div>
    
    <div class="container">
        <div id="user-badge" class="user-info hidden">
            <span>
                <strong id="current-user"></strong>
                <span id="user-status" class="status-badge status-pending" style="margin-left: 10px;"></span>
            </span>
            <a href="#" onclick="logout()">Выйти</a>
        </div>
        
        <div class="tabs">
            <button class="tab active" onclick="showView('auth')" id="tab-auth">Регистрация / Вход</button>
            <button class="tab disabled" onclick="showView('upload')" id="tab-upload">Загрузка документов</button>
            <button class="tab disabled" onclick="showView('consents')" id="tab-consents">Согласия на ПДн</button>
        </div>

        <!-- Registration / Login View -->
        <div id="auth" class="view active">
            <h2>Регистрация нового пользователя</h2>
            
            <div class="form-row">
                <div class="form-group">
                    <label for="surname">Фамилия *</label>
                    <input type="text" id="surname" placeholder="Иванов">
                </div>
                <div class="form-group">
                    <label for="first_name">Имя *</label>
                    <input type="text" id="first_name" placeholder="Иван">
                </div>
            </div>
            
            <div class="form-group">
                <label for="patronymic">Отчество</label>
                <input type="text" id="patronymic" placeholder="Иванович">
            </div>
            
            <h3>Паспортные данные</h3>
            <div class="form-row">
                <div class="form-group">
                    <label for="passport_series">Серия паспорта *</label>
                    <input type="text" id="passport_series" placeholder="1234" maxlength="4">
                </div>
                <div class="form-group">
                    <label for="passport_number">Номер паспорта *</label>
                    <input type="text" id="passport_number" placeholder="567890" maxlength="6">
                </div>
            </div>
            
            <div class="form-group">
                <label for="password">Пароль *</label>
                <input type="password" id="password" placeholder="Минимум 8 символов">
                <small>Пароль должен содержать не менее 8 символов</small>
            </div>
            
            <div class="checkbox-group">
                <input type="checkbox" id="consent_accepted">
                <label for="consent_accepted">
                    Я даю согласие на обработку моих персональных данных в соответствии с Федеральным законом от 27.07.2006 № 152-ФЗ «О персональных данных». 
                    Я подтверждаю, что ознакомлен(а) с политикой обработки персональных данных и принимаю её условия.
                </label>
            </div>
            <p class="consent-info">
                Ваши паспортные данные будут зашифрованы и храниться в соответствии с требованиями безопасности.
            </p>
            
            <div class="btn-group">
                <button class="btn btn-success" onclick="register()">Зарегистрироваться</button>
            </div>
            <div id="res-register" class="message"></div>
            
            <div class="info-box" style="margin-top: 25px;">
                <strong>Важно:</strong> После регистрации ваш аккаунт должен быть подтверждён администратором приёмной комиссии. 
                О статусе подтверждения вы узнаете при попытке входа в систему.
            </div>
            
            <h2 style="margin-top: 30px;">Вход в систему</h2>
            
            <div class="form-row">
                <div class="form-group">
                    <label for="login_surname">Фамилия *</label>
                    <input type="text" id="login_surname" placeholder="Иванов">
                </div>
                <div class="form-group">
                    <label for="login_passport_series">Серия паспорта *</label>
                    <input type="text" id="login_passport_series" placeholder="1234" maxlength="4">
                </div>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label for="login_passport_number">Номер паспорта *</label>
                    <input type="text" id="login_passport_number" placeholder="567890" maxlength="6">
                </div>
                <div class="form-group">
                    <label for="login_password">Пароль *</label>
                    <input type="password" id="login_password" placeholder="Ваш пароль">
                </div>
            </div>
            
            <div class="btn-group">
                <button class="btn" onclick="login()">Войти</button>
            </div>
            <div id="res-login" class="message"></div>
        </div>

        <!-- Upload Documents View -->
        <div id="upload" class="view">
            <h2>Загрузка документов</h2>
            
            <div id="account-status-message" class="info-box">
                Ваш аккаунт активен. Вы можете загружать документы в формате PDF.
            </div>
            
            <div class="upload-area">
                <p>Выберите один или несколько PDF файлов для загрузки</p>
                <input type="file" id="files-upload" accept="application/pdf" multiple>
            </div>
            
            <div class="form-group">
                <label for="upload_comment">Комментарий (необязательно)</label>
                <input type="text" id="upload_comment" placeholder="Например: Копия диплома">
            </div>
            
            <div class="btn-group">
                <button class="btn btn-success" onclick="uploadFiles()">Загрузить файлы</button>
            </div>
            <div id="res-upload" class="message"></div>
            
            <h3 style="margin-top: 30px;">Мои документы</h3>
            <div id="doc-list" class="doc-list">
                <p style="color: #666; text-align: center;">Загрузка списка документов...</p>
            </div>
        </div>

        <!-- Consents View -->
        <div id="consents" class="view">
            <h2>Согласия на обработку персональных данных</h2>
            
            <div id="consents-list">
                <p style="color: #666; text-align: center;">Загрузка информации о согласиях...</p>
            </div>
            
            <div class="info-box" style="margin-top: 25px;">
                <strong>Отзыв согласия:</strong> В соответствии со ст. 9 Федерального закона № 152-ФЗ, 
                вы имеете право отозвать согласие на обработку персональных данных. 
                Для отзыва согласия необходимо подтвердить действие паролем.
            </div>
            
            <h3 style="margin-top: 25px;">Отзыв согласия на обработку ПДн</h3>
            <div class="form-group">
                <label for="revoke_password">Подтверждение паролем *</label>
                <input type="password" id="revoke_password" placeholder="Введите ваш пароль">
            </div>
            <div class="btn-group">
                <button class="btn btn-danger" onclick="revokeConsent()">Отозвать согласие</button>
            </div>
            <div id="res-revoke" class="message"></div>
        </div>
    </div>

    <script>
        let TOKEN = localStorage.getItem('admission_token') || null;
        let USER = JSON.parse(localStorage.getItem('admission_user') || 'null');

        if (TOKEN && USER) {
            setLoggedIn(USER);
        }

        function showView(viewId) {
            document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.getElementById(viewId).classList.add('active');
            
            const tabMap = {'auth': 'tab-auth', 'upload': 'tab-upload', 'consents': 'tab-consents'};
            if (tabMap[viewId]) {
                document.getElementById(tabMap[viewId]).classList.add('active');
            }
            
            if (viewId === 'upload' && TOKEN) {
                loadDocuments();
            }
            if (viewId === 'consents' && TOKEN) {
                loadConsents();
            }
        }

        function setLoggedIn(userData) {
            USER = userData;
            TOKEN = localStorage.getItem('admission_token');
            
            const fullName = USER.surname + ' ' + USER.first_name + (USER.patronymic ? ' ' + USER.patronymic : '');
            document.getElementById('current-user').innerText = fullName;
            
            const statusEl = document.getElementById('user-status');
            const statusText = {
                'pending': 'Ожидает подтверждения',
                'active': 'Активен',
                'blocked': 'Заблокирован'
            };
            statusEl.innerText = statusText[USER.status] || USER.status;
            statusEl.className = 'status-badge status-' + USER.status;
            
            document.getElementById('user-badge').classList.remove('hidden');
            
            // Enable tabs only if account is active
            if (USER.status === 'active') {
                document.getElementById('tab-upload').classList.remove('disabled');
                document.getElementById('tab-upload').style.pointerEvents = 'auto';
                document.getElementById('tab-consents').classList.remove('disabled');
                document.getElementById('tab-consents').style.pointerEvents = 'auto';
                showView('upload');
            } else {
                document.getElementById('account-status-message').innerHTML = 
                    '<strong>Внимание:</strong> Ваш аккаунт ещё не подтверждён администратором. ' +
                    'После подтверждения вы сможете загружать документы.';
            }
        }

        function logout() {
            localStorage.removeItem('admission_token');
            localStorage.removeItem('admission_user');
            TOKEN = null;
            USER = null;
            location.reload();
        }

        async function api(url, data, method = 'POST', isFile = false) {
            const headers = {};
            if (TOKEN) headers['X-Token'] = TOKEN;
            
            let body = null;
            if (method === 'POST') {
                if (isFile) {
                    body = data;
                } else {
                    const fd = new FormData();
                    for (let key in data) {
                        if (data[key] !== undefined && data[key] !== null) {
                            fd.append(key, data[key]);
                        }
                    }
                    body = fd;
                }
            }
            
            const res = await fetch(url, {method, headers, body});
            const ct = res.headers.get('content-type');
            
            if (ct && (ct.includes('image') || ct.includes('zip') || ct.includes('pdf'))) {
                return {ok: true, blob: await res.blob()};
            }
            
            try {
                return await res.json();
            } catch {
                return {status: 'error', message: 'Ошибка сервера'};
            }
        }

        function showMessage(elementId, success, text) {
            const el = document.getElementById(elementId);
            el.style.display = 'block';
            el.className = 'message ' + (success ? 'success' : 'error');
            el.innerText = text;
        }

        async function register() {
            const surname = document.getElementById('surname').value.trim();
            const first_name = document.getElementById('first_name').value.trim();
            const patronymic = document.getElementById('patronymic').value.trim();
            const passport_series = document.getElementById('passport_series').value.trim();
            const passport_number = document.getElementById('passport_number').value.trim();
            const password = document.getElementById('password').value;
            const consent_accepted = document.getElementById('consent_accepted').checked;
            
            if (!surname || !first_name || !passport_series || !passport_number || !password) {
                alert('Заполните все обязательные поля');
                return;
            }
            
            if (!consent_accepted) {
                alert('Необходимо дать согласие на обработку персональных данных');
                return;
            }
            
            const btn = event.target;
            btn.disabled = true;
            btn.innerText = 'Регистрация...';
            
            try {
                const r = await api('/api/register', {
                    surname, first_name, patronymic, passport_series, passport_number, password, consent_accepted
                }, 'POST', false);
                
                if (r.status === 'success' || r.message) {
                    showMessage('res-register', true, 'Регистрация успешна! Теперь войдите в систему.');
                    // Clear form
                    document.getElementById('surname').value = '';
                    document.getElementById('first_name').value = '';
                    document.getElementById('patronymic').value = '';
                    document.getElementById('passport_series').value = '';
                    document.getElementById('passport_number').value = '';
                    document.getElementById('password').value = '';
                    document.getElementById('consent_accepted').checked = false;
                } else {
                    showMessage('res-register', false, r.detail || r.message || 'Ошибка регистрации');
                }
            } catch(e) {
                showMessage('res-register', false, 'Ошибка сети: ' + e.message);
            } finally {
                btn.disabled = false;
                btn.innerText = 'Зарегистрироваться';
            }
        }

        async function login() {
            const surname = document.getElementById('login_surname').value.trim();
            const passport_series = document.getElementById('login_passport_series').value.trim();
            const passport_number = document.getElementById('login_passport_number').value.trim();
            const password = document.getElementById('login_password').value;
            
            if (!surname || !passport_series || !passport_number || !password) {
                alert('Заполните все поля для входа');
                return;
            }
            
            const btn = event.target;
            btn.disabled = true;
            btn.innerText = 'Вход...';
            
            try {
                const r = await api('/api/login', {
                    surname, passport_series, passport_number, password
                }, 'POST', false);
                
                if (r.status === 'success') {
                    localStorage.setItem('admission_token', r.token);
                    // Fetch user info
                    const headers = {'X-Token': r.token};
                    const userRes = await fetch('/api/me', {headers});
                    const userData = await userRes.json();
                    localStorage.setItem('admission_user', JSON.stringify(userData));
                    setLoggedIn(userData);
                } else {
                    showMessage('res-login', false, r.detail || r.message || 'Ошибка входа');
                }
            } catch(e) {
                showMessage('res-login', false, 'Ошибка сети: ' + e.message);
            } finally {
                btn.disabled = false;
                btn.innerText = 'Войти';
            }
        }

        async function uploadFiles() {
            const files = document.getElementById('files-upload').files;
            const comment = document.getElementById('upload_comment').value || '';
            
            if (files.length === 0) {
                alert('Выберите хотя бы один файл для загрузки');
                return;
            }
            
            const btn = event.target;
            btn.disabled = true;
            btn.innerText = 'Загрузка...';
            
            let uploadedCount = 0;
            let failedCount = 0;
            
            for (let i = 0; i < files.length; i++) {
                const file = files[i];
                
                if (!file.name.endsWith('.pdf')) {
                    failedCount++;
                    continue;
                }
                
                const fd = new FormData();
                fd.append('file', file);
                fd.append('comment', comment);
                
                try {
                    const r = await api('/api/docs/upload', fd, 'POST', true);
                    if (r.status === 'success' || r.document_id) {
                        uploadedCount++;
                    } else {
                        failedCount++;
                    }
                } catch(e) {
                    failedCount++;
                }
            }
            
            const msg = uploadedCount > 0 
                ? 'Успешно загружено файлов: ' + uploadedCount 
                : 'Не удалось загрузить файлы';
            
            showMessage('res-upload', uploadedCount > 0, msg);
            
            if (uploadedCount > 0) {
                loadDocuments();
                document.getElementById('files-upload').value = '';
                document.getElementById('upload_comment').value = '';
            }
            
            btn.disabled = false;
            btn.innerText = 'Загрузить файлы';
        }

        async function loadDocuments() {
            if (!TOKEN) return;
            
            try {
                const headers = {'X-Token': TOKEN};
                const res = await fetch('/api/docs/', {headers});
                const docs = await res.json();
                
                const list = document.getElementById('doc-list');
                
                if (!docs || docs.length === 0) {
                    list.innerHTML = '<p style="color: #666; text-align: center;">У вас пока нет загруженных документов</p>';
                    return;
                }
                
                list.innerHTML = docs.map(doc => {
                    const date = new Date(doc.uploaded_at).toLocaleDateString('ru-RU');
                    const size = (doc.file_size / 1024).toFixed(1) + ' КБ';
                    return `
                        <div class="doc-item">
                            <div class="doc-info">
                                <h4>${doc.original_filename}</h4>
                                <p>Загружен: ${date} | Размер: ${size}</p>
                                ${doc.comment ? '<p>Комментарий: ' + doc.comment + '</p>' : ''}
                            </div>
                            <div class="doc-actions">
                                <button class="btn btn-sm" onclick="downloadDoc(${doc.id})">Скачать</button>
                                <button class="btn btn-sm btn-danger" onclick="deleteDoc(${doc.id})">Удалить</button>
                            </div>
                        </div>
                    `;
                }).join('');
            } catch (e) {
                document.getElementById('doc-list').innerHTML = '<p style="color: red; text-align: center;">Ошибка загрузки списка документов</p>';
            }
        }

        async function downloadDoc(id) {
            window.location.href = '/api/docs/' + id + '?token=' + TOKEN;
        }

        async function deleteDoc(id) {
            if (!confirm('Вы уверены, что хотите удалить этот документ?')) return;
            
            try {
                const headers = {'X-Token': TOKEN};
                const res = await fetch('/api/docs/' + id, {method: 'DELETE', headers});
                const r = await res.json();
                
                if (r.status === 'success') {
                    loadDocuments();
                } else {
                    alert('Ошибка удаления: ' + (r.detail || r.message));
                }
            } catch (e) {
                alert('Ошибка сети: ' + e.message);
            }
        }

        async function loadConsents() {
            if (!TOKEN) return;
            
            try {
                const headers = {'X-Token': TOKEN};
                const res = await fetch('/api/consents', {headers});
                const consents = await res.json();
                
                const list = document.getElementById('consents-list');
                
                if (!consents || consents.length === 0) {
                    list.innerHTML = '<p style="color: #666; text-align: center;">Информация о согласиях недоступна</p>';
                    return;
                }
                
                list.innerHTML = consents.map(c => {
                    const grantedDate = new Date(c.granted_at).toLocaleString('ru-RU');
                    const revokedDate = c.revoked_at ? new Date(c.revoked_at).toLocaleString('ru-RU') : 'Не отозвано';
                    const statusHtml = c.is_active 
                        ? '<span class="status-badge status-active">Действует</span>'
                        : '<span class="status-badge status-blocked">Отозвано</span>';
                    
                    return `
                        <div class="doc-item">
                            <div class="doc-info">
                                <h4>Версия согласия: ${c.consent_version}</h4>
                                <p>Дата предоставления: ${grantedDate}</p>
                                <p>Дата отзыва: ${revokedDate}</p>
                            </div>
                            <div>${statusHtml}</div>
                        </div>
                    `;
                }).join('');
            } catch (e) {
                document.getElementById('consents-list').innerHTML = '<p style="color: red; text-align: center;">Ошибка загрузки информации о согласиях</p>';
            }
        }

        async function revokeConsent() {
            const password = document.getElementById('revoke_password').value;
            
            if (!password) {
                alert('Введите пароль для подтверждения отзыва согласия');
                return;
            }
            
            if (!confirm('Вы уверены, что хотите отозвать согласие на обработку персональных данных? Это действие заблокирует доступ к вашему аккаунту.')) {
                return;
            }
            
            const btn = event.target;
            btn.disabled = true;
            btn.innerText = 'Отзыв...';
            
            try {
                const r = await api('/api/consent/revoke', {password}, 'POST', false);
                
                if (r.status === 'success') {
                    showMessage('res-revoke', true, 'Согласие на обработку персональных данных отозвано');
                    document.getElementById('revoke_password').value = '';
                    loadConsents();
                } else {
                    showMessage('res-revoke', false, r.detail || r.message || 'Ошибка отзыва согласия');
                }
            } catch (e) {
                showMessage('res-revoke', false, 'Ошибка сети: ' + e.message);
            } finally {
                btn.disabled = false;
                btn.innerText = 'Отозвать согласие';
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
