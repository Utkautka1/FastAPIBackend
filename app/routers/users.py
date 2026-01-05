# Роутер пользователей - endpoints для управления пользователями
from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc, or_
import csv
import io

from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate, UserResponse
from app.services.user_service import (
    create_user, get_user_by_id, get_users, update_user, delete_user, log_action
)
from app.routers.auth import get_current_user_id, get_current_admin_user

router = APIRouter(prefix="/api/users", tags=["users"])

@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user_endpoint(
    user: UserCreate,
    db: Session = Depends(get_db),
    current_admin = Depends(get_current_admin_user)
):
    """Создание нового пользователя"""
    from app.services.user_service import get_user_by_email
    
    existing_user = get_user_by_email(db, user.email)
    if existing_user:
        raise HTTPException(status_code=400, detail="Email уже занят")
    
    existing_nickname = db.query(User).filter(User.nickname == user.nickname).first()
    if existing_nickname:
        raise HTTPException(status_code=400, detail="Никнейм уже занят")
    
    new_user = create_user(db, user)
    log_action(db, current_admin.id, "CREATE_USER", f"Создан: {new_user.email}")
    return new_user

@router.get("/export")
async def export_users(
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Экспорт пользователей в CSV"""
    users = db.query(User).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Nickname", "Email", "Role", "Blocked", "Created At", "Last Login"])
    
    for u in users:
        writer.writerow([u.id, u.nickname, u.email, u.role, u.is_blocked, u.created_at, u.last_login])
    
    output.seek(0)
    log_action(db, admin.id, "EXPORT_USERS", f"Экспортировано: {len(users)}")
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=users_export.csv"}
    )

@router.get("/audit")
async def get_audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Получение логов аудита"""
    from app.models.audit import AuditLog
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).offset(skip).limit(limit).all()
    return logs

@router.get("")
async def get_users_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    search: str = Query(None),
    role: str = Query(None),
    is_blocked: Optional[bool] = Query(None),
    date_from: str = Query(None),
    date_to: str = Query(None),
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Получение списка пользователей с пагинацией, фильтрами и total"""
    valid_sort_fields = ["id", "nickname", "email", "role", "created_at", "updated_at", "last_login"]
    if sort_by not in valid_sort_fields:
        sort_by = "created_at"
    
    order_func = desc if sort_order == "desc" else asc
    sort_column = getattr(User, sort_by, User.created_at)
    
    query = db.query(User)
    
    # Фильтры
    if search:
        query = query.filter(or_(
            User.nickname.ilike(f"%{search}%"),
            User.email.ilike(f"%{search}%")
        ))
    
    if role:
        query = query.filter(User.role == role)
    
    if is_blocked is not None:
        query = query.filter(User.is_blocked == is_blocked)
    
    if date_from:
        try:
            dt = datetime.strptime(date_from, "%Y-%m-%d")
            query = query.filter(User.created_at >= dt)
        except: pass
    
    if date_to:
        try:
            dt = datetime.strptime(date_to, "%Y-%m-%d") + timedelta(days=1)
            query = query.filter(User.created_at < dt)
        except: pass
    
    total = query.count()
    users = query.order_by(order_func(sort_column)).offset(skip).limit(limit).all()
    
    return {
        "items": users,
        "total": total,
        "page": skip // limit + 1,
        "per_page": limit,
        "pages": (total + limit - 1) // limit if limit else 1
    }

@router.get("/{user_id}", response_model=UserResponse)
async def get_user_endpoint(
    user_id: str,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Получение пользователя по ID"""
    user = get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return user

@router.put("/{user_id}", response_model=UserResponse)
async def update_user_endpoint(
    user_id: str,
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Обновление пользователя"""
    from app.services.user_service import get_user_by_email
    
    if user_update.email:
        existing = get_user_by_email(db, user_update.email)
        if existing and existing.id != user_id:
            raise HTTPException(status_code=400, detail="Email уже занят")
    
    if user_update.nickname:
        existing = db.query(User).filter(User.nickname == user_update.nickname).first()
        if existing and existing.id != user_id:
            raise HTTPException(status_code=400, detail="Никнейм уже занят")
    
    updated_user = update_user(db, user_id, user_update)
    if not updated_user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    log_action(db, admin.id, "UPDATE_USER", f"Обновлён: {updated_user.email}")
    return updated_user

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_endpoint(
    user_id: str,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Удаление пользователя"""
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Нельзя удалить себя")
    
    user = get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    log_action(db, admin.id, "DELETE_USER", f"Удалён: {user.email}")
    delete_user(db, user_id)

# === Блокировка пользователей ===

@router.post("/{user_id}/block")
async def block_user(
    user_id: str,
    reason: str = Query(None),
    days: int = Query(None, description="Дни блокировки (пусто = навсегда)"),
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Заблокировать пользователя"""
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Нельзя заблокировать себя")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    user.is_blocked = True
    user.block_reason = reason
    user.blocked_until = datetime.utcnow() + timedelta(days=days) if days else None
    db.commit()
    
    log_action(db, admin.id, "BLOCK_USER", f"Заблокирован: {user.email}, причина: {reason}")
    
    return {"message": f"Пользователь {user.nickname} заблокирован"}

@router.post("/{user_id}/unblock")
async def unblock_user(
    user_id: str,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Разблокировать пользователя"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    user.is_blocked = False
    user.block_reason = None
    user.blocked_until = None
    db.commit()
    
    log_action(db, admin.id, "UNBLOCK_USER", f"Разблокирован: {user.email}")
    return {"message": f"Пользователь {user.nickname} разблокирован"}
