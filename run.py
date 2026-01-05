# Скрипт для запуска приложения
import uvicorn
from app.core.config import settings

if __name__ == "__main__":
    # Запускаем сервер с настройками из конфигурации
    print(f"Запуск сервера на http://{settings.HOST}:{settings.PORT}")
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True  # Всегда включаем reload для разработки
    )

