# Конфигурация приложения - загрузка переменных окружения и настройка параметров
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Настройки базы данных
    DATABASE_URL: str = "sqlite:///./admin_panel.db"  # URL подключения к SQLite базе данных (по умолчанию)
    
    # Настройки JWT
    SECRET_KEY: str  # Секретный ключ для подписи JWT токенов
    ALGORITHM: str = "HS256"  # Алгоритм шифрования для JWT
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30  # Время жизни токена в минутах
    
    # Настройки приложения
    DEBUG: bool = True  # Режим отладки
    HOST: str = "0.0.0.0"  # Хост для запуска сервера
    PORT: int = 8000  # Порт для запуска сервера
    
    # Настройки администратора по умолчанию (для первого создания)
    ADMIN_EMAIL: str = "admin@admin.com"  # Email администратора по умолчанию
    ADMIN_PASSWORD: str = "admin123"  # Пароль администратора по умолчанию
    ADMIN_NICKNAME: str = "admin"  # Nickname администратора по умолчанию
    
    class Config:
        env_file = ".env"  # Файл с переменными окружения
        case_sensitive = True  # Учитывать регистр в переменных окружения


# Создание экземпляра настроек
settings = Settings()

