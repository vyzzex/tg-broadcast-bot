import asyncio
import time
import database as db
import userbot.client as ub
import config as cfg


async def loop():
    while True:
        try:
            await tick()
        except Exception:
            pass
        await asyncio.sleep(cfg.TICK)


async def tick():
    if not await ub.authed():
        return
    now = int(time.time())
    for msg in await db.msgs_active():
        if now - msg["last_sent"] < msg["interval"] * 60:
            continue
        chats = await db.chats_for_msg(msg["id"])
        if not chats:
            continue
        for ch in chats:
            try:
                await ub.send(ch["chat_id"], msg["text"], msg["media_path"], msg.get("entities"), ch.get("topic_id"))
                await db.log_it(msg["id"], ch["id"], True)
            except Exception as e:
                print(f"[ERR] msg#{msg['id']} -> {ch['title']} ({ch['chat_id']}): {e}")
                await db.log_it(msg["id"], ch["id"], False, str(e))
            await asyncio.sleep(msg["delay"])
        await db.msg_sent_now(msg["id"])
