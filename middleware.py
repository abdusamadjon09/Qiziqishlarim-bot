import logging
from aiogram import BaseMiddleware

class LogMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            return await handler(event, data)
        except Exception:
            logging.exception("Telegram update xatosi")
            raise
