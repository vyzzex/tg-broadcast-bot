import aiosqlite
import time
import config as cfg


async def init():
    async with aiosqlite.connect(cfg.DB) as db:
        await db.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA foreign_keys=ON;

            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER UNIQUE,
                title TEXT,
                username TEXT,
                invite_link TEXT,
                topic_id INTEGER,
                added_at INTEGER DEFAULT (strftime('%s','now'))
            );

            CREATE TABLE IF NOT EXISTS msgs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT,
                entities TEXT,
                media_path TEXT,
                media_type TEXT,
                added_at INTEGER DEFAULT (strftime('%s','now'))
            );

            CREATE TABLE IF NOT EXISTS msg_chats (
                msg_id INTEGER,
                chat_db_id INTEGER,
                PRIMARY KEY (msg_id, chat_db_id),
                FOREIGN KEY (msg_id) REFERENCES msgs(id) ON DELETE CASCADE,
                FOREIGN KEY (chat_db_id) REFERENCES chats(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS msg_cfg (
                msg_id INTEGER PRIMARY KEY,
                interval INTEGER DEFAULT 60,
                delay INTEGER DEFAULT 5,
                active INTEGER DEFAULT 0,
                last_sent INTEGER DEFAULT 0,
                FOREIGN KEY (msg_id) REFERENCES msgs(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS kv (
                k TEXT PRIMARY KEY,
                v TEXT
            );

            CREATE TABLE IF NOT EXISTS log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                msg_id INTEGER,
                chat_db_id INTEGER,
                sent_at INTEGER DEFAULT (strftime('%s','now')),
                ok INTEGER DEFAULT 1,
                err TEXT
            );
        """)
        await db.commit()
        try:
            await db.execute("ALTER TABLE msgs ADD COLUMN entities TEXT")
            await db.commit()
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE chats ADD COLUMN topic_id INTEGER")
            await db.commit()
        except Exception:
            pass


async def kv_get(k):
    async with aiosqlite.connect(cfg.DB) as db:
        async with db.execute("SELECT v FROM kv WHERE k=?", (k,)) as c:
            r = await c.fetchone()
            return r[0] if r else None


async def kv_set(k, v):
    async with aiosqlite.connect(cfg.DB) as db:
        await db.execute("INSERT OR REPLACE INTO kv(k,v) VALUES(?,?)", (k, v))
        await db.commit()


async def chat_add(chat_id, title, username, invite_link, topic_id=None):
    async with aiosqlite.connect(cfg.DB) as db:
        cur = await db.execute(
            "INSERT OR IGNORE INTO chats(chat_id,title,username,invite_link,topic_id) VALUES(?,?,?,?,?)",
            (chat_id, title, username, invite_link, topic_id)
        )
        await db.commit()
        return cur.rowcount > 0


async def chats_get(offset=0, limit=10):
    async with aiosqlite.connect(cfg.DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM chats ORDER BY added_at DESC LIMIT ? OFFSET ?", (limit, offset)
        ) as c:
            return [dict(r) for r in await c.fetchall()]


async def chats_count():
    async with aiosqlite.connect(cfg.DB) as db:
        async with db.execute("SELECT COUNT(*) FROM chats") as c:
            r = await c.fetchone()
            return r[0] if r else 0


async def chat_del(db_id):
    async with aiosqlite.connect(cfg.DB) as db:
        await db.execute("DELETE FROM chats WHERE id=?", (db_id,))
        await db.commit()


async def chat_set_topic(db_id, topic_id):
    async with aiosqlite.connect(cfg.DB) as db:
        await db.execute("UPDATE chats SET topic_id=? WHERE id=?", (topic_id, db_id))
        await db.commit()


async def msg_add(text, entities, media_path, media_type):
    async with aiosqlite.connect(cfg.DB) as db:
        cur = await db.execute(
            "INSERT INTO msgs(text,entities,media_path,media_type) VALUES(?,?,?,?)",
            (text, entities, media_path, media_type)
        )
        mid = cur.lastrowid
        await db.execute("INSERT INTO msg_cfg(msg_id) VALUES(?)", (mid,))
        await db.commit()
        return mid


async def msgs_all():
    async with aiosqlite.connect(cfg.DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT m.*, c.interval, c.delay, c.active, c.last_sent
            FROM msgs m JOIN msg_cfg c ON m.id=c.msg_id
            ORDER BY m.added_at DESC
        """) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def msg_get(mid):
    async with aiosqlite.connect(cfg.DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT m.*, c.interval, c.delay, c.active, c.last_sent
            FROM msgs m JOIN msg_cfg c ON m.id=c.msg_id
            WHERE m.id=?
        """, (mid,)) as cur:
            r = await cur.fetchone()
            return dict(r) if r else None


async def msg_del(mid):
    async with aiosqlite.connect(cfg.DB) as db:
        async with db.execute("SELECT media_path FROM msgs WHERE id=?", (mid,)) as c:
            r = await c.fetchone()
        await db.execute("DELETE FROM msgs WHERE id=?", (mid,))
        await db.commit()
    if r and r[0]:
        import os
        try:
            os.remove(r[0])
        except OSError:
            pass


async def msg_chats_get(mid):
    async with aiosqlite.connect(cfg.DB) as db:
        async with db.execute("SELECT chat_db_id FROM msg_chats WHERE msg_id=?", (mid,)) as c:
            return [r[0] for r in await c.fetchall()]


async def msg_chats_set(mid, ids):
    async with aiosqlite.connect(cfg.DB) as db:
        await db.execute("DELETE FROM msg_chats WHERE msg_id=?", (mid,))
        for i in ids:
            await db.execute(
                "INSERT OR IGNORE INTO msg_chats(msg_id,chat_db_id) VALUES(?,?)", (mid, i)
            )
        await db.commit()


async def msg_chats_count(mid):
    async with aiosqlite.connect(cfg.DB) as db:
        async with db.execute("SELECT COUNT(*) FROM msg_chats WHERE msg_id=?", (mid,)) as c:
            r = await c.fetchone()
            return r[0] if r else 0


async def msg_cfg_update(mid, interval=None, delay=None):
    fields, vals = [], []
    if interval is not None:
        fields.append("interval=?")
        vals.append(interval)
    if delay is not None:
        fields.append("delay=?")
        vals.append(delay)
    if not fields:
        return
    vals.append(mid)
    async with aiosqlite.connect(cfg.DB) as db:
        await db.execute(f"UPDATE msg_cfg SET {','.join(fields)} WHERE msg_id=?", vals)
        await db.commit()


async def msg_set_active(mid, val):
    async with aiosqlite.connect(cfg.DB) as db:
        await db.execute("UPDATE msg_cfg SET active=? WHERE msg_id=?", (1 if val else 0, mid))
        await db.commit()


async def msgs_active():
    async with aiosqlite.connect(cfg.DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT m.*, c.interval, c.delay, c.active, c.last_sent
            FROM msgs m JOIN msg_cfg c ON m.id=c.msg_id
            WHERE c.active=1
        """) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def chats_for_msg(mid):
    async with aiosqlite.connect(cfg.DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT ch.* FROM chats ch
            JOIN msg_chats mc ON ch.id=mc.chat_db_id
            WHERE mc.msg_id=?
        """, (mid,)) as cur:
            return [dict(r) for r in await cur.fetchall()]


async def msg_sent_now(mid):
    async with aiosqlite.connect(cfg.DB) as db:
        await db.execute(
            "UPDATE msg_cfg SET last_sent=? WHERE msg_id=?", (int(time.time()), mid)
        )
        await db.commit()


async def log_it(mid, chat_db_id, ok, err=None):
    async with aiosqlite.connect(cfg.DB) as db:
        await db.execute(
            "INSERT INTO log(msg_id,chat_db_id,ok,err) VALUES(?,?,?,?)",
            (mid, chat_db_id, 1 if ok else 0, err)
        )
        await db.commit()


async def recent_errors(limit=10):
    async with aiosqlite.connect(cfg.DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT l.msg_id, l.err, l.sent_at, c.title
            FROM log l
            LEFT JOIN chats c ON c.id = l.chat_db_id
            WHERE l.ok = 0
            ORDER BY l.sent_at DESC
            LIMIT ?
        """, (limit,)) as cur:
            return [dict(r) for r in await cur.fetchall()]
