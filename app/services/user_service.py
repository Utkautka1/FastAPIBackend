# Сервис пользователей - бизнес-логика для работы с пользователями
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, asc, or_
from typing import List, Optional, Dict
from datetime import datetime, timedelta
from app.models.user import User
from app.models.audit import AuditLog
from app.schemas.user import UserCreate, UserUpdate
from app.core.security import get_password_hash, verify_password

def log_action(db: Session, user_id: str, action: str, details: str = None, ip: str = None):
    """
    Запись действия в аудит
    """
    log = AuditLog(user_id=user_id, action=action, details=details, ip_address=ip)
    db.add(log)
    db.commit()

def create_user(db: Session, user: UserCreate) -> User:
    """
    Создание нового пользователя - добавляет пользователя в БД
    """
    # Хешируем пароль перед сохранением
    hashed_password = get_password_hash(user.password)
    
    # Валидируем роль - только "user" или "admin"
    role = user.role if user.role in ["user", "admin"] else "user"
    
    # Создаем объект пользователя
    db_user = User(
        nickname=user.nickname,
        email=user.email,
        password=hashed_password,
        role=role
    )
    
    # Добавляем в сессию и сохраняем
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    # Real-time уведомление
    import asyncio
    from app.core.websocket_manager import manager
    asyncio.create_task(manager.broadcast({"event": "USER_CREATED", "total": db.query(func.count(User.id)).scalar()}))
    
    return db_user


def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
    """
    Получение пользователя по ID
    """
    return db.query(User).filter(User.id == user_id).first()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """
    Получение пользователя по email
    """
    return db.query(User).filter(User.email == email).first()


def get_users(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    search: str = None
) -> List[User]:
    """
    Получение списка пользователей с поиском
    """
    order_func = desc if sort_order == "desc" else asc
    sort_column = getattr(User, sort_by, User.created_at)
    
    query = db.query(User)
    
    if search:
        search_filter = f"%{search}%"
        query = query.filter(or_(
            User.nickname.ilike(search_filter),
            User.email.ilike(search_filter)
        ))
    
    return query.order_by(order_func(sort_column)).offset(skip).limit(limit).all()


def update_user(db: Session, user_id: str, user_update: UserUpdate) -> Optional[User]:
    """
    Обновление данных пользователя
    """
    # Получаем пользователя из БД
    db_user = get_user_by_id(db, user_id)
    
    if not db_user:
        return None
    
    # Обновляем поля, если они указаны
    update_data = user_update.dict(exclude_unset=True)
    
    if "password" in update_data:
        # Хешируем новый пароль
        update_data["password"] = get_password_hash(update_data["password"])
    
    # Валидируем роль, если она указана
    if "role" in update_data:
        if update_data["role"] not in ["user", "admin"]:
            update_data["role"] = "user"
    
    # Применяем обновления
    for field, value in update_data.items():
        setattr(db_user, field, value)
    
    # Сохраняем изменения
    db.commit()
    db.refresh(db_user)
    
    return db_user


def delete_user(db: Session, user_id: str) -> bool:
    """
    Удаление пользователя
    """
    # Получаем пользователя из БД
    db_user = get_user_by_id(db, user_id)
    
    if not db_user:
        return False
    
    # Удаляем пользователя
    db.delete(db_user)
    db.commit()
    
    # Real-time уведомление
    import asyncio
    from app.core.websocket_manager import manager
    asyncio.create_task(manager.broadcast({"event": "USER_DELETED", "total": db.query(func.count(User.id)).scalar()}))
    
    return True


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    """
    Аутентификация пользователя - проверка email и пароля
    """
    # Получаем пользователя по email
    user = get_user_by_email(db, email)
    
    if not user:
        return None
    
    # Проверяем пароль
    if not verify_password(password, user.password):
        return None
    
    return user


def get_user_statistics(db: Session) -> Dict:
    """
    Расширенная статистика пользователей для аналитики
    """
    # Общее количество
    total_users = db.query(func.count(User.id)).scalar()
    
    # Регистрации за периоды
    today = datetime.utcnow().date()
    users_today = db.query(func.count(User.id)).filter(func.date(User.created_at) == today).scalar()
    
    week_ago = datetime.utcnow() - timedelta(days=7)
    users_week = db.query(func.count(User.id)).filter(User.created_at >= week_ago).scalar()
    
    month_ago = datetime.utcnow() - timedelta(days=30)
    users_month = db.query(func.count(User.id)).filter(User.created_at >= month_ago).scalar()
    
    # 1. Динамика регистраций (30 дней)
    days_ago = datetime.utcnow() - timedelta(days=30)
    daily_stats = db.query(
        func.date(User.created_at).label('date'),
        func.count(User.id).label('count')
    ).filter(User.created_at >= days_ago).group_by(func.date(User.created_at)).all()
    
    # 2. Распределение по ролям
    role_stats = db.query(
        User.role,
        func.count(User.id).label('count')
    ).group_by(User.role).all()
    
    # 3. Активность по часам (за всё время)
    hour_stats = db.query(
        func.strftime('%H', User.created_at).label('hour'),
        func.count(User.id).label('count')
    ).group_by('hour').all()
    
    # 4. Активность по дням недели
    # В SQLite 0=Sunday, 6=Saturday
    weekday_stats = db.query(
        func.strftime('%w', User.created_at).label('weekday'),
        func.count(User.id).label('count')
    ).group_by('weekday').all()
    
    return {
        "total_users": total_users,
        "users_today": users_today,
        "users_week": users_week,
        "users_month": users_month,
        "chart_data": [{"date": str(s.date), "count": s.count} for s in daily_stats],
        "role_data": [{"role": s.role, "count": s.count} for s in role_stats],
        "hour_data": [{"hour": s.hour, "count": s.count} for s in hour_stats],
        "weekday_data": [{"weekday": s.weekday, "count": s.count} for s in weekday_stats]
    }

