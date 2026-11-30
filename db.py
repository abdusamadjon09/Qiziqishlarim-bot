import aiosqlite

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
        await con.commit()

async def save_user(path, user_id, role, data):
    async with aiosqlite.connect(path) as con:
        await con.execute("""INSERT OR REPLACE INTO users
        (telegram_id,role,first_name,last_name,region,district,school,grade,subjects)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        (user_id, role, data.get("first_name"), data.get("last_name"),
         data.get("region"), data.get("district"), data.get("school"),
         data.get("grade"), data.get("subjects")))
        await con.commit()

async def all_interests(path):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT id,name FROM interests WHERE active=1 ORDER BY name")
        return await cur.fetchall()

async def save_user_interests(path, user_id, ids):
    async with aiosqlite.connect(path) as con:
        await con.execute("DELETE FROM user_interests WHERE user_id=?", (user_id,))
        await con.executemany("INSERT OR IGNORE INTO user_interests VALUES (?,?)",
                              [(user_id, x) for x in ids])
        await con.commit()

async def user_interest_details(path, user_id):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("""SELECT i.name,i.channel_id,i.channel_link,i.group_link
        FROM interests i JOIN user_interests ui ON ui.interest_id=i.id
        WHERE ui.user_id=? AND i.active=1 ORDER BY i.name""", (user_id,))
        return await cur.fetchall()

async def add_interest(path, name):
    async with aiosqlite.connect(path) as con:
        await con.execute("INSERT OR IGNORE INTO interests(name) VALUES (?)", (name,))
        await con.commit()

async def update_interest(path, name, field, value):
    allowed = {"channel_id", "channel_link", "group_link"}
    if field not in allowed:
        raise ValueError("Noto‘g‘ri maydon")
    async with aiosqlite.connect(path) as con:
        await con.execute(f"UPDATE interests SET {field}=? WHERE name=?", (value, name))
        await con.commit()

async def admin_interests(path):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT id,name,channel_id,channel_link,group_link FROM interests ORDER BY name")
        return await cur.fetchall()

async def counts(path):
    async with aiosqlite.connect(path) as con:
        a = await (await con.execute("SELECT COUNT(*) FROM users WHERE role='student'")).fetchone()
        b = await (await con.execute("SELECT COUNT(*) FROM users WHERE role='teacher'")).fetchone()
        c = await (await con.execute("SELECT COUNT(*) FROM interests")).fetchone()
        return a[0], b[0], c[0]

async def user_ids(path):
    async with aiosqlite.connect(path) as con:
        cur = await con.execute("SELECT telegram_id FROM users")
        return [r[0] for r in await cur.fetchall()]
