import time
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup as Kb, InlineKeyboardButton as Btn
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
import userbot.client as ub
import database as db
from bot.keyboards import main_kb
import config as cfg

r = Router()


@r.callback_query(F.data == "noop")
async def noop(cb: CallbackQuery):
    await cb.answer()


@r.message(CommandStart())
async def start(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    await state.clear()
    ok = await ub.authed()
    await msg.answer(
        f"Главное меню\nUserbot: {'подключен' if ok else 'не авторизован'}",
        reply_markup=main_kb(ok)
    )


@r.callback_query(F.data == "home")
async def home(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    await state.clear()
    ok = await ub.authed()
    await cb.message.edit_text(
        f"Главное меню\nUserbot: {'подключен' if ok else 'не авторизован'}",
        reply_markup=main_kb(ok)
    )
    await cb.answer()


@r.callback_query(F.data == "status")
async def status(cb: CallbackQuery):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    all_msgs = await db.msgs_all()
    active = [m for m in all_msgs if m["active"]]
    lines = ["Статус рассылки\n"]
    if not active:
        lines.append("Ничего не запущено")
    else:
        now = int(time.time())
        for m in active:
            n = await db.msg_chats_count(m["id"])
            left = max(0, m["interval"] * 60 - (now - m["last_sent"]))
            mm, ss = divmod(left, 60)
            lines.append(f"#{m['id']}  {m['media_type'] or 'текст'}  чатов: {n}  следующая через {mm}м {ss}с")
    await cb.message.edit_text(
        "\n".join(lines),
        reply_markup=Kb(inline_keyboard=[
            [Btn(text="Последние ошибки", callback_data="errors")],
            [Btn(text="Назад", callback_data="home")],
        ])
    )
    await cb.answer()


@r.callback_query(F.data == "errors")
async def show_errors(cb: CallbackQuery):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    errs = await db.recent_errors(10)
    if not errs:
        text = "Ошибок нет"
    else:
        lines = ["Последние ошибки:\n"]
        for e in errs:
            t = time.strftime("%H:%M:%S", time.localtime(e["sent_at"]))
            chat = e["title"] or "?"
            err = (e["err"] or "")[:120]
            lines.append(f"{t}  {chat}\n{err}\n")
        text = "\n".join(lines)
    await cb.message.edit_text(
        text,
        reply_markup=Kb(inline_keyboard=[[Btn(text="Назад", callback_data="status")]])
    )
    await cb.answer()
