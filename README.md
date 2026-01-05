# FastAPI Admin Panel

Админ панель для управления пользователями на FastAPI с SQLite.

## Структура проекта

```
petproject/
├── app/
│   ├── admin/              # Frontend админ панели
│   │   ├── index.html     # Главная страница
│   │   ├── users.html     # Управление пользователями
│   │   ├── analytics.html # Аналитика
│   │   ├── login.html     # Страница входа
│   │   ├── styles.css     # Стили
│   │   ├── auth.js        # Аутентификация
│   │   ├── dashboard.js   # Скрипт главной страницы
│   │   ├── users.js       # Скрипт управления пользователями
│   │   └── analytics.js   # Скрипт аналитики
│   ├── core/              # Ядро приложения
│   │   ├── config.py      # Конфигурация
│   │   └── security.py    # JWT и безопасность
│   ├── models/            # SQLAlchemy модели
│   │   └── user.py        # Модель пользователя
│   ├── schemas/           # Pydantic схемы
│   │   └── user.py        # Схемы пользователя
│   ├── services/          # Бизнес-логика
│   │   └── user_service.py # Сервис пользователей
│   ├── routers/           # API роутеры
│   │   ├── auth.py        # Аутентификация
│   │   ├── users.py       # Управление пользователями
│   │   └── analytics.py   # Аналитика
│   ├── database.py        # Подключение к БД
│   └── main.py            # Главный файл приложения
├── venv/                  # Виртуальное окружение
├── .env                   # Переменные окружения
├── requirements.txt       # Зависимости
└── README.md             # Документация
```

## Установка

1. Активируйте виртуальное окружение:
```bash
# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

2. Установите зависимости:
```bash
pip install -r requirements.txt
```

3. Настройте файл `.env` (уже создан с настройками по умолчанию):
```env
DATABASE_URL=sqlite:///./admin_panel.db
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
DEBUG=True
HOST=0.0.0.0
PORT=8000
```

**Примечание:** SQLite не требует отдельного сервера - база данных создается автоматически в файле `admin_panel.db`

4. Запустите приложение:
```bash
uvicorn app.main:app --reload
```

5. Откройте в браузере:
- API документация: http://localhost:8000/docs
- Админ панель: http://localhost:8000/admin/index.html

## Функционал

### API Endpoints

- `POST /api/auth/register` - Регистрация пользователя
- `POST /api/auth/login` - Вход в систему
- `GET /api/users` - Список пользователей (с пагинацией и сортировкой)
- `POST /api/users` - Создание пользователя
- `GET /api/users/{user_id}` - Получение пользователя
- `PUT /api/users/{user_id}` - Обновление пользователя
- `DELETE /api/users/{user_id}` - Удаление пользователя
- `GET /api/analytics/users` - Статистика пользователей

### Админ панель

- **Главная страница** - общая статистика и график регистраций
- **Управление пользователями** - CRUD операции, сортировка, пагинация
- **Аналитика** - детальная статистика с графиками

## Технологии

- FastAPI - веб-фреймворк
- SQLAlchemy - ORM
- SQLite - база данных (легковесная, не требует отдельного сервера)
- JWT - аутентификация
- Chart.js - графики
- HTML/CSS/JavaScript - фронтенд

