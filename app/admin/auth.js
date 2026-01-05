// Модуль аутентификации - управление токенами и проверка авторизации
const API_BASE_URL = '/api';  // Базовый URL API

// Получение токена из localStorage
function getToken() {
    return localStorage.getItem('access_token');
}

// Сохранение токена в localStorage
function saveToken(token) {
    localStorage.setItem('access_token', token);
}

// Удаление токена из localStorage
function removeToken() {
    localStorage.removeItem('access_token');
}

// Проверка авторизации - проверяет наличие токена
function checkAuth() {
    const token = getToken();
    if (!token) {
        // Если токена нет, перенаправляем на страницу входа
        window.location.href = 'login.html';
        return false;
    }
    return true;
}

// Выход из системы
function logout() {
    removeToken();
    window.location.href = 'login.html';
}

// Выполнение авторизованного запроса - добавляет токен в заголовки
async function authFetch(url, options = {}) {
    const token = getToken();
    
    if (!token) {
        throw new Error('Токен не найден');
    }
    
    // Добавляем токен в заголовки запроса
    const headers = {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`,
        ...options.headers
    };
    
    // Выполняем запрос с токеном
    const response = await fetch(url, {
        ...options,
        headers
    });
    
    // Если получили 401, значит токен невалидный - выходим
    if (response.status === 401) {
        logout();
        throw new Error('Сессия истекла');
    }
    
    return response;
}

// Вход в систему
async function login(email, password) {
    const formData = new FormData();
    formData.append('username', email);  // OAuth2 требует username
    formData.append('password', password);
    
    // Отправляем запрос на вход
    const response = await fetch(`${API_BASE_URL}/auth/login`, {
        method: 'POST',
        body: formData
    });
    
    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Ошибка входа');
    }
    
    // Получаем токен и сохраняем
    const data = await response.json();
    saveToken(data.access_token);
    localStorage.setItem('user_email', email); // Сохраняем email для шапки
    
    return data;
}

// Регистрация нового пользователя
async function register(nickname, email, password) {
    // Отправляем запрос на регистрацию
    const response = await fetch(`${API_BASE_URL}/auth/register`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            nickname,
            email,
            password
        })
    });
    
    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Ошибка регистрации');
    }
    
    return await response.json();
}

