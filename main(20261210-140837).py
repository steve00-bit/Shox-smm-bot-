import os
import logging
import json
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

def main_menu(user_id: int):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(tr(user_id, "services_btn"), callback_data="services")],
        [InlineKeyboardButton(tr(user_id, "channel"), url="https://t.me/ShoxSMM_Official")],
        [InlineKeyboardButton(tr(user_id, "about_btn"), callback_data="about")],
        [InlineKeyboardButton(tr(user_id, "language_btn"), callback_data="change_language")],
    ])

def services_menu(user_id: int):
    rows = []
    for key, (name, price, eta) in SERVICES.items():
        rows.append([InlineKeyboardButton(
            f"{name} — {money(price)}", callback_data=f"service:{key}"
        )])
    rows.append([InlineKeyboardButton(tr(user_id, "back"), callback_data="home")])
    return InlineKeyboardMarkup(rows)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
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

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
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

async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Telegram ID: {update.effective_user.id}")

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN muhit o'zgaruvchisiga kiritilmagan.")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", show_id))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    app.run_polling()

if __name__ == "__main__":
    main()
