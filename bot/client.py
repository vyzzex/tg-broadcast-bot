from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
import config as cfg

bot = Bot(token=cfg.BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


def reg():
    from bot.handlers.auth import r as auth_r
    from bot.handlers.home import r as home_r
    from bot.handlers.chats import r as chats_r
    from bot.handlers.msgs import r as msgs_r
    dp.include_router(auth_r)
    dp.include_router(home_r)
    dp.include_router(chats_r)
    dp.include_router(msgs_r)
