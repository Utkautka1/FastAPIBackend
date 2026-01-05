# Middleware для безопасности - защита от различных уязвимостей
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
import time
from collections import defaultdict
from typing import Dict, Tuple
import re


# Rate limiting - ограничение количества запросов
class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware для ограничения количества запросов от одного IP
    Защита от DDoS и brute force атак
    """
    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests: Dict[str, list] = defaultdict(list)
    
    async def dispatch(self, request: Request, call_next):
        # Получаем IP адрес клиента
        client_ip = request.client.host if request.client else "unknown"
        
        # Не ограничиваем запросы с локального хоста для удобства разработки
        if client_ip in ["127.0.0.1", "localhost", "::1"]:
            return await call_next(request)
            
        # Получаем текущее время
        current_time = time.time()
        
        # Очищаем старые запросы (старше 1 минуты)
        if client_ip in self.requests:
            self.requests[client_ip] = [
                req_time for req_time in self.requests[client_ip]
                if current_time - req_time < 60
            ]
        
        # Проверяем лимит запросов
        if len(self.requests[client_ip]) >= self.requests_per_minute:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Слишком много запросов. Попробуйте позже."}
            )
        
        # Добавляем текущий запрос
        self.requests[client_ip].append(current_time)
        
        # Продолжаем обработку запроса
        response = await call_next(request)
        return response


# Защита от SQL Injection - валидация входных данных
def validate_input(data: str, max_length: int = 1000) -> str:
    """
    Валидация входных данных - защита от SQL injection и XSS
    """
    if not isinstance(data, str):
        return ""
    
    # Ограничиваем длину
    if len(data) > max_length:
        data = data[:max_length]
    
    # Удаляем опасные символы для SQL injection
    dangerous_chars = ["'", '"', ";", "--", "/*", "*/", "xp_", "sp_"]
    for char in dangerous_chars:
        if char in data.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Недопустимые символы в данных"
            )
    
    # Удаляем HTML теги для защиты от XSS
    data = re.sub(r'<[^>]+>', '', data)
    
    return data.strip()


# Защита от XSS в ответах
def sanitize_output(data: any) -> any:
    """
    Очистка выходных данных от потенциально опасного контента
    """
    if isinstance(data, str):
        # Экранируем HTML символы
        data = data.replace("<", "&lt;").replace(">", "&gt;")
        data = data.replace("&", "&amp;").replace('"', "&quot;").replace("'", "&#x27;")
    elif isinstance(data, dict):
        return {key: sanitize_output(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [sanitize_output(item) for item in data]
    
    return data


# Настройка CORS для безопасности
def setup_cors(app):
    """
    Настройка CORS middleware с безопасными параметрами
    """
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8000"],  # Только локальный хост
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],  # Только необходимые методы
        allow_headers=["Content-Type", "Authorization"],  # Только необходимые заголовки
        max_age=3600,  # Кеширование preflight запросов на 1 час
    )


# Защита заголовков безопасности
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware для добавления заголовков безопасности
    """
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        # Добавляем заголовки безопасности
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        
        # Настройка Content Security Policy (CSP)
        # Разрешаем self, CDN ресурсы и инлайн скрипты для Chart.js и FontAwesome
        csp = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
            "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com; "
            "img-src 'self' data: https://ui-avatars.com; "
            "connect-src 'self' ws://localhost:* wss://localhost:*;"
        )
        response.headers["Content-Security-Policy"] = csp
        
        return response

