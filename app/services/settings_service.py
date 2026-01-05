from sqlalchemy.orm import Session
from typing import Optional, Dict, List
from app.models.settings import Settings, Notification
import json

# Значения по умолчанию
DEFAULT_SETTINGS = {
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "notifications_enabled": "true",
    "email_notifications": "false",
    "theme": "light",
    "items_per_page": "10",
    "session_timeout": "30",
    "allow_registration": "true",
    "require_email_verification": "false",
    "max_login_attempts": "5",
    "openai_api_key": "",
    "ai_assistant_enabled": "false"
}

def get_setting(db: Session, key: str) -> Optional[str]:
    """Получить значение настройки"""
    setting = db.query(Settings).filter(Settings.key == key).first()
    if setting:
        return setting.value
    return DEFAULT_SETTINGS.get(key)

def set_setting(db: Session, key: str, value: str, description: str = None) -> Settings:
    """Установить значение настройки"""
    setting = db.query(Settings).filter(Settings.key == key).first()
    if setting:
        setting.value = value
        if description:
            setting.description = description
    else:
        setting = Settings(key=key, value=value, description=description)
        db.add(setting)
    db.commit()
    db.refresh(setting)
    return setting

def get_all_settings(db: Session) -> Dict[str, str]:
    """Получить все настройки"""
    settings = db.query(Settings).all()
    result = DEFAULT_SETTINGS.copy()
    for s in settings:
        result[s.key] = s.value
    return result

def bulk_update_settings(db: Session, settings_dict: Dict[str, str]) -> bool:
    """Массовое обновление настроек"""
    for key, value in settings_dict.items():
        set_setting(db, key, value)
    return True

# Уведомления
def create_notification(db: Session, title: str, message: str = None, 
                       type: str = "info", user_id: str = None) -> Notification:
    """Создать уведомление"""
    notif = Notification(
        title=title,
        message=message,
        type=type,
        user_id=user_id
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif

def get_notifications(db: Session, user_id: str = None, 
                     unread_only: bool = False, limit: int = 50) -> List[Notification]:
    """Получить уведомления"""
    query = db.query(Notification)
    if user_id:
        query = query.filter((Notification.user_id == user_id) | (Notification.user_id == None))
    if unread_only:
        query = query.filter(Notification.is_read == False)
    return query.order_by(Notification.created_at.desc()).limit(limit).all()

def mark_notification_read(db: Session, notification_id: int) -> bool:
    """Отметить уведомление как прочитанное"""
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if notif:
        notif.is_read = True
        db.commit()
        return True
    return False

def mark_all_notifications_read(db: Session, user_id: str = None) -> int:
    """Отметить все уведомления как прочитанные"""
    query = db.query(Notification).filter(Notification.is_read == False)
    if user_id:
        query = query.filter((Notification.user_id == user_id) | (Notification.user_id == None))
    count = query.update({Notification.is_read: True})
    db.commit()
    return count

