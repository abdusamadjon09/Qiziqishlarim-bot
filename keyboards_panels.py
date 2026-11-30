from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def role_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="👨‍🎓 O‘quvchi"), KeyboardButton(text="👨‍🏫 O‘qituvchi")]],
        resize_keyboard=True
    )

def main_menu_keyboard(role, panels=None):
    rows = []
    if role == "student":
        rows.append([KeyboardButton(text="🎯 Yo‘nalishlarim"), KeyboardButton(text="👤 Profilim")])
    else:
        rows.append([KeyboardButton(text="👤 Profilim")])

    # Admin yaratgan faol panellar asosiy menyuda alohida tugma bo'lib ko'rinadi.
    panels = panels or []
    for i in range(0, len(panels), 2):
        rows.append([KeyboardButton(text=name) for name in panels[i:i + 2]])

    rows.append([KeyboardButton(text="✏️ Ma’lumotni yangilash"), KeyboardButton(text="ℹ️ Yordam")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

def admin_keyboard():
    rows = [
        [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="👥 Guruhlar")],
        [KeyboardButton(text="👨‍🎓 O‘quvchilar"), KeyboardButton(text="👨‍🏫 O‘qituvchilar")],
        [KeyboardButton(text="🔎 Qidirish"), KeyboardButton(text="🎯 Qiziqishlar")],
        [KeyboardButton(text="➕ Panel qo‘shish"), KeyboardButton(text="📂 Panel ichiga qo‘shish")],
        [KeyboardButton(text="✏️ Ma’lumotni yangilash"), KeyboardButton(text="🔗 Kanal/guruh sozlash")],
        [KeyboardButton(text="📢 Xabar yuborish"), KeyboardButton(text="🚫 Bloklash")],
        [KeyboardButton(text="📥 CSV eksport"), KeyboardButton(text="💾 Zaxira nusxa")],
        [KeyboardButton(text="🏠 Bosh menyu")]
    ]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

def interests_keyboard(items, selected):
    rows, line = [], []
    for iid, name in items:
        mark = "✅ " if iid in selected else ""
        line.append(InlineKeyboardButton(text=mark + name, callback_data=f"interest:{iid}"))
        if len(line) == 2:
            rows.append(line)
            line = []
    if line:
        rows.append(line)
    rows.append([InlineKeyboardButton(text="✅ Tanlovni yakunlash", callback_data="interest_done")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def subscription_keyboard(rows):
    buttons = []
    for row in rows:
        name, link = row[0], row[2]
        if link:
            buttons.append([InlineKeyboardButton(text=f"📢 {name} kanaliga o‘tish", url=link)])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
