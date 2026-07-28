from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup as Kb, InlineKeyboardButton as Btn
from aiogram.fsm.context import FSMContext
import userbot.client as ub
import database as db
from bot.states import AddChat
from bot.keyboards import chats_kb, chat_list_kb, cancel_kb, back_kb
import config as cfg

r = Router()
PP = 5


@r.callback_query(F.data == "chats")
async def chats(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    await state.clear()
    n = await db.chats_count()
    await cb.message.edit_text(f"Чаты\nДобавлено: {n}", reply_markup=chats_kb(n))
    await cb.answer()


@r.callback_query(F.data == "chat_pub")
async def ask_pub(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    await state.set_state(AddChat.public)
    await cb.message.edit_text(
        "@username, t.me/username или t.me/username/ID_ТЕМЫ:",
        reply_markup=cancel_kb("chats")
    )
    await cb.answer()


@r.message(AddChat.public)
async def do_pub(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    tmp = await msg.answer("...")
    try:
        info = await ub.join_public(msg.text.strip())
        added = await db.chat_add(info["chat_id"], info["title"], info["username"], info["invite_link"], info.get("topic_id"))
        await state.clear()
        n = await db.chats_count()
        res = f"Добавлен: {info['title']}" if added else f"Уже есть: {info['title']}"
        topic_hint = f"\nТема: {info['topic_id']}" if info.get("topic_id") else ""
        await tmp.edit_text(f"{res}{topic_hint}\nВсего: {n}", reply_markup=chats_kb(n))
    except Exception as e:
        await tmp.edit_text(f"Ошибка: {e}", reply_markup=cancel_kb("chats"))


@r.callback_query(F.data == "chat_inv")
async def ask_inv(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    await state.set_state(AddChat.private)
    await cb.message.edit_text("t.me/+XXXXX или t.me/joinchat/XXXXX:", reply_markup=cancel_kb("chats"))
    await cb.answer()


@r.message(AddChat.private)
async def do_inv(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    tmp = await msg.answer("...")
    try:
        info = await ub.join_invite(msg.text.strip())
        added = await db.chat_add(info["chat_id"], info["title"], info["username"], info["invite_link"])
        await state.clear()
        n = await db.chats_count()
        res = f"Добавлен: {info['title']}" if added else f"Уже есть: {info['title']}"
        await tmp.edit_text(f"{res}\nВсего: {n}", reply_markup=chats_kb(n))
    except Exception as e:
        await tmp.edit_text(f"Ошибка: {e}", reply_markup=cancel_kb("chats"))


@r.callback_query(F.data.startswith("chat_list_"))
async def chat_list(cb: CallbackQuery):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    page = int(cb.data.split("_")[-1])
    total = await db.chats_count()
    if total == 0:
        await cb.message.edit_text("Список пуст", reply_markup=chats_kb(0))
        await cb.answer()
        return
    rows = await db.chats_get(offset=page * PP, limit=PP)
    await cb.message.edit_text(f"Чаты (стр. {page+1})", reply_markup=chat_list_kb(rows, page, total))
    await cb.answer()


@r.callback_query(F.data.startswith("chat_del_"))
async def chat_del(cb: CallbackQuery):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    await db.chat_del(int(cb.data.split("_")[-1]))
    await cb.answer("Удалено")
    total = await db.chats_count()
    if total == 0:
        await cb.message.edit_text("Чаты\nДобавлено: 0", reply_markup=chats_kb(0))
        return
    rows = await db.chats_get(offset=0, limit=PP)
    await cb.message.edit_text("Чаты (стр. 1)", reply_markup=chat_list_kb(rows, 0, total))


@r.callback_query(F.data.startswith("chat_topic_"))
async def chat_topic_ask(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    db_id = int(cb.data.split("_")[-1])
    await state.set_state(AddChat.topic)
    await state.update_data(chat_db_id=db_id)
    await cb.message.edit_text(
        "Введите ID темы (число из ссылки t.me/group/ЧИСЛО)\nили 0 чтобы сбросить:",
        reply_markup=back_kb("chat_list_0")
    )
    await cb.answer()


@r.message(AddChat.topic)
async def chat_topic_set(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    d = await state.get_data()
    db_id = d["chat_db_id"]
    try:
        tid = int(msg.text.strip())
    except ValueError:
        await msg.answer("Введите число:", reply_markup=back_kb("chat_list_0"))
        return
    await db.chat_set_topic(db_id, tid if tid > 0 else None)
    await state.clear()
    total = await db.chats_count()
    rows = await db.chats_get(offset=0, limit=PP)
    label = f"Тема {tid} установлена" if tid > 0 else "Тема сброшена"
    await msg.answer(label, reply_markup=chat_list_kb(rows, 0, total))
