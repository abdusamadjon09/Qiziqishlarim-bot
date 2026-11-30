QIZIQISHLARIM TELEGRAM BOTI

1) Python 3.11+ o‘rnating.
2) Terminalda:
   pip install -r requirements.txt
3) .env.example faylidan nusxa olib .env nomlang.
4) BOT_TOKEN va ADMIN_IDS qiymatlarini kiriting.
   ADMIN_IDS — Telegram raqamli ID, bir nechta admin bo‘lsa vergul bilan yozing.
5) Ishga tushirish:
   python bot.py

ADMIN:
- Botga /admin yuboring.
- ➕ Qiziqish qo‘shish orqali yo‘nalish yarating.
- 🔗 Kanal/guruh sozlash orqali qiziqishga kanal ID, kanal havolasi va guruh havolasini biriktiring.
- Bot majburiy kanal a’zoligini tekshirishi uchun botni tegishli kanallarga administrator qilib qo‘shing.
- Kanal ID odatda -100 bilan boshlanadi.
- Kanal havolasi va guruh havolasi https://t.me/... ko‘rinishida bo‘lsin.

O‘QUVCHI:
- /start → O‘quvchi → ma’lumotlarni kiriting → bir yoki bir nechta qiziqishni tanlang.
- Har bir tanlangan yo‘nalishning kanaliga obuna bo‘lish talab qilinadi.
- “Obunani tekshirish” bosilganda barcha kanallar tekshiriladi.
- Tekshiruvdan keyin tegishli guruh havolalari beriladi.

O‘QITUVCHI:
- /start → O‘qituvchi → ism, familiya, hudud, tuman, maktab va fanlarini kiriting.

MUHIM:
- Bu birinchi ishlaydigan asosiy versiya. Admin paneldagi ayrim boshqaruvlar (masalan, o‘quvchi/o‘qituvchini tahrirlash, bloklash, kurs materiallari va kengaytirilgan eksport) keyingi bosqichda qo‘shiladi.
- Render bepul xizmatida lokal disk ma’lumotlari saqlanib qolmasligi mumkin. Doimiy disk yoki tashqi ma’lumotlar bazasidan foydalaning.
- Telegram Bot API botga kanal a’zoligini tekshirish uchun kanal administrator huquqlarini talab qiladi.
