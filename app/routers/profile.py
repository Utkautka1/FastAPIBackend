from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel, EmailStr
from datetime import datetime

from app.database import get_db
from app.routers.auth import get_current_admin_user
from app.models.user import User
from app.models.audit import AuditLog
from app.core.security import get_password_hash, verify_password
from app.services.user_service import log_action

router = APIRouter(prefix="/api/profile", tags=["profile"])

class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str

class ProfileUpdateRequest(BaseModel):
    nickname: Optional[str] = None
    email: Optional[EmailStr] = None

class LoginHistoryResponse(BaseModel):
    action: str
    details: Optional[str]
    ip_address: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

@router.get("")
async def get_profile(
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Получить профиль текущего пользователя"""
    return {
        "id": admin.id,
        "nickname": admin.nickname,
        "email": admin.email,
        "role": admin.role,
        "avatar_url": admin.avatar_url,
        "is_2fa_enabled": admin.is_2fa_enabled,
        "last_login": admin.last_login,
        "login_count": admin.login_count,
        "created_at": admin.created_at
    }

@router.put("")
async def update_profile(
    data: ProfileUpdateRequest,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Обновить профиль"""
    if data.nickname:
        # Проверяем уникальность
        existing = db.query(User).filter(User.nickname == data.nickname, User.id != admin.id).first()
        if existing:
            raise HTTPException(status_code=400, detail="Этот никнейм уже занят")
        admin.nickname = data.nickname
    
    if data.email:
        existing = db.query(User).filter(User.email == data.email, User.id != admin.id).first()
        if existing:
            raise HTTPException(status_code=400, detail="Этот email уже занят")
        admin.email = data.email
    
    db.commit()
    log_action(db, admin.id, "PROFILE_UPDATE", "Профиль обновлён")
    
    return {"message": "Профиль обновлён"}

@router.post("/change-password")
async def change_password(
    data: PasswordChangeRequest,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Сменить пароль"""
    # Проверяем текущий пароль
    if not verify_password(data.current_password, admin.password):
        raise HTTPException(status_code=400, detail="Неверный текущий пароль")
    
    # Проверяем что новый пароль отличается
    if data.current_password == data.new_password:
        raise HTTPException(status_code=400, detail="Новый пароль должен отличаться от текущего")
    
    # Проверяем длину
    if len(data.new_password) < 6:
        raise HTTPException(status_code=400, detail="Пароль должен быть минимум 6 символов")
    
    admin.password = get_password_hash(data.new_password)
    db.commit()
    
    log_action(db, admin.id, "PASSWORD_CHANGE", "Пароль изменён")
    
    return {"message": "Пароль успешно изменён"}

@router.get("/login-history", response_model=List[LoginHistoryResponse])
async def get_login_history(
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """История входов текущего пользователя"""
    logs = db.query(AuditLog).filter(
        AuditLog.user_id == admin.id,
        AuditLog.action.in_(["LOGIN", "LOGIN_FAILED", "LOGOUT", "PASSWORD_CHANGE"])
    ).order_by(AuditLog.created_at.desc()).limit(50).all()
    
    return logs

# === 2FA ===

@router.post("/2fa/enable")
async def enable_2fa(
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Включить 2FA - генерирует секрет для TOTP"""
    import pyotp
    import qrcode
    import io
    import base64
    
    # Генерируем секрет
    secret = pyotp.random_base32()
    admin.totp_secret = secret
    db.commit()
    
    # Генерируем URI для QR-кода
    totp = pyotp.TOTP(secret)
    provisioning_uri = totp.provisioning_uri(
        name=admin.email,
        issuer_name="Admin Panel"
    )
    
    # Генерируем QR-код как base64
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(provisioning_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Конвертируем в base64
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    qr_base64 = base64.b64encode(buffer.getvalue()).decode()
    
    return {
        "secret": secret,
        "qr_base64": f"data:image/png;base64,{qr_base64}",
        "message": "Отсканируйте QR-код в приложении аутентификации"
    }

@router.post("/2fa/verify")
async def verify_2fa(
    code: str,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Подтвердить включение 2FA"""
    import pyotp
    
    if not admin.totp_secret:
        raise HTTPException(status_code=400, detail="2FA не инициализирована")
    
    totp = pyotp.TOTP(admin.totp_secret)
    if totp.verify(code):
        admin.is_2fa_enabled = True
        db.commit()
        log_action(db, admin.id, "2FA_ENABLED", "Двухфакторная аутентификация включена")
        return {"message": "2FA успешно включена"}
    else:
        raise HTTPException(status_code=400, detail="Неверный код")

@router.post("/2fa/disable")
async def disable_2fa(
    code: str,
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    """Отключить 2FA"""
    import pyotp
    
    if not admin.is_2fa_enabled:
        raise HTTPException(status_code=400, detail="2FA не включена")
    
    totp = pyotp.TOTP(admin.totp_secret)
    if totp.verify(code):
        admin.is_2fa_enabled = False
        admin.totp_secret = None
        db.commit()
        log_action(db, admin.id, "2FA_DISABLED", "Двухфакторная аутентификация отключена")
        return {"message": "2FA отключена"}
    else:
        raise HTTPException(status_code=400, detail="Неверный код")

