from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
import re
import html
import logging
import config, db
from keyboards import role_keyboard, main_menu_keyboard, interests_keyboard, subscription_keyboard

router = Router()

class Registration(StatesGroup):
    first_name = State()
    last_name = State()
    region = State()
    district = State()
    school = State()
    grade = State()
    subjects = State()
    interests = State()

async def show_role_choice(message: Message):
    """Rol tanlash paneli FAQAT ro'yxatdan o'tish uchun chiqadi."""
    await message.answer(
        "🎓 <b>QIZIQISHLARIM</b>\n\nQiziqishingni tanla, bilimli do‘stlar va ustozlar bilan bog‘lan!\n\nKim sifatida davom etasan?",
        reply_markup=role_keyboard())


@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    # Foydalanuvchi bazada bormi? Bo'lsa - qayta ro'yxatdan o'tkazmaymiz, asosiy panel ko'rsatiladi.
    user = await db.get_user(config.DB_PATH, message.from_user.id)
    if user:
        role, first_name, last_name = user
        name = html.escape(f"{first_name or ''} {last_name or ''}".strip())
        await message.answer(f"👋 Xush kelibsiz, <b>{name}</b>!\nQuyidagi paneldan kerakli bo‘limni tanlang.",
                             reply_markup=main_menu_keyboard(role))
        return
    await show_role_choice(message)


@router.message(F.text == "🎯 Yo‘nalishlarim")
async def my_interests(message: Message, state: FSMContext):
    await state.clear()
    user = await db.get_user(config.DB_PATH, message.from_user.id)
    if not user:
        await show_role_choice(message)
        return
    if user[0] != "student":
        await message.answer("Bu bo‘lim faqat o‘quvchilar uchun.", reply_markup=main_menu_keyboard(user[0]))
        return
    await send_access(message, message.from_user.id)


@router.message(F.text == "👤 Profilim")
async def my_profile(message: Message, state: FSMContext):
    await state.clear()
    r = await db.fetchone(config.DB_PATH,
        "SELECT role,first_name,last_name,region,district,school,grade,subjects FROM users WHERE telegram_id=?",
        (message.from_user.id,))
    if not r:
        await show_role_choice(message)
        return
    role, fn, ln, region, district, school, grade, subjects = r
    e = html.escape
    lines = ["👤 <b>Profilim</b>",
             "Ism: " + e(((fn or "") + " " + (ln or "")).strip()),
             "Rol: " + ("O‘quvchi" if role == "student" else "O‘qituvchi"),
             f"Hudud: {e(region or '-')}, {e(district or '-')}",
             f"Maktab: {e(school or '-')}"]
    if role == "student":
        lines.append(f"Sinf: {e(grade or '-')}")
        rows = await db.user_interest_details(config.DB_PATH, message.from_user.id)
        if rows:
            lines.append("🎯 Qiziqishlar: " + e(", ".join(x[0] for x in rows)))
    else:
        lines.append(f"Fanlar: {e(subjects or '-')}")
    await message.answer("\n".join(lines), reply_markup=main_menu_keyboard(role))


@router.message(F.text == "✏️ Ma’lumotni yangilash")
async def update_profile(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Ma’lumotlarni qaytadan kiritamiz.")
    await show_role_choice(message)


@router.message(F.text == "ℹ️ Yordam")
async def help_msg(message: Message):
    user = await db.get_user(config.DB_PATH, message.from_user.id)
    await message.answer("ℹ️ <b>Yordam</b>\n\n/start — asosiy panel\n/id — Telegram ID\n"
                         "🎯 Yo‘nalishlarim — kanal va guruh havolalari\n👤 Profilim — kiritgan ma’lumotlaringiz\n"
                         "✏️ Ma’lumotni yangilash — ro‘yxatdan qayta o‘tish",
                         reply_markup=main_menu_keyboard(user[0]) if user else None)


@router.message(Command("id"))
async def my_id(message: Message):
    await message.answer(f"Sizning ID: <code>{message.from_user.id}</code>")

@router.message(F.text == "👨‍🎓 O‘quvchi")
async def student_start(message: Message, state: FSMContext):
    await state.clear()
    await state.update_data(role="student")
    await state.set_state(Registration.first_name)
    await message.answer("👋 Ismingni yoz:", reply_markup=ReplyKeyboardRemove())

@router.message(F.text == "👨‍🏫 O‘qituvchi")
async def teacher_start(message: Message, state: FSMContext):
    await state.clear()
    await state.update_data(role="teacher")
    await state.set_state(Registration.first_name)
    await message.answer("👋 Ismingizni yozing:", reply_markup=ReplyKeyboardRemove())

@router.message(Registration.first_name)
async def first_name(message: Message, state: FSMContext):
    await state.update_data(first_name=message.text.strip())
    await state.set_state(Registration.last_name)
    await message.answer("Familiyangizni yozing:")

@router.message(Registration.last_name)
async def last_name(message: Message, state: FSMContext):
    await state.update_data(last_name=message.text.strip())
    await state.set_state(Registration.region)
    await message.answer("Viloyat yoki shahar nomini kiriting:")

@router.message(Registration.region)
async def region(message: Message, state: FSMContext):
    await state.update_data(region=message.text.strip())
    await state.set_state(Registration.district)
    await message.answer("Tumaningizni kiriting:")

@router.message(Registration.district)
async def district(message: Message, state: FSMContext):
    await state.update_data(district=message.text.strip())
    await state.set_state(Registration.school)
    await message.answer("Maktabingiz nomi yoki raqamini kiriting:")

@router.message(Registration.school)
async def school(message: Message, state: FSMContext):
    await state.update_data(school=message.text.strip())
    data = await state.get_data()
    if data["role"] == "student":
        await state.set_state(Registration.grade)
        await message.answer("Nechanchi sinfda o‘qiysiz?")
    else:
        await state.set_state(Registration.subjects)
        await message.answer("Qaysi fan(lar)dan dars berasiz?")

async def notify_admins(bot, text):
    for aid in config.ADMIN_IDS:
        try:
            await bot.send_message(aid, text)
        except Exception:
            pass


def split_interests(text):
    parts = [p.strip() for p in re.split(r"[,;\n]+", text or "") if p.strip()]
    return parts[:8]


@router.message(Registration.grade)
async def grade(message: Message, state: FSMContext):
    await state.update_data(grade=message.text.strip())
    await state.set_state(Registration.interests)
    await message.answer("🎯 Qiziqishlaringizni yozing (bir nechta bo‘lsa vergul bilan ajrating).\n\nMasalan: <i>IT, ingliz tili, futbol</i>")


@router.message(Registration.interests)
async def interests_text(message: Message, state: FSMContext):
    parts = split_interests(message.text)
    if not parts:
        await message.answer("Iltimos, qiziqishingizni matn bilan yozing. Masalan: IT, ingliz tili")
        return
    data = await state.get_data()
    uid = message.from_user.id
    await state.clear()
    await db.save_user(config.DB_PATH, uid, "student", data, message.from_user.username)

    ids, names, new_ones = [], [], []
    for part in parts:
        found = await db.find_interest(config.DB_PATH, part)
        if found:
            iid, name = found
        else:
            iid, name, created = await db.ensure_interest(config.DB_PATH, part)
            if created:
                new_ones.append(name)
        if iid not in ids:
            ids.append(iid)
            names.append(name)
    await db.save_user_interests(config.DB_PATH, uid, ids)

    e = html.escape
    tg = f"@{message.from_user.username}" if message.from_user.username else "username yo‘q"
    admin_text = (f"🆕 <b>Yangi o‘quvchi</b>\n"
                  f"👤 {e(data.get('first_name',''))} {e(data.get('last_name',''))} | <code>{uid}</code> | {e(tg)}\n"
                  f"📍 {e(data.get('region',''))}, {e(data.get('district',''))}\n"
                  f"🏫 {e(data.get('school',''))} | {e(data.get('grade',''))}\n"
                  f"🎯 {e(', '.join(names))}")
    if new_ones:
        admin_text += ("\n\n⚠️ <b>Yangi yo‘nalish yaratildi, guruhi yo‘q:</b> "
                       + e(", ".join(new_ones))
                       + "\nTelegramda guruh oching, botni admin qiling va "
                         "«🔗 Kanal/guruh sozlash» orqali biriktiring.")
    await notify_admins(message.bot, admin_text)

    await message.answer("✅ Ro‘yxatdan o‘tdingiz!\n🎯 Qiziqishlaringiz: <b>" + e(", ".join(names)) + "</b>",
                         reply_markup=main_menu_keyboard("student"))
    await send_access(message, uid)


@router.message(Registration.subjects)
async def subjects(message: Message, state: FSMContext):
    data = await state.update_data(subjects=message.text.strip())
    uid = message.from_user.id
    await db.save_user(config.DB_PATH, uid, "teacher", data, message.from_user.username)
    await state.clear()
    e = html.escape
    tg = f"@{message.from_user.username}" if message.from_user.username else "username yo‘q"
    await notify_admins(message.bot,
        f"🆕 <b>Yangi o‘qituvchi</b>\n👤 {e(data.get('first_name',''))} {e(data.get('last_name',''))} | <code>{uid}</code> | {e(tg)}\n"
        f"📍 {e(data.get('region',''))}, {e(data.get('district',''))}\n🏫 {e(data.get('school',''))}\n📚 {e(data.get('subjects',''))}")
    await message.answer("✅ O‘qituvchi sifatida ro‘yxatdan o‘tdingiz. Administrator ma’lumotlaringizni ko‘radi.",
                         reply_markup=main_menu_keyboard("teacher"))


def chat_ref(value):
    """Kanal ID yoki ommaviy kanal username'ini Telegram API formatiga keltiradi.

    To'g'ri qiymatlar:
      -1001234567890
      @kanal_username
      https://t.me/kanal_username

    Kanal nomi (masalan, 'dhi') chat ID hisoblanmaydi.
    """
    v = str(value or "").strip()
    if not v:
        raise ValueError("Kanal ID bo'sh. Kanal sozlamasiga -100... ID yoki @username kiriting.")

    # Telegramning raqamli chat ID si
    if re.fullmatch(r"-?\d+", v):
        return int(v)

    # t.me havolasidan username ajratish
    m = re.fullmatch(r"(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]{5,})/?", v)
    if m:
        return "@" + m.group(1)

    # @username yoki username
    username = v[1:] if v.startswith("@") else v
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{4,31}", username):
        return "@" + username

    raise ValueError(
        f"'{v}' kanal ID yoki username emas. Kanalning raqamli -100... ID sini "
        "yoki @ bilan boshlanadigan haqiqiy t.me username'ini kiriting."
    )


async def group_link_for(bot, user_id, group_link, group_chat_id):
    """Guruh ID si bo'lsa, shu foydalanuvchi uchun 1 martalik havola yaratadi."""
    if group_chat_id:
        try:
            inv = await bot.create_chat_invite_link(chat_ref(group_chat_id), member_limit=1, name=str(user_id)[:32])
            return inv.invite_link
        except Exception:
            logging.exception("Guruh havolasini yaratib bo‘lmadi (bot guruhda admin emasmi?)")
    return group_link


async def send_access(message_or_call, user_id):
    bot = message_or_call.bot
    rows = await db.user_interest_details(config.DB_PATH, user_id)
    is_call = isinstance(message_or_call, CallbackQuery)
    target = message_or_call.message if is_call else message_or_call

    missing = []
    debug = []
    for name, channel_id, _cl, _gl, _gc in rows:
        if not channel_id:
            continue  # kanal talab qilinmaydi
        try:
            member = await bot.get_chat_member(chat_ref(channel_id), user_id)
            ok = member.status in ("member", "administrator", "creator") or \
                 (member.status == "restricted" and getattr(member, "is_member", False))
            if not ok:
                missing.append(name)
                debug.append(f"{name}: kanal={channel_id} | tekshirilgan akkaunt ID={user_id} | holat={member.status}")
        except Exception as ex:
            logging.warning("Obunani tekshirib bo‘lmadi (%s, kanal=%s): %s", name, channel_id, ex)
            missing.append(name)
            hint = ""
            if isinstance(ex, ValueError):
                hint = " | YECHIM: kanal sozlamasidagi ID/username noto'g'ri formatda"
            elif "chat not found" in str(ex).lower():
                hint = " | YECHIM: kanal ID boshqa kanalniki yoki noto'g'ri; haqiqiy -100... ID ni kiriting"
            elif "not enough rights" in str(ex).lower() or "administrator" in str(ex).lower():
                hint = " | YECHIM: bot aynan shu kanalda administrator ekanini tekshiring"
            debug.append(
                f"{name}: kanal={channel_id} | tekshirilgan akkaunt ID={user_id} "
                f"| XATO: {ex}{hint}"
            )
    if debug:
        await notify_admins(bot, "⚠️ <b>Obuna tekshiruvi (admin uchun)</b>\n" + html.escape("\n".join(debug))
                            + "\n\nholat=left → shu akkaunt kanalda yo‘q yoki kanal ID boshqa kanalniki.\n"
                              "XATO: chat not found → ID noto‘g‘ri; not enough rights → bot kanalda admin emas.")
    if missing:
        text = "📢 Quyidagi yo‘nalishlar kanaliga obuna bo‘ling, so‘ng «🔄 Obunani tekshirish» tugmasini bosing:\n" + "\n".join("• " + x for x in missing)
        await target.answer(text, reply_markup=subscription_keyboard(rows))
        if is_call:
            await message_or_call.answer("Obuna hali to‘liq emas", show_alert=True)
        return

    DEFAULT_THANKS = "✅ Obuna bo‘lganingiz uchun rahmat! Shu kanalda sizga kerakli dars o‘tiladi."
    blocks, waiting = [], []
    for name, channel_id, _cl, group_link, group_chat_id in rows:
        lines = [f"🎯 <b>{html.escape(name)}</b>"]
        if channel_id:
            lines.append(html.escape(await db.get_welcome(config.DB_PATH, name) or DEFAULT_THANKS))
        items = await db.list_items(config.DB_PATH, name)
        for _iid, title, content in items[:5]:
            lines.append(f"📌 <b>{html.escape(title)}</b>" + (f"\n{html.escape((content or '')[:500])}" if content else ""))
        link = await group_link_for(bot, user_id, group_link, group_chat_id)
        if link:
            lines.append("👥 Guruh: " + link)
        else:
            waiting.append(name)
        blocks.append("\n".join(lines))
    parts = []
    if blocks:
        parts.append("\n\n".join(blocks))
    if waiting:
        parts.append("⏳ Quyidagi yo‘nalishlar uchun guruh tez orada ochiladi, ochilishi bilan sizga xabar beramiz:\n"
                     + "\n".join("• " + html.escape(x) for x in waiting))
    await target.answer("\n\n".join(parts) if parts else "Qiziqishlar topilmadi.")
    if is_call:
        await message_or_call.answer("Tekshiruv yakunlandi")


@router.callback_query(F.data == "check_subs")
async def check_subs(call: CallbackQuery):
    await send_access(call, call.from_user.id)


@router.message(F.text == "🏠 Bosh menyu")
async def back_home(message: Message, state: FSMContext):
    await state.clear()
    await start(message, state)
