# Роутер аналитики - endpoints для статистики пользователей
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.user_service import get_user_statistics
from app.routers.auth import get_current_admin_user


router = APIRouter(prefix="/api/analytics", tags=["analytics"])  # Префикс и теги для Swagger


@router.get("/users")
async def get_user_analytics(
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin_user)
):
    """
    Получение статистики пользователей (требует аутентификации)
    Возвращает общее количество, за день/неделю/месяц и данные для графика
    """
    statistics = get_user_statistics(db)
    
    return statistics

