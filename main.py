import asyncio
import os
import database as db
import userbot.client as ub
import config as cfg
from userbot.sender import loop
from bot.client import bot, dp, reg


async def main():
    await db.init()
    os.makedirs(cfg.MEDIA, exist_ok=True)
    os.makedirs("sessions", exist_ok=True)
    await ub.start()
    reg()
    t = asyncio.create_task(loop())
    try:
        await dp.start_polling(bot, skip_updates=True)
    finally:
        t.cancel()
        if ub.tg:
            await ub.tg.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
