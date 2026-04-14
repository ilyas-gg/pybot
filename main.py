import asyncio
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv
from sqlmodel import select

from database import init_db, get_session
from models import Appointment, Review, User
from states import BookingStates, ReviewStates
from scheduler import send_reminders, check_finished_appointments
import keyboards as kb

load_dotenv()

bot = Bot(token=os.getenv("BOT_TOKEN"))
dp = Dispatcher()
ADMIN_ID = os.getenv("ADMIN_ID")


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    session = await get_session()
    statement = select(User).where(User.user_id == message.from_user.id)
    existing_user = (await session.exec(statement)).first()
    
    if not existing_user:
        new_user = User(user_id=message.from_user.id, username=message.from_user.username)
        session.add(new_user)
        await session.commit()
    await session.close()

    await message.answer(
        f"Привет, {message.from_user.first_name}! 👋\n"
        "Я бот-помощник салона красоты. Здесь вы можете записаться на процедуру, "
        "посмотреть свои записи или оставить отзыв.",
        reply_markup=kb.get_main_menu()
    )

@dp.message(F.text == "👩‍⚕️ О НАС")
async def about_us(message: types.Message):
    await message.answer(
        "🌟 **Наш салон — это место вашего преображения!**\n\n"
        "✅ Только стерильные инструменты\n"
        "✅ Мастера с опытом от 5 лет\n"
        "✅ Уютная атмосфера и вкусный кофе",
        reply_markup=kb.get_main_menu()
    )


@dp.message(F.text == "📅 Записаться")
async def start_booking(message: types.Message, state: FSMContext):
    await state.set_state(BookingStates.choosing_service)
    await message.answer("Какую услугу вы хотите выбрать?", reply_markup=kb.get_services_kb())

@dp.message(BookingStates.choosing_service)
async def process_service(message: types.Message, state: FSMContext):
    if message.text == "🏠 Главное меню":
        await state.clear()
        return await message.answer("Возврат в меню:", reply_markup=kb.get_main_menu())
    
    await state.update_data(service_type=message.text)
    await state.set_state(BookingStates.choosing_date)
    await message.answer("Введите желаемую дату (например, 25.05):", reply_markup=types.ReplyKeyboardRemove())

@dp.message(BookingStates.choosing_date)
async def process_date(message: types.Message, state: FSMContext):
    if message.text == "/start": 
        await state.clear()
        return
    
    await state.update_data(appointment_date=message.text)
    await state.set_state(BookingStates.choosing_time)
    await message.answer("Введите удобное время (например, 14:00):")

@dp.message(BookingStates.choosing_time)
async def process_time(message: types.Message, state: FSMContext):
    user_data = await state.get_data()
    selected_date = user_data['appointment_date']
    selected_time = message.text
    
    session = await get_session()
    st = select(Appointment).where(
        Appointment.appointment_date == selected_date, 
        Appointment.appointment_time == selected_time
    )
    res = await session.exec(st)
    if res.first():
        await session.close()
        return await message.answer("❌ Извините, это время уже занято. Пожалуйста, введите другое:")
    
    await state.update_data(appointment_time=selected_time)
    await state.set_state(BookingStates.entering_phone)
    await message.answer("Введите ваш номер телефона для связи:")
    await session.close()

@dp.message(BookingStates.entering_phone)
async def process_phone(message: types.Message, state: FSMContext):
    data = await state.get_data()
    
    session = await get_session()
    new_appt = Appointment(
        user_id=message.from_user.id,
        service_type=data['service_type'],
        appointment_date=data['appointment_date'],
        appointment_time=data['appointment_time'],
        phone=message.text
    )
    session.add(new_appt)
    await session.commit()
    await session.close()
    
    await state.clear()
    await message.answer(
        f"✅ Вы успешно записаны!\n"
        f"💅 {data['service_type']}\n"
        f"📅 {data['appointment_date']} в {data['appointment_time']}",
        reply_markup=kb.get_main_menu()
    )
    
    if ADMIN_ID:
        try:
            await bot.send_message(ADMIN_ID, f"🔔 Новая запись: {data['appointment_date']} {data['appointment_time']} - {message.from_user.full_name}")
        except: pass


@dp.message(F.text == "✍️ Мои записи")
async def my_appts(message: types.Message):
    session = await get_session()
    st = select(Appointment).where(
        Appointment.user_id == message.from_user.id, 
        Appointment.procedure_completed == False
    )
    res = await session.exec(st)
    appts = res.all()
    await session.close()
    
    if not appts:
        return await message.answer("У вас нет активных записей.")
    
    for a in appts:
        kb_del = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="❌ Отменить запись", callback_data=f"del_{a.id}")
        ]])
        await message.answer(
            f"📅 {a.appointment_date} в {a.appointment_time}\n💅 {a.service_type}", 
            reply_markup=kb_del
        )

@dp.callback_query(F.data.startswith("del_"))
async def del_appt(cb: types.CallbackQuery):
    aid = int(cb.data.split("_")[1])
    session = await get_session()
    a = await session.get(Appointment, aid)
    if a:
        await session.delete(a)
        await session.commit()
        await cb.answer("Запись удалена", show_alert=True)
        await cb.message.edit_text("❌ Запись была отменена.")
    await session.close()


@dp.message(Command("promo"))
async def send_promo(message: types.Message):
    if str(message.from_user.id) != str(ADMIN_ID): return
    
    session = await get_session()
    users = (await session.exec(select(User))).all()
    await session.close()
    
    count = 0
    for u in users:
        try:
            await bot.send_message(u.user_id, "🔥 Спецпредложение! Только на этой неделе скидка 10% на педикюр!")
            count += 1
        except: continue
    await message.answer(f"✅ Рассылка завершена. Получили: {count} чел.")

@dp.callback_query(F.data == "start_review")
async def start_rev(cb: types.CallbackQuery, state: FSMContext):
    kb_stars = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐"*i, callback_data=f"st_{i}")] for i in range(5, 0, -1)
    ])
    await cb.message.edit_text("Оцените наш салон:", reply_markup=kb_stars)

@dp.callback_query(F.data.startswith("st_"))
async def set_st(cb: types.CallbackQuery, state: FSMContext):
    await state.update_data(stars=int(cb.data.split("_")[1]))
    await state.set_state(ReviewStates.waiting_for_text)
    await cb.message.edit_text("Напишите, что вам понравилось или что стоит улучшить:")

@dp.message(ReviewStates.waiting_for_text)
async def save_rev(message: types.Message, state: FSMContext):
    data = await state.get_data()
    session = await get_session()
    session.add(Review(
        user_id=message.from_user.id, 
        client_name=message.from_user.full_name, 
        stars=data['stars'], 
        text=message.text
    ))
    await session.commit()
    await session.close()
    await state.clear()
    await message.answer("💖 Спасибо! Ваш отзыв очень важен для нас.", reply_markup=kb.get_main_menu())


async def main():
    await init_db()
    scheduler = AsyncIOScheduler()
    scheduler.add_job(send_reminders, "interval", minutes=30, args=[bot])
    scheduler.add_job(check_finished_appointments, "interval", minutes=15, args=[bot])
    scheduler.start()
    
    print("Бот успешно запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Бот остановлен")