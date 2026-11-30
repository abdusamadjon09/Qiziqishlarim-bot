import csv
import html
import io
import os
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, BufferedInputFile, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton
import config, db
from keyboards import admin_keyboard, subscription_keyboard
from user_handlers import group_link_for

router = Router()
e = html.escape


def is_admin(uid):
    return uid in config.ADMIN_IDS


class AdminFlow(StatesGroup):
    interest_name = State()
    setup_name = State()
    setup_channel_id = State()
    setup_channel_link = State()
    setup_group_chat_id = State()
    setup_group_link = State()
    broadcast = State()
    search = State()
    block = State()
    item_interest = State()
    item_title = State()
    item_content = State()
    edit_name = State()
    edit_value = State()


async def send_long(message: Message, blocks, header=""):
    """Uzun ro'yxatni Telegram limitiga mos bo'laklab yuboradi."""
    chunk = header
    for b in blocks:
        if len(chunk) + len(b) > 3800:
            await message.answer(chunk)
            chunk = ""
        chunk += b + "\n\n"
    if chunk.strip():
        await message.answer(chunk)


def fmt_user(r):
    uid, fn, ln, un, reg, dis, sch, gr, subj, blk, ints = r
    s = f"{'🚫 ' if blk else ''}<b>{e(fn or '')} {e(ln or '')}</b> | <code>{uid}</code>"
    if un:
        s += f" @{e(un)}"
    s += f"\n📍 {e(reg or '')}, {e(dis or '')} | 🏫 {e(sch or '')}"
    if gr:
        s += f" | {e(gr)}"
    if subj:
        s += f"\n📚 {e(subj)}"
    if ints:
        s += f"\n🎯 {e(ints)}"
    return s


# ======================= TUGMALAR (state filtrsiz) =======================
@router.message(Command("admin"))
@router.message(F.text == "🛠 Admin panel")
async def admin_panel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer(f"⛔ Siz admin emassiz.\nSizning ID: <code>{message.from_user.id}</code>\nShu ID ni hostingdagi ADMIN_IDS ga kiriting.")
        return
    await state.clear()
    await message.answer("🛠 <b>QIZIQISHLARIM — ADMIN PRO</b>\nBoshqaruv bo‘limini tanlang:", reply_markup=admin_keyboard())


@router.message(F.text == "📊 Statistika")
async def stats(message: Message):
    if not is_admin(message.from_user.id): return
    s, t, i, b, w = await db.counts(config.DB_PATH)
    await message.answer(
        f"📊 <b>Statistika</b>\n\n👨‍🎓 O‘quvchilar: {s}\n👨‍🏫 O‘qituvchilar: {t}\n🎯 Qiziqishlar: {i}\n"
        f"⏳ Guruhi yo‘q (foydalanuvchisi bor) yo‘nalishlar: {w}\n🚫 Bloklanganlar: {b}")


@router.message(F.text == "👨‍🎓 O‘quvchilar")
async def list_students(message: Message):
    if not is_admin(message.from_user.id): return
    rows = await db.query_users(config.DB_PATH, role="student", limit=30)
    if not rows:
        await message.answer("Hozircha o‘quvchilar yo‘q."); return
    await send_long(message, [fmt_user(r) for r in rows], "👨‍🎓 <b>So‘nggi o‘quvchilar</b>\n\n")


@router.message(F.text == "👨‍🏫 O‘qituvchilar")
async def list_teachers(message: Message):
    if not is_admin(message.from_user.id): return
    rows = await db.query_users(config.DB_PATH, role="teacher", limit=30)
    if not rows:
        await message.answer("Hozircha o‘qituvchilar yo‘q."); return
    await send_long(message, [fmt_user(r) for r in rows], "👨‍🏫 <b>So‘nggi o‘qituvchilar</b>\n\n")


@router.message(F.text == "🎯 Qiziqishlar")
async def list_interests(message: Message):
    if not is_admin(message.from_user.id): return
    rows = await db.group_stats(config.DB_PATH)
    if not rows:
        await message.answer("Hozircha qiziqish yo‘nalishlari yo‘q."); return
    blocks = []
    for _id, name, cid, clink, glink, gcid, n in rows:
        blocks.append(f"• <b>{e(name)}</b> ({n} kishi)\n  Kanal: {e(clink or cid or 'yo‘q')}\n  Guruh: {e(glink or gcid or 'yo‘q')}")
    await send_long(message, blocks, "🎯 <b>Qiziqishlar</b>\n\n")


@router.message(F.text == "👥 Guruhlar")
async def groups(message: Message):
    if not is_admin(message.from_user.id): return
    rows = await db.group_stats(config.DB_PATH)
    ok, wait = [], []
    for _id, name, cid, clink, glink, gcid, n in rows:
        if glink or gcid:
            ok.append(f"✅ {e(name)} — {n} kishi")
        else:
            wait.append(f"⚠️ {e(name)} — {n} kishi kutmoqda" if n else f"⚪ {e(name)} — guruh yo‘q")
    text = "👥 <b>Guruhlar holati</b>\n\n" + "\n".join(ok + wait)
    if wait:
        text += "\n\nGuruhi yo‘q yo‘nalishlar uchun Telegramda guruh oching, botni admin qiling va «🔗 Kanal/guruh sozlash» ni bosing."
    await message.answer(text)


@router.message(F.text == "➕ Panel qo‘shish")
async def add_interest_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminFlow.interest_name)
    await message.answer("Yangi qiziqish nomini yuboring. Kalit so‘zlarni | belgisidan keyin yozing (ixtiyoriy).\n\nMasalan:\n<code>Shaxmat | shaxmat, chess, shashka</code>")


@router.message(F.text == "🔗 Kanal/guruh sozlash")
async def setup_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    names = await db.interest_names(config.DB_PATH)
    await state.set_state(AdminFlow.setup_name)
    await message.answer("Sozlamoqchi bo‘lgan qiziqish nomini aynan yozing:\n\n" + "\n".join("• " + e(n) for n in names))


@router.message(F.text == "📢 Xabar yuborish")
async def broadcast_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminFlow.broadcast)
    await message.answer("Barcha ro‘yxatdan o‘tgan foydalanuvchilarga yuboriladigan xabarni kiriting:")


@router.message(F.text == "🔎 Qidirish")
async def search_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminFlow.search)
    await message.answer("Ism, familiya, @username yoki Telegram ID yozing:")


@router.message(F.text == "🚫 Bloklash")
async def block_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminFlow.block)
    await message.answer("Bloklash (yoki blokdan chiqarish) uchun foydalanuvchi Telegram ID sini yuboring:")


@router.message(F.text == "📥 CSV eksport")
async def export_csv(message: Message):
    if not is_admin(message.from_user.id): return
    rows = await db.query_users(config.DB_PATH, limit=0)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["telegram_id", "ism", "familiya", "username", "viloyat", "tuman", "maktab", "sinf", "fanlar", "bloklangan", "qiziqishlar"])
    for r in rows:
        w.writerow(["" if x is None else x for x in r])
    data = buf.getvalue().encode("utf-8-sig")
    await message.answer_document(BufferedInputFile(data, filename="foydalanuvchilar.csv"), caption=f"📥 {len(rows)} ta foydalanuvchi")


@router.message(F.text == "💾 Zaxira nusxa")
async def backup(message: Message):
    if not is_admin(message.from_user.id): return
    if db.USE_PG:
        await message.answer("💾 Baza Postgres’da doimiy saqlanadi. Nusxa kerak bo‘lsa «📥 CSV eksport» dan foydalaning.")
        return
    if not os.path.exists(config.DB_PATH):
        await message.answer("Baza fayli topilmadi."); return
    await message.answer_document(FSInputFile(config.DB_PATH), caption="💾 Baza nusxasi")


@router.message(F.text == "📂 Panel ichiga qo‘shish")
async def item_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    names = await db.interest_names(config.DB_PATH)
    await state.set_state(AdminFlow.item_interest)
    await message.answer("Qaysi panel ichiga qo‘shamiz? Nomini aynan yozing:\n\n" + "\n".join("• " + e(n) for n in names))


@router.message(F.text == "✏️ Ma‘lumotni yangilash")
async def edit_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    names = await db.interest_names(config.DB_PATH)
    await state.set_state(AdminFlow.edit_name)
    await message.answer("Qaysi panel ma’lumotini yangilaymiz? Nomini aynan yozing:\n\n" + "\n".join("• " + e(n) for n in names))


# ======================= HOLATLAR (state) =======================
@router.message(AdminFlow.interest_name)
async def add_interest_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    name, _, kw = (message.text or "").partition("|")
    name = name.strip()
    if not name:
        await message.answer("Nom bo‘sh bo‘lmasin."); return
    await db.add_interest(config.DB_PATH, name, kw.strip().lower() or None)
    await state.clear()
    await message.answer("✅ Qiziqish qo‘shildi.")


@router.message(AdminFlow.setup_name)
async def setup_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    name = (message.text or "").strip()
    if name not in await db.interest_names(config.DB_PATH):
        await message.answer("Bunday qiziqish topilmadi. Ro‘yxatdagi nomni aynan yozing.")
        await state.clear(); return
    await state.update_data(interest=name)
    await state.set_state(AdminFlow.setup_channel_id)
    await message.answer("Kanal ID sini yuboring (masalan -1001234567890). Kanal kerak bo‘lmasa <code>-</code> yuboring.")


def _val(text):
    t = (text or "").strip()
    return None if t in ("-", "") else t


@router.message(AdminFlow.setup_channel_id)
async def setup_channel_id(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.update_data(channel_id=_val(message.text))
    await state.set_state(AdminFlow.setup_channel_link)
    await message.answer("Kanal taklif havolasini yuboring (https://t.me/...) yoki <code>-</code>:")


@router.message(AdminFlow.setup_channel_link)
async def setup_channel_link(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.update_data(channel_link=_val(message.text))
    await state.set_state(AdminFlow.setup_group_chat_id)
    await message.answer("Guruh ID sini yuboring (masalan -1009876543210). Bot guruhda administrator bo‘lsa, har bir o‘quvchiga 1 martalik havola yaratadi. Bilmasangiz <code>-</code>:")


@router.message(AdminFlow.setup_group_chat_id)
async def setup_group_chat_id(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.update_data(group_chat_id=_val(message.text))
    await state.set_state(AdminFlow.setup_group_link)
    await message.answer("Guruh havolasini yuboring (https://t.me/...) yoki <code>-</code>:")


@router.message(AdminFlow.setup_group_link)
async def setup_group_link(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    data = await state.get_data()
    name = data["interest"]
    glink = _val(message.text)
    for field, value in (("channel_id", data.get("channel_id")), ("channel_link", data.get("channel_link")),
                         ("group_chat_id", data.get("group_chat_id")), ("group_link", glink)):
        await db.update_interest(config.DB_PATH, name, field, value)
    await state.clear()
    await message.answer("✅ Kanal va guruh qiziqishga biriktirildi.")

    if glink or data.get("group_chat_id"):
        sent = 0
        for uid in await db.interest_user_ids(config.DB_PATH, name):
            try:
                rows = await db.user_interest_details(config.DB_PATH, uid)
                await message.bot.send_message(
                    uid, f"🎉 <b>{e(name)}</b> yo‘nalishi uchun guruh ochildi! Pastdagi tugmani bosing:",
                    reply_markup=subscription_keyboard(rows))
                sent += 1
            except Exception:
                pass
        await message.answer(f"📨 {sent} ta kutayotgan foydalanuvchiga xabar yuborildi.")


@router.message(AdminFlow.broadcast)
async def broadcast_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    ids = await db.user_ids(config.DB_PATH)
    sent = 0
    for uid in ids:
        try:
            await message.bot.copy_message(uid, message.chat.id, message.message_id)
            sent += 1
        except Exception:
            pass
    await state.clear()
    await message.answer(f"📢 Xabar {sent}/{len(ids)} foydalanuvchiga yuborildi.")


@router.message(AdminFlow.search)
async def search_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    rows = await db.query_users(config.DB_PATH, q=(message.text or "").strip(), limit=20)
    await state.clear()
    if not rows:
        await message.answer("Hech narsa topilmadi."); return
    await send_long(message, [fmt_user(r) for r in rows], f"🔎 <b>Natija: {len(rows)} ta</b>\n\n")


@router.message(AdminFlow.block)
async def block_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    t = (message.text or "").strip()
    await state.clear()
    if not t.isdigit():
        await message.answer("ID faqat raqam bo‘lishi kerak."); return
    res = await db.toggle_block(config.DB_PATH, int(t))
    if res is None:
        await message.answer("Bunday foydalanuvchi topilmadi.")
    else:
        await message.answer("🚫 Bloklandi." if res else "✅ Blokdan chiqarildi.")


@router.message(AdminFlow.item_interest)
async def item_interest(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    name = (message.text or "").strip()
    if name not in await db.interest_names(config.DB_PATH):
        await message.answer("Bunday panel topilmadi. Ro‘yxatdagi nomni aynan yozing.")
        await state.clear(); return
    await state.update_data(interest=name)
    await state.set_state(AdminFlow.item_title)
    await message.answer("Qo‘shiladigan narsa sarlavhasini yozing (masalan: 1-dars, Dars jadvali, Foydali havola):")


@router.message(AdminFlow.item_title)
async def item_title(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.update_data(title=(message.text or "").strip()[:100])
    await state.set_state(AdminFlow.item_content)
    await message.answer("Endi matnini yoki havolasini yuboring:")


@router.message(AdminFlow.item_content)
async def item_content(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    data = await state.get_data()
    await db.add_item(config.DB_PATH, data["interest"], data["title"], (message.text or "").strip())
    await state.clear()
    await message.answer(f"✅ «{e(data['interest'])}» paneli ichiga qo‘shildi. O‘quvchilar guruh ma’lumoti bilan birga buni ham ko‘radi.")


def edit_keyboard():
    b = lambda t, d: InlineKeyboardButton(text=t, callback_data="ed:" + d)
    return InlineKeyboardMarkup(inline_keyboard=[
        [b("✏️ Nomi", "name"), b("🔑 Kalit so‘zlar", "keywords")],
        [b("📢 Kanal ID", "channel_id"), b("🔗 Kanal havola", "channel_link")],
        [b("👥 Guruh ID", "group_chat_id"), b("🔗 Guruh havola", "group_link")],
        [b("💬 Rahmat matni", "welcome_text"), b("📂 Ichidagilar", "items")],
        [b("🚫 O‘chirish / Yoqish", "toggle")],
    ])


def interest_card(i):
    return (f"✏️ <b>{e(i['name'])}</b> {'✅ faol' if i['active'] else '🚫 o‘chirilgan'}\n\n"
            f"🔑 Kalit so‘zlar: {e(i['keywords'] or '-')}\n"
            f"📢 Kanal ID: {e(i['channel_id'] or '-')}\n"
            f"🔗 Kanal havola: {e(i['channel_link'] or '-')}\n"
            f"👥 Guruh ID: {e(i['group_chat_id'] or '-')}\n"
            f"🔗 Guruh havola: {e(i['group_link'] or '-')}\n"
            f"💬 Rahmat matni: {e(i['welcome_text'] or 'standart')}\n\n"
            "Qaysi ma’lumotni yangilaymiz?")


@router.message(AdminFlow.edit_name)
async def edit_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    info = await db.get_interest(config.DB_PATH, (message.text or "").strip())
    if not info:
        await message.answer("Bunday panel topilmadi. Ro‘yxatdagi nomni aynan yozing.")
        await state.clear(); return
    await state.set_state(None)
    await state.update_data(interest=info["name"])
    await message.answer(interest_card(info), reply_markup=edit_keyboard())


@router.callback_query(F.data.startswith("ed:"))
async def edit_choose(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        await call.answer(); return
    data = await state.get_data()
    name = data.get("interest")
    if not name:
        await call.answer("Avval «✏️ Ma‘lumotni yangilash» ni bosing", show_alert=True); return
    field = call.data.split(":", 1)[1]
    if field == "toggle":
        res = await db.toggle_interest(config.DB_PATH, name)
        await call.message.answer("✅ Panel yoqildi." if res else "🚫 Panel o‘chirildi (o‘quvchilarga ko‘rinmaydi).")
        await call.answer(); return
    if field == "items":
        items = await db.list_items(config.DB_PATH, name)
        if not items:
            await call.message.answer("Bu panel ichida hozircha hech narsa yo‘q. «📂 Panel ichiga qo‘shish» orqali qo‘shing.")
        else:
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"🗑 {t[:40]}", callback_data=f"delitem:{i}")] for i, t, _c in items])
            await call.message.answer("📂 <b>Panel ichidagilar</b> (o‘chirish uchun bosing):\n\n" + "\n".join(f"• {e(t)}" for _i, t, _c in items), reply_markup=kb)
        await call.answer(); return
    await state.update_data(field=field)
    await state.set_state(AdminFlow.edit_value)
    hint = "Tozalash uchun <code>-</code> yuboring." if field != "name" else ""
    await call.message.answer(f"Yangi qiymatni yuboring. {hint}")
    await call.answer()


@router.callback_query(F.data.startswith("delitem:"))
async def delete_item_cb(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer(); return
    await db.delete_item(config.DB_PATH, int(call.data.split(":")[1]))
    await call.answer("O‘chirildi")
    await call.message.answer("🗑 O‘chirildi.")


@router.message(AdminFlow.edit_value)
async def edit_value(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    data = await state.get_data()
    name, field = data["interest"], data["field"]
    value = (message.text or "").strip()
    if field == "name":
        if not value or value == "-":
            await message.answer("Nom bo‘sh bo‘lmasin."); return
        if value != name and value in await db.interest_names(config.DB_PATH):
            await message.answer("Bunday nom allaqachon bor."); return
    else:
        value = None if value == "-" else value
        if field == "keywords" and value:
            value = value.lower()
    await db.update_interest(config.DB_PATH, name, field, value)
    new_name = value if field == "name" else name
    await state.set_state(None)
    await state.update_data(interest=new_name)
    info = await db.get_interest(config.DB_PATH, new_name)
    await message.answer("✅ Yangilandi.\n\n" + interest_card(info), reply_markup=edit_keyboard())
