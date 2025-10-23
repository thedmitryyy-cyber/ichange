import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.enums import ParseMode
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.filters import Command, CommandStart
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.client.default import DefaultBotProperties
import os
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from datetime import datetime
import random

# === Настройки ===
TOKEN = "7040046305:AAFW2PPQKjBe7N70psxvqzQfurgnMyb1ysA"
GROUP_ID = -1002558246180

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# === Курсы валют ===
EXCHANGE_RATES = {"USDT": 93.0, "BTC": 7800000.0}

# === Реквизиты для оплаты ===
PAYMENT_DETAILS = {"card": "4444 4444 4444 4444"}

# === Админы ===
ADMINS = [5612390631]

# === Контекст пользователя ===
user_context = {}

# === Файл для хранения номера заказа ===
ORDER_FILE = "order_id.txt"
if os.path.exists(ORDER_FILE):
    with open(ORDER_FILE, "r") as f:
        ORDER_ID = int(f.read().strip())
else:
    ORDER_ID = 10000

def save_order_id():
    with open(ORDER_FILE, "w") as f:
        f.write(str(ORDER_ID))

# === Регистрируем шрифты ===
pdfmetrics.registerFont(TTFont("DejaVuSans", "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DejaVuSans-Oblique", "DejaVuSans-Oblique.ttf"))

# === Генерация PDF-чека ===
def generate_pdf(order_id, ctx):
    filename = f"order_{order_id}.pdf"
    width, height = 230, 500  # компактный формат
    c = canvas.Canvas(filename, pagesize=(width, height))

    # === Фон ===
    dark_gray = colors.HexColor("#1b1b1b")
    c.setFillColor(dark_gray)
    c.rect(0, 0, width, height, fill=1)

    # === Эффект пикселей ===
    c.setFillColor(colors.Color(1, 1, 1, alpha=0.02))
    for _ in range(400):
        x = random.randint(0, int(width))
        y = random.randint(0, int(height))
        c.rect(x, y, 1, 1, fill=1, stroke=0)

    # === Градиентный шар ===
    c.setFillColor(colors.Color(0.9, 0.3, 1, alpha=0.07))
    c.circle(width / 3, height / 2.5, 90, fill=1, stroke=0)

    # === ЛОГО ===
    c.setFont("DejaVuSans-Bold", 20)
    c.setFillColor(colors.white)
    c.drawCentredString(width / 2, height - 60, "IChange")
    c.setStrokeColor(colors.white)
    c.setLineWidth(1)
    c.line(25, height - 70, width - 25, height - 70)

    # === Текст ===
    c.setFont("DejaVuSans", 7)
    c.setFillColor(colors.white)
    text_y = height - 100
    fields = [
        f"Номер операции: {order_id}",
        f"Валюта: {ctx['currency']}",
        f"Сумма крипто: {ctx['crypto_amount']} {ctx['currency']}",
        f"К оплате: {ctx['rub_amount']} ₽",
        f"Кошелек клиента: {ctx.get('wallet', '-')}",
        f"Дата/время: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    ]
    for line in fields:
        c.drawString(25, text_y, line)
        c.setStrokeColor(colors.Color(1, 1, 1, alpha=0.2))
        c.setLineWidth(0.3)
        c.line(20, text_y - 3, width - 20, text_y - 3)
        text_y -= 40

    # === Подпись "пером" ===
    c.setFont("DejaVuSans-Oblique", 10)
    c.setFillColor(colors.Color(0.7, 0.3, 1))
    c.drawString(25, 25, "IChange.")

    c.save()
    return filename

# === Клавиатура ===
def get_keyboard(buttons):
    builder = InlineKeyboardBuilder()
    for text, data in buttons:
        builder.button(text=text, callback_data=data)
    builder.adjust(1)
    return builder.as_markup()

# === Старт ===
@dp.message(CommandStart())
async def cmd_start(message: Message):
    keyboard = get_keyboard([
        ("💱 Обменять валюту", "exchange"),
        ("📊 Курс валют", "rate"),
        ("🛟 Поддержка", "support")
    ])
    await message.answer(
        "<b>Добро пожаловать в iChange!</b> 🔄\n\nВыберите действие ниже ⬇️",
        reply_markup=keyboard
    )

# === Обмен ===
@dp.callback_query(lambda c: c.data == "exchange")
async def choose_currency(callback: CallbackQuery):
    keyboard = get_keyboard([
        ("💵 Рубли → USDT", "exchange_usdt"),
        ("💰 Рубли → BTC", "exchange_btc"),
        ("🔙 Назад", "main_menu")
    ])
    await callback.message.edit_text(
        "<b>Выберите криптовалюту</b>, которую хотите обменять на рубли:",
        reply_markup=keyboard
    )

@dp.callback_query(lambda c: c.data.startswith("exchange_"))
async def ask_amount(callback: CallbackQuery):
    currency = callback.data.split("_")[1].upper()
    user_context[callback.from_user.id] = {"currency": currency}
    keyboard = get_keyboard([
        ("💸 Ввести сумму в рублях", "input_rub"),
        ("💰 Ввести сумму в криптовалюте", "input_crypto"),
        ("🔙 Назад", "exchange")
    ])
    await callback.message.answer(
        f"<b>Выберите способ ввода суммы для {currency}:</b>",
        reply_markup=keyboard
    )

@dp.callback_query(lambda c: c.data in ["input_rub", "input_crypto"])
async def input_choice(callback: CallbackQuery):
    ctx = user_context.get(callback.from_user.id)
    if not ctx:
        return
    ctx["input_type"] = "rub" if callback.data == "input_rub" else "crypto"
    user_context[callback.from_user.id] = ctx
    text = "💵 Введите сумму в рублях, которую хотите обменять:" if ctx["input_type"]=="rub" \
           else f"💰 Введите сумму в {ctx['currency']}, которую хотите получить:"
    await callback.message.answer(text)

# === Обработка введенной суммы ===
@dp.message(lambda m: m.text and m.text.replace('.', '', 1).isdigit())
async def process_amount(message: Message):
    ctx = user_context.get(message.from_user.id)
    if not ctx or "currency" not in ctx or "input_type" not in ctx:
        return
    currency = ctx["currency"]
    rate = EXCHANGE_RATES[currency]
    amount = float(message.text)
    if ctx["input_type"]=="rub":
        rub_amount = amount
        crypto_amount = round(rub_amount / rate, 8)
    else:
        crypto_amount = amount
        rub_amount = round(crypto_amount * rate, 2)
    ctx.update({"rub_amount": rub_amount, "crypto_amount": crypto_amount, "rate": rate})
    user_context[message.from_user.id] = ctx
    keyboard = get_keyboard([("✏️ Изменить сумму", "change_amount"), ("🔙 Назад", "exchange")])
    await message.answer(
        f"✅ <b>Вы получите:</b>\n{crypto_amount} {currency}\n📈 <b>Курс:</b> {rate} ₽\n"
        f"💳 <b>К оплате:</b> {rub_amount} ₽\n\n"
        f"Реквизиты для оплаты: <code>{PAYMENT_DETAILS['card']}</code>\n\n"
        f"📥 Отправьте <b>адрес вашего криптокошелька (сеть TRC-20)</b>:",
        reply_markup=keyboard
    )

@dp.callback_query(lambda c: c.data == "change_amount")
async def change_amount(callback: CallbackQuery):
    await ask_amount(callback)

# === КОМАНДЫ ДЛЯ АДМИНОВ ===
@dp.message(Command(commands=["setrate"]))
async def set_rate(message: Message):
    if message.from_user.id not in ADMINS:
        await message.answer("❌ У вас нет доступа.")
        return
    try:
        _, currency, rate = message.text.split()
        currency = currency.upper()
        rate = float(rate)
        EXCHANGE_RATES[currency] = rate
        await message.answer(f"✅ Курс {currency} обновлён: {rate} ₽")
    except Exception:
        await message.answer("❌ Ошибка! Формат: /setrate USDT 95.5")

@dp.message(Command(commands=["setwallet"]))
async def set_wallet(message: Message):
    if message.from_user.id not in ADMINS:
        await message.answer("❌ У вас нет доступа.")
        return
    try:
        _, new_wallet = message.text.split(maxsplit=1)
        PAYMENT_DETAILS["card"] = new_wallet
        await message.answer(f"✅ Реквизиты обновлены: {new_wallet}")
    except Exception:
        await message.answer("❌ Ошибка! Формат: /setwallet 1234 1234 1234 1234")

# === Обработка PDF/чеков ===
@dp.message()
async def handle_all_messages(message: Message):
    if message.text and message.text.startswith("/"):
        return
    ctx = user_context.get(message.from_user.id)
    if not ctx:
        return
    if message.text and "wallet" not in ctx and any(c.isalnum() for c in message.text):
        ctx["wallet"] = message.text
        user_context[message.from_user.id] = ctx
        await message.answer("📎 Пожалуйста, прикрепите чек или скриншот оплаты (PDF или фото):")
        return
    if "wallet" not in ctx:
        return

    global ORDER_ID
    ORDER_ID += 1
    save_order_id()

    client_file = None
    if message.document:
        file_info = await bot.get_file(message.document.file_id)
        client_file = f"client_check_{ORDER_ID}.pdf"
        await bot.download_file(file_info.file_path, client_file)
    elif message.photo:
        file_info = await bot.get_file(message.photo[-1].file_id)
        client_file = f"client_check_{ORDER_ID}.jpg"
        await bot.download_file(file_info.file_path, client_file)

    pdf_file = generate_pdf(ORDER_ID, ctx)

    caption = (
        f"📥 <b>Новый заказ №{ORDER_ID}</b>\n"
        f"👤 Клиент: @{message.from_user.username or message.from_user.full_name}\n"
        f"🆔 ID: {message.from_user.id}\n\n"
        f"💰 Валюта: {ctx['currency']}\n"
        f"💸 Сумма: {ctx['crypto_amount']} {ctx['currency']}\n"
        f"💳 К оплате: {ctx['rub_amount']} ₽"
    )

    media = [
        types.InputMediaDocument(media=FSInputFile(client_file), caption=caption, parse_mode="HTML"),
        types.InputMediaDocument(media=FSInputFile(pdf_file), caption="🧾 Чек от iChange"),
    ]

    await bot.send_media_group(GROUP_ID, media=media)
    await message.answer_document(FSInputFile(pdf_file), caption=f"🎉 Ваш чек №{ORDER_ID} создан!")

    for f in [client_file, pdf_file]:
        if f and os.path.exists(f):
            os.remove(f)

    await message.answer(
        f"✅ Чек получен и оформлен!\nНомер операции: <b>№{ORDER_ID}</b>",
        reply_markup=get_keyboard([("🏠 Меню", "main_menu")])
    )

# === Курс ===
@dp.callback_query(lambda c: c.data == "rate")
async def show_rates(callback: CallbackQuery):
    text = "<b>📊 Актуальные курсы валют:</b>\n" + "\n".join(f"{k}: {v} ₽" for k,v in EXCHANGE_RATES.items())
    await callback.message.edit_text(text, reply_markup=get_keyboard([("🔙 Назад", "main_menu")]))

# === Поддержка ===
@dp.callback_query(lambda c: c.data == "support")
async def support_message(callback: CallbackQuery):
    await callback.message.edit_text(
        "💬 <b>Служба поддержки:</b>\n\nОператор свяжется с вами в ближайшее время. Спасибо за ожидание! 🤝",
        reply_markup=get_keyboard([("🔙 Назад", "main_menu")])
    )
    await bot.send_message(GROUP_ID, f"📞 Пользователь @{callback.from_user.username or callback.from_user.full_name} запросил поддержку.")

# === Главное меню ===
@dp.callback_query(lambda c: c.data == "main_menu")
async def return_main_menu(callback: CallbackQuery):
    await cmd_start(callback.message)

# === Старт бота ===
async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
