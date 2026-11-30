import logging
from aiogram import BaseMiddleware
import config, db


class LogMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            return await handler(event, data)
        except Exception:
            logging.exception("Telegram update xatosi")
            raise


class BlockMiddleware(BaseMiddleware):
    """Admin bloklagan foydalanuvchilarga bot javob bermaydi."""
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user and user.id not in config.ADMIN_IDS and await db.is_blocked(config.DB_PATH, user.id):
            return
        return await handler(event, data)
