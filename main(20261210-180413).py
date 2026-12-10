import os
import logging
import json
import sqlite3
import html
import asyncio
import shutil
import subprocess
import tempfile
from pathlib import Path

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = {
    int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}
LANG_FILE = Path(os.getenv("LANG_FILE", "user_languages.json"))
DB_PATH = os.getenv("DB_PATH", "/data/shoxsmm.db" if Path("/data").exists() else "shoxsmm.db")
CARD_HOLDER = os.getenv("CARD_HOLDER", "Islomov Shoxrux")
UZCARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
HUMO_NUMBER = os.getenv("HUMO_NUMBER", "")
SUBSCRIPTION_CHANNELS = [
    ("@ShoxSMM_Official", "https://t.me/ShoxSMM_Official", "⚡ SHOX SMM"),
    ("@marvel_mafia2", "https://t.me/marvel_mafia2", "🦸 Marvel Mafia"),
]
# Backward-compatible: Railway'dagi eski SUBSCRIPTION_CHANNEL qiymati saqlanadi.
if os.getenv("SUBSCRIPTION_CHANNEL"):
    SUBSCRIPTION_CHANNELS[0] = (
        os.getenv("SUBSCRIPTION_CHANNEL"),
        os.getenv("SUBSCRIPTION_URL", "https://t.me/ShoxSMM_Official"),
        "⚡ SHOX SMM",
    )

LANGUAGES = {
    "uz": ("🇺🇿 O‘zbekcha", {
        "welcome": "⚡ SHOX SMM ga xush kelibsiz!\n\nProfessional SMM xizmatlari.\nKerakli bo‘limni tanlang:",
        "choose": "🌐 Tilni tanlang:",
        "services": "🛍 Xizmatlardan birini tanlang:",
        "about": "⚡ SHOX SMM — Professional SMM xizmatlari.\n👑 Created by Shoxrux Islomov.",
        "back": "⬅️ Orqaga",
        "selected": "✅ Tanlangan xizmat: {name}\n💳 Narxi: {price}\n⏱ Bajarish muddati: {eta}",
        "intro": "Kamchiliklar bo‘lmasligi uchun bir qancha savollarga javob berishingizni so‘raymiz.",
        "q1": "1-savol: Loyihangiz yoki sahifangiz haqida qisqacha yozing.",
        "q2": "2-savol: Qaysi platforma uchun kerak? (Instagram, Telegram, TikTok va hokazo)",
        "q3": "3-savol: Siz kutayotgan natija va qo‘shimcha talablaringiz qanday?",
        "received": "✅ So‘rovingiz qabul qilindi. Admin ko‘rib chiqib, siz bilan bog‘lanadi.",
        "received_no_admin": "✅ So‘rovingiz qabul qilindi. Adminlar hozircha sozlanmagan bo‘lishi mumkin.",
        "start_again": "Bo‘limni tanlash uchun /start buyrug‘ini yuboring.",
        "channel": "📣 Kanal", "about_btn": "ℹ️ Ma’lumot", "services_btn": "🛍 Xizmatlar",
        "language_changed": "✅ Til muvaffaqiyatli o‘zgartirildi.",
        "language_btn": "🌐 Tilni o‘zgartirish",
    }),
    "ru": ("🇷🇺 Русский", {
        "welcome": "⚡ Добро пожаловать в SHOX SMM!\n\nПрофессиональные SMM-услуги.\nВыберите нужный раздел:",
        "choose": "🌐 Выберите язык:",
        "services": "🛍 Выберите одну из услуг:",
        "about": "⚡ SHOX SMM — профессиональные SMM-услуги.\n👑 Создатель: Shoxrux Islomov.",
        "back": "⬅️ Назад",
        "selected": "✅ Вы выбрали: {name}\n💳 Цена: {price}\n⏱ Срок выполнения: {eta}",
        "intro": "Чтобы избежать ошибок, ответьте, пожалуйста, на несколько вопросов.",
        "q1": "Вопрос 1: Кратко расскажите о вашем проекте или странице.",
        "q2": "Вопрос 2: Для какой платформы нужна услуга? (Instagram, Telegram, TikTok и т. д.)",
        "q3": "Вопрос 3: Какого результата вы ожидаете? Есть ли дополнительные требования?",
        "received": "✅ Ваша заявка принята. Администратор рассмотрит её и свяжется с вами.",
        "received_no_admin": "✅ Заявка принята. Возможно, администраторы ещё не настроены.",
        "start_again": "Отправьте /start, чтобы открыть меню.",
        "channel": "📣 Канал", "about_btn": "ℹ️ Информация", "services_btn": "🛍 Услуги",
        "language_changed": "✅ Язык успешно изменён.",
        "language_btn": "🌐 Изменить язык",
    }),
    "en": ("🇬🇧 English", {
        "welcome": "⚡ Welcome to SHOX SMM!\n\nProfessional SMM services.\nChoose a section:",
        "choose": "🌐 Choose your language:",
        "services": "🛍 Choose a service:",
        "about": "⚡ SHOX SMM — Professional SMM services.\n👑 Created by Shoxrux Islomov.",
        "back": "⬅️ Back",
        "selected": "✅ Selected service: {name}\n💳 Price: {price}\n⏱ Delivery time: {eta}",
        "intro": "To avoid mistakes, please answer a few questions.",
        "q1": "Question 1: Briefly describe your project or page.",
        "q2": "Question 2: Which platform is this for? (Instagram, Telegram, TikTok, etc.)",
        "q3": "Question 3: What result do you expect? Any additional requirements?",
        "received": "✅ Your request has been received. An administrator will review it and contact you.",
        "received_no_admin": "✅ Your request has been received. Administrator settings may be incomplete.",
        "start_again": "Send /start to open the menu.",
        "channel": "📣 Channel", "about_btn": "ℹ️ About", "services_btn": "🛍 Services",
        "language_changed": "✅ Language changed successfully.",
        "language_btn": "🌐 Change language",
    }),
    "kk": ("🇰🇿 Қазақша", {
        "welcome": "⚡ SHOX SMM-ге қош келдіңіз!\n\nКәсіби SMM қызметтері.\nҚажетті бөлімді таңдаңыз:",
        "choose": "🌐 Тілді таңдаңыз:",
        "services": "🛍 Қызметтердің бірін таңдаңыз:",
        "about": "⚡ SHOX SMM — кәсіби SMM қызметтері.\n👑 Құрушы: Shoxrux Islomov.",
        "back": "⬅️ Артқа",
        "selected": "✅ Таңдалған қызмет: {name}\n💳 Бағасы: {price}\n⏱ Орындау мерзімі: {eta}",
        "intro": "Қателіктер болмауы үшін бірнеше сұраққа жауап беруіңізді сұраймыз.",
        "q1": "1-сұрақ: Жобаңыз немесе парақшаңыз туралы қысқаша жазыңыз.",
        "q2": "2-сұрақ: Қай платформа үшін қажет? (Instagram, Telegram, TikTok және т.б.)",
        "q3": "3-сұрақ: Қандай нәтижені күтесіз? Қосымша талаптарыңыз бар ма?",
        "received": "✅ Өтініміңіз қабылданды. Әкімші қарап, сізбен байланысады.",
        "received_no_admin": "✅ Өтінім қабылданды. Әкімші баптаулары толық болмауы мүмкін.",
        "start_again": "Мәзірді ашу үшін /start жіберіңіз.",
        "channel": "📣 Арна", "about_btn": "ℹ️ Ақпарат", "services_btn": "🛍 Қызметтер",
        "language_changed": "✅ Тіл сәтті өзгертілді.",
        "language_btn": "🌐 Тілді өзгерту",
    }),
    "ky": ("🇰🇬 Кыргызча", {
        "welcome": "⚡ SHOX SMMге кош келиңиз!\n\nКесипкөй SMM кызматтары.\nКеректүү бөлүмдү тандаңыз:",
        "choose": "🌐 Тилди тандаңыз:",
        "services": "🛍 Кызматтардын бирин тандаңыз:",
        "about": "⚡ SHOX SMM — кесипкөй SMM кызматтары.\n👑 Негиздөөчү: Shoxrux Islomov.",
        "back": "⬅️ Артка",
        "selected": "✅ Тандалган кызмат: {name}\n💳 Баасы: {price}\n⏱ Аткаруу мөөнөтү: {eta}",
        "intro": "Ката кетирбөө үчүн бир нече суроого жооп бериңиз.",
        "q1": "1-суроо: Долбооруңуз же баракчаңыз жөнүндө кыскача жазыңыз.",
        "q2": "2-суроо: Кайсы платформа үчүн керек? (Instagram, Telegram, TikTok ж.б.)",
        "q3": "3-суроо: Кандай натыйжа күтөсүз? Кошумча талаптарыңыз барбы?",
        "received": "✅ Өтүнүчүңүз кабыл алынды. Администратор карап чыгып, сиз менен байланышат.",
        "received_no_admin": "✅ Өтүнүч кабыл алынды. Администратордун жөндөөлөрү толук эмес болушу мүмкүн.",
        "start_again": "Менюну ачуу үчүн /start жөнөтүңүз.",
        "channel": "📣 Канал", "about_btn": "ℹ️ Маалымат", "services_btn": "🛍 Кызматтар",
        "language_changed": "✅ Тил ийгиликтүү өзгөртүлдү.",
        "language_btn": "🌐 Тилди өзгөртүү",
    }),
    "tr": ("🇹🇷 Türkçe", {
        "welcome": "⚡ SHOX SMM'ye hoş geldiniz!\n\nProfesyonel SMM hizmetleri.\nBir bölüm seçin:",
        "choose": "🌐 Dilinizi seçin:",
        "services": "🛍 Bir hizmet seçin:",
        "about": "⚡ SHOX SMM — Profesyonel SMM hizmetleri.\n👑 Kurucu: Shoxrux Islomov.",
        "back": "⬅️ Geri",
        "selected": "✅ Seçilen hizmet: {name}\n💳 Fiyat: {price}\n⏱ Teslim süresi: {eta}",
        "intro": "Hata olmaması için lütfen birkaç soruyu yanıtlayın.",
        "q1": "1. Soru: Projenizi veya sayfanızı kısaca anlatın.",
        "q2": "2. Soru: Hangi platform için gerekiyor? (Instagram, Telegram, TikTok vb.)",
        "q3": "3. Soru: Hangi sonucu bekliyorsunuz? Ek talepleriniz var mı?",
        "received": "✅ Talebiniz alındı. Yönetici inceleyip sizinle iletişime geçecek.",
        "received_no_admin": "✅ Talebiniz alındı. Yönetici ayarları henüz tamamlanmamış olabilir.",
        "start_again": "Menüyü açmak için /start gönderin.",
        "channel": "📣 Kanal", "about_btn": "ℹ️ Hakkında", "services_btn": "🛍 Hizmetler",
        "language_changed": "✅ Dil başarıyla değiştirildi.",
        "language_btn": "🌐 Dili değiştir",
    }),
}

SERVICES = {
    "audit": ("Profil auditi", 15000, "1–2 soat"),
    "plan": ("Kontent reja", 18000, "2–3 soat"),
    "design": ("Post dizayni", 25000, "2–3 soat"),
    "video": ("Video montaj", 30000, "3–4 soat"),
    "consult": ("SMM konsultatsiya", 15000, "2 soat ichida"),
}

def money(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " so'm"

def load_languages():
    try:
        return json.loads(LANG_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}

def save_languages(data):
    try:
        LANG_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        logging.exception("Could not save user language preferences")

USER_LANGUAGES = load_languages()

def get_lang(user_id: int) -> str:
    return USER_LANGUAGES.get(str(user_id), "uz")

def tr(user_id: int, key: str) -> str:
    lang = get_lang(user_id)
    return LANGUAGES.get(lang, LANGUAGES["uz"])[1][key]

def language_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(LANGUAGES["uz"][0], callback_data="lang:uz"),
            InlineKeyboardButton(LANGUAGES["ru"][0], callback_data="lang:ru"),
        ],
        [
            InlineKeyboardButton(LANGUAGES["en"][0], callback_data="lang:en"),
            InlineKeyboardButton(LANGUAGES["kk"][0], callback_data="lang:kk"),
        ],
        [
            InlineKeyboardButton(LANGUAGES["ky"][0], callback_data="lang:ky"),
            InlineKeyboardButton(LANGUAGES["tr"][0], callback_data="lang:tr"),
        ],
    ])

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def subscription_keyboard():
    rows = [
        [InlineKeyboardButton("⚡ SHOX SMM kanaliga obuna", url=SUBSCRIPTION_CHANNELS[0][1])],
        [InlineKeyboardButton("🦸 Marvel Mafia kanaliga obuna", url=SUBSCRIPTION_CHANNELS[1][1])],
        [InlineKeyboardButton("🔄 Obunani tekshirish", callback_data="check_sub")],
    ]
    return InlineKeyboardMarkup(rows)

async def check_subscription(bot, user_id: int) -> bool:
    for channel, _url, _label in SUBSCRIPTION_CHANNELS:
        try:
            member = await bot.get_chat_member(channel, user_id)
            if member.status not in ("member", "administrator", "creator") and not getattr(member, "is_member", False):
                return False
        except Exception:
            logging.exception("Obuna tekshirilmadi: %s. Bot ikkala kanalga admin qilinganini tekshiring.", channel)
            return False
    return True

async def subscription_gate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    if not user or is_admin(user.id):
        return True
    if await check_subscription(context.bot, user.id):
        return True

    text = (
        "🔒 Botdan foydalanish uchun ikkala kanalga ham obuna bo‘ling:\n\n"
        "⚡ @ShoxSMM_Official\n🦸 @marvel_mafia2\n\n"
        "Obuna bo‘lgach, «Obunani tekshirish» tugmasini bosing."
    )
    if update.callback_query:
        await update.callback_query.message.reply_text(
            text, reply_markup=subscription_keyboard()
        )
    elif update.effective_message:
        await update.effective_message.reply_text(
            text, reply_markup=subscription_keyboard()
        )
    return False

def main_menu(user_id: int):
    # Galagram uslubidagi ixcham, bo‘limlarga ajratilgan inline menyu.
    rows = [
        [InlineKeyboardButton("✦ XIZMATLAR", callback_data="services"),
         InlineKeyboardButton("▣ AI VIDEO", callback_data="video_edit")],
        [InlineKeyboardButton("＋ BALANSNI TO‘LDIRISH", callback_data="payment")],
        [InlineKeyboardButton("◈ MENING BALANSIM", callback_data="balance")],
        [InlineKeyboardButton("◉ SHOX SMM KANALI", url="https://t.me/ShoxSMM_Official")],
        [InlineKeyboardButton("ⓘ MA’LUMOT", callback_data="about"),
         InlineKeyboardButton("文 TIL", callback_data="change_language")],
        [InlineKeyboardButton("✉️ ADMIN 1", url="tg://user?id=8391119320"),
         InlineKeyboardButton("✉️ ADMIN 2", url="tg://user?id=8674895982")],
    ]
    # Admin boshqaruv tugmasi oddiy foydalanuvchilarga umuman yuborilmaydi.
    if is_admin(user_id):
        rows.insert(0, [InlineKeyboardButton("👑 ADMIN PANEL", callback_data="adm:home")])
    return InlineKeyboardMarkup(rows)

def services_menu(user_id: int):
    rows = []
    pending = []
    for key, (name, price, eta) in SERVICES.items():
        pending.append(InlineKeyboardButton(f"✨ {name} · {money(price)}", callback_data=f"service:{key}"))
        if len(pending) == 2:
            rows.append(pending)
            pending = []
    if pending:
        rows.append(pending)
    rows.append([InlineKeyboardButton("↩️ Bosh menyu", callback_data="home")])
    return InlineKeyboardMarkup(rows)


def db_connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER NOT NULL DEFAULT 0,
            username TEXT,
            full_name TEXT,
            joined_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            method TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Safe migrations for databases created by earlier bot versions.
    user_columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    if "username" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN username TEXT")
    if "full_name" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN full_name TEXT")
    if "joined_at" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN joined_at TEXT")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS service_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            service TEXT NOT NULL,
            details TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'new',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn

def register_user(user):
    if not user:
        return
    with db_connect() as conn:
        conn.execute(
            """INSERT INTO users(user_id, username, full_name)
               VALUES (?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET
               username=excluded.username, full_name=excluded.full_name""",
            (user.id, user.username, user.full_name)
        )

def get_balance(user_id: int) -> int:
    with db_connect() as conn:
        conn.execute("INSERT OR IGNORE INTO users(user_id, balance) VALUES (?, 0)", (user_id,))
        row = conn.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)).fetchone()
        return int(row[0]) if row else 0

def create_deposit(user_id: int, amount: int, method: str) -> int:
    with db_connect() as conn:
        conn.execute("INSERT OR IGNORE INTO users(user_id, balance) VALUES (?, 0)", (user_id,))
        cur = conn.execute(
            "INSERT INTO deposits(user_id, amount, method) VALUES (?, ?, ?)",
            (user_id, amount, method)
        )
        return int(cur.lastrowid)

def deposit_keyboard(deposit_id: int):
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"dep_ok:{deposit_id}"),
        InlineKeyboardButton("❌ Rad etish", callback_data=f"dep_no:{deposit_id}")
    ]])

def rejection_reasons_keyboard(deposit_id: int):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚫 Soxta chek", callback_data=f"dep_reason:{deposit_id}:fake")],
        [InlineKeyboardButton("📅 Sanasi noma’lum", callback_data=f"dep_reason:{deposit_id}:date")],
        [InlineKeyboardButton("🌫 Chek xira / o‘qilmaydi", callback_data=f"dep_reason:{deposit_id}:blur")],
        [InlineKeyboardButton("💰 Summa mos emas", callback_data=f"dep_reason:{deposit_id}:amount")],
        [InlineKeyboardButton("❓ Boshqa sabab", callback_data=f"dep_reason:{deposit_id}:other")],
        [InlineKeyboardButton("⬅️ Bekor qilish", callback_data=f"dep_cancel:{deposit_id}")],
    ])

REJECTION_REASONS = {
    "fake": "Soxta chek yuborilgan.",
    "date": "Chekdagi sana aniq ko‘rinmaydi yoki noma’lum.",
    "blur": "Chek xira yoki undagi ma’lumotlar o‘qilmaydi.",
    "amount": "Chekdagi summa kiritilgan summaga mos kelmaydi.",
}

async def payment_start(query, context):
    context.user_data["payment_step"] = "amount"
    await query.edit_message_text(
        "💳 Balansni to‘ldirish\n\nTo‘ldirmoqchi bo‘lgan summani so‘mda yuboring.\n"
        "Masalan: 50000"
    )

async def process_payment_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    step = context.user_data.get("payment_step")
    if not step:
        return False
    user = update.effective_user

    if step == "amount":
        raw = (update.message.text or "").replace(" ", "").replace(",", "")
        if not raw.isdigit() or int(raw) < 1000:
            await update.message.reply_text("Summani raqam bilan yuboring (kamida 1 000 so‘m).")
            return True
        context.user_data["payment_amount"] = int(raw)
        context.user_data["payment_step"] = "method"
        await update.message.reply_text(
            "To‘lov turini tanlang:",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💳 Uzcard", callback_data="paymethod:uzcard"),
                 InlineKeyboardButton("💳 Humo", callback_data="paymethod:humo")]
            ])
        )
        return True

    if step == "receipt":
        if not update.message.photo:
            await update.message.reply_text("Iltimos, to‘lov chekini rasm ko‘rinishida yuboring.")
            return True
        amount = int(context.user_data["payment_amount"])
        method = context.user_data["payment_method"]
        deposit_id = create_deposit(user.id, amount, method)
        photo_id = update.message.photo[-1].file_id
        register_user(user)
        username_line = (
            f'Username: <a href="https://t.me/{html.escape(user.username)}">@{html.escape(user.username)}</a>'
            if user.username else
            f'Username: <a href="tg://user?id={user.id}">username yo‘q — profilni ochish</a>'
        )
        caption = (
            f"🧾 Yangi to‘lov cheki\n"
            f"Ariza: #{deposit_id}\n"
            f"Foydalanuvchi: {html.escape(user.full_name)}\n"
            f"ID: <code>{user.id}</code>\n"
            f"{username_line}\n"
            f"Karta turi: {method.upper()}\n"
            f"Summa: {money(amount)}"
        )
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_photo(
                    admin_id, photo_id, caption=caption, parse_mode="HTML",
                    reply_markup=deposit_keyboard(deposit_id)
                )
            except Exception:
                logging.exception("Chek adminlarga yuborilmadi")
        context.user_data.pop("payment_step", None)
        context.user_data.pop("payment_amount", None)
        context.user_data.pop("payment_method", None)
        await update.message.reply_text(
            "✅ Chekingiz adminga yuborildi.\n"
            "⏳ Tekshiruv odatda 1–6 soat ichida amalga oshiriladi.\n"
            "⚠️ Agar 8 soatdan oshsa, adminga murojaat qiling.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✉️ ADMIN 1", url="tg://user?id=8391119320"),
                InlineKeyboardButton("✉️ ADMIN 2", url="tg://user?id=8674895982")
            ]])
        )
        return True
    return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    register_user(update.effective_user)
    if not await subscription_gate(update, context):
        return
    context.user_data.clear()
    if str(user_id) not in USER_LANGUAGES:
        await update.message.reply_text(
            "🌐 Tilni tanlang / Выберите язык / Choose your language:",
            reply_markup=language_keyboard()
        )
        return
    await update.message.reply_text(
        tr(user_id, "welcome"), reply_markup=main_menu(user_id)
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data.startswith("adm:"):
        handled = await admin_callback(query, context)
        if handled:
            return

    if data == "check_sub":
        if await check_subscription(context.bot, user_id):
            await query.edit_message_text(
                tr(user_id, "welcome") if str(user_id) in USER_LANGUAGES else "🌐 Tilni tanlang:",
                reply_markup=main_menu(user_id) if str(user_id) in USER_LANGUAGES else language_keyboard()
            )
        else:
            await query.answer("Hali kanalga obuna bo‘lmagansiz.", show_alert=True)
        return

    if not await subscription_gate(update, context):
        return

    if data == "video_edit":
        context.user_data["awaiting_video_edit"] = True
        await query.edit_message_text(
            "🎬 AI VIDEO MONTAJ\n\n"
            "MP4 yoki video faylingizni yuboring. Bot uni MP4 formatiga moslab, "
            "720p gacha o‘lcham va audio darajasini standartlashtirib qaytaradi.\n\n"
            "Hozirgi bosqichda bu avtomatik texnik montaj; kreativ kesish, musiqa tanlash, "
            "subtitr va noldan video generatsiyasi hali ulanmagan.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Orqaga", callback_data="home")]])
        )
        return
    if data == "payment":
        await payment_start(query, context)
        return
    if data == "balance":
        bal = get_balance(user_id)
        await query.edit_message_text(
            f"💰 Joriy balans: {money(bal)}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("💳 Balansni to‘ldirish", callback_data="payment")
            ], [
                InlineKeyboardButton(tr(user_id, "back"), callback_data="home")
            ]])
        )
        return
    if data.startswith("paymethod:"):
        method = data.split(":", 1)[1]
        card = UZCARD_NUMBER if method == "uzcard" else HUMO_NUMBER
        if not card:
            await query.edit_message_text(
                "⚠️ Ushbu karta raqami hali sozlanmagan. Keyinroq urinib ko‘ring."
            )
            return
        context.user_data["payment_method"] = method
        context.user_data["payment_step"] = "receipt"
        amount = int(context.user_data.get("payment_amount", 0))
        await query.edit_message_text(
            f"💳 To‘lov ma’lumotlari\n\n"
            f"Karta: {method.upper()}\n"
            f"Raqam: {card}\n"
            f"Karta egasi: {CARD_HOLDER}\n"
            f"Summa: {money(amount)}\n\n"
            "To‘lovni amalga oshirgach, chek rasmini shu chatga yuboring."
        )
        return
    if data.startswith("dep_ok:"):
        if not is_admin(user_id):
            await query.answer("Faqat adminlar uchun.", show_alert=True)
            return
        dep_id = int(data.split(":", 1)[1])
        with db_connect() as conn:
            row = conn.execute(
                "SELECT user_id, amount, status FROM deposits WHERE id=?", (dep_id,)
            ).fetchone()
            if not row or row[2] != "pending":
                await query.answer("Bu chek avval ko‘rib chiqilgan.", show_alert=True)
                return
            client_id, amount, _ = row
            conn.execute("UPDATE deposits SET status='approved' WHERE id=? AND status='pending'", (dep_id,))
            conn.execute(
                "INSERT OR IGNORE INTO users(user_id, balance) VALUES (?, 0)", (client_id,)
            )
            conn.execute(
                "UPDATE users SET balance=balance+? WHERE user_id=?", (amount, client_id)
            )
        await context.bot.send_message(
            client_id, f"✅ To‘lovingiz tasdiqlandi. Balansingizga {money(amount)} qo‘shildi."
        )
        await query.edit_message_caption(caption=(query.message.caption or "") + "\n\n✅ TASDIQLANDI", reply_markup=None)
        return

    if data.startswith("dep_no:"):
        if not is_admin(user_id):
            await query.answer("Faqat adminlar uchun.", show_alert=True)
            return
        dep_id = int(data.split(":", 1)[1])
        with db_connect() as conn:
            row = conn.execute(
                "SELECT status FROM deposits WHERE id=?", (dep_id,)
            ).fetchone()
        if not row or row[0] != "pending":
            await query.answer("Bu chek avval ko‘rib chiqilgan.", show_alert=True)
            return
        await query.edit_message_reply_markup(
            reply_markup=rejection_reasons_keyboard(dep_id)
        )
        await query.answer("Rad etish sababini tanlang.")
        return

    if data.startswith("dep_cancel:"):
        if not is_admin(user_id):
            await query.answer("Faqat adminlar uchun.", show_alert=True)
            return
        dep_id = int(data.split(":", 1)[1])
        await query.edit_message_reply_markup(reply_markup=deposit_keyboard(dep_id))
        return

    if data.startswith("dep_reason:"):
        if not is_admin(user_id):
            await query.answer("Faqat adminlar uchun.", show_alert=True)
            return
        _, dep_id_text, reason_code = data.split(":", 2)
        dep_id = int(dep_id_text)
        if reason_code == "other":
            context.user_data["reject_deposit_id"] = dep_id
            await query.message.reply_text(
                f"📝 Chek #{dep_id} uchun rad etish sababini matn ko‘rinishida yuboring."
            )
            await query.answer()
            return
        reason = REJECTION_REASONS.get(reason_code)
        if not reason:
            return
        with db_connect() as conn:
            row = conn.execute(
                "SELECT user_id, status FROM deposits WHERE id=?", (dep_id,)
            ).fetchone()
            if not row or row[1] != "pending":
                await query.answer("Bu chek avval ko‘rib chiqilgan.", show_alert=True)
                return
            client_id = row[0]
            conn.execute("UPDATE deposits SET status='rejected' WHERE id=? AND status='pending'", (dep_id,))
        await context.bot.send_message(
            client_id, f"❌ To‘lov chekingiz rad etildi. Sabab: {reason}"
        )
        await query.edit_message_caption(
            caption=(query.message.caption or "") + f"\n\n❌ RAD ETILDI\nSabab: {reason}",
            reply_markup=None
        )
        return

    if data.startswith("lang:"):
        lang = data.split(":", 1)[1]
        if lang not in LANGUAGES:
            return
        USER_LANGUAGES[str(user_id)] = lang
        save_languages(USER_LANGUAGES)
        await query.edit_message_text(
            tr(user_id, "language_changed") + "\n\n" + tr(user_id, "welcome"),
            reply_markup=main_menu(user_id)
        )
    elif data == "change_language":
        await query.edit_message_text(
            "🌐 " + tr(user_id, "choose"),
            reply_markup=language_keyboard()
        )
    elif data == "home":
        context.user_data.clear()
        await query.edit_message_text(
            tr(user_id, "welcome"), reply_markup=main_menu(user_id)
        )
    elif data == "services":
        await query.edit_message_text(
            tr(user_id, "services"), reply_markup=services_menu(user_id)
        )
    elif data == "about":
        await query.edit_message_text(
            tr(user_id, "about"),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(tr(user_id, "back"), callback_data="home")
            ]])
        )
    elif data.startswith("service:"):
        key = data.split(":", 1)[1]
        if key not in SERVICES:
            return
        name, price, eta = SERVICES[key]
        context.user_data["selected_service"] = key
        context.user_data["answers"] = []
        template = tr(user_id, "selected")
        await query.edit_message_text(
            template.format(name=name, price=money(price), eta=eta)
            + "\n\n" + tr(user_id, "intro")
            + "\n\n" + tr(user_id, "q1")
        )

async def capture_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    message = update.effective_message
    if not user or not is_admin(user.id) or not context.user_data.get("awaiting_broadcast"):
        return False
    context.user_data["broadcast_message"] = {
        "chat_id": message.chat_id,
        "message_id": message.message_id,
    }
    context.user_data["awaiting_broadcast"] = False
    await message.reply_text(
        "👁 Reklama namunasi. Barcha bot foydalanuvchilariga yuborilsinmi?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Tasdiqlash va yuborish", callback_data="adm:bc:send")],
            [InlineKeyboardButton("❌ Bekor qilish", callback_data="adm:bc:cancel")],
        ])
    )
    return True

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not await subscription_gate(update, context):
        return

    if await capture_broadcast(update, context):
        return
    if await admin_text_handler(update, context):
        return

    reject_deposit_id = context.user_data.get("reject_deposit_id")
    if reject_deposit_id is not None:
        if not is_admin(user_id):
            context.user_data.pop("reject_deposit_id", None)
            return
        reason = (update.message.text or "").strip()
        if len(reason) < 3:
            await update.message.reply_text("Iltimos, rad etish sababini aniqroq yozing.")
            return
        with db_connect() as conn:
            row = conn.execute(
                "SELECT user_id, status FROM deposits WHERE id=?", (reject_deposit_id,)
            ).fetchone()
            if not row or row[1] != "pending":
                context.user_data.pop("reject_deposit_id", None)
                await update.message.reply_text("Bu chek avval ko‘rib chiqilgan.")
                return
            client_id = row[0]
            conn.execute(
                "UPDATE deposits SET status='rejected' WHERE id=? AND status='pending'",
                (reject_deposit_id,)
            )
        await context.bot.send_message(
            client_id, f"❌ To‘lov chekingiz rad etildi. Sabab: {reason}"
        )
        await update.message.reply_text(f"✅ Chek #{reject_deposit_id} rad etildi. Sabab foydalanuvchiga yuborildi.")
        context.user_data.pop("reject_deposit_id", None)
        return

    if await process_payment_text(update, context):
        return
    key = context.user_data.get("selected_service")
    if not key:
        await update.message.reply_text(tr(user_id, "start_again"))
        return

    answers = context.user_data.setdefault("answers", [])
    answers.append(update.message.text or "")
    if len(answers) == 1:
        await update.message.reply_text(tr(user_id, "q2"))
    elif len(answers) == 2:
        await update.message.reply_text(tr(user_id, "q3"))
    elif len(answers) == 3:
        name, price, eta = SERVICES[key]
        user = update.effective_user
        register_user(user)
        details_text = "\n".join(f"{i+1}. {a}" for i, a in enumerate(answers))
        with db_connect() as conn:
            conn.execute(
                "INSERT INTO service_requests(user_id, service, details) VALUES (?, ?, ?)",
                (user.id, name, details_text)
            )
        summary = (
            f"🆕 Yangi so'rov\n"
            f"Xizmat: {name}\nNarx: {money(price)}\n"
            f"Muddat: {eta}\n"
            f"Foydalanuvchi: {user.full_name}\n"
            f"ID: {user.id}\n"
            f"Username: @{user.username if user.username else 'yoq'}\n\n"
            + "\n".join(f"{i+1}. {a}" for i, a in enumerate(answers))
        )
        sent = False
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(admin_id, summary)
                sent = True
            except Exception:
                logging.exception("Admin notification failed")
        context.user_data.clear()
        await update.message.reply_text(
            tr(user_id, "received") if sent else tr(user_id, "received_no_admin")
        )

async def video_edit_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Basic automated video processing using FFmpeg (no paid video API)."""
    if await capture_broadcast(update, context):
        return
    if not await subscription_gate(update, context):
        return
    if not context.user_data.get("awaiting_video_edit"):
        return

    message = update.effective_message
    video = message.video or (message.document if message.document and
                               (message.document.mime_type or "").startswith("video/") else None)
    if not video:
        await message.reply_text("Iltimos, MP4 yoki boshqa video fayl yuboring.")
        return

    if not shutil.which("ffmpeg"):
        await message.reply_text(
            "⚠️ Video montaj serverda hozircha ishga tushmagan. Admin FFmpeg o‘rnatilishini tekshirishi kerak."
        )
        logging.error("FFmpeg executable not found")
        return

    max_bytes = 20 * 1024 * 1024
    if video.file_size and video.file_size > max_bytes:
        await message.reply_text("Video hajmi 20 MB dan oshmasin. Iltimos, kichikroq video yuboring.")
        return

    status = await message.reply_text("🎬 Video qabul qilindi. Montaj va optimallashtirish boshlandi...")
    try:
        with tempfile.TemporaryDirectory(prefix="shoxsmm_video_") as temp_dir:
            input_path = os.path.join(temp_dir, "input_video")
            output_path = os.path.join(temp_dir, "shoxsmm_edited.mp4")
            tg_file = await context.bot.get_file(video.file_id)
            await tg_file.download_to_drive(custom_path=input_path)

            # Safe baseline edit: fit to 720p, normalize frame rate/audio,
            # encode to broadly compatible H.264/AAC MP4.
            command = [
                "ffmpeg", "-y", "-i", input_path,
                "-vf", "scale='min(1280,iw)':-2:force_original_aspect_ratio=decrease,fps=30",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                output_path
            ]
            result = await asyncio.to_thread(
                subprocess.run, command, capture_output=True, text=True, timeout=600
            )
            if result.returncode != 0 or not os.path.exists(output_path):
                logging.error("FFmpeg failed: %s", (result.stderr or "")[-3000:])
                await status.edit_text("❌ Videoni qayta ishlashda xatolik yuz berdi. Boshqa video bilan urinib ko‘ring.")
                return

            with open(output_path, "rb") as edited:
                await message.reply_video(
                    video=edited,
                    caption="✅ Video qayta ishlash tugadi.\nSHOX SMM AI — MP4"
                )
            await status.delete()
    except subprocess.TimeoutExpired:
        await status.edit_text("⏳ Video juda uzun. Qisqaroq video yuborib ko‘ring.")
    except Exception:
        logging.exception("Video processing failed")
        await status.edit_text("❌ Video bilan ishlashda xatolik yuz berdi. Keyinroq urinib ko‘ring.")

async def payment_photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await capture_broadcast(update, context):
        return
    if not await subscription_gate(update, context):
        return
    if await process_payment_text(update, context):
        return
    await update.message.reply_text(tr(update.effective_user.id, "start_again"))

async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Telegram ID: {update.effective_user.id}")


def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Statistika", callback_data="adm:stats"),
         InlineKeyboardButton("👥 Foydalanuvchilar", callback_data="adm:users:0")],
        [InlineKeyboardButton("💳 To‘lovlar", callback_data="adm:deposits:0"),
         InlineKeyboardButton("📦 Buyurtmalar", callback_data="adm:orders:0")],
        [InlineKeyboardButton("💰 Balans o‘tkazish", callback_data="adm:balance")],
        [InlineKeyboardButton("📢 Reklama markazi", callback_data="adm:broadcast")],
    ])

def admin_back_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Admin panel", callback_data="adm:home")]])

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Sizda admin huquqi yo‘q.")
        return
    await update.message.reply_text(
        "👑 SHOX SMM ADMIN PANEL\n\nKerakli boshqaruv bo‘limini tanlang:",
        reply_markup=admin_keyboard()
    )

async def admin_callback(query, context):
    uid = query.from_user.id
    if not is_admin(uid):
        await query.answer("Faqat adminlar uchun.", show_alert=True)
        return True
    data = query.data

    if data == "adm:home":
        context.user_data.pop("admin_action", None)
        context.user_data.pop("awaiting_broadcast", None)
        context.user_data.pop("broadcast_message", None)
        await query.edit_message_text("👑 SHOX SMM ADMIN PANEL\n\nBo‘limni tanlang:", reply_markup=admin_keyboard())
        return True

    if data == "adm:broadcast":
        context.user_data["awaiting_broadcast"] = True
        context.user_data.pop("broadcast_message", None)
        await query.edit_message_text(
            "📢 REKLAMA YUBORISH\n\nBotni ishga tushirgan foydalanuvchilarga yuboriladigan matn, rasm yoki videoni yuboring.\n"
            "Yuborishdan oldin tasdiqlash oynasi chiqadi. Reklama faqat bot foydalanuvchilariga yuboriladi.",
            reply_markup=admin_back_keyboard()
        )
        return True

    if data == "adm:bc:cancel":
        context.user_data.pop("broadcast_message", None)
        context.user_data["awaiting_broadcast"] = True
        await query.edit_message_text("Reklama bekor qilindi. Yangi matn, rasm yoki video yuborishingiz mumkin.", reply_markup=admin_back_keyboard())
        return True

    if data == "adm:bc:send":
        payload = context.user_data.get("broadcast_message")
        if not payload:
            await query.answer("Reklama topilmadi. Qaytadan yuboring.", show_alert=True)
            return True
        context.user_data["awaiting_broadcast"] = False
        context.user_data.pop("broadcast_message", None)
        with db_connect() as conn:
            recipients = [r[0] for r in conn.execute("SELECT user_id FROM users").fetchall()]
        sent = failed = 0
        status_msg = await query.message.reply_text(f"📢 Reklama yuborilmoqda: 0/{len(recipients)}")
        for index, recipient in enumerate(recipients, 1):
            try:
                await context.bot.copy_message(
                    chat_id=recipient,
                    from_chat_id=payload["chat_id"],
                    message_id=payload["message_id"]
                )
                sent += 1
            except Exception as exc:
                failed += 1
                logging.info("Broadcast failed for %s: %s", recipient, exc)
            if index % 25 == 0:
                await asyncio.sleep(1)
        await status_msg.edit_text(
            f"✅ Reklama yuborish yakunlandi.\n\n📨 Yetkazildi: {sent}\n⚠️ Yetkazilmadi: {failed}\n👥 Jami: {len(recipients)}",
            reply_markup=admin_keyboard()
        )
        return True

    if data == "adm:stats":
        with db_connect() as conn:
            users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            total_balance = conn.execute("SELECT COALESCE(SUM(balance),0) FROM users").fetchone()[0]
            pending = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM deposits WHERE status='pending'").fetchone()
            approved = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM deposits WHERE status='approved'").fetchone()
            rejected = conn.execute("SELECT COUNT(*) FROM deposits WHERE status='rejected'").fetchone()[0]
            requests = conn.execute("SELECT COUNT(*) FROM service_requests").fetchone()[0]
            new_requests = conn.execute("SELECT COUNT(*) FROM service_requests WHERE status='new'").fetchone()[0]
        text = (
            "📊 SHOX SMM STATISTIKA\n\n"
            f"👥 Foydalanuvchilar: {users}\n"
            f"💰 Jami balanslar: {money(total_balance)}\n"
            f"⏳ Kutilayotgan to‘lovlar: {pending[0]} ta / {money(pending[1])}\n"
            f"✅ Tasdiqlangan to‘lovlar: {approved[0]} ta / {money(approved[1])}\n"
            f"❌ Rad etilgan to‘lovlar: {rejected} ta\n"
            f"📦 Jami buyurtmalar: {requests}\n"
            f"🆕 Yangi buyurtmalar: {new_requests}"
        )
        await query.edit_message_text(text, reply_markup=admin_back_keyboard())
        return True

    if data.startswith("adm:users:"):
        page = max(0, int(data.rsplit(":", 1)[1]))
        limit, offset = 10, page * 10
        with db_connect() as conn:
            rows = conn.execute(
                "SELECT user_id, username, full_name, balance FROM users ORDER BY joined_at DESC LIMIT ? OFFSET ?",
                (limit, offset)
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        lines = [f"👥 FOYDALANUVCHILAR ({total} ta)\n"]
        for user_id, username, full_name, balance in rows:
            label = f"@{username}" if username else (full_name or "Noma’lum")
            lines.append(f"ID: {user_id} | {label}\nBalans: {money(balance)}")
        if not rows:
            lines.append("Hozircha foydalanuvchi yo‘q.")
        buttons = []
        nav = []
        if page > 0:
            nav.append(InlineKeyboardButton("⬅️ Oldingi", callback_data=f"adm:users:{page-1}"))
        if offset + limit < total:
            nav.append(InlineKeyboardButton("Keyingi ➡️", callback_data=f"adm:users:{page+1}"))
        if nav:
            buttons.append(nav)
        buttons.append([InlineKeyboardButton("⬅️ Admin panel", callback_data="adm:home")])
        await query.edit_message_text("\n\n".join(lines), reply_markup=InlineKeyboardMarkup(buttons))
        return True

    if data.startswith("adm:deposits:"):
        page = max(0, int(data.rsplit(":", 1)[1]))
        limit, offset = 8, page * 8
        with db_connect() as conn:
            rows = conn.execute(
                """SELECT id,user_id,amount,method,status,created_at FROM deposits
                   ORDER BY id DESC LIMIT ? OFFSET ?""", (limit, offset)
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM deposits").fetchone()[0]
        labels = {"pending":"⏳ Kutilmoqda", "approved":"✅ Tasdiqlangan", "rejected":"❌ Rad etilgan"}
        lines = [f"💳 TO‘LOVLAR TARIXI ({total} ta)\n"]
        for dep_id, client_id, amount, method, status, created in rows:
            lines.append(
                f"#{dep_id} | {labels.get(status,status)}\n"
                f"ID: {client_id} | {method.upper()} | {money(amount)}\n{created}"
            )
        if not rows:
            lines.append("To‘lovlar mavjud emas.")
        buttons = []
        nav=[]
        if page > 0:
            nav.append(InlineKeyboardButton("⬅️ Oldingi", callback_data=f"adm:deposits:{page-1}"))
        if offset + limit < total:
            nav.append(InlineKeyboardButton("Keyingi ➡️", callback_data=f"adm:deposits:{page+1}"))
        if nav: buttons.append(nav)
        buttons.append([InlineKeyboardButton("⬅️ Admin panel", callback_data="adm:home")])
        await query.edit_message_text("\n\n".join(lines), reply_markup=InlineKeyboardMarkup(buttons))
        return True

    if data.startswith("adm:orders:"):
        page = max(0, int(data.rsplit(":", 1)[1]))
        limit, offset = 5, page * 5
        with db_connect() as conn:
            rows = conn.execute(
                """SELECT id,user_id,service,details,status,created_at FROM service_requests
                   ORDER BY id DESC LIMIT ? OFFSET ?""", (limit, offset)
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM service_requests").fetchone()[0]
        lines = [f"📦 BUYURTMALAR ({total} ta)\n"]
        for req_id, client_id, service, details, status, created in rows:
            lines.append(
                f"#{req_id} | {service} | {status}\n"
                f"Foydalanuvchi ID: {client_id}\n{details}\n{created}"
            )
        if not rows: lines.append("Buyurtmalar mavjud emas.")
        buttons=[]
        nav=[]
        if page > 0: nav.append(InlineKeyboardButton("⬅️ Oldingi", callback_data=f"adm:orders:{page-1}"))
        if offset + limit < total: nav.append(InlineKeyboardButton("Keyingi ➡️", callback_data=f"adm:orders:{page+1}"))
        if nav: buttons.append(nav)
        buttons.append([InlineKeyboardButton("⬅️ Admin panel", callback_data="adm:home")])
        await query.edit_message_text("\n\n".join(lines), reply_markup=InlineKeyboardMarkup(buttons))
        return True

    if data == "adm:balance":
        context.user_data["admin_action"] = "balance_user"
        await query.edit_message_text(
            "💰 Balansni boshqarish\n\nFoydalanuvchining Telegram ID raqamini yuboring:",
            reply_markup=admin_back_keyboard()
        )
        return True

    if data.startswith("adm:balop:"):
        action = data.split(":")[-1]
        if action not in ("add", "sub"):
            return True
        context.user_data["admin_action"] = f"balance_amount:{action}"
        await query.edit_message_text(
            "Summani so‘mda yuboring (faqat raqam):",
            reply_markup=admin_back_keyboard()
        )
        return True
    return False

async def admin_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    action = context.user_data.get("admin_action")
    if not action or not is_admin(update.effective_user.id):
        return False
    raw = (update.message.text or "").strip()

    if action == "balance_user":
        if not raw.isdigit():
            await update.message.reply_text("ID faqat raqamlardan iborat bo‘lishi kerak.")
            return True
        target = int(raw)
        with db_connect() as conn:
            row = conn.execute("SELECT user_id,balance FROM users WHERE user_id=?", (target,)).fetchone()
        if not row:
            await update.message.reply_text("Bu foydalanuvchi bazada topilmadi.")
            return True
        context.user_data["admin_target_user"] = target
        context.user_data["admin_action"] = None
        await update.message.reply_text(
            f"Foydalanuvchi ID: {target}\nJoriy balans: {money(row[1])}\nAmalni tanlang:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("💸 Foydalanuvchiga balans o‘tkazish", callback_data="adm:balop:add"),
                InlineKeyboardButton("➖ Balansdan ayirish", callback_data="adm:balop:sub")
            ], [InlineKeyboardButton("⬅️ Admin panel", callback_data="adm:home")]])
        )
        return True

    if action.startswith("balance_amount:"):
        if not raw.isdigit() or int(raw) <= 0:
            await update.message.reply_text("Summani musbat raqam bilan yuboring.")
            return True
        target = context.user_data.get("admin_target_user")
        if not target:
            context.user_data.pop("admin_action", None)
            await update.message.reply_text("Foydalanuvchi tanlanmagan. /admin orqali qayta boshlang.")
            return True
        amount = int(raw)
        op = action.split(":")[1]
        with db_connect() as conn:
            conn.execute("INSERT OR IGNORE INTO users(user_id,balance) VALUES (?,0)", (target,))
            if op == "add":
                conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount,target))
            else:
                current = conn.execute("SELECT balance FROM users WHERE user_id=?", (target,)).fetchone()[0]
                if current < amount:
                    await update.message.reply_text(f"Balansda yetarli mablag‘ yo‘q. Joriy balans: {money(current)}")
                    return True
                conn.execute("UPDATE users SET balance=balance-? WHERE user_id=?", (amount,target))
            new_balance = conn.execute("SELECT balance FROM users WHERE user_id=?", (target,)).fetchone()[0]
        context.user_data.pop("admin_action", None)
        context.user_data.pop("admin_target_user", None)
        await update.message.reply_text(
            f"✅ Amal bajarildi.\nFoydalanuvchi ID: {target}\nYangi balans: {money(new_balance)}",
            reply_markup=admin_keyboard()
        )
        try:
            await context.bot.send_message(target, f"💰 Balansingiz yangilandi. Joriy balans: {money(new_balance)}")
        except Exception:
            logging.info("User notification could not be delivered: %s", target)
        return True
    return False

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN muhit o'zgaruvchisiga kiritilmagan.")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", show_id))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, video_edit_handler))
    app.add_handler(MessageHandler(filters.PHOTO, payment_photo_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    app.run_polling()

if __name__ == "__main__":
    main()
