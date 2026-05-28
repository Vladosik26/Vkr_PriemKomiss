# -*- coding: utf-8 -*-
"""
Точка входа FastAPI приложения
Сервис приёмной комиссии для загрузки документов абитуриентов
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
    title="Приёмная комиссия - Загрузка документов",
    version="1.0.0",
    description="""
## Сервис приёмной комиссии

Система для регистрации и загрузки документов абитуриентами.

### Возможности
- Регистрация абитуриентов с паспортными данными
- Согласие на обработку персональных данных (152-ФЗ)
- Подтверждение аккаунтов администратором
- Загрузка PDF документов
- Шифрование паспортных данных (AES-256)
- Отзыв согласия на обработку ПДн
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
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Приёмная комиссия | Загрузка документов</title>
    <style>
        * { box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f8f9fa; margin: 0; padding: 0; }
        .header { background: #2c3e50; color: white; padding: 20px 0; text-align: center; }
        .header h1 { margin: 0; font-size: 24px; font-weight: 500; }
        .header p { margin: 8px 0 0; opacity: 0.8; font-size: 14px; }
        .container { max-width: 1000px; margin: 30px auto; background: #fff; padding: 40px; border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
        .section-title { color: #2c3e50; font-size: 18px; font-weight: 500; margin-bottom: 20px; padding-bottom: 10px; border-bottom: 2px solid #3498db; }
        .tabs { display: flex; gap: 0; margin-bottom: 30px; border-bottom: 2px solid #e0e0e0; }
        .tab { padding: 12px 24px; cursor: pointer; border: none; background: transparent; color: #666; font-size: 14px; transition: 0.2s; border-bottom: 2px solid transparent; margin-bottom: -2px; }
        .tab:hover { color: #3498db; }
        .tab.active { color: #3498db; border-bottom-color: #3498db; font-weight: 500; }
        .view { display: none; } .view.active { display: block; }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; color: #2c3e50; font-size: 14px; margin-bottom: 6px; font-weight: 500; }
        .form-row { display: flex; gap: 15px; }
        .form-row .form-group { flex: 1; }
        input[type="text"], input[type="password"], input[type="email"] { width: 100%; padding: 10px 12px; border: 1px solid #ddd; border-radius: 3px; font-size: 14px; transition: border-color 0.2s; }
        input:focus { outline: none; border-color: #3498db; }
        .checkbox-group { display: flex; align-items: flex-start; gap: 10px; margin: 15px 0; padding: 15px; background: #f8f9fa; border-radius: 3px; }
        .checkbox-group input[type="checkbox"] { margin-top: 3px; flex-shrink: 0; }
        .checkbox-group label { font-size: 13px; color: #555; line-height: 1.5; cursor: pointer; }
        .consent-text { font-size: 12px; color: #666; background: #fff; padding: 10px; border: 1px solid #e0e0e0; border-radius: 3px; margin-top: 8px; max-height: 150px; overflow-y: auto; }
        button { background: #3498db; color: white; border: none; padding: 12px 24px; border-radius: 3px; cursor: pointer; font-size: 14px; font-weight: 500; transition: background 0.2s; }
        button:hover { background: #2980b9; }
        button:disabled { background: #bdc3c7; cursor: not-allowed; }
        button.secondary { background: #95a5a6; }
        button.secondary:hover { background: #7f8c8d; }
        button.danger { background: #e74c3c; }
        button.danger:hover { background: #c0392b; }
        .alert { padding: 12px 15px; border-radius: 3px; margin-bottom: 20px; font-size: 14px; }
        .alert-success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .alert-error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
        .alert-info { background: #d1ecf1; color: #0c5460; border: 1px solid #bee5eb; }
        .user-info { background: #f8f9fa; padding: 15px; border-radius: 3px; margin-bottom: 20px; }
        .user-info p { margin: 5px 0; font-size: 14px; }
        .status-badge { display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 500; }
        .status-pending { background: #fff3cd; color: #856404; }
        .status-active { background: #d4edda; color: #155724; }
        .status-blocked { background: #f8d7da; color: #721c24; }
        .file-upload { border: 2px dashed #ddd; padding: 30px; text-align: center; border-radius: 3px; cursor: pointer; transition: border-color 0.2s; }
        .file-upload:hover { border-color: #3498db; }
        .file-upload input { display: none; }
        .document-list { margin-top: 20px; }
        .document-item { display: flex; justify-content: space-between; align-items: center; padding: 12px; border: 1px solid #e0e0e0; border-radius: 3px; margin-bottom: 10px; }
        .document-item .doc-info { flex: 1; }
        .document-item .doc-name { font-weight: 500; color: #2c3e50; }
        .document-item .doc-meta { font-size: 12px; color: #666; margin-top: 4px; }
        .admin-panel { background: #fff3cd; border: 1px solid #ffc107; padding: 20px; border-radius: 3px; margin-bottom: 20px; }
        .user-table { width: 100%; border-collapse: collapse; margin-top: 15px; }
        .user-table th, .user-table td { padding: 10px; text-align: left; border-bottom: 1px solid #e0e0e0; font-size: 14px; }
        .user-table th { background: #f8f9fa; font-weight: 500; color: #2c3e50; }
        .action-buttons { display: flex; gap: 8px; }
        .action-buttons button { padding: 6px 12px; font-size: 12px; }
        .hidden { display: none !important; }
    </style>
</head>
<body>
    <div class="header">
        <h1>ПРИЁМНАЯ КОМИССИЯ</h1>
        <p>Система загрузки документов абитуриентов</p>
    </div>
    
    <div class="container">
        <div id="auth-view" class="view active">
            <h2 class="section-title">Авторизация</h2>
            
            <div id="auth-alert"></div>
            
            <div class="tabs">
                <div class="tab active" onclick="showAuthTab('login')">Вход</div>
                <div class="tab" onclick="showAuthTab('register')">Регистрация</div>
            </div>
            
            <!-- Форма входа -->
            <div id="login-form">
                <div class="form-row">
                    <div class="form-group">
                        <label>Фамилия</label>
                        <input type="text" id="login-last-name" placeholder="Иванов">
                    </div>
                </div>
                <div class="form-row">
                    <div class="form-group">
                        <label>Серия паспорта</label>
                        <input type="text" id="login-passport-series" placeholder="1234" maxlength="4">
                    </div>
                    <div class="form-group">
                        <label>Номер паспорта</label>
                        <input type="text" id="login-passport-number" placeholder="567890" maxlength="6">
                    </div>
                </div>
                <div class="form-group">
                    <label>Пароль</label>
                    <input type="password" id="login-password" placeholder="Ваш пароль">
                </div>
                <button onclick="login()">Войти</button>
            </div>
            
            <!-- Форма регистрации -->
            <div id="register-form" class="hidden">
                <div class="form-group">
                    <label>Логин (для входа в систему)</label>
                    <input type="text" id="reg-user-id" placeholder="ivanov2024">
                </div>
                <div class="form-row">
                    <div class="form-group">
                        <label>Фамилия</label>
                        <input type="text" id="reg-last-name" placeholder="Иванов">
                    </div>
                    <div class="form-group">
                        <label>Имя</label>
                        <input type="text" id="reg-first-name" placeholder="Иван">
                    </div>
                    <div class="form-group">
                        <label>Отчество</label>
                        <input type="text" id="reg-middle-name" placeholder="Иванович">
                    </div>
                </div>
                <div class="form-row">
                    <div class="form-group">
                        <label>Серия паспорта</label>
                        <input type="text" id="reg-passport-series" placeholder="1234" maxlength="4">
                    </div>
                    <div class="form-group">
                        <label>Номер паспорта</label>
                        <input type="text" id="reg-passport-number" placeholder="567890" maxlength="6">
                    </div>
                </div>
                <div class="form-group">
                    <label>Пароль</label>
                    <input type="password" id="reg-password" placeholder="Не менее 6 символов">
                </div>
                
                <div class="checkbox-group">
                    <input type="checkbox" id="reg-consent-checkbox" onchange="toggleConsent()">
                    <label for="reg-consent-checkbox">
                        Я даю согласие на обработку моих персональных данных в соответствии с Федеральным законом № 152-ФЗ «О персональных данных»
                        <div id="consent-text-block" class="consent-text hidden">
                            <strong>СОГЛАСИЕ НА ОБРАБОТКУ ПЕРСОНАЛЬНЫХ ДАННЫХ</strong><br><br>
                            Я, субъект персональных данных, в соответствии с Федеральным законом от 27.07.2006 № 152-ФЗ «О персональных данных», даю своё согласие оператору на обработку моих персональных данных, включая:<br>
                            • Фамилию, имя, отчество;<br>
                            • Паспортные данные (серия и номер);<br>
                            • Иные данные, предоставленные при регистрации.<br><br>
                            Обработка осуществляется в целях:<br>
                            • Регистрации в системе приёмной комиссии;<br>
                            • Загрузки и хранения документов;<br>
                            • Обеспечения доступа к сервису.<br><br>
                            Согласие действует до момента его отзыва. Я имею право отозвать согласие путём направления письменного заявления оператору.
                        </div>
                    </label>
                </div>
                
                <button onclick="register()" id="reg-submit-btn" disabled>Зарегистрироваться</button>
            </div>
        </div>
        
        <div id="main-view" class="view">
            <div class="user-info">
                <p><strong>Пользователь:</strong> <span id="user-fullname"></span></p>
                <p><strong>Логин:</strong> <span id="user-login"></span></p>
                <p><strong>Статус:</strong> <span id="user-status" class="status-badge"></span></p>
                <button class="secondary" onclick="logout()" style="margin-top: 10px;">Выйти</button>
            </div>
            
            <div id="pending-message" class="alert alert-info hidden">
                Ваш аккаунт ожидает подтверждения администратором. После подтверждения вы сможете загружать документы.
            </div>
            
            <div id="active-user-content">
                <h2 class="section-title">Загрузка документов</h2>
                
                <div class="form-group">
                    <label>Выберите PDF файлы для загрузки</label>
                    <div class="file-upload" onclick="document.getElementById('file-input').click()">
                        <p>📁 Нажмите для выбора файлов или перетащите их сюда</p>
                        <p style="font-size: 12px; color: #666;">Поддерживаются только PDF файлы</p>
                        <input type="file" id="file-input" accept=".pdf" multiple onchange="handleFileSelect()">
                    </div>
                    <div id="selected-files" style="margin-top: 10px;"></div>
                </div>
                
                <button onclick="uploadFiles()" id="upload-btn" disabled>Загрузить файлы</button>
                
                <h3 class="section-title" style="margin-top: 30px;">Мои документы</h3>
                <div id="documents-list" class="document-list"></div>
                
                <h3 class="section-title" style="margin-top: 30px;">Согласия на обработку ПДн</h3>
                <div id="consents-list"></div>
                <button class="danger" onclick="showRevokeConsent()" style="margin-top: 10px;">Отозвать согласие</button>
            </div>
        </div>
        
        <div id="admin-view" class="view">
            <h2 class="section-title">Панель администратора</h2>
            
            <div class="admin-panel">
                <h3>Пользователи, ожидающие подтверждения</h3>
                <button onclick="loadPendingUsers()">Обновить список</button>
                <table class="user-table" id="pending-users-table">
                    <thead>
                        <tr>
                            <th>Логин</th>
                            <th>ФИО</th>
                            <th>Дата регистрации</th>
                            <th>Согласие</th>
                            <th>Действия</th>
                        </tr>
                    </thead>
                    <tbody id="pending-users-body"></tbody>
                </table>
            </div>
            
            <button class="secondary" onclick="showView('main-view')">Вернуться к загрузке документов</button>
        </div>
    </div>
    
    <script>
        let authToken = localStorage.getItem('authToken');
        let currentUser = null;
        let selectedFiles = [];
        
        // Переключение вкладок авторизации
        function showAuthTab(tab) {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            event.target.classList.add('active');
            
            if (tab === 'login') {
                document.getElementById('login-form').classList.remove('hidden');
                document.getElementById('register-form').classList.add('hidden');
            } else {
                document.getElementById('login-form').classList.add('hidden');
                document.getElementById('register-form').classList.remove('hidden');
            }
        }
        
        // Показать/скрыть текст согласия
        function toggleConsent() {
            const checkbox = document.getElementById('reg-consent-checkbox');
            const textBlock = document.getElementById('consent-text-block');
            const submitBtn = document.getElementById('reg-submit-btn');
            
            if (checkbox.checked) {
                textBlock.classList.remove('hidden');
                submitBtn.disabled = false;
            } else {
                textBlock.classList.add('hidden');
                submitBtn.disabled = true;
            }
        }
        
        // Авторизация
        async function login() {
            const last_name = document.getElementById('login-last-name').value.trim();
            const passport_series = document.getElementById('login-passport-series').value.trim();
            const passport_number = document.getElementById('login-passport-number').value.trim();
            const password = document.getElementById('login-password').value;
            
            if (!last_name || !passport_series || !passport_number || !password) {
                showAlert('auth-alert', 'Заполните все поля', 'error');
                return;
            }
            
            try {
                const response = await fetch('/api/login', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ last_name, passport_series, passport_number, password })
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    authToken = data.token;
                    localStorage.setItem('authToken', authToken);
                    showAlert('auth-alert', 'Вход выполнен успешно', 'success');
                    setTimeout(loadUserInfo, 500);
                } else {
                    showAlert('auth-alert', data.detail || 'Ошибка входа', 'error');
                }
            } catch (e) {
                showAlert('auth-alert', 'Ошибка соединения с сервером', 'error');
            }
        }
        
        // Регистрация
        async function register() {
            const user_id = document.getElementById('reg-user-id').value.trim();
            const last_name = document.getElementById('reg-last-name').value.trim();
            const first_name = document.getElementById('reg-first-name').value.trim();
            const middle_name = document.getElementById('reg-middle-name').value.trim();
            const passport_series = document.getElementById('reg-passport-series').value.trim();
            const passport_number = document.getElementById('reg-passport-number').value.trim();
            const password = document.getElementById('reg-password').value;
            const consentChecked = document.getElementById('reg-consent-checkbox').checked;
            
            if (!user_id || !last_name || !first_name || !passport_series || !passport_number || !password) {
                showAlert('auth-alert', 'Заполните все обязательные поля', 'error');
                return;
            }
            
            if (!consentChecked) {
                showAlert('auth-alert', 'Необходимо дать согласие на обработку ПДн', 'error');
                return;
            }
            
            const consentText = `Я, ${last_name} ${first_name} ${middle_name || ''}, даю согласие на обработку моих персональных данных в соответствии с Федеральным законом № 152-ФЗ «О персональных данных». Согласие предоставлено ${new Date().toLocaleDateString('ru-RU')}.`;
            
            try {
                const response = await fetch('/api/register', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id,
                        password,
                        last_name,
                        first_name,
                        middle_name: middle_name || null,
                        passport_series,
                        passport_number,
                        consent: {
                            consent_text: consentText,
                            consent_version: "1.0"
                        }
                    })
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    showAlert('auth-alert', data.message, 'success');
                    // Очистить форму
                    document.getElementById('reg-user-id').value = '';
                    document.getElementById('reg-last-name').value = '';
                    document.getElementById('reg-first-name').value = '';
                    document.getElementById('reg-middle-name').value = '';
                    document.getElementById('reg-passport-series').value = '';
                    document.getElementById('reg-passport-number').value = '';
                    document.getElementById('reg-password').value = '';
                    document.getElementById('reg-consent-checkbox').checked = false;
                    toggleConsent();
                } else {
                    showAlert('auth-alert', data.detail || 'Ошибка регистрации', 'error');
                }
            } catch (e) {
                showAlert('auth-alert', 'Ошибка соединения с сервером', 'error');
            }
        }
        
        // Загрузка информации о пользователе
        async function loadUserInfo() {
            if (!authToken) return;
            
            try {
                const response = await fetch('/api/me', {
                    headers: { 'Authorization': `Bearer ${authToken}` }
                });
                
                if (response.ok) {
                    currentUser = await response.json();
                    document.getElementById('user-fullname').textContent = 
                        `${currentUser.last_name} ${currentUser.first_name} ${currentUser.middle_name || ''}`;
                    document.getElementById('user-login').textContent = currentUser.user_id;
                    
                    const statusEl = document.getElementById('user-status');
                    statusEl.textContent = getStatusText(currentUser.status);
                    statusEl.className = 'status-badge status-' + currentUser.status;
                    
                    if (currentUser.status === 'pending') {
                        document.getElementById('pending-message').classList.remove('hidden');
                        document.getElementById('active-user-content').classList.add('hidden');
                    } else if (currentUser.status === 'active') {
                        document.getElementById('pending-message').classList.add('hidden');
                        document.getElementById('active-user-content').classList.remove('hidden');
                        loadDocuments();
                        loadConsents();
                    }
                    
                    document.getElementById('auth-view').classList.remove('active');
                    document.getElementById('main-view').classList.add('active');
                    
                    // Проверка на администратора
                    if (currentUser.is_admin) {
                        document.querySelector('.header h1').textContent = 'ПРИЁМНАЯ КОМИССИЯ | Администратор';
                        // Показать кнопку админ панели
                        const adminBtn = document.createElement('button');
                        adminBtn.textContent = 'Панель администратора';
                        adminBtn.style.cssText = 'margin-top: 10px; background: #2c3e50;';
                        adminBtn.onclick = () => { showView('admin-view'); loadPendingUsers(); };
                        document.querySelector('.user-info').appendChild(adminBtn);
                    }
                } else {
                    logout();
                }
            } catch (e) {
                logout();
            }
        }
        
        function getStatusText(status) {
            const statuses = { pending: 'Ожидает подтверждения', active: 'Активен', blocked: 'Заблокирован' };
            return statuses[status] || status;
        }
        
        // Выход
        function logout() {
            authToken = null;
            localStorage.removeItem('authToken');
            currentUser = null;
            document.getElementById('auth-view').classList.add('active');
            document.getElementById('main-view').classList.remove('active');
            document.getElementById('admin-view').classList.remove('active');
        }
        
        // Переключение вида
        function showView(viewId) {
            document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
            document.getElementById(viewId).classList.add('active');
        }
        
        // Выбор файлов
        function handleFileSelect() {
            const input = document.getElementById('file-input');
            selectedFiles = Array.from(input.files).filter(f => f.type === 'application/pdf');
            
            const container = document.getElementById('selected-files');
            if (selectedFiles.length > 0) {
                container.innerHTML = '<p>Выбрано файлов: ' + selectedFiles.length + '</p>' +
                    selectedFiles.map(f => `<div style="font-size: 12px; color: #666;">${f.name}</div>`).join('');
                document.getElementById('upload-btn').disabled = false;
            } else {
                container.innerHTML = '';
                document.getElementById('upload-btn').disabled = true;
            }
        }
        
        // Загрузка файлов
        async function uploadFiles() {
            if (selectedFiles.length === 0) return;
            
            const formData = new FormData();
            selectedFiles.forEach(file => formData.append('files', file));
            
            try {
                const response = await fetch('/api/docs/upload-multiple', {
                    method: 'POST',
                    headers: { 'Authorization': `Bearer ${authToken}` },
                    body: formData
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    alert('Файлы успешно загружены!');
                    selectedFiles = [];
                    document.getElementById('file-input').value = '';
                    document.getElementById('selected-files').innerHTML = '';
                    document.getElementById('upload-btn').disabled = true;
                    loadDocuments();
                } else {
                    alert(data.detail || 'Ошибка загрузки');
                }
            } catch (e) {
                alert('Ошибка соединения с сервером');
            }
        }
        
        // Загрузка списка документов
        async function loadDocuments() {
            try {
                const response = await fetch('/api/docs/', {
                    headers: { 'Authorization': `Bearer ${authToken}` }
                });
                
                if (response.ok) {
                    const data = await response.json();
                    const container = document.getElementById('documents-list');
                    
                    if (data.documents.length === 0) {
                        container.innerHTML = '<p style="color: #666;">Нет загруженных документов</p>';
                    } else {
                        container.innerHTML = data.documents.map(doc => `
                            <div class="document-item">
                                <div class="doc-info">
                                    <div class="doc-name">${doc.original_filename}</div>
                                    <div class="doc-meta">Загружен: ${new Date(doc.uploaded_at).toLocaleDateString('ru-RU')} | Размер: ${(doc.file_size / 1024).toFixed(1)} КБ</div>
                                </div>
                                <button class="danger" onclick="deleteDocument(${doc.id})">Удалить</button>
                            </div>
                        `).join('');
                    }
                }
            } catch (e) {
                console.error('Ошибка загрузки документов:', e);
            }
        }
        
        // Удаление документа
        async function deleteDocument(docId) {
            if (!confirm('Вы уверены, что хотите удалить этот документ?')) return;
            
            try {
                const response = await fetch(`/api/docs/${docId}`, {
                    method: 'DELETE',
                    headers: { 'Authorization': `Bearer ${authToken}` }
                });
                
                if (response.ok) {
                    loadDocuments();
                } else {
                    alert('Ошибка удаления');
                }
            } catch (e) {
                alert('Ошибка соединения с сервером');
            }
        }
        
        // Загрузка согласий
        async function loadConsents() {
            try {
                const response = await fetch('/api/consents', {
                    headers: { 'Authorization': `Bearer ${authToken}` }
                });
                
                if (response.ok) {
                    const data = await response.json();
                    const container = document.getElementById('consents-list');
                    
                    if (data.consents.length === 0) {
                        container.innerHTML = '<p style="color: #666;">Нет записей о согласии</p>';
                    } else {
                        container.innerHTML = data.consents.map(c => `
                            <div class="document-item">
                                <div class="doc-info">
                                    <div class="doc-name">Согласие версии ${c.consent_version}</div>
                                    <div class="doc-meta">
                                        Предоставлено: ${new Date(c.granted_at).toLocaleString('ru-RU')}<br>
                                        Статус: ${c.is_active ? '<span style="color: green;">Активно</span>' : '<span style="color: red;">Отозвано</span>'}
                                        ${c.revoked_at ? `<br>Отозвано: ${new Date(c.revoked_at).toLocaleString('ru-RU')}` : ''}
                                    </div>
                                </div>
                            </div>
                        `).join('');
                    }
                }
            } catch (e) {
                console.error('Ошибка загрузки согласий:', e);
            }
        }
        
        // Отзыв согласия
        async function showRevokeConsent() {
            const password = prompt('Для отзыва согласия введите ваш пароль:');
            if (!password) return;
            
            // Получаем первое активное согласие
            const response = await fetch('/api/consents', {
                headers: { 'Authorization': `Bearer ${authToken}` }
            });
            
            if (response.ok) {
                const data = await response.json();
                const activeConsent = data.consents.find(c => c.is_active);
                
                if (!activeConsent) {
                    alert('Нет активного согласия для отзыва');
                    return;
                }
                
                const revokeResponse = await fetch('/api/consent/revoke', {
                    method: 'POST',
                    headers: { 
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${authToken}`
                    },
                    body: JSON.stringify({
                        password: password,
                        consent_id: activeConsent.id
                    })
                });
                
                const result = await revokeResponse.json();
                
                if (revokeResponse.ok) {
                    alert(result.message);
                    loadConsents();
                } else {
                    alert(result.detail || 'Ошибка отзыва согласия');
                }
            }
        }
        
        // Загрузка пользователей (админ)
        async function loadPendingUsers() {
            try {
                const response = await fetch('/api/admin/users/pending', {
                    headers: { 'Authorization': `Bearer ${authToken}` }
                });
                
                if (response.ok) {
                    const data = await response.json();
                    const tbody = document.getElementById('pending-users-body');
                    
                    if (data.users.length === 0) {
                        tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; color: #666;">Нет пользователей, ожидающих подтверждения</td></tr>';
                    } else {
                        tbody.innerHTML = data.users.map(u => `
                            <tr>
                                <td>${u.user_id}</td>
                                <td>${u.last_name} ${u.first_name} ${u.middle_name || ''}</td>
                                <td>${new Date(u.created_at).toLocaleDateString('ru-RU')}</td>
                                <td>${u.has_active_consent ? '✅' : '❌'}</td>
                                <td class="action-buttons">
                                    <button onclick="confirmUser(${u.id})">Подтвердить</button>
                                    <button class="danger" onclick="blockUser(${u.id})">Заблокировать</button>
                                </td>
                            </tr>
                        `).join('');
                    }
                } else {
                    alert('Ошибка загрузки списка пользователей');
                }
            } catch (e) {
                console.error('Ошибка:', e);
            }
        }
        
        // Подтверждение пользователя (админ)
        async function confirmUser(userId) {
            try {
                const response = await fetch(`/api/admin/users/${userId}/confirm`, {
                    method: 'POST',
                    headers: { 'Authorization': `Bearer ${authToken}` }
                });
                
                if (response.ok) {
                    alert('Пользователь подтверждён');
                    loadPendingUsers();
                } else {
                    alert('Ошибка подтверждения');
                }
            } catch (e) {
                alert('Ошибка соединения с сервером');
            }
        }
        
        // Блокировка пользователя (админ)
        async function blockUser(userId) {
            if (!confirm('Вы уверены, что хотите заблокировать этого пользователя?')) return;
            
            try {
                const response = await fetch(`/api/admin/users/${userId}/block`, {
                    method: 'POST',
                    headers: { 'Authorization': `Bearer ${authToken}` }
                });
                
                if (response.ok) {
                    alert('Пользователь заблокирован');
                    loadPendingUsers();
                } else {
                    alert('Ошибка блокировки');
                }
            } catch (e) {
                alert('Ошибка соединения с сервером');
            }
        }
        
        // Показ уведомлений
        function showAlert(containerId, message, type) {
            const container = document.getElementById(containerId);
            container.innerHTML = `<div class="alert alert-${type}">${message}</div>`;
            setTimeout(() => container.innerHTML = '', 5000);
        }
        
        // При загрузке страницы
        if (authToken) {
            loadUserInfo();
        }
    </script>
</body>
</html>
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
