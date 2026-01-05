# Модель пользователя - определение структуры таблицы users в БД
import secrets
from sqlalchemy import Column, String, DateTime, Boolean, Integer
from sqlalchemy.sql import func
from app.database import Base


def generate_user_id():
    """
    Генерация случайного ID пользователя - 20 символов
    """
    return secrets.token_urlsafe(15)[:20]


class User(Base):
    """
    Модель пользователя в базе данных
    """
    __tablename__ = "users"  # Имя таблицы в БД
    
    # Идентификатор пользователя - 20 случайных символов
    id = Column(String(20), primary_key=True, default=generate_user_id)
    
    # Никнейм пользователя
    nickname = Column(String(100), nullable=False, unique=True)
    
    # Email пользователя
    email = Column(String(255), nullable=False, unique=True)
    
    # Хешированный пароль
    password = Column(String(255), nullable=False)
    
    # Роль пользователя - по умолчанию "user", может быть "admin"
    role = Column(String(20), nullable=False, default="user")
    
    # URL аватара пользователя
    avatar_url = Column(String(255), nullable=True)
    
    # Блокировка пользователя
    is_blocked = Column(Boolean, default=False, nullable=False)
    block_reason = Column(String(255), nullable=True)
    blocked_until = Column(DateTime(timezone=True), nullable=True)  # Временная блокировка
    
    # Отслеживание активности
    last_login = Column(DateTime(timezone=True), nullable=True)
    login_count = Column(Integer, default=0)
    
    # 2FA
    totp_secret = Column(String(32), nullable=True)
    is_2fa_enabled = Column(Boolean, default=False)
    
    # Дата создания записи - автоматически устанавливается при создании
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Дата изменения записи - автоматически обновляется при изменении
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

