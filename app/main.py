# Главный файл приложения - точка входа FastAPI
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import os
from app.database import engine, Base
from app.routers import auth, users, analytics, files
from app.routers import settings as settings_router
from app.routers import bulk, profile
from app.core.websocket_manager import manager
from app.core.security_middleware import (
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    setup_cors
)
from app.core.config import settings

# Создаем папки
os.makedirs("static/uploads/avatars", exist_ok=True)
os.makedirs("backups", exist_ok=True)

# Импортируем модели для создания таблиц
from app.models.user import User
from app.models.audit import AuditLog
from app.models.settings import Settings, Notification, Permission, PasswordReset, Backup, UserCustomField

# Создаем таблицы в БД при запуске
try:
    Base.metadata.create_all(bind=engine)
except Exception as e:
    print(f"Предупреждение: Не удалось подключиться к БД: {e}")

# Создаем экземпляр FastAPI приложения
app = FastAPI(
    title="Admin Panel API",
    description="API для управления пользователями и админ панелью",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# WebSocket эндпоинт для real-time обновлений
@app.websocket("/ws/stats")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# Добавляем middleware для безопасности
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, requests_per_minute=60)
setup_cors(app)

# Подключаем роутеры
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(analytics.router)
app.include_router(files.router)
app.include_router(settings_router.router)
app.include_router(bulk.router)
app.include_router(profile.router)

# Монтируем статические файлы
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/admin", StaticFiles(directory="app/admin", html=True), name="admin")


@app.get("/", response_class=HTMLResponse)
async def root():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta http-equiv="refresh" content="0; url=/admin/index.html">
    </head>
    <body>
        <p>Перенаправление на админ панель...</p>
    </body>
    </html>
    """


@app.get("/health")
async def health_check():
    return {"status": "ok", "version": "2.0.0"}
