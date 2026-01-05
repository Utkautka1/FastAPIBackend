# Скрипт для создания первого администратора
from app.database import SessionLocal, engine, Base
from app.models.user import User
from app.services.user_service import get_user_by_email, create_user
from app.schemas.user import UserCreate
from app.core.config import settings
import sys

# Создаем таблицы, если их нет
Base.metadata.create_all(bind=engine)

def create_admin(email=None, nickname=None, password=None):
    """
    Создание первого администратора с дефолтными данными
    """
    db = SessionLocal()
    
    try:
        # Используем данные из .env если не указаны
        if email is None:
            email = settings.ADMIN_EMAIL
        if nickname is None:
            nickname = settings.ADMIN_NICKNAME
        if password is None:
            password = settings.ADMIN_PASSWORD
        
        # Проверяем, не существует ли уже пользователь с таким email
        existing_user = get_user_by_email(db, email)
        if existing_user:
            print(f"[INFO] Пользователь с email {email} уже существует!")
            print(f"      Email: {existing_user.email}")
            print(f"      Nickname: {existing_user.nickname}")
            print()
            print("Используйте эти данные для входа:")
            print(f"  Email: {existing_user.email}")
            print(f"  Пароль: (установленный при создании)")
            return existing_user
        
        # Проверяем, не существует ли уже пользователь с таким nickname
        existing_nickname = db.query(User).filter(User.nickname == nickname).first()
        if existing_nickname:
            print(f"[INFO] Пользователь с nickname {nickname} уже существует!")
            print(f"      Email: {existing_nickname.email}")
            print(f"      Nickname: {existing_nickname.nickname}")
            return existing_nickname
        
        # Создаем администратора с ролью admin
        admin_data = UserCreate(
            email=email,
            nickname=nickname,
            password=password,
            role="admin"
        )
        
        admin = create_user(db, admin_data)
        
        print()
        print("=" * 50)
        print("Администратор успешно создан!")
        print("=" * 50)
        print(f"Email:    {admin.email}")
        print(f"Nickname: {admin.nickname}")
        print(f"Password: {password}")
        print()
        print("Используйте эти данные для входа в админ панель:")
        print(f"  Email:    {admin.email}")
        print(f"  Пароль:   {password}")
        print("=" * 50)
        
        return admin
        
    except Exception as e:
        print(f"[ERROR] Ошибка при создании администратора: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        db.close()

if __name__ == "__main__":
    # Используем дефолтные значения или аргументы командной строки
    if len(sys.argv) > 1:
        email = sys.argv[1] if len(sys.argv) > 1 else "admin@admin.com"
        nickname = sys.argv[2] if len(sys.argv) > 2 else "admin"
        password = sys.argv[3] if len(sys.argv) > 3 else "admin123"
        create_admin(email, nickname, password)
    else:
        # Дефолтные значения
        create_admin()

