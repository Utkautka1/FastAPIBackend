// Admin Panel v2.0 - Main Application
const TOKEN_KEY = 'access_token';
const API = '';
let currentPage = 1;
let perPage = 10;
let charts = {};
let ws = null;
let selectedUsers = new Set();
let currentAvatarUserId = null;
let currentAdminId = null;
let headerNickname = 'Admin';
let viewsLoaded = {};

// ===== INITIALIZATION =====
document.addEventListener('DOMContentLoaded', () => {
    if (!checkAuth()) return;
    loadAdminProfile();
    loadSettings();
    loadNotifications();
    initWS();
    initGlobalSearch();
    initAvatarDragDrop();
    initNewUserAvatar();
    showView('dashboard');
});

function checkAuth() {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) { window.location.href = 'login.html'; return false; }
    return true;
}

// ===== VIEWS =====
function showView(view) {
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.querySelectorAll('.sidebar-menu a').forEach(a => a.classList.remove('active'));
    document.getElementById(`view-${view}`)?.classList.add('active');
    document.getElementById(`nav-${view}`)?.classList.add('active');
    
    const loaders = { dashboard: loadDashboard, users: loadUsers, analytics: loadAnalytics, 
                     audit: loadAudit, settings: loadSettingsView, profile: loadProfile };
    if (loaders[view]) loaders[view]();
}

// ===== DASHBOARD =====
async function loadDashboard() {
    try {
        const data = await authFetch('/api/analytics/users');
        updateText('dash-totalUsers', data.total_users);
        updateText('dash-usersToday', data.users_today);
        updateText('dash-usersWeek', data.users_week);
        
        // Получаем количество заблокированных
        const users = await authFetch('/api/users?is_blocked=true&limit=1');
        updateText('dash-blocked', users.total || 0);
        
        renderChart('dash-mainChart', 'line', {
            labels: data.chart_data.map(d => d.date.slice(5)),
            datasets: [{ label: 'Регистрации', data: data.chart_data.map(d => d.count), 
                        borderColor: '#6366f1', backgroundColor: 'rgba(99,102,241,0.1)', fill: true, tension: 0.4 }]
        });
    } catch (e) { console.error('Dashboard error:', e); }
}

// ===== USERS =====
async function loadUsers() {
    const sortBy = document.getElementById('sort-field')?.value || 'created_at';
    const sortOrder = document.getElementById('sort-order')?.value || 'desc';
    const role = document.getElementById('filter-role')?.value || '';
    const blocked = document.getElementById('filter-blocked')?.value || '';
    const dateFrom = document.getElementById('filter-date-from')?.value || '';
    const dateTo = document.getElementById('filter-date-to')?.value || '';
    const search = document.getElementById('global-search')?.value || '';
    
    let url = `/api/users?skip=${(currentPage-1)*perPage}&limit=${perPage}&sort_by=${sortBy}&sort_order=${sortOrder}`;
    if (role) url += `&role=${role}`;
    if (blocked) url += `&is_blocked=${blocked}`;
    if (dateFrom) url += `&date_from=${dateFrom}`;
    if (dateTo) url += `&date_to=${dateTo}`;
    if (search) url += `&search=${encodeURIComponent(search)}`;
    
    try {
        const data = await authFetch(url);
        const users = data.items || [];
        const total = data.total || 0;
        const pages = data.pages || 1;
        
        document.getElementById('users-total-badge').textContent = total;
        
        const tbody = document.getElementById('users-table-body');
        tbody.innerHTML = users.map(u => `
            <tr data-id="${u.id}">
                <td><input type="checkbox" class="user-checkbox" value="${u.id}" onchange="updateSelection()"></td>
                <td><img src="${u.avatar_url || `https://ui-avatars.com/api/?name=${encodeURIComponent(u.nickname)}&background=6366f1&color=fff`}" 
                    style="width:32px;height:32px;border-radius:50%;object-fit:cover;cursor:pointer;border:2px solid var(--border);" 
                    onclick="openAvatarModal('${u.id}','${esc(u.nickname)}')" title="Изменить"></td>
                <td><strong>${esc(u.nickname)}</strong></td>
                <td>${esc(u.email)}</td>
                <td><span class="role-badge ${u.role}">${u.role}</span></td>
                <td><span class="status-badge ${u.is_blocked ? 'blocked' : 'active'}">${u.is_blocked ? 'Заблокирован' : 'Активен'}</span></td>
                <td>${formatDate(u.created_at)}</td>
                <td>
                    <button class="btn btn-sm btn-secondary" onclick="openEditModal('${u.id}')"><i class="fas fa-edit"></i></button>
                    ${u.is_blocked 
                        ? `<button class="btn btn-sm btn-secondary" onclick="unblockUser('${u.id}')"><i class="fas fa-check"></i></button>`
                        : `<button class="btn btn-sm btn-secondary" onclick="openBlockModal('${u.id}')"><i class="fas fa-ban"></i></button>`}
                    <button class="btn btn-sm btn-danger" onclick="deleteUser('${u.id}')"><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        `).join('');
        
        renderPagination(pages, total);
    } catch (e) { console.error('Users error:', e); }
}

function renderPagination(pages, total) {
    document.getElementById('pagination-info').textContent = `Страница ${currentPage} из ${pages} (всего: ${total})`;
    const pg = document.getElementById('pagination');
    let html = '';
    if (currentPage > 1) html += `<button onclick="goToPage(${currentPage-1})">«</button>`;
    for (let i = 1; i <= pages; i++) {
        if (i === 1 || i === pages || (i >= currentPage - 2 && i <= currentPage + 2)) {
            html += `<button class="${i === currentPage ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
        } else if (i === currentPage - 3 || i === currentPage + 3) {
            html += `<button disabled>...</button>`;
        }
    }
    if (currentPage < pages) html += `<button onclick="goToPage(${currentPage+1})">»</button>`;
    pg.innerHTML = html;
}

function goToPage(page) { currentPage = page; loadUsers(); }
function clearFilters() {
    ['filter-role', 'filter-blocked', 'filter-date-from', 'filter-date-to'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = '';
    });
    document.getElementById('global-search').value = '';
    currentPage = 1;
    loadUsers();
}

// ===== BULK ACTIONS =====
function updateSelection() {
    selectedUsers.clear();
    document.querySelectorAll('.user-checkbox:checked').forEach(cb => selectedUsers.add(cb.value));
    const bulkBar = document.getElementById('bulk-actions');
    if (selectedUsers.size > 0) {
        bulkBar.style.display = 'flex';
        document.getElementById('selected-count').textContent = `${selectedUsers.size} выбрано`;
    } else {
        bulkBar.style.display = 'none';
    }
}

function toggleSelectAll(cb) {
    document.querySelectorAll('.user-checkbox').forEach(c => c.checked = cb.checked);
    updateSelection();
}

async function bulkDelete() {
    if (!confirm(`Удалить ${selectedUsers.size} пользователей?`)) return;
    await authFetch('/api/bulk/delete', 'POST', { user_ids: Array.from(selectedUsers) });
    selectedUsers.clear();
    loadUsers();
}

function bulkChangeRole() {
    document.getElementById('role-modal').style.display = 'block';
}

async function confirmBulkRole() {
    const role = document.getElementById('bulk-role-select').value;
    await authFetch('/api/bulk/role', 'POST', { user_ids: Array.from(selectedUsers), role });
    closeRoleModal();
    selectedUsers.clear();
    loadUsers();
}

async function bulkBlock(block) {
    const reason = block ? prompt('Причина блокировки (необязательно):') : null;
    await authFetch('/api/bulk/block', 'POST', { user_ids: Array.from(selectedUsers), block, reason });
    selectedUsers.clear();
    loadUsers();
}

function closeRoleModal() { document.getElementById('role-modal').style.display = 'none'; }

// ===== USER CRUD =====
function openCreateModal() {
    document.getElementById('modal-title').textContent = 'Новый пользователь';
    document.getElementById('user-form').reset();
    document.getElementById('user-form').dataset.id = '';
    document.getElementById('pass-field').style.display = 'block';
    document.getElementById('user-password').required = true;
    document.getElementById('new-user-avatar-field').style.display = 'block';
    resetNewUserAvatar();
    document.getElementById('user-modal').style.display = 'block';
}

async function openEditModal(id) {
    const user = await authFetch(`/api/users/${id}`);
    document.getElementById('modal-title').textContent = 'Редактировать';
    document.getElementById('user-nickname').value = user.nickname;
    document.getElementById('user-email').value = user.email;
    document.getElementById('user-role').value = user.role;
    document.getElementById('user-password').value = '';
    document.getElementById('user-password').required = false;
    document.getElementById('pass-field').style.display = 'block';
    document.getElementById('new-user-avatar-field').style.display = 'none';
    document.getElementById('user-form').dataset.id = id;
    document.getElementById('user-modal').style.display = 'block';
}

async function handleUserSubmit(e) {
    e.preventDefault();
    const id = e.target.dataset.id;
    const data = {
        nickname: document.getElementById('user-nickname').value,
        email: document.getElementById('user-email').value,
        role: document.getElementById('user-role').value
    };
    const pass = document.getElementById('user-password').value;
    if (pass) data.password = pass;
    
    try {
        let user;
        if (id) {
            user = await authFetch(`/api/users/${id}`, 'PUT', data);
        } else {
            user = await authFetch('/api/users', 'POST', data);
            // Загружаем аватар если выбран
            const avatarFile = document.getElementById('new-user-avatar').files[0];
            if (avatarFile && user.id) {
                await uploadAvatar(user.id, avatarFile);
            }
        }
        closeModal();
        loadUsers();
    } catch (e) { alert(e.message); }
}

async function deleteUser(id) {
    if (!confirm('Удалить пользователя?')) return;
    await authFetch(`/api/users/${id}`, 'DELETE');
    loadUsers();
}

function closeModal() { document.getElementById('user-modal').style.display = 'none'; }

// ===== BLOCK USER =====
let blockUserId = null;
function openBlockModal(id) {
    blockUserId = id;
    document.getElementById('block-reason').value = '';
    document.getElementById('block-days').value = '';
    document.getElementById('block-modal').style.display = 'block';
}

async function confirmBlock() {
    const reason = document.getElementById('block-reason').value;
    const days = document.getElementById('block-days').value;
    let url = `/api/users/${blockUserId}/block?`;
    if (reason) url += `reason=${encodeURIComponent(reason)}&`;
    if (days) url += `days=${days}`;
    await authFetch(url, 'POST');
    closeBlockModal();
    loadUsers();
}

async function unblockUser(id) {
    await authFetch(`/api/users/${id}/unblock`, 'POST');
    loadUsers();
}

function closeBlockModal() { document.getElementById('block-modal').style.display = 'none'; }

// ===== AVATAR =====
function openAvatarModal(userId, userName) {
    currentAvatarUserId = userId;
    document.getElementById('avatar-user-name').textContent = userName;
    document.getElementById('avatar-preview').style.display = 'none';
    document.getElementById('avatar-placeholder').style.display = 'block';
    document.getElementById('avatar-save-btn').disabled = true;
    document.getElementById('avatar-error').style.display = 'none';
    document.getElementById('avatar-file').value = '';
    document.getElementById('avatar-modal').style.display = 'block';
}

function closeAvatarModal() { document.getElementById('avatar-modal').style.display = 'none'; }

function initAvatarDragDrop() {
    const zone = document.getElementById('avatar-drop-zone');
    const input = document.getElementById('avatar-file');
    if (!zone) return;
    
    zone.onclick = () => input.click();
    zone.ondragover = e => { e.preventDefault(); zone.classList.add('dragover'); };
    zone.ondragleave = () => zone.classList.remove('dragover');
    zone.ondrop = e => {
        e.preventDefault();
        zone.classList.remove('dragover');
        if (e.dataTransfer.files[0]) handleAvatarFile(e.dataTransfer.files[0]);
    };
    input.onchange = () => { if (input.files[0]) handleAvatarFile(input.files[0]); };
}

function handleAvatarFile(file) {
    const error = document.getElementById('avatar-error');
    if (!['image/png', 'image/jpeg', 'image/gif', 'image/webp'].includes(file.type)) {
        error.textContent = 'Неверный формат файла';
        error.style.display = 'block';
        return;
    }
    if (file.size > 2 * 1024 * 1024) {
        error.textContent = 'Файл слишком большой (макс. 2 МБ)';
        error.style.display = 'block';
        return;
    }
    error.style.display = 'none';
    const reader = new FileReader();
    reader.onload = e => {
        document.getElementById('avatar-preview').src = e.target.result;
        document.getElementById('avatar-preview').style.display = 'block';
        document.getElementById('avatar-placeholder').style.display = 'none';
        document.getElementById('avatar-save-btn').disabled = false;
    };
    reader.readAsDataURL(file);
}

async function saveAvatar() {
    const file = document.getElementById('avatar-file').files[0];
    if (!file) return;
    const btn = document.getElementById('avatar-save-btn');
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
    
    try {
        const result = await uploadAvatar(currentAvatarUserId, file);
        // Обновляем аватар в хедере если это текущий админ
        if (currentAvatarUserId === currentAdminId) {
            document.getElementById('header-avatar').src = result.url;
            document.getElementById('profile-avatar').src = result.url;
        }
        closeAvatarModal();
        loadUsers();
    } catch (e) {
        document.getElementById('avatar-error').textContent = e.message;
        document.getElementById('avatar-error').style.display = 'block';
    }
    btn.disabled = false;
    btn.innerHTML = 'Загрузить';
}

async function uploadAvatar(userId, file) {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`/api/files/upload-avatar/${userId}`, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${localStorage.getItem(TOKEN_KEY)}` },
        body: formData
    });
    if (!res.ok) throw new Error((await res.json()).detail || 'Ошибка загрузки');
    return await res.json();
}

// New user avatar
function initNewUserAvatar() {
    const zone = document.getElementById('new-user-avatar-zone');
    const input = document.getElementById('new-user-avatar');
    if (!zone) return;
    input.onchange = () => {
        if (input.files[0]) {
            const reader = new FileReader();
            reader.onload = e => {
                document.getElementById('new-user-avatar-preview').src = e.target.result;
                document.getElementById('new-user-avatar-preview').style.display = 'block';
                document.getElementById('new-user-avatar-icon').style.display = 'none';
            };
            reader.readAsDataURL(input.files[0]);
        }
    };
}

function resetNewUserAvatar() {
    document.getElementById('new-user-avatar').value = '';
    document.getElementById('new-user-avatar-preview').style.display = 'none';
    document.getElementById('new-user-avatar-icon').style.display = 'block';
}

// ===== IMPORT/EXPORT =====
async function exportUsers() {
    const res = await fetch('/api/users/export', { headers: { 'Authorization': `Bearer ${localStorage.getItem(TOKEN_KEY)}` } });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'users_export.csv';
    a.click();
}

async function downloadTemplate() {
    const res = await fetch('/api/bulk/import/template', { headers: { 'Authorization': `Bearer ${localStorage.getItem(TOKEN_KEY)}` } });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'import_template.csv';
    a.click();
}

async function importUsers(input) {
    if (!input.files[0]) return;
    const formData = new FormData();
    formData.append('file', input.files[0]);
    try {
        const res = await fetch('/api/bulk/import', {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${localStorage.getItem(TOKEN_KEY)}` },
            body: formData
        });
        const data = await res.json();
        alert(`Импортировано: ${data.created}\nОшибок: ${data.errors?.length || 0}`);
        loadUsers();
    } catch (e) { alert('Ошибка импорта'); }
    input.value = '';
}

// ===== ANALYTICS =====
async function loadAnalytics() {
    try {
        const data = await authFetch('/api/analytics/users');
        const adminCount = data.role_data?.find(r => r.role === 'admin')?.count || 0;
        const userCount = data.role_data?.find(r => r.role === 'user')?.count || 0;
        
        updateText('ana-adminCount', adminCount);
        updateText('ana-userCount', userCount);
        
        // Пиковый час
        const peakHour = data.hour_data?.reduce((a, b) => (a.count > b.count ? a : b), { hour: '-', count: 0 });
        updateText('ana-peakHour', peakHour.hour ? `${peakHour.hour}:00` : '-');
        
        // Рост
        const thisWeek = data.users_week || 0;
        const growth = data.total_users > 0 ? Math.round((thisWeek / data.total_users) * 100) : 0;
        updateText('ana-growth', `+${growth}%`);
        
        // Графики
        renderChart('ana-mainChart', 'line', {
            labels: data.chart_data.map(d => d.date.slice(5)),
            datasets: [{ label: 'Регистрации', data: data.chart_data.map(d => d.count), borderColor: '#6366f1', backgroundColor: 'rgba(99,102,241,0.1)', fill: true, tension: 0.4 }]
        });
        
        renderChart('ana-roleChart', 'doughnut', {
            labels: data.role_data.map(r => r.role),
            datasets: [{ data: data.role_data.map(r => r.count), backgroundColor: ['#ef4444', '#22c55e', '#f59e0b', '#3b82f6'] }]
        });
        
        const weekdays = ['Вс', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'];
        const wdData = new Array(7).fill(0);
        data.weekday_data?.forEach(d => { wdData[parseInt(d.weekday)] = d.count; });
        renderChart('ana-weekdayChart', 'bar', {
            labels: weekdays,
            datasets: [{ label: 'Регистрации', data: wdData, backgroundColor: '#6366f1' }]
        });
        
        const hData = new Array(24).fill(0);
        data.hour_data?.forEach(d => { hData[parseInt(d.hour)] = d.count; });
        renderChart('ana-hourChart', 'bar', {
            labels: hData.map((_, i) => `${i}:00`),
            datasets: [{ label: 'Регистрации', data: hData, backgroundColor: '#22c55e' }]
        });
    } catch (e) { console.error('Analytics error:', e); }
}

// ===== AUDIT =====
async function loadAudit() {
    try {
        const logs = await authFetch('/api/users/audit');
        document.getElementById('audit-table-body').innerHTML = logs.map(l => `
            <tr>
                <td>${formatDate(l.created_at)}</td>
                <td><strong>${l.action}</strong></td>
                <td>${esc(l.details || '-')}</td>
                <td>${l.ip_address || '-'}</td>
            </tr>
        `).join('');
    } catch (e) { console.error('Audit error:', e); }
}

// ===== SETTINGS =====
async function loadSettingsView() {
    try {
        const settings = await authFetch('/api/settings');
        document.getElementById('set-notifications').checked = settings.notifications_enabled === 'true';
        document.getElementById('set-email-notif').checked = settings.email_notifications === 'true';
        document.getElementById('set-theme').value = localStorage.getItem('darkMode') === 'true' ? 'dark' : 'light';
        document.getElementById('set-per-page').value = settings.items_per_page || '10';
        document.getElementById('set-openai-key').value = settings.openai_api_key || '';
        document.getElementById('set-ai-enabled').checked = settings.ai_assistant_enabled === 'true';
        document.getElementById('set-session-timeout').value = settings.session_timeout || '30';
        document.getElementById('set-max-login').value = settings.max_login_attempts || '5';
        document.getElementById('set-allow-reg').checked = settings.allow_registration === 'true';
        
        loadBackups();
    } catch (e) { console.error('Settings error:', e); }
}

async function saveSettings() {
    const settings = {
        notifications_enabled: document.getElementById('set-notifications').checked ? 'true' : 'false',
        email_notifications: document.getElementById('set-email-notif').checked ? 'true' : 'false',
        items_per_page: document.getElementById('set-per-page').value,
        openai_api_key: document.getElementById('set-openai-key').value,
        ai_assistant_enabled: document.getElementById('set-ai-enabled').checked ? 'true' : 'false',
        session_timeout: document.getElementById('set-session-timeout').value,
        max_login_attempts: document.getElementById('set-max-login').value,
        allow_registration: document.getElementById('set-allow-reg').checked ? 'true' : 'false'
    };
    
    try {
        await authFetch('/api/settings', 'PUT', { settings });
        perPage = parseInt(settings.items_per_page);
        alert('Настройки сохранены');
    } catch (e) { alert('Ошибка сохранения'); }
}

function applyTheme(theme) {
    const isDark = theme === 'dark';
    localStorage.setItem('darkMode', isDark);
    document.body.classList.toggle('dark-mode', isDark);
    document.documentElement.classList.toggle('dark-mode', isDark);
}

// ===== BACKUPS =====
async function loadBackups() {
    try {
        const backups = await authFetch('/api/settings/backups');
        document.getElementById('backups-list').innerHTML = backups.map(b => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border);">
                <div>
                    <div style="font-weight:600;">${b.filename}</div>
                    <div style="font-size:11px;color:var(--text-muted);">${formatDate(b.created_at)} • ${formatBytes(b.size)}</div>
                </div>
                <div>
                    <a href="/api/settings/backup/${b.filename}" class="btn btn-sm btn-secondary"><i class="fas fa-download"></i></a>
                    <button class="btn btn-sm btn-danger" onclick="deleteBackup(${b.id})"><i class="fas fa-trash"></i></button>
                </div>
            </div>
        `).join('') || '<p style="color:var(--text-muted);">Нет бэкапов</p>';
    } catch (e) { console.error('Backups error:', e); }
}

async function createBackup() {
    try {
        await authFetch('/api/settings/backup', 'POST');
        loadBackups();
        alert('Бэкап создан');
    } catch (e) { alert('Ошибка создания бэкапа'); }
}

async function deleteBackup(id) {
    if (!confirm('Удалить бэкап?')) return;
    await authFetch(`/api/settings/backup/${id}`, 'DELETE');
    loadBackups();
}

// ===== PROFILE =====
async function loadProfile() {
    try {
        const profile = await authFetch('/api/profile');
        currentAdminId = profile.id;
        document.getElementById('profile-avatar').src = profile.avatar_url || `https://ui-avatars.com/api/?name=${encodeURIComponent(profile.nickname)}&size=128&background=6366f1&color=fff`;
        document.getElementById('profile-nickname').textContent = profile.nickname;
        document.getElementById('profile-email').textContent = profile.email;
        document.getElementById('profile-role').textContent = profile.role;
        document.getElementById('profile-role').className = `role-badge ${profile.role}`;
        document.getElementById('profile-edit-nickname').value = profile.nickname;
        document.getElementById('profile-edit-email').value = profile.email;
        
        // 2FA status
        document.getElementById('2fa-status').textContent = profile.is_2fa_enabled ? '2FA включена ✓' : '2FA выключена';
        document.getElementById('2fa-toggle-btn').textContent = profile.is_2fa_enabled ? 'Отключить' : 'Включить';
        
        // Login history
        const history = await authFetch('/api/profile/login-history');
        document.getElementById('login-history').innerHTML = history.map(h => `
            <tr><td>${formatDate(h.created_at)}</td><td>${h.action}</td><td>${h.ip_address || '-'}</td></tr>
        `).join('');
    } catch (e) { console.error('Profile error:', e); }
}

async function updateProfile() {
    const data = {
        nickname: document.getElementById('profile-edit-nickname').value,
        email: document.getElementById('profile-edit-email').value
    };
    try {
        await authFetch('/api/profile', 'PUT', data);
        loadProfile();
        loadAdminProfile();
        alert('Профиль обновлён');
    } catch (e) { alert(e.message); }
}

async function changePassword() {
    const current = document.getElementById('current-password').value;
    const newPass = document.getElementById('new-password').value;
    const confirm = document.getElementById('confirm-password').value;
    
    if (newPass !== confirm) { alert('Пароли не совпадают'); return; }
    
    try {
        await authFetch('/api/profile/change-password', 'POST', { current_password: current, new_password: newPass });
        alert('Пароль изменён');
        document.getElementById('current-password').value = '';
        document.getElementById('new-password').value = '';
        document.getElementById('confirm-password').value = '';
    } catch (e) { alert(e.message); }
}

async function toggle2FA() {
    const profile = await authFetch('/api/profile');
    if (profile.is_2fa_enabled) {
        const code = prompt('Введите код из приложения для отключения:');
        if (!code) return;
        try {
            await authFetch(`/api/profile/2fa/disable?code=${code}`, 'POST');
            loadProfile();
        } catch (e) { alert('Неверный код'); }
    } else {
        try {
            const res = await authFetch('/api/profile/2fa/enable', 'POST');
            document.getElementById('2fa-setup').style.display = 'block';
            // Отображаем QR-код из base64
            document.getElementById('2fa-qr').innerHTML = `
                <img src="${res.qr_base64}" style="width:200px;height:200px;border-radius:8px;">
                <p style="margin-top:8px;font-size:11px;color:var(--text-muted);">Или введите код вручную:</p>
                <code style="font-size:11px;word-break:break-all;">${res.secret}</code>
            `;
        } catch (e) { alert('Ошибка включения 2FA'); }
    }
}

async function verify2FA() {
    const code = document.getElementById('2fa-code').value;
    try {
        await authFetch(`/api/profile/2fa/verify?code=${code}`, 'POST');
        document.getElementById('2fa-setup').style.display = 'none';
        loadProfile();
        alert('2FA включена!');
    } catch (e) { alert('Неверный код'); }
}

// ===== NOTIFICATIONS =====
async function loadNotifications() {
    try {
        const notifs = await authFetch('/api/settings/notifications?unread_only=false');
        const unread = notifs.filter(n => !n.is_read).length;
        const badge = document.getElementById('notif-badge');
        if (unread > 0) {
            badge.textContent = unread;
            badge.style.display = 'block';
        } else {
            badge.style.display = 'none';
        }
        document.getElementById('notif-list').innerHTML = notifs.slice(0, 10).map(n => `
            <div class="notif-item ${n.is_read ? '' : 'unread'}" onclick="markNotifRead(${n.id})">
                <div class="notif-title">${esc(n.title)}</div>
                <div class="notif-time">${formatDate(n.created_at)}</div>
            </div>
        `).join('') || '<p style="padding:16px;color:var(--text-muted);">Нет уведомлений</p>';
    } catch (e) { console.error('Notifications error:', e); }
}

function toggleNotifications() {
    const dd = document.getElementById('notifications-dropdown');
    dd.style.display = dd.style.display === 'none' ? 'block' : 'none';
}

async function markNotifRead(id) {
    await authFetch(`/api/settings/notifications/${id}/read`, 'POST');
    loadNotifications();
}

async function markAllRead() {
    await authFetch('/api/settings/notifications/read-all', 'POST');
    loadNotifications();
}

// ===== TERMINAL =====
const terminalCommands = {
    help: () => `Доступные команды:
  help - показать справку
  stats - статистика системы
  users - количество пользователей
  clear - очистить терминал
  export - экспорт пользователей
  backup - создать бэкап`,
    stats: async () => {
        const data = await authFetch('/api/analytics/users');
        return `Всего пользователей: ${data.total_users}\nСегодня: ${data.users_today}\nНеделя: ${data.users_week}`;
    },
    users: async () => {
        const data = await authFetch('/api/users?limit=1');
        return `Всего пользователей: ${data.total}`;
    },
    clear: () => { document.getElementById('terminal-output').innerHTML = ''; return ''; },
    export: () => { exportUsers(); return 'Экспорт начат...'; },
    backup: async () => { await createBackup(); return 'Бэкап создан'; }
};

async function handleTerminalInput(e) {
    if (e.key !== 'Enter') return;
    const input = document.getElementById('terminal-input');
    const output = document.getElementById('terminal-output');
    const cmd = input.value.trim().toLowerCase();
    input.value = '';
    
    output.innerHTML += `<div class="terminal-line"><span style="color:#3fb950;">></span> ${cmd}</div>`;
    
    if (terminalCommands[cmd]) {
        const result = await terminalCommands[cmd]();
        if (result) output.innerHTML += `<div class="terminal-line info">${result.replace(/\n/g, '<br>')}</div>`;
    } else if (cmd) {
        output.innerHTML += `<div class="terminal-line error">Неизвестная команда: ${cmd}</div>`;
    }
    output.scrollTop = output.scrollHeight;
}

// ===== AI ASSISTANT =====
async function sendAIMessage() {
    const input = document.getElementById('ai-input');
    const chat = document.getElementById('ai-chat');
    const msg = input.value.trim();
    if (!msg) return;
    
    chat.innerHTML += `<div class="ai-message user">${esc(msg)}</div>`;
    input.value = '';
    
    // Простой AI-ответ (заглушка)
    const settings = await authFetch('/api/settings');
    if (settings.ai_assistant_enabled !== 'true') {
        chat.innerHTML += `<div class="ai-message bot">AI-помощник отключён. Включите его в настройках и добавьте OpenAI API ключ.</div>`;
    } else {
        chat.innerHTML += `<div class="ai-message bot">Обработка запроса... (Интеграция с OpenAI в разработке)</div>`;
    }
    chat.scrollTop = chat.scrollHeight;
}

// ===== WEBSOCKET =====
function initWS() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${protocol}//${window.location.host}/ws/stats`);
    ws.onopen = () => document.getElementById('ws-status').style.background = '#22c55e';
    ws.onclose = () => { document.getElementById('ws-status').style.background = '#ef4444'; setTimeout(initWS, 5000); };
    ws.onmessage = (e) => {
        const data = JSON.parse(e.data);
        if (data.type === 'user_created' || data.type === 'user_deleted') loadUsers();
    };
}

// ===== SEARCH =====
function initGlobalSearch() {
    let timeout;
    document.getElementById('global-search')?.addEventListener('input', (e) => {
        clearTimeout(timeout);
        timeout = setTimeout(() => { currentPage = 1; loadUsers(); }, 300);
    });
}

// ===== ADMIN PROFILE =====
async function loadAdminProfile() {
    try {
        const admin = await authFetch('/api/auth/me');
        currentAdminId = admin.id;
        headerNickname = admin.nickname;
        document.getElementById('header-nickname').textContent = admin.nickname;
        document.getElementById('header-avatar').src = admin.avatar_url || `https://ui-avatars.com/api/?name=${encodeURIComponent(admin.nickname)}&background=6366f1&color=fff`;
    } catch (e) { console.error('Admin profile error:', e); }
}

async function loadSettings() {
    try {
        const settings = await authFetch('/api/settings');
        perPage = parseInt(settings.items_per_page) || 10;
    } catch (e) {}
}

// ===== DARK MODE =====
function toggleDarkMode() {
    const isDark = !document.body.classList.contains('dark-mode');
    localStorage.setItem('darkMode', isDark);
    document.body.classList.toggle('dark-mode', isDark);
    document.documentElement.classList.toggle('dark-mode', isDark);
}

// ===== CHARTS =====
function renderChart(id, type, data) {
    const ctx = document.getElementById(id)?.getContext('2d');
    if (!ctx) return;
    if (charts[id]) charts[id].destroy();
    charts[id] = new Chart(ctx, {
        type,
        data,
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: type === 'doughnut' } },
            scales: type !== 'doughnut' ? { y: { beginAtZero: true } } : {}
        }
    });
}

// ===== UTILITIES =====
async function authFetch(url, method = 'GET', body = null) {
    const opts = {
        method,
        headers: { 'Authorization': `Bearer ${localStorage.getItem(TOKEN_KEY)}`, 'Content-Type': 'application/json' }
    };
    if (body) opts.body = JSON.stringify(body);
    const res = await fetch(API + url, opts);
    if (res.status === 401) { logout(); throw new Error('Unauthorized'); }
    if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Error');
    }
    if (res.status === 204) return null;
    return res.json();
}

function updateText(id, value) {
    const el = document.getElementById(id);
    if (el && el.textContent !== String(value)) el.textContent = value;
}

function formatDate(d) {
    if (!d) return '-';
    return new Date(d).toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' });
}

function formatBytes(bytes) {
    if (!bytes) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

function esc(str) { return str ? String(str).replace(/</g, '&lt;').replace(/>/g, '&gt;') : ''; }

function logout() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem('user_email');
    window.location.href = 'login.html';
}

// Close dropdowns on outside click
document.addEventListener('click', (e) => {
    if (!e.target.closest('.notification-bell') && !e.target.closest('.notifications-dropdown')) {
        document.getElementById('notifications-dropdown').style.display = 'none';
    }
});
