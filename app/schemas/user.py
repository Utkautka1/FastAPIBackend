# Схемы пользователя - Pydantic модели для валидации данных
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr


class UserBase(BaseModel):
    """
    Базовая схема пользователя - общие поля
    """
    nickname: str  # Никнейм пользователя
    email: EmailStr  # Email пользователя (валидация формата)
    role: str = "user"  # Роль пользователя - по умолчанию "user"
    avatar_url: Optional[str] = None  # URL аватара


class UserCreate(UserBase):
    """
    Схема для создания пользователя - включает пароль
    """
    password: str  # Пароль пользователя


class UserUpdate(BaseModel):
    """
    Схема для обновления пользователя - все поля опциональны
    """
    nickname: Optional[str] = None  # Опциональный никнейм
    email: Optional[EmailStr] = None  # Опциональный email
    password: Optional[str] = None  # Опциональный пароль
    role: Optional[str] = None  # Опциональная роль


class UserResponse(UserBase):
    """
    Схема ответа с данными пользователя - исключает пароль
    """
    id: str
    role: str
    is_blocked: bool = False
    block_reason: Optional[str] = None
    last_login: Optional[datetime] = None
    login_count: int = 0
    is_2fa_enabled: bool = False
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    """
    Схема для входа пользователя
    """
    email: EmailStr  # Email для входа
    password: str  # Пароль для входа


class Token(BaseModel):
    """
    Схема токена доступа
    """
    access_token: str  # JWT токен
    token_type: str = "bearer"  # Тип токена

