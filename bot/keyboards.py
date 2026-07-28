from aiogram.types import InlineKeyboardMarkup as Kb, InlineKeyboardButton as Btn

PP = 5


def main_kb(ok):
    if not ok:
        return Kb(inline_keyboard=[[Btn(text="Авторизовать аккаунт", callback_data="auth")]])
    return Kb(inline_keyboard=[
        [Btn(text="Чаты", callback_data="chats"), Btn(text="Сообщения", callback_data="msgs")],
        [Btn(text="Статус", callback_data="status")],
    ])


def chats_kb(n):
    return Kb(inline_keyboard=[
        [Btn(text="Добавить публичный", callback_data="chat_pub")],
        [Btn(text="Добавить по ссылке", callback_data="chat_inv")],
        [Btn(text=f"Список ({n})", callback_data="chat_list_0")],
        [Btn(text="Назад", callback_data="home")],
    ])


def chat_list_kb(rows, page, total):
    btns = []
    for ch in rows:
        label = ch["title"] + (f"  @{ch['username']}" if ch["username"] else "")
        if ch.get("topic_id"):
            label += f"  [тема {ch['topic_id']}]"
        btns.append([
            Btn(text=label, callback_data="noop"),
            Btn(text="Тема", callback_data=f"chat_topic_{ch['id']}"),
            Btn(text="x", callback_data=f"chat_del_{ch['id']}"),
        ])
    nav = _nav(page, total, PP, "chat_list")
    if nav:
        btns.append(nav)
    btns.append([Btn(text="Назад", callback_data="chats")])
    return Kb(inline_keyboard=btns)


def msgs_kb(all_msgs):
    btns = []
    for m in all_msgs:
        t = m["media_type"] or "текст"
        s = "on" if m["active"] else "off"
        btns.append([Btn(text=f"#{m['id']}  {t}  {m['interval']}мин  [{s}]", callback_data=f"msg_{m['id']}")])
    btns.append([Btn(text="+ Добавить", callback_data="msg_add")])
    btns.append([Btn(text="Назад", callback_data="home")])
    return Kb(inline_keyboard=btns)


def msg_kb(m, n):
    toggle = "Стоп" if m["active"] else "Старт"
    tcb = f"msg_stop_{m['id']}" if m["active"] else f"msg_go_{m['id']}"
    return Kb(inline_keyboard=[
        [Btn(text=f"Чаты  ({n} выбрано)", callback_data=f"sel_{m['id']}_0")],
        [Btn(text=f"Интервал: {m['interval']} мин", callback_data=f"msg_interval_{m['id']}")],
        [Btn(text=f"Задержка: {m['delay']} сек", callback_data=f"msg_delay_{m['id']}")],
        [Btn(text=toggle, callback_data=tcb)],
        [Btn(text="Удалить", callback_data=f"msg_del_{m['id']}")],
        [Btn(text="Назад", callback_data="msgs")],
    ])


def sel_kb(chats, selected, mid, page, total):
    btns = []
    for ch in chats:
        mark = "x" if ch["id"] in selected else " "
        label = f"[{mark}]  {ch['title']}" + (f"  @{ch['username']}" if ch["username"] else "")
        if ch.get("topic_id"):
            label += f"  [тема {ch['topic_id']}]"
        btns.append([Btn(text=label, callback_data=f"stoggle_{mid}_{ch['id']}_{page}")])
    nav = _nav(page, total, PP, f"sel_{mid}")
    if nav:
        btns.append(nav)
    btns.append([Btn(text="Готово", callback_data=f"sel_done_{mid}")])
    return Kb(inline_keyboard=btns)


def cancel_kb(back="home"):
    return Kb(inline_keyboard=[[Btn(text="Отмена", callback_data=back)]])


def back_kb(cb):
    return Kb(inline_keyboard=[[Btn(text="Назад", callback_data=cb)]])


def _nav(page, total, pp, prefix):
    pages = max(1, (total + pp - 1) // pp)
    if pages <= 1:
        return None
    row = []
    if page > 0:
        row.append(Btn(text="<", callback_data=f"{prefix}_{page-1}"))
    row.append(Btn(text=f"{page+1}/{pages}", callback_data="noop"))
    if (page + 1) * pp < total:
        row.append(Btn(text=">", callback_data=f"{prefix}_{page+1}"))
    return row if len(row) > 1 else None
