from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
import config, db
from keyboards import admin_keyboard

router = Router()

def is_admin(uid):
    return uid in config.ADMIN_IDS

class AdminFlow(StatesGroup):
    interest_name = State()
    setup_name = State()
    setup_channel_id = State()
    setup_channel_link = State()
    setup_group_link = State()
    broadcast = State()

@router.message(Command("admin"))
@router.message(F.text == "🛠 Admin panel")
async def admin_panel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await message.answer("🛠 <b>QIZIQISHLARIM — ADMIN PRO</b>\nBoshqaruv bo‘limini tanlang:", reply_markup=admin_keyboard())

@router.message(F.text == "📊 Statistika")
async def stats(message: Message):
    if not is_admin(message.from_user.id): return
    students, teachers, interests = await db.counts(config.DB_PATH)
    await message.answer(f"📊 <b>Statistika</b>\n\n👨‍🎓 O‘quvchilar: {students}\n👨‍🏫 O‘qituvchilar: {teachers}\n🎯 Qiziqishlar: {interests}")

@router.message(F.text == "🎯 Qiziqishlar")
async def list_interests(message: Message):
    if not is_admin(message.from_user.id): return
    rows = await db.admin_interests(config.DB_PATH)
    if not rows:
        await message.answer("Hozircha qiziqish yo‘nalishlari yo‘q.")
        return
    text = "🎯 <b>Qiziqishlar va bog‘langan kanallar</b>\n\n"
    for _id, name, cid, clink, glink in rows:
        text += f"• <b>{name}</b>\n  Kanal ID: {cid or 'kiritilmagan'}\n  Kanal havolasi: {clink or 'kiritilmagan'}\n  Guruh havolasi: {glink or 'kiritilmagan'}\n\n"
    await message.answer(text)

@router.message(F.text == "➕ Qiziqish qo‘shish")
async def add_interest_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminFlow.interest_name)
    await message.answer("Yangi qiziqish nomini yuboring. Masalan: IT va dasturlash")

@router.message(AdminFlow.interest_name)
async def add_interest_finish(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await db.add_interest(config.DB_PATH, message.text.strip())
    await state.clear()
    await message.answer("✅ Qiziqish qo‘shildi.")

@router.message(F.text == "🔗 Kanal/guruh sozlash")
async def setup_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminFlow.setup_name)
    await message.answer("Sozlamoqchi bo‘lgan qiziqish nomini aynan yozing:")

@router.message(AdminFlow.setup_name)
async def setup_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    name = message.text.strip()
    rows = await db.admin_interests(config.DB_PATH)
    if not any(r[1] == name for r in rows):
        await message.answer("Bunday qiziqish topilmadi. Avval uni qo‘shing.")
        await state.clear(); return
    await state.update_data(interest=name)
    await state.set_state(AdminFlow.setup_channel_id)
    await message.answer("Kanal ID sini yuboring (masalan -1001234567890). Bot shu kanalda administrator bo‘lishi kerak.")

@router.message(AdminFlow.setup_channel_id)
async def setup_channel_id(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.update_data(channel_id=message.text.strip())
    await state.set_state(AdminFlow.setup_channel_link)
    await message.answer("Kanalga taklif havolasini yuboring (https://t.me/...):")

@router.message(AdminFlow.setup_channel_link)
async def setup_channel_link(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.update_data(channel_link=message.text.strip())
    await state.set_state(AdminFlow.setup_group_link)
    await message.answer("Shu qiziqishga tegishli guruh havolasini yuboring (https://t.me/...):")

@router.message(AdminFlow.setup_group_link)
async def setup_group_link(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    data = await state.get_data()
    await db.update_interest(config.DB_PATH, data["interest"], "channel_id", data["channel_id"])
    await db.update_interest(config.DB_PATH, data["interest"], "channel_link", data["channel_link"])
    await db.update_interest(config.DB_PATH, data["interest"], "group_link", message.text.strip())
    await state.clear()
    await message.answer("✅ Kanal va guruh qiziqishga biriktirildi.")

@router.message(F.text == "📢 Xabar yuborish")
async def broadcast_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminFlow.broadcast)
    await message.answer("Barcha ro‘yxatdan o‘tgan foydalanuvchilarga yuboriladigan xabarni kiriting:")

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
