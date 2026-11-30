from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def role_keyboard():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="👨‍🎓 O‘quvchi"), KeyboardButton(text="👨‍🏫 O‘qituvchi")]
    ], resize_keyboard=True, one_time_keyboard=True)

def main_menu_keyboard(role):
    """Ro'yxatdan o'tgan foydalanuvchi uchun asosiy panel."""
    rows = []
    if role == "student":
        rows.append([KeyboardButton(text="🎯 Yo‘nalishlarim"), KeyboardButton(text="👤 Profilim")])
    else:
        rows.append([KeyboardButton(text="👤 Profilim")])
    rows.append([KeyboardButton(text="✏️ Ma’lumotni yangilash"), KeyboardButton(text="ℹ️ Yordam")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

def admin_keyboard():
    rows = [
        [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="👥 Guruhlar")],
        [KeyboardButton(text="👨‍🎓 O‘quvchilar"), KeyboardButton(text="👨‍🏫 O‘qituvchilar")],
        [KeyboardButton(text="🔎 Qidirish"), KeyboardButton(text="🎯 Qiziqishlar")],
        [KeyboardButton(text="➕ Panel qo‘shish"), KeyboardButton(text="📂 Panel ichiga qo‘shish")],
        [KeyboardButton(text="✏️ Ma‘lumotni yangilash"), KeyboardButton(text="🔗 Kanal/guruh sozlash")],
        [KeyboardButton(text="📢 Xabar yuborish"), KeyboardButton(text="🚫 Bloklash")],
        [KeyboardButton(text="📥 CSV eksport"), KeyboardButton(text="💾 Zaxira nusxa")],
        [KeyboardButton(text="🏠 Bosh menyu")],
    ]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

def interests_keyboard(items, selected):
    rows, line = [], []
    for iid, name in items:
        mark = "✅ " if iid in selected else ""
        line.append(InlineKeyboardButton(text=mark + name, callback_data=f"interest:{iid}"))
        if len(line) == 2:
            rows.append(line); line = []
    if line: rows.append(line)
    rows.append([InlineKeyboardButton(text="✅ Tanlovni yakunlash", callback_data="interest_done")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def subscription_keyboard(rows):
    buttons = []
    for r in rows:
        name, link = r[0], r[2]
        if link:
            buttons.append([InlineKeyboardButton(text=f"📢 {name} kanaliga obuna bo‘lish", url=link)])
    buttons.append([InlineKeyboardButton(text="🔄 Obunani tekshirish", callback_data="check_subs")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
