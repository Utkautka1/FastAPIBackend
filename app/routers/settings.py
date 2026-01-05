from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session
from typing import Dict, List, Optional
from pydantic import BaseModel
import os
import shutil
import json
from datetime import datetime

from app.database import get_db
from app.routers.auth import get_current_admin_user
from app.services.settings_service import (
    get_all_settings, bulk_update_settings, get_setting, set_setting,
    get_notifications, mark_notification_read, mark_all_notifications_read, create_notification
)
from app.models.settings import Backup

router = APIRouter(prefix="/api/settings", tags=["settings"])

class SettingsUpdate(BaseModel):
    settings: Dict[str, str]

class NotificationResponse(BaseModel):
    id: int
    type: str
    title: str
    message: Optional[str]
    is_read: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# === Настройки ===

@router.get("")
async def get_settings(
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Получить все настройки"""
    settings = get_all_settings(db)
    # Маскируем чувствительные данные
    if settings.get("openai_api_key"):
        settings["openai_api_key"] = settings["openai_api_key"][:10] + "..." if len(settings["openai_api_key"]) > 10 else "***"
    return settings

@router.put("")
async def update_settings(
    data: SettingsUpdate,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Обновить настройки"""
    bulk_update_settings(db, data.settings)
    create_notification(db, "Настройки обновлены", f"Администратор {admin.email} изменил настройки", "info")
    return {"message": "Настройки сохранены"}

# === Уведомления ===

@router.get("/notifications", response_model=List[NotificationResponse])
async def get_user_notifications(
    unread_only: bool = False,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Получить уведомления"""
    return get_notifications(db, admin.id, unread_only)

@router.post("/notifications/{notification_id}/read")
async def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Отметить уведомление как прочитанное"""
    mark_notification_read(db, notification_id)
    return {"success": True}

@router.post("/notifications/read-all")
async def mark_all_read(
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Отметить все как прочитанные"""
    count = mark_all_notifications_read(db, admin.id)
    return {"marked": count}

# === Бэкапы ===

BACKUP_DIR = "backups"
os.makedirs(BACKUP_DIR, exist_ok=True)

@router.post("/backup")
async def create_backup(
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Создать бэкап базы данных"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"backup_{timestamp}.db"
    filepath = os.path.join(BACKUP_DIR, filename)
    
    # Копируем файл БД
    source_db = "admin_panel.db"
    if os.path.exists(source_db):
        shutil.copy2(source_db, filepath)
        size = os.path.getsize(filepath)
        
        # Сохраняем запись о бэкапе
        backup = Backup(filename=filename, size_bytes=size, created_by=admin.id)
        db.add(backup)
        db.commit()
        
        create_notification(db, "Бэкап создан", f"Файл: {filename}", "success")
        return {"filename": filename, "size": size}
    
    raise HTTPException(status_code=500, detail="Не удалось создать бэкап")

@router.get("/backups")
async def list_backups(
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Список бэкапов"""
    backups = db.query(Backup).order_by(Backup.created_at.desc()).all()
    return [{"id": b.id, "filename": b.filename, "size": b.size_bytes, "created_at": b.created_at} for b in backups]

@router.get("/backup/{filename}")
async def download_backup(
    filename: str,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Скачать бэкап"""
    filepath = os.path.join(BACKUP_DIR, filename)
    if os.path.exists(filepath):
        return FileResponse(filepath, filename=filename, media_type="application/octet-stream")
    raise HTTPException(status_code=404, detail="Бэкап не найден")

@router.delete("/backup/{backup_id}")
async def delete_backup(
    backup_id: int,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Удалить бэкап"""
    backup = db.query(Backup).filter(Backup.id == backup_id).first()
    if backup:
        filepath = os.path.join(BACKUP_DIR, backup.filename)
        if os.path.exists(filepath):
            os.remove(filepath)
        db.delete(backup)
        db.commit()
        return {"success": True}
    raise HTTPException(status_code=404, detail="Бэкап не найден")

