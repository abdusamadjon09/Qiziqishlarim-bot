import html
import logging
import time
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
import config, db


class LogMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            return await handler(event, data)
        except Exception:
            logging.exception("Telegram update xatosi")
            raise


class BlockMiddleware(BaseMiddleware):
    """Admin bloklagan foydalanuvchilarga bot javob bermaydi."""
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user and user.id not in config.ADMIN_IDS and await db.is_blocked(config.DB_PATH, user.id):
            return
        return await handler(event, data)


# ---------------- Majburiy obuna ----------------
_gate = {"ts": 0.0, "on": False, "channels": []}   # sozlama keshi (bazaga har xabarda murojaat qilmaslik uchun)
_ok_until = {}                                      # user_id -> obuna tasdiqlangan vaqt (qisqa kesh)
_warned = set()                                     # xato haqida adminga bir marta xabar berilgan kanallar


def invalidate_gate_cache():
    """Admin sozlamani o'zgartirganda darhol kuchga kirishi uchun."""
    _gate["ts"] = 0.0
    _ok_until.clear()
    _warned.clear()


def is_member(member):
    return member.status in ("member", "administrator", "creator") or \
        (member.status == "restricted" and getattr(member, "is_member", False))


async def _load_gate():
    now = time.time()
    if now - _gate["ts"] > 15:
        on = await db.get_setting(config.DB_PATH, "force_sub", "0") == "1"
        channels = await db.list_required_channels(config.DB_PATH) if on else []
        _gate.update(ts=now, on=on, channels=channels)
    return _gate["on"], _gate["channels"]


async def missing_channels(bot, user_id, channels):
    """Foydalanuvchi obuna bo'lmagan kanallar: [(title, link, chat_id)].
    Kanalni tekshirib bo'lmasa (bot admin emas, ID xato) - foydalanuvchini to'smaydi, adminga xabar beradi."""
    from user_handlers import chat_ref
    missing = []
    for _id, chat_id, title, link in channels:
        try:
            member = await bot.get_chat_member(chat_ref(chat_id), user_id)
            if not is_member(member):
                missing.append((title, link, chat_id))
        except Exception as ex:
            logging.warning("Majburiy obuna: kanalni tekshirib bo‘lmadi (%s): %s", chat_id, ex)
            if chat_id not in _warned:
                _warned.add(chat_id)
                for aid in config.ADMIN_IDS:
                    try:
                        await bot.send_message(
                            aid, "⚠️ <b>Majburiy obuna xatosi</b>\n"
                                 f"Kanal: {html.escape(title or chat_id)}\nXATO: {html.escape(str(ex))}\n\n"
                                 "Bot shu kanalda administrator ekanini tekshiring. "
                                 "Shu vaqtgacha bu kanal bo‘yicha foydalanuvchilar to‘silmaydi.")
                    except Exception:
                        pass
    return missing


def gate_keyboard(missing):
    rows = []
    for title, link, chat_id in missing:
        url = link or (f"https://t.me/{chat_id.lstrip('@')}" if str(chat_id).startswith("@") else None)
        if url:
            rows.append([InlineKeyboardButton(text=f"📢 {title or chat_id}"[:60], url=url)])
    rows.append([InlineKeyboardButton(text="✅ Obunani tekshirish", callback_data="gate_check")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


class SubscriptionMiddleware(BaseMiddleware):
    """Admin «Majburiy obuna»ni yoqqan bo'lsa, foydalanuvchi kanal(lar)ga obuna bo'lmaguncha bot ishlamaydi."""
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if not user or user.id in config.ADMIN_IDS:
            return await handler(event, data)
        if isinstance(event, Message) and event.chat.type != "private":
            return await handler(event, data)

        is_check = isinstance(event, CallbackQuery) and event.data == "gate_check"
        on, channels = await _load_gate()
        if not on or not channels:
            if is_check:
                await event.answer("Majburiy obuna o‘chirilgan")
                return
            return await handler(event, data)

        now = time.time()
        if not is_check and _ok_until.get(user.id, 0) > now:
            return await handler(event, data)

        missing = await missing_channels(data["bot"], user.id, channels)
        if not missing:
            _ok_until[user.id] = now + 120
            if is_check:
                await event.answer("✅ Obuna tasdiqlandi")
                try:
                    await event.message.edit_text("✅ Rahmat! Obuna tasdiqlandi.\nDavom etish uchun /start ni bosing.")
                except Exception:
                    pass
                return
            return await handler(event, data)

        text = ("🔒 Botdan foydalanish uchun quyidagi kanal(lar)ga obuna bo‘ling:\n"
                + "\n".join("• " + html.escape(t or str(c)) for t, _l, c in missing)
                + "\n\nObuna bo‘lgach «✅ Obunani tekshirish» tugmasini bosing.")
        kb = gate_keyboard(missing)
        if isinstance(event, CallbackQuery):
            await event.answer("Obuna hali to‘liq emas" if is_check else "Avval kanalga obuna bo‘ling", show_alert=True)
            if not is_check:
                await event.message.answer(text, reply_markup=kb)
            return
        await event.answer(text, reply_markup=kb)
