from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
import config, db
from keyboards import role_keyboard, interests_keyboard, subscription_keyboard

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

@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🎓 <b>QIZIQISHLARIM</b>\n\nQiziqishingni tanla, bilimli do‘stlar va ustozlar bilan bog‘lan!\n\nKim sifatida davom etasan?",
        reply_markup=role_keyboard())

@router.message(F.text == "👨‍🎓 O‘quvchi")
async def student_start(message: Message, state: FSMContext):
    await state.clear()
    await state.update_data(role="student")
    await state.set_state(Registration.first_name)
    await message.answer("👋 Ismingni yoz:")

@router.message(F.text == "👨‍🏫 O‘qituvchi")
async def teacher_start(message: Message, state: FSMContext):
    await state.clear()
    await state.update_data(role="teacher")
    await state.set_state(Registration.first_name)
    await message.answer("👋 Ismingizni yozing:")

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

@router.message(Registration.grade)
async def grade(message: Message, state: FSMContext):
    await state.update_data(grade=message.text.strip())
    await state.set_state(Registration.interests)
    await show_interests(message, state)

@router.message(Registration.subjects)
async def subjects(message: Message, state: FSMContext):
    await state.update_data(subjects=message.text.strip())
    await db.save_user(config.DB_PATH, message.from_user.id, "teacher", await state.get_data())
    await state.clear()
    await message.answer("✅ O‘qituvchi sifatida ro‘yxatdan o‘tdingiz. Administrator profilingizni ko‘rib chiqishi mumkin.")

async def show_interests(message, state):
    items = await db.all_interests(config.DB_PATH)
    if not items:
        await message.answer("Hozircha qiziqish yo‘nalishlari qo‘shilmagan. Keyinroq urinib ko‘ring.")
        await state.clear()
        return
    await state.update_data(selected=[])
    await message.answer("🎯 Bir yoki bir nechta qiziqishingizni tanlang:", reply_markup=interests_keyboard(items, []))

@router.callback_query(F.data.startswith("interest:"))
async def toggle_interest(call: CallbackQuery, state: FSMContext):
    iid = int(call.data.split(":")[1])
    data = await state.get_data()
    selected = data.get("selected", [])
    if iid in selected: selected.remove(iid)
    else: selected.append(iid)
    await state.update_data(selected=selected)
    items = await db.all_interests(config.DB_PATH)
    await call.message.edit_reply_markup(reply_markup=interests_keyboard(items, selected))
    await call.answer("Tanlov yangilandi")

@router.callback_query(F.data == "interest_done")
async def finish_interests(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    selected = data.get("selected", [])
    if not selected:
        await call.answer("Kamida bitta qiziqish tanlang", show_alert=True); return
    await db.save_user(config.DB_PATH, call.from_user.id, "student", data)
    await db.save_user_interests(config.DB_PATH, call.from_user.id, selected)
    await state.clear()
    rows = await db.user_interest_details(config.DB_PATH, call.from_user.id)
    await call.message.answer(
        "✅ Ro‘yxatdan o‘tish yakunlandi!\n\nQuyidagi qiziqishlaringiz bo‘yicha kanallarga obuna bo‘ling. Barcha kanallar tekshirilgach, guruh havolalari ochiladi.",
        reply_markup=subscription_keyboard(rows))
    await call.answer()

async def send_access(message_or_call, user_id):
    rows = await db.user_interest_details(config.DB_PATH, user_id)
    missing = []
    for name, channel_id, channel_link, group_link in rows:
        if not channel_id:
            missing.append(name + " (kanal hali sozlanmagan)")
            continue
        try:
            member = await message_or_call.bot.get_chat_member(channel_id, user_id)
            if member.status not in ("member", "administrator", "creator"):
                missing.append(name)
        except Exception:
            missing.append(name)
    if missing:
        text = "⛔ Hali obuna bo‘lmagan yoki tekshirib bo‘lmayotgan kanallar:\n" + "\n".join("• " + x for x in missing)
        if isinstance(message_or_call, CallbackQuery):
            await message_or_call.message.answer(text, reply_markup=subscription_keyboard(rows))
            await message_or_call.answer("Obuna hali to‘liq emas", show_alert=True)
        else:
            await message_or_call.answer(text, reply_markup=subscription_keyboard(rows))
        return
    links = [f"🎯 <b>{name}</b>\n{group_link}" for name, _cid, _clink, group_link in rows if group_link]
    text = "🎉 <b>Barcha obunalar tasdiqlandi!</b>\n\n" + ("\n\n".join(links) if links else "Guruh havolalari administrator tomonidan hali kiritilmagan.")
    if isinstance(message_or_call, CallbackQuery):
        await message_or_call.message.answer(text)
        await message_or_call.answer("Tekshiruv yakunlandi")
    else:
        await message_or_call.answer(text)

@router.callback_query(F.data == "check_subs")
async def check_subs(call: CallbackQuery):
    await send_access(call, call.from_user.id)

@router.message(F.text == "🏠 Bosh menyu")
async def back_home(message: Message, state: FSMContext):
    await state.clear()
    await start(message, state)
