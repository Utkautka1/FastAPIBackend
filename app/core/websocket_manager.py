from typing import List, Dict
from fastapi import WebSocket
import json

class ConnectionManager:
    """
    Менеджер WebSocket соединений для real-time обновлений
    """
    def __init__(self):
        # Список активных подключений
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        """
        Отправка сообщения всем подключенным клиентам
        """
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except:
                # Если клиент отключился, удалим его позже или проигнорируем ошибку
                pass

manager = ConnectionManager()

