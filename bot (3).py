import asyncio
import logging
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

import config
import db
import admin_handlers
import user_handlers
from middleware import LogMiddleware, BlockMiddleware, SubscriptionMiddleware

async def health(_):
    return web.Response(text="Qiziqishlarim bot ishlayapti ✅")

async def main():
    logging.basicConfig(level=logging.INFO)
    if not config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN .env yoki hosting Environment ichida kiritilmagan")
    await db.init(config.DB_PATH)
    await db.seed_defaults(config.DB_PATH)
    logging.info("ADMIN_IDS: %s", config.ADMIN_IDS or "KIRITILMAGAN!")

    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.message.outer_middleware(LogMiddleware())
    dp.message.outer_middleware(BlockMiddleware())
    dp.message.outer_middleware(SubscriptionMiddleware())
    dp.callback_query.outer_middleware(BlockMiddleware())
    dp.callback_query.outer_middleware(SubscriptionMiddleware())
    dp.include_router(admin_handlers.router)
    dp.include_router(user_handlers.router)

    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", config.PORT).start()

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

if __name__ == "__main__":
    asyncio.run(main())
