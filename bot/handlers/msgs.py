import json
import os
import time
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
import database as db
from bot.states import AddMsg
from bot.keyboards import msgs_kb, msg_kb, sel_kb, cancel_kb, back_kb
import config as cfg

r = Router()
PP = 5


def _ents(entities) -> str | None:
    if not entities:
        return None
    out = []
    for e in entities:
        d = {"type": e.type.value if hasattr(e.type, "value") else str(e.type), "offset": e.offset, "length": e.length}
        if hasattr(e, "url") and e.url:
            d["url"] = e.url
        if hasattr(e, "custom_emoji_id") and e.custom_emoji_id:
            d["custom_emoji_id"] = e.custom_emoji_id
        if hasattr(e, "language") and e.language:
            d["language"] = e.language
        out.append(d)
    return json.dumps(out, ensure_ascii=False) if out else None



def _info(m):
    lines = [
        f"Сообщение #{m['id']}",
        f"Тип: {m['media_type'] or 'текст'}",
        f"Интервал: {m['interval']} мин",
        f"Задержка: {m['delay']} сек",
        f"Статус: {'Активна' if m['active'] else 'Стоп'}",
    ]
    if m["active"] and m["last_sent"]:
        left = max(0, m["interval"] * 60 - (int(time.time()) - m["last_sent"]))
        mm, ss = divmod(left, 60)
        lines.append(f"Следующая через: {mm}м {ss}с")
    return "\n".join(lines)


@r.callback_query(F.data == "msgs")
async def msgs(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    await state.clear()
    all_msgs = await db.msgs_all()
    await cb.message.edit_text(f"Сообщения\nВсего: {len(all_msgs)}", reply_markup=msgs_kb(all_msgs))
    await cb.answer()


@r.callback_query(F.data == "msg_add")
async def msg_add_ask(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    await state.set_state(AddMsg.content)
    await cb.message.edit_text(
        "Отправьте сообщение (текст, фото, видео, документ, гиф, стикер).\nМожно переслать из канала.",
        reply_markup=cancel_kb("msgs")
    )
    await cb.answer()


@r.message(AddMsg.content)
async def msg_got(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    os.makedirs(cfg.MEDIA, exist_ok=True)
    text = media_path = media_type = entities = None
    try:
        if msg.text:
            text = msg.text
            entities = _ents(msg.entities)
            media_type = "текст"
        elif msg.photo:
            ph = msg.photo[-1]
            text = msg.caption
            entities = _ents(msg.caption_entities)
            p = os.path.join(cfg.MEDIA, f"ph_{ph.file_unique_id}.jpg")
            await msg.bot.download_file((await msg.bot.get_file(ph.file_id)).file_path, p)
            media_path, media_type = p, "фото"
        elif msg.video:
            v = msg.video
            text = msg.caption
            entities = _ents(msg.caption_entities)
            p = os.path.join(cfg.MEDIA, f"v_{v.file_unique_id}.mp4")
            await msg.bot.download_file((await msg.bot.get_file(v.file_id)).file_path, p)
            media_path, media_type = p, "видео"
        elif msg.document:
            d = msg.document
            text = msg.caption
            entities = _ents(msg.caption_entities)
            ext = d.file_name.rsplit(".", 1)[-1] if d.file_name and "." in d.file_name else "bin"
            p = os.path.join(cfg.MEDIA, f"d_{d.file_unique_id}.{ext}")
            await msg.bot.download_file((await msg.bot.get_file(d.file_id)).file_path, p)
            media_path, media_type = p, "документ"
        elif msg.animation:
            a = msg.animation
            text = msg.caption
            entities = _ents(msg.caption_entities)
            p = os.path.join(cfg.MEDIA, f"gif_{a.file_unique_id}.mp4")
            await msg.bot.download_file((await msg.bot.get_file(a.file_id)).file_path, p)
            media_path, media_type = p, "gif"
        elif msg.sticker:
            s = msg.sticker
            ext = "tgs" if s.is_animated else ("webm" if s.is_video else "webp")
            p = os.path.join(cfg.MEDIA, f"st_{s.file_unique_id}.{ext}")
            await msg.bot.download_file((await msg.bot.get_file(s.file_id)).file_path, p)
            media_path, media_type = p, "стикер"
        else:
            await msg.answer("Не поддерживается", reply_markup=cancel_kb("msgs"))
            return
    except Exception as e:
        await msg.answer(f"Ошибка: {e}", reply_markup=cancel_kb("msgs"))
        return
    mid = await db.msg_add(text, entities, media_path, media_type)
    await state.clear()
    m = await db.msg_get(mid)
    n = await db.msg_chats_count(mid)
    await msg.answer(_info(m), reply_markup=msg_kb(m, n))


@r.callback_query(F.data.startswith("msg_") & ~F.data.startswith("msg_add"))
async def msg_actions(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    data = cb.data

    if data.startswith("msg_go_"):
        mid = int(data.split("_")[-1])
        n = await db.msg_chats_count(mid)
        if n == 0:
            await cb.answer("Сначала выберите чаты", show_alert=True)
            return
        await db.msg_set_active(mid, True)
        m = await db.msg_get(mid)
        await cb.message.edit_text(_info(m), reply_markup=msg_kb(m, n))
        await cb.answer("Запущено")

    elif data.startswith("msg_stop_"):
        mid = int(data.split("_")[-1])
        await db.msg_set_active(mid, False)
        m = await db.msg_get(mid)
        n = await db.msg_chats_count(mid)
        await cb.message.edit_text(_info(m), reply_markup=msg_kb(m, n))
        await cb.answer("Остановлено")

    elif data.startswith("msg_del_"):
        mid = int(data.split("_")[-1])
        await db.msg_del(mid)
        await cb.answer("Удалено")
        all_msgs = await db.msgs_all()
        await cb.message.edit_text(f"Сообщения\nВсего: {len(all_msgs)}", reply_markup=msgs_kb(all_msgs))

    elif data.startswith("msg_interval_"):
        mid = int(data.split("_")[-1])
        await state.set_state(AddMsg.interval)
        await state.update_data(mid=mid)
        await cb.message.edit_text("Интервал в минутах:", reply_markup=back_kb(f"msg_{mid}"))
        await cb.answer()

    elif data.startswith("msg_delay_"):
        mid = int(data.split("_")[-1])
        await state.set_state(AddMsg.delay)
        await state.update_data(mid=mid)
        await cb.message.edit_text("Задержка между чатами в секундах:", reply_markup=back_kb(f"msg_{mid}"))
        await cb.answer()

    else:
        mid = int(data.split("_")[-1])
        await state.clear()
        m = await db.msg_get(mid)
        if not m:
            await cb.answer("Не найдено", show_alert=True)
            return
        n = await db.msg_chats_count(mid)
        await cb.message.edit_text(_info(m), reply_markup=msg_kb(m, n))
        await cb.answer()


@r.message(AddMsg.interval)
async def got_interval(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    d = await state.get_data()
    mid = d["mid"]
    try:
        mins = int(msg.text.strip())
        if mins < 1:
            raise ValueError
    except ValueError:
        await msg.answer("Число > 0:", reply_markup=back_kb(f"msg_{mid}"))
        return
    await db.msg_cfg_update(mid, interval=mins)
    await state.clear()
    m = await db.msg_get(mid)
    n = await db.msg_chats_count(mid)
    await msg.answer(_info(m), reply_markup=msg_kb(m, n))


@r.message(AddMsg.delay)
async def got_delay(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    d = await state.get_data()
    mid = d["mid"]
    try:
        secs = int(msg.text.strip())
        if secs < 1:
            raise ValueError
    except ValueError:
        await msg.answer("Число > 0:", reply_markup=back_kb(f"msg_{mid}"))
        return
    await db.msg_cfg_update(mid, delay=secs)
    await state.clear()
    m = await db.msg_get(mid)
    n = await db.msg_chats_count(mid)
    await msg.answer(_info(m), reply_markup=msg_kb(m, n))


@r.callback_query(F.data.startswith("sel_"))
async def sel(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    data = cb.data

    if data.startswith("sel_done_"):
        mid = int(data.split("_")[-1])
        await state.clear()
        m = await db.msg_get(mid)
        n = await db.msg_chats_count(mid)
        await cb.message.edit_text(_info(m), reply_markup=msg_kb(m, n))
        await cb.answer()
        return

    parts = data.split("_")
    mid = int(parts[1])
    page = int(parts[2])
    total = await db.chats_count()
    if total == 0:
        await cb.answer("Сначала добавьте чаты", show_alert=True)
        return
    chats = await db.chats_get(offset=page * PP, limit=PP)
    selected = await db.msg_chats_get(mid)
    await state.update_data(mid=mid, sel=selected)
    await cb.message.edit_text(
        f"Чаты для #{mid}",
        reply_markup=sel_kb(chats, selected, mid, page, total)
    )
    await cb.answer()


@r.callback_query(F.data.startswith("stoggle_"))
async def stoggle(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    _, mid, chat_id, page = cb.data.split("_")
    mid, chat_id, page = int(mid), int(chat_id), int(page)
    d = await state.get_data()
    sel = list(d.get("sel", []))
    if chat_id in sel:
        sel.remove(chat_id)
    else:
        sel.append(chat_id)
    await state.update_data(sel=sel)
    await db.msg_chats_set(mid, sel)
    total = await db.chats_count()
    chats = await db.chats_get(offset=page * PP, limit=PP)
    await cb.message.edit_reply_markup(reply_markup=sel_kb(chats, sel, mid, page, total))
    await cb.answer()
