from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def get_main_menu():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="📅 Записаться")],
        [KeyboardButton(text="✍️ Мои записи"), KeyboardButton(text="⭐ Отзывы")]
    ], resize_keyboard=True)

def get_services_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="💅 Маникюр"), KeyboardButton(text="🎨 Педикюр")],
        [KeyboardButton(text="🏠 Главное меню")]
    ], resize_keyboard=True)

def get_review_start_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✍️ Оставить отзыв", callback_data="start_review")]
    ])