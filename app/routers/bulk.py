from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
import csv
import io
from datetime import datetime

from app.database import get_db
from app.routers.auth import get_current_admin_user
from app.models.user import User
from app.services.user_service import log_action
from app.services.settings_service import create_notification

router = APIRouter(prefix="/api/bulk", tags=["bulk"])

class BulkDeleteRequest(BaseModel):
    user_ids: List[str]

class BulkRoleRequest(BaseModel):
    user_ids: List[str]
    role: str

class BulkBlockRequest(BaseModel):
    user_ids: List[str]
    block: bool
    reason: Optional[str] = None

# === Массовые действия ===

@router.post("/delete")
async def bulk_delete_users(
    data: BulkDeleteRequest,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Массовое удаление пользователей"""
    # Не даем удалить себя
    if admin.id in data.user_ids:
        raise HTTPException(status_code=400, detail="Нельзя удалить свой аккаунт")
    
    deleted = 0
    for user_id in data.user_ids:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            db.delete(user)
            deleted += 1
    
    db.commit()
    log_action(db, admin.id, "BULK_DELETE", f"Удалено пользователей: {deleted}")
    create_notification(db, "Массовое удаление", f"Удалено {deleted} пользователей", "warning")
    
    return {"deleted": deleted}

@router.post("/role")
async def bulk_change_role(
    data: BulkRoleRequest,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Массовое изменение роли"""
    if data.role not in ["user", "admin", "moderator", "viewer"]:
        raise HTTPException(status_code=400, detail="Недопустимая роль")
    
    updated = 0
    for user_id in data.user_ids:
        user = db.query(User).filter(User.id == user_id).first()
        if user and user.id != admin.id:  # Не даем менять свою роль
            user.role = data.role
            updated += 1
    
    db.commit()
    log_action(db, admin.id, "BULK_ROLE_CHANGE", f"Изменено пользователей: {updated}, роль: {data.role}")
    
    return {"updated": updated}

@router.post("/block")
async def bulk_block_users(
    data: BulkBlockRequest,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Массовая блокировка/разблокировка"""
    updated = 0
    for user_id in data.user_ids:
        user = db.query(User).filter(User.id == user_id).first()
        if user and user.id != admin.id:
            user.is_blocked = data.block
            user.block_reason = data.reason if data.block else None
            updated += 1
    
    db.commit()
    action = "заблокировано" if data.block else "разблокировано"
    log_action(db, admin.id, "BULK_BLOCK", f"{action} пользователей: {updated}")
    
    return {"updated": updated}

# === Импорт пользователей ===

@router.post("/import")
async def import_users(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Импорт пользователей из CSV"""
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Только CSV файлы")
    
    contents = await file.read()
    decoded = contents.decode('utf-8')
    
    reader = csv.DictReader(io.StringIO(decoded))
    
    created = 0
    errors = []
    
    from app.core.security import get_password_hash
    import secrets
    import string
    
    for row_num, row in enumerate(reader, start=2):
        try:
            nickname = row.get('nickname', '').strip()
            email = row.get('email', '').strip()
            role = row.get('role', 'user').strip()
            password = row.get('password', '').strip()
            
            if not nickname or not email:
                errors.append(f"Строка {row_num}: отсутствует nickname или email")
                continue
            
            # Проверяем уникальность
            if db.query(User).filter(User.email == email).first():
                errors.append(f"Строка {row_num}: email {email} уже существует")
                continue
            
            # Генерируем пароль если не указан
            if not password:
                password = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(12))
            
            # Создаем пользователя
            user = User(
                nickname=nickname,
                email=email,
                password=get_password_hash(password),
                role=role if role in ['user', 'admin', 'moderator', 'viewer'] else 'user'
            )
            db.add(user)
            created += 1
            
        except Exception as e:
            errors.append(f"Строка {row_num}: {str(e)}")
    
    db.commit()
    log_action(db, admin.id, "IMPORT_USERS", f"Импортировано: {created}, ошибок: {len(errors)}")
    create_notification(db, "Импорт завершён", f"Создано {created} пользователей", "success")
    
    return {
        "created": created,
        "errors": errors[:10]  # Возвращаем только первые 10 ошибок
    }

@router.get("/import/template")
async def get_import_template(admin = Depends(get_current_admin_user)):
    """Скачать шаблон CSV для импорта"""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['nickname', 'email', 'password', 'role'])
    writer.writerow(['john_doe', 'john@example.com', 'password123', 'user'])
    writer.writerow(['jane_admin', 'jane@example.com', '', 'admin'])
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=import_template.csv"}
    )

