from sqlalchemy import Column, String, Integer, Boolean, Text, DateTime
from sqlalchemy.sql import func
from app.database import Base

class Settings(Base):
    """
    Глобальные настройки приложения
    """
    __tablename__ = "settings"
    
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value = Column(Text, nullable=True)
    description = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Notification(Base):
    """
    Уведомления для администраторов
    """
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(String(20), nullable=True)  # Кому предназначено (null = всем)
    type = Column(String(50), nullable=False)  # info, warning, error, success
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Permission(Base):
    """
    Разрешения для ролей
    """
    __tablename__ = "permissions"
    
    id = Column(Integer, primary_key=True)
    role = Column(String(50), nullable=False)  # admin, moderator, viewer
    resource = Column(String(100), nullable=False)  # users, settings, analytics
    can_view = Column(Boolean, default=False)
    can_create = Column(Boolean, default=False)
    can_edit = Column(Boolean, default=False)
    can_delete = Column(Boolean, default=False)


class PasswordReset(Base):
    """
    Токены для сброса пароля
    """
    __tablename__ = "password_resets"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(String(20), nullable=False)
    token = Column(String(100), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class UserCustomField(Base):
    """
    Кастомные поля пользователей
    """
    __tablename__ = "user_custom_fields"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(String(20), nullable=False)
    field_name = Column(String(100), nullable=False)
    field_value = Column(Text, nullable=True)


class Backup(Base):
    """
    История бэкапов
    """
    __tablename__ = "backups"
    
    id = Column(Integer, primary_key=True)
    filename = Column(String(255), nullable=False)
    size_bytes = Column(Integer, nullable=True)
    created_by = Column(String(20), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

