import re
import json
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError, UserAlreadyParticipantError
from telethon.tl.functions.channels import JoinChannelRequest, GetForumTopicsRequest
from telethon.tl.functions.messages import ImportChatInviteRequest, CheckChatInviteRequest
from telethon.tl.types import (
    MessageEntityBold, MessageEntityItalic, MessageEntityCode, MessageEntityPre,
    MessageEntityTextUrl, MessageEntityCustomEmoji, MessageEntityStrike,
    MessageEntityUnderline, MessageEntitySpoiler, MessageEntityMention,
    MessageEntityHashtag, MessageEntityEmail, MessageEntityUrl,
)
import config as cfg

tg = None


async def start():
    global tg
    import os
    os.makedirs("sessions", exist_ok=True)
    tg = TelegramClient(cfg.SESSION, cfg.API_ID, cfg.API_HASH)
    await tg.connect()


async def authed():
    return tg is not None and await tg.is_user_authorized()


async def req_code(phone):
    r = await tg.send_code_request(phone)
    return r.phone_code_hash


async def login(phone, code, ph):
    await tg.sign_in(phone, code, phone_code_hash=ph)


async def login_2fa(pwd):
    await tg.sign_in(password=pwd)


async def me():
    return await tg.get_me()


def _to_tl(e: dict):
    t = e.get("type", "")
    o, l = e["offset"], e["length"]
    if t == "bold":           return MessageEntityBold(o, l)
    if t == "italic":         return MessageEntityItalic(o, l)
    if t == "code":           return MessageEntityCode(o, l)
    if t == "pre":            return MessageEntityPre(o, l, language=e.get("language") or "")
    if t == "text_link":      return MessageEntityTextUrl(o, l, url=e.get("url", ""))
    if t == "custom_emoji":   return MessageEntityCustomEmoji(o, l, document_id=int(e.get("custom_emoji_id", 0)))
    if t == "strikethrough":  return MessageEntityStrike(o, l)
    if t == "underline":      return MessageEntityUnderline(o, l)
    if t == "spoiler":        return MessageEntitySpoiler(o, l)
    if t == "mention":        return MessageEntityMention(o, l)
    if t == "hashtag":        return MessageEntityHashtag(o, l)
    if t == "email":          return MessageEntityEmail(o, l)
    if t == "url":            return MessageEntityUrl(o, l)
    return None


def _parse_ents(entities_json: str | None):
    if not entities_json:
        return None
    try:
        raw = json.loads(entities_json)
        result = [_to_tl(e) for e in raw]
        result = [e for e in result if e is not None]
        return result or None
    except Exception:
        return None


async def _first_open_topic(ent):
    try:
        res = await tg(GetForumTopicsRequest(
            channel=ent,
            offset_date=0,
            offset_id=0,
            offset_topic=0,
            limit=100,
            q=""
        ))
        for t in res.topics:
            if not getattr(t, "closed", False):
                return t.id
    except Exception:
        pass
    return None


async def join_public(raw):
    u = raw.strip()
    topic_id = None
    if "t.me/" in u:
        path = u.split("t.me/")[-1].rstrip("/")
        parts = path.split("/")
        if parts[0] == "c" and len(parts) >= 2:
            u = int("-100" + parts[1])
            if len(parts) >= 3 and parts[2].isdigit():
                topic_id = int(parts[2])
        else:
            u = parts[0]
            if len(parts) >= 2 and parts[1].isdigit():
                topic_id = int(parts[1])
    if isinstance(u, str):
        u = u.lstrip("@")
    ent = await tg.get_entity(u)
    try:
        await tg(JoinChannelRequest(ent))
    except Exception:
        pass
    title = getattr(ent, "title", None) or getattr(ent, "first_name", str(ent.id))
    return {"chat_id": ent.id, "title": title, "username": getattr(ent, "username", None), "invite_link": None, "topic_id": topic_id}


async def join_invite(link):
    link = link.strip()
    m = re.search(r"(?:joinchat/|\+)([A-Za-z0-9_\-]+)", link)
    if not m:
        raise ValueError("Не распознать ссылку")
    h = m.group(1)
    try:
        res = await tg(ImportChatInviteRequest(h))
        chat = res.chats[0]
    except UserAlreadyParticipantError:
        inv = await tg(CheckChatInviteRequest(h))
        chat = inv.chat
    return {
        "chat_id": chat.id,
        "title": chat.title,
        "username": getattr(chat, "username", None),
        "invite_link": link,
    }


async def _do_send(ent, text, media_path, fmtents, reply_to):
    kw = {}
    if reply_to is not None:
        kw["reply_to"] = reply_to
    if media_path:
        if fmtents:
            await tg.send_file(ent, media_path, caption=text or "", formatting_entities=fmtents, **kw)
        else:
            await tg.send_file(ent, media_path, caption=text or "", parse_mode="html", **kw)
    else:
        if fmtents:
            await tg.send_message(ent, text or "", formatting_entities=fmtents, **kw)
        else:
            await tg.send_message(ent, text or "", parse_mode="html", **kw)


async def send(chat_id, text, media_path, entities_json=None, topic_id=None):
    try:
        ent = await tg.get_entity(chat_id)
    except Exception:
        ent = chat_id

    fmtents = _parse_ents(entities_json)
    is_forum = not isinstance(ent, int) and getattr(ent, "forum", False)

    if topic_id is not None:
        reply_to = topic_id
    elif is_forum:
        reply_to = 1
    else:
        reply_to = None

    try:
        await _do_send(ent, text, media_path, fmtents, reply_to)
    except Exception as e:
        err = str(e).upper()
        if "TOPIC_CLOSED" in err:
            open_id = await _first_open_topic(ent)
            if open_id:
                await _do_send(ent, text, media_path, fmtents, open_id)
            else:
                raise
        elif "TOPIC" in err and reply_to is None:
            await _do_send(ent, text, media_path, fmtents, 1)
        else:
            raise
