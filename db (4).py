"""Baza qatlami.

DATABASE_URL (Postgres: Supabase/Neon) berilsa - doimiy Postgres ishlatiladi.
Berilmasa - avvalgidek SQLite fayl (DB_PATH) ishlatiladi.
"""
import os
import re
import difflib
import aiosqlite

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
USE_PG = bool(DATABASE_URL)
_pool = None

BIG = "BIGINT" if USE_PG else "INTEGER"
PKAUTO = "SERIAL PRIMARY KEY" if USE_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
AGG = "string_agg(i.name, ', ')" if USE_PG else "group_concat(i.name, ', ')"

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


# ---------------- past darajadagi yordamchilar ----------------
def _pg_sql(sql):
    s = sql
    if s.lstrip().upper().startswith("INSERT OR IGNORE"):
        s = re.sub(r"INSERT OR IGNORE", "INSERT", s, count=1, flags=re.I) + " ON CONFLICT DO NOTHING"
    counter = [0]

    def rep(_m):
        counter[0] += 1
        return f"${counter[0]}"
    return re.sub(r"\?", rep, s)


async def _get_pool():
    global _pool
    if _pool is None:
        import asyncpg
        _pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=5,
                                          ssl="require", statement_cache_size=0)
    return _pool


async def fetchall(path, sql, args=()):
    if USE_PG:
        pool = await _get_pool()
        async with pool.acquire() as con:
            rows = await con.fetch(_pg_sql(sql), *args)
        return [tuple(r) for r in rows]
    async with aiosqlite.connect(path) as con:
        cur = await con.execute(sql, tuple(args))
        return await cur.fetchall()


async def fetchone(path, sql, args=()):
    rows = await fetchall(path, sql, args)
    return rows[0] if rows else None


async def execute(path, sql, args=()):
    """O'zgargan qatorlar sonini qaytaradi."""
    if USE_PG:
        pool = await _get_pool()
        async with pool.acquire() as con:
            status = await con.execute(_pg_sql(sql), *args)
        m = re.search(r"(\d+)$", status or "")
        return int(m.group(1)) if m else 0
    async with aiosqlite.connect(path) as con:
        cur = await con.execute(sql, tuple(args))
        n = cur.rowcount
        await con.commit()
        return n


async def _add_col(path, table, col, decl):
    if USE_PG:
        await execute(path, f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {decl}")
    else:
        rows = await fetchall(path, f"PRAGMA table_info({table})")
        if col not in [r[1] for r in rows]:
            await execute(path, f"ALTER TABLE {table} ADD COLUMN {col} {decl}")


async def init(path):
    await execute(path, f"""CREATE TABLE IF NOT EXISTS users (
        telegram_id {BIG} PRIMARY KEY, role TEXT NOT NULL,
        first_name TEXT, last_name TEXT, region TEXT, district TEXT,
        school TEXT, grade TEXT, subjects TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    await execute(path, f"""CREATE TABLE IF NOT EXISTS interests (
        id {PKAUTO}, name TEXT UNIQUE NOT NULL,
        channel_id TEXT, channel_link TEXT, group_link TEXT, active INTEGER DEFAULT 1
    )""")
    await execute(path, f"""CREATE TABLE IF NOT EXISTS user_interests (
        user_id {BIG} NOT NULL, interest_id INTEGER NOT NULL,
        PRIMARY KEY(user_id, interest_id)
    )""")
    await _add_col(path, "users", "username", "TEXT")
    await _add_col(path, "users", "blocked", "INTEGER DEFAULT 0")
    await _add_col(path, "interests", "group_chat_id", "TEXT")
    await _add_col(path, "interests", "keywords", "TEXT")
    await _add_col(path, "interests", "welcome_text", "TEXT")
    await _add_col(path, "interests", "menu_visible", "INTEGER DEFAULT 0")  # asosiy menyuda ko'rinadimi
    await execute(path, "CREATE TABLE IF NOT EXISTS settings (skey TEXT PRIMARY KEY, svalue TEXT)")
    await execute(path, f"""CREATE TABLE IF NOT EXISTS required_channels (
        id {PKAUTO}, chat_id TEXT UNIQUE NOT NULL, title TEXT, link TEXT
    )""")
    await execute(path, f"""CREATE TABLE IF NOT EXISTS items (
        id {PKAUTO}, interest_id INTEGER NOT NULL,
        title TEXT NOT NULL, content TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")


async def seed_defaults(path):
    """Interests jadvali bo'sh bo'lsa, boshlang'ich yo'nalishlarni qo'shadi."""
    if (await fetchone(path, "SELECT COUNT(*) FROM interests"))[0] == 0:
        for name, kw in DEFAULT_INTERESTS:
            await execute(path, "INSERT OR IGNORE INTO interests(name,keywords) VALUES (?,?)", (name, kw))


# ---------------- foydalanuvchilar ----------------
async def save_user(path, user_id, role, data, username=None):
    await execute(path, """INSERT INTO users
    (telegram_id,role,first_name,last_name,username,region,district,school,grade,subjects)
    VALUES (?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(telegram_id) DO UPDATE SET
      role=excluded.role, first_name=excluded.first_name, last_name=excluded.last_name,
      username=excluded.username, region=excluded.region, district=excluded.district,
      school=excluded.school, grade=excluded.grade, subjects=excluded.subjects""",
    (user_id, role, data.get("first_name"), data.get("last_name"), username,
     data.get("region"), data.get("district"), data.get("school"),
     data.get("grade"), data.get("subjects")))


async def get_user(path, user_id):
    """(role, first_name, last_name) yoki None"""
    return await fetchone(path, "SELECT role,first_name,last_name FROM users WHERE telegram_id=?", (user_id,))


async def is_blocked(path, user_id):
    r = await fetchone(path, "SELECT blocked FROM users WHERE telegram_id=?", (user_id,))
    return bool(r and r[0])


async def toggle_block(path, user_id):
    """Foydalanuvchi bloklanadi/blokdan chiqariladi. None - topilmadi."""
    r = await fetchone(path, "SELECT blocked FROM users WHERE telegram_id=?", (user_id,))
    if not r:
        return None
    new = 0 if r[0] else 1
    await execute(path, "UPDATE users SET blocked=? WHERE telegram_id=?", (new, user_id))
    return bool(new)


_USER_SQL = f"""SELECT u.telegram_id,u.first_name,u.last_name,u.username,u.region,u.district,
    u.school,u.grade,u.subjects,u.blocked,
    (SELECT {AGG} FROM user_interests ui
       JOIN interests i ON i.id=ui.interest_id WHERE ui.user_id=u.telegram_id)
    FROM users u"""


async def query_users(path, role=None, q=None, limit=30):
    where, args = [], []
    if role:
        where.append("u.role=?"); args.append(role)
    if q:
        like = f"%{q}%"
        where.append("(LOWER(u.first_name) LIKE LOWER(?) OR LOWER(u.last_name) LIKE LOWER(?) "
                     "OR LOWER(u.username) LIKE LOWER(?) OR CAST(u.telegram_id AS TEXT)=?)")
        args += [like, like, like, q.lstrip("@")]
    sql = _USER_SQL + (" WHERE " + " AND ".join(where) if where else "")
    sql += " ORDER BY u.created_at DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    return await fetchall(path, sql, args)


async def user_ids(path, role=None):
    sql, args = "SELECT telegram_id FROM users WHERE COALESCE(blocked,0)=0", []
    if role:
        sql += " AND role=?"; args.append(role)
    rows = await fetchall(path, sql, args)
    return [r[0] for r in rows]


async def user_roles(path):
    """[(telegram_id, role)] - bloklanmaganlar"""
    return await fetchall(path, "SELECT telegram_id,role FROM users WHERE COALESCE(blocked,0)=0")


async def interest_user_ids_by_id(path, interest_id):
    rows = await fetchall(path, """SELECT ui.user_id FROM user_interests ui
        JOIN users u ON u.telegram_id=ui.user_id
        WHERE ui.interest_id=? AND COALESCE(u.blocked,0)=0""", (interest_id,))
    return [r[0] for r in rows]


async def counts(path):
    async def one(sql):
        return (await fetchone(path, sql))[0]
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
    return await fetchall(path, "SELECT id,name FROM interests WHERE active=1 ORDER BY name")


async def find_interest(path, text):
    """Foydalanuvchi yozgan matnga mos qiziqishni topadi: (id, name) yoki None."""
    t = _norm(text)
    if not t:
        return None
    tokens = set(re.findall(r"[\w']+", t))
    rows = await fetchall(path, "SELECT id,name,keywords FROM interests WHERE active=1")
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
    created = (await execute(path, "INSERT OR IGNORE INTO interests(name,keywords) VALUES (?,?)",
                             (name, _norm(name)))) > 0
    r = await fetchone(path, "SELECT id,name FROM interests WHERE name=?", (name,))
    return r[0], r[1], created


async def add_interest(path, name, keywords=None):
    await execute(path, "INSERT OR IGNORE INTO interests(name,keywords) VALUES (?,?)",
                  (name, keywords or _norm(name)))
    if keywords:
        await execute(path, "UPDATE interests SET keywords=? WHERE name=?", (keywords, name))


async def save_user_interests(path, user_id, ids):
    await execute(path, "DELETE FROM user_interests WHERE user_id=?", (user_id,))
    for x in ids:
        await execute(path, "INSERT OR IGNORE INTO user_interests(user_id,interest_id) VALUES (?,?)", (user_id, x))


async def user_interest_details(path, user_id):
    """(name, channel_id, channel_link, group_link, group_chat_id)"""
    return await fetchall(path, """SELECT i.name,i.channel_id,i.channel_link,i.group_link,i.group_chat_id
        FROM interests i JOIN user_interests ui ON ui.interest_id=i.id
        WHERE ui.user_id=? AND i.active=1 ORDER BY i.name""", (user_id,))


async def update_interest(path, name, field, value):
    allowed = {"channel_id", "channel_link", "group_link", "group_chat_id", "name", "keywords", "welcome_text"}
    if field not in allowed:
        raise ValueError("Noto‘g‘ri maydon")
    await execute(path, f"UPDATE interests SET {field}=? WHERE name=?", (value, name))


async def interest_names(path):
    rows = await fetchall(path, "SELECT name FROM interests ORDER BY name")
    return [r[0] for r in rows]


async def interest_user_ids(path, name):
    rows = await fetchall(path, """SELECT ui.user_id FROM user_interests ui
        JOIN interests i ON i.id=ui.interest_id JOIN users u ON u.telegram_id=ui.user_id
        WHERE i.name=? AND COALESCE(u.blocked,0)=0""", (name,))
    return [r[0] for r in rows]


async def group_stats(path):
    """(id,name,channel_id,channel_link,group_link,group_chat_id,foydalanuvchilar_soni)"""
    return await fetchall(path, """SELECT i.id,i.name,i.channel_id,i.channel_link,i.group_link,i.group_chat_id,
        (SELECT COUNT(*) FROM user_interests ui WHERE ui.interest_id=i.id)
        FROM interests i ORDER BY i.name""")


async def get_interest(path, name):
    """dict yoki None"""
    r = await fetchone(path, """SELECT id,name,keywords,channel_id,channel_link,group_chat_id,group_link,
        welcome_text,active FROM interests WHERE name=?""", (name,))
    if not r:
        return None
    keys = ["id", "name", "keywords", "channel_id", "channel_link", "group_chat_id", "group_link", "welcome_text", "active"]
    return dict(zip(keys, r))


async def toggle_interest(path, name):
    r = await fetchone(path, "SELECT active FROM interests WHERE name=?", (name,))
    if not r:
        return None
    new = 0 if r[0] else 1
    await execute(path, "UPDATE interests SET active=? WHERE name=?", (new, name))
    return bool(new)


async def get_welcome(path, name):
    r = await fetchone(path, "SELECT welcome_text FROM interests WHERE name=?", (name,))
    return r[0] if r and r[0] else None


async def add_item(path, interest_name, title, content):
    r = await fetchone(path, "SELECT id FROM interests WHERE name=?", (interest_name,))
    if not r:
        return False
    await execute(path, "INSERT INTO items(interest_id,title,content) VALUES (?,?,?)", (r[0], title, content))
    return True


async def list_items(path, interest_name):
    return await fetchall(path, """SELECT t.id,t.title,t.content FROM items t
        JOIN interests i ON i.id=t.interest_id WHERE i.name=? ORDER BY t.id""", (interest_name,))


async def delete_item(path, item_id):
    await execute(path, "DELETE FROM items WHERE id=?", (item_id,))


# ---------------- asosiy menyudagi panellar ----------------
async def menu_panels(path):
    """Asosiy menyuda ko'rinadigan panellar: [(id, name)]"""
    return await fetchall(path, """SELECT id,name FROM interests
        WHERE active=1 AND COALESCE(menu_visible,0)=1 ORDER BY name""")


async def panels_overview(path):
    """[(id, name, menu_visible, active)] - admin uchun hamma panellar"""
    return await fetchall(path, "SELECT id,name,COALESCE(menu_visible,0),active FROM interests ORDER BY name")


async def toggle_menu_visible(path, interest_id):
    r = await fetchone(path, "SELECT COALESCE(menu_visible,0) FROM interests WHERE id=?", (interest_id,))
    if not r:
        return None
    new = 0 if r[0] else 1
    await execute(path, "UPDATE interests SET menu_visible=? WHERE id=?", (new, interest_id))
    return bool(new)


async def find_menu_panel(path, text):
    """Menyudagi panel tugmasi matniga mos panel nomi yoki None."""
    t = _norm(text)
    for _id, name in await menu_panels(path):
        if _norm(name) == t:
            return name
    return None


# ---------------- bot sozlamalari ----------------
async def get_setting(path, key, default=None):
    r = await fetchone(path, "SELECT svalue FROM settings WHERE skey=?", (key,))
    return r[0] if r and r[0] is not None else default


async def set_setting(path, key, value):
    await execute(path, """INSERT INTO settings(skey,svalue) VALUES (?,?)
        ON CONFLICT(skey) DO UPDATE SET svalue=excluded.svalue""", (key, str(value)))


async def toggle_setting(path, key, default="1"):
    """'1' <-> '0'. Yangi holat True/False qaytaradi."""
    new = "0" if await get_setting(path, key, default) == "1" else "1"
    await set_setting(path, key, new)
    return new == "1"


# ---------------- majburiy obuna kanallari ----------------
async def add_required_channel(path, chat_id, title, link):
    await execute(path, "INSERT OR IGNORE INTO required_channels(chat_id,title,link) VALUES (?,?,?)",
                  (str(chat_id), title, link))
    await execute(path, "UPDATE required_channels SET title=?, link=? WHERE chat_id=?",
                  (title, link, str(chat_id)))


async def list_required_channels(path):
    """[(id, chat_id, title, link)]"""
    return await fetchall(path, "SELECT id,chat_id,title,link FROM required_channels ORDER BY id")


async def delete_required_channel(path, cid):
    await execute(path, "DELETE FROM required_channels WHERE id=?", (cid,))


# ---------------- batafsil statistika ----------------
def _since(days):
    return f"NOW() - INTERVAL '{int(days)} days'" if USE_PG else f"datetime('now','-{int(days)} days')"


async def signups(path):
    """(bugun, 7 kun, 30 kun) ichida ro'yxatdan o'tganlar"""
    today = "date_trunc('day', NOW())" if USE_PG else "date('now')"

    async def one(cond):
        return (await fetchone(path, f"SELECT COUNT(*) FROM users WHERE created_at >= {cond}"))[0]
    return await one(today), await one(_since(7)), await one(_since(30))


async def top_interests(path, limit=5):
    return await fetchall(path, f"""SELECT i.name, COUNT(*) FROM user_interests ui
        JOIN interests i ON i.id=ui.interest_id GROUP BY i.name ORDER BY 2 DESC, 1 LIMIT {int(limit)}""")


async def top_regions(path, limit=5):
    return await fetchall(path, f"""SELECT LOWER(TRIM(region)), COUNT(*) FROM users
        WHERE COALESCE(TRIM(region),'')<>'' GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT {int(limit)}""")
