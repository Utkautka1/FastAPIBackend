import os
import shutil
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.database import get_db
from app.routers.auth import get_current_admin_user
from app.services.user_service import get_user_by_id, log_action

router = APIRouter(prefix="/api/files", tags=["files"])

UPLOAD_DIR = "static/uploads/avatars"
MAX_FILE_SIZE = 2 * 1024 * 1024  # 2 MB
ALLOWED_TYPES = ["image/png", "image/jpeg", "image/gif", "image/webp"]

os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload-avatar/{user_id}")
async def upload_avatar(
    user_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin = Depends(get_current_admin_user)
):
    # Проверка типа файла
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Разрешены только PNG, JPG, GIF, WebP")
    
    # Проверка размера (читаем файл и проверяем)
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="Файл слишком большой. Максимум 2 МБ")
    
    # Сбрасываем позицию чтения
    await file.seek(0)
    
    user = get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    # Генерация безопасного имени файла
    ext = file.filename.split(".")[-1].lower()
    if ext not in ["png", "jpg", "jpeg", "gif", "webp"]:
        ext = "jpg"
    filename = f"{uuid.uuid4()}.{ext}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    
    # Сохранение файла
    with open(filepath, "wb") as buffer:
        buffer.write(contents)
    
    # Удаление старого аватара
    old_avatar = user.avatar_url
    if old_avatar and old_avatar.startswith("/static"):
        old_path = old_avatar.lstrip("/")
        if os.path.exists(old_path):
            try:
                os.remove(old_path)
            except:
                pass  # Игнорируем ошибки удаления
    
    # Обновление в БД
    user.avatar_url = f"/static/uploads/avatars/{filename}"
    db.commit()
    
    # Логирование действия
    log_action(db, admin.id, "UPLOAD_AVATAR", f"User: {user_id}, File: {filename}")
    
    return {"url": user.avatar_url, "message": "Аватар успешно загружен"}

