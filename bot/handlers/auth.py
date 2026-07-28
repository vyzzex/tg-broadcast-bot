from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError
import userbot.client as ub
from bot.states import Auth
from bot.keyboards import main_kb, cancel_kb
import config as cfg

r = Router()


@r.callback_query(F.data == "auth")
async def go(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != cfg.OWNER_ID:
        await cb.answer()
        return
    await state.set_state(Auth.phone)
    await cb.message.edit_text("Номер телефона:", reply_markup=cancel_kb())
    await cb.answer()


@r.message(Auth.phone)
async def got_phone(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    try:
        ph = await ub.req_code(msg.text.strip())
        await state.update_data(phone=msg.text.strip(), ph=ph)
        await state.set_state(Auth.code)
        await msg.answer("Код из Telegram:", reply_markup=cancel_kb())
    except Exception as e:
        await msg.answer(f"Ошибка: {e}", reply_markup=cancel_kb())


@r.message(Auth.code)
async def got_code(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    d = await state.get_data()
    try:
        await ub.login(d["phone"], msg.text.strip().replace(" ", ""), d["ph"])
        await state.clear()
        me = await ub.me()
        await msg.answer(
            f"Вошли как {me.first_name}",
            reply_markup=main_kb(True)
        )
    except SessionPasswordNeededError:
        await state.set_state(Auth.pwd)
        await msg.answer("Пароль 2FA:", reply_markup=cancel_kb())
    except PhoneCodeInvalidError:
        await msg.answer("Неверный код:", reply_markup=cancel_kb())
    except Exception as e:
        await msg.answer(f"Ошибка: {e}", reply_markup=cancel_kb())


@r.message(Auth.pwd)
async def got_pwd(msg: Message, state: FSMContext):
    if msg.from_user.id != cfg.OWNER_ID:
        return
    try:
        await ub.login_2fa(msg.text.strip())
        await state.clear()
        me = await ub.me()
        await msg.answer(f"Вошли как {me.first_name}", reply_markup=main_kb(True))
    except Exception as e:
        await msg.answer(f"Неверный пароль: {e}", reply_markup=cancel_kb())
