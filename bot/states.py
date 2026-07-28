from aiogram.fsm.state import State, StatesGroup


class Auth(StatesGroup):
    phone = State()
    code = State()
    pwd = State()


class AddChat(StatesGroup):
    public = State()
    private = State()
    topic = State()


class AddMsg(StatesGroup):
    content = State()
    interval = State()
    delay = State()
