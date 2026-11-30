import re
import difflib
import aiosqlite

DEFAULT_INTERESTS = [
    ("IT va dasturlash", "it, dastur, python, kod, kompyuter, web, sayt, bot, android, ai, robot, texnologiya"),
    ("Matematika", "matem, algebra, geometriya, hisob, olimpiada"),
    ("Fizika", "fizik"),
    ("Kimyo", "kimyo"),
    ("Biologiya", "biolog, tabiat"),
    ("Ingliz tili", "ingliz, english, ielts, toefl"),
    ("Arab tili", "arab"),
    ("Rus tili", "rus, russian"),
    ("Tarix", "tarix, history"),
    ("Adabiyot", "adabiyot, she'r, yozuvchi, kitob"),
    ("Sport", "sport, futbol, boks, kurash, fitnes, gym, voleybol"),
    ("Musiqa", "musiqa, gitara, qo'shiq, ashula, vokal"),
    ("Rasm va dizayn", "rasm, dizayn, chizish, grafika, art"),
]


def _norm(s):
    return re.sub(r"[‘’ʻʼ`´]", "'", (s or "").lower()).strip()


async def _add_col(con, table, col, decl):
    cur = await con.execute(f"PRAGMA table_info({table})")
    cols = [r[1] for r in await cur.fetchall()]
    if col not in cols:
        await con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")


async def init(path):
    async with aiosqlite.connect(path) as con:
        await con.execute("""CREATE TABLE IF NOT EXISTS users (
            telegram_id INTEGER PRIMARY KEY, role TEXT NOT NULL,
            first_name TEXT, last_name TEXT, region TEXT, district TEXT,
            school TEXT, grade TEXT, subjects TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        await con.execute("""CREATE TABLE IF NOT EXISTS interests (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
            channel_id TEXT, channel_link TEXT, group_link TEXT, active INTEGER DEFAULT 1
        )""")
        await con.execute("""CREATE TABLE IF NOT EXISTS user_interests (
            user_id INTEGER NOT NULL, interest_id INTEGER NOT NULL,
            PRIMARY KEY(user_id, interest_id)
        )""")
        await _add_col(con, "users", "username", "TEXT")
        await _add_col(con, "users", "blocked", "INTEGER DEFAULT 0")
        await _add_col(con, "interests", "group_chat_id", "TEXT")
        await _add_col(con, "interests", "keywords", "TEXT")
        await _add_col(con, "interests", "welcome_text", "TEXT")
        await con.execute("""CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, interest_id INTEGER NOT NULL,
            title TEXT NOT NULL, content TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        await con.commit()


async def seed_defaults(path):
    """Interests jadvali bo'sh bo'lsa, boshlang'ich yo'nalishlarni qo'shadi."""
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT COUNT(*) FROM interests")
        if (await cur.fetchone())[0] == 0:
            await con.executemany("INSERT OR IGNORE INTO interests(name,keywords) VALUES (?,?)",
                                  DEFAULT_INTERESTS)
            await con.commit()


# ---------------- foydalanuvchilar ----------------
async def save_user(path, user_id, role, data, username=None):
    async with aiosqlite.connect(path) as con:
        await con.execute("""INSERT INTO users
        (telegram_id,role,first_name,last_name,username,region,district,school,grade,subjects)
        VALUES (?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(telegram_id) DO UPDATE SET
          role=excluded.role, first_name=excluded.first_name, last_name=excluded.last_name,
          username=excluded.username, region=excluded.region, district=excluded.district,
          school=excluded.school, grade=excluded.grade, subjects=excluded.subjects""",
        (user_id, role, data.get("first_name"), data.get("last_name"), username,
         data.get("region"), data.get("district"), data.get("school"),
         data.get("grade"), data.get("subjects")))
        await con.commit()


async def is_blocked(path, user_id):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT blocked FROM users WHERE telegram_id=?", (user_id,))
        r = await cur.fetchone()
        return bool(r and r[0])


async def toggle_block(path, user_id):
    """Foydalanuvchi bloklanadi/blokdan chiqariladi. None - topilmadi."""
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT blocked FROM users WHERE telegram_id=?", (user_id,))
        r = await cur.fetchone()
        if not r:
            return None
        new = 0 if r[0] else 1
        await con.execute("UPDATE users SET blocked=? WHERE telegram_id=?", (new, user_id))
        await con.commit()
        return bool(new)


_USER_SQL = """SELECT u.telegram_id,u.first_name,u.last_name,u.username,u.region,u.district,
    u.school,u.grade,u.subjects,u.blocked,
    (SELECT group_concat(i.name, ', ') FROM user_interests ui
       JOIN interests i ON i.id=ui.interest_id WHERE ui.user_id=u.telegram_id)
    FROM users u"""


async def query_users(path, role=None, q=None, limit=30):
    where, args = [], []
    if role:
        where.append("u.role=?"); args.append(role)
    if q:
        like = f"%{q}%"
        where.append("(u.first_name LIKE ? OR u.last_name LIKE ? OR u.username LIKE ? "
                     "OR CAST(u.telegram_id AS TEXT)=?)")
        args += [like, like, like, q.lstrip("@")]
    sql = _USER_SQL + (" WHERE " + " AND ".join(where) if where else "")
    sql += " ORDER BY u.created_at DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    async with aiosqlite.connect(path) as con:
        cur = await con.execute(sql, args)
        return await cur.fetchall()


async def user_ids(path):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT telegram_id FROM users WHERE COALESCE(blocked,0)=0")
        return [r[0] for r in await cur.fetchall()]


async def counts(path):
    async with aiosqlite.connect(path) as con:
        async def one(sql):
            return (await (await con.execute(sql)).fetchone())[0]
        students = await one("SELECT COUNT(*) FROM users WHERE role='student'")
        teachers = await one("SELECT COUNT(*) FROM users WHERE role='teacher'")
        interests = await one("SELECT COUNT(*) FROM interests")
        blocked = await one("SELECT COUNT(*) FROM users WHERE blocked=1")
        waiting = await one("""SELECT COUNT(*) FROM interests i WHERE
            COALESCE(i.group_link,'')='' AND COALESCE(i.group_chat_id,'')=''
            AND EXISTS (SELECT 1 FROM user_interests ui WHERE ui.interest_id=i.id)""")
        return students, teachers, interests, blocked, waiting


# ---------------- qiziqishlar ----------------
async def all_interests(path):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT id,name FROM interests WHERE active=1 ORDER BY name")
        return await cur.fetchall()


async def find_interest(path, text):
    """Foydalanuvchi yozgan matnga mos qiziqishni topadi: (id, name) yoki None."""
    t = _norm(text)
    if not t:
        return None
    tokens = set(re.findall(r"[\w']+", t))
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT id,name,keywords FROM interests WHERE active=1")
        rows = await cur.fetchall()
    keys_of = {}
    for iid, name, kw in rows:
        keys = [_norm(name)] + [_norm(k) for k in (kw or "").split(",") if k.strip()]
        keys_of[iid] = (name, [k for k in keys if k])
    for iid, (name, keys) in keys_of.items():
        for k in keys:
            if k == t:
                return iid, name
            if len(k) < 4:
                if k in tokens:
                    return iid, name
            elif k in t or (len(t) >= 4 and t in k):
                return iid, name
    best, best_r = None, 0.0
    for iid, (name, keys) in keys_of.items():
        for k in keys:
            for tok in tokens | {t}:
                r = difflib.SequenceMatcher(None, tok, k).ratio()
                if r > best_r:
                    best, best_r = (iid, name), r
    return best if best_r >= 0.78 else None


async def ensure_interest(path, name):
    """Yo'nalish bo'lmasa yangisini yaratadi. (id, name, yangi_yaratildimi)"""
    name = name.strip()[:60]
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("INSERT OR IGNORE INTO interests(name,keywords) VALUES (?,?)",
                                (name, _norm(name)))
        created = cur.rowcount > 0
        await con.commit()
        cur = await con.execute("SELECT id,name FROM interests WHERE name=?", (name,))
        r = await cur.fetchone()
        return r[0], r[1], created


async def add_interest(path, name, keywords=None):
    async with aiosqlite.connect(path) as con:
        await con.execute("INSERT OR IGNORE INTO interests(name,keywords) VALUES (?,?)",
                          (name, keywords or _norm(name)))
        if keywords:
            await con.execute("UPDATE interests SET keywords=? WHERE name=?", (keywords, name))
        await con.commit()


async def save_user_interests(path, user_id, ids):
    async with aiosqlite.connect(path) as con:
        await con.execute("DELETE FROM user_interests WHERE user_id=?", (user_id,))
        await con.executemany("INSERT OR IGNORE INTO user_interests VALUES (?,?)",
                              [(user_id, x) for x in ids])
        await con.commit()


async def user_interest_details(path, user_id):
    """(name, channel_id, channel_link, group_link, group_chat_id)"""
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("""SELECT i.name,i.channel_id,i.channel_link,i.group_link,i.group_chat_id
        FROM interests i JOIN user_interests ui ON ui.interest_id=i.id
        WHERE ui.user_id=? AND i.active=1 ORDER BY i.name""", (user_id,))
        return await cur.fetchall()


async def update_interest(path, name, field, value):
    allowed = {"channel_id", "channel_link", "group_link", "group_chat_id", "name", "keywords", "welcome_text"}
    if field not in allowed:
        raise ValueError("Noto‘g‘ri maydon")
    async with aiosqlite.connect(path) as con:
        await con.execute(f"UPDATE interests SET {field}=? WHERE name=?", (value, name))
        await con.commit()


async def interest_names(path):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT name FROM interests ORDER BY name")
        return [r[0] for r in await cur.fetchall()]


async def interest_user_ids(path, name):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("""SELECT ui.user_id FROM user_interests ui
            JOIN interests i ON i.id=ui.interest_id JOIN users u ON u.telegram_id=ui.user_id
            WHERE i.name=? AND COALESCE(u.blocked,0)=0""", (name,))
        return [r[0] for r in await cur.fetchall()]


async def group_stats(path):
    """(id,name,channel_id,channel_link,group_link,group_chat_id,foydalanuvchilar_soni)"""
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("""SELECT i.id,i.name,i.channel_id,i.channel_link,i.group_link,i.group_chat_id,
            (SELECT COUNT(*) FROM user_interests ui WHERE ui.interest_id=i.id)
            FROM interests i ORDER BY i.name""")
        return await cur.fetchall()


async def get_interest(path, name):
    """dict yoki None"""
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("""SELECT id,name,keywords,channel_id,channel_link,group_chat_id,group_link,
            welcome_text,active FROM interests WHERE name=?""", (name,))
        r = await cur.fetchone()
    if not r:
        return None
    keys = ["id", "name", "keywords", "channel_id", "channel_link", "group_chat_id", "group_link", "welcome_text", "active"]
    return dict(zip(keys, r))


async def toggle_interest(path, name):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT active FROM interests WHERE name=?", (name,))
        r = await cur.fetchone()
        if not r:
            return None
        new = 0 if r[0] else 1
        await con.execute("UPDATE interests SET active=? WHERE name=?", (new, name))
        await con.commit()
        return bool(new)


async def get_welcome(path, name):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT welcome_text FROM interests WHERE name=?", (name,))
        r = await cur.fetchone()
        return r[0] if r and r[0] else None


async def add_item(path, interest_name, title, content):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT id FROM interests WHERE name=?", (interest_name,))
        r = await cur.fetchone()
        if not r:
            return False
        await con.execute("INSERT INTO items(interest_id,title,content) VALUES (?,?,?)", (r[0], title, content))
        await con.commit()
        return True


async def list_items(path, interest_name):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("""SELECT t.id,t.title,t.content FROM items t
            JOIN interests i ON i.id=t.interest_id WHERE i.name=? ORDER BY t.id""", (interest_name,))
        return await cur.fetchall()


async def delete_item(path, item_id):
    async with aiosqlite.connect(path) as con:
        await con.execute("DELETE FROM items WHERE id=?", (item_id,))
        await con.commit()
