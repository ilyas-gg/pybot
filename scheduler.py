from datetime import datetime, timedelta
from sqlmodel import select
from database import get_session
from models import Appointment
import keyboards as kb

async def send_reminders(bot):
    session = await get_session()
    now = datetime.now()
    tomorrow = (now + timedelta(days=1)).strftime('%d.%m')
    
    statement = select(Appointment).where(
        Appointment.appointment_date == tomorrow,
        Appointment.reminder_sent_24h == False
    )
    result = await session.exec(statement)
    for appt in result.all():
        try:
            await bot.send_message(appt.user_id, f"🔔 Напоминание: Ждем вас завтра в {appt.appointment_time}!")
            appt.reminder_sent_24h = True
            session.add(appt)
        except: pass
    
    await session.commit()
    await session.close()

async def check_finished_appointments(bot):
    session = await get_session()
    now = datetime.now()
    today = now.strftime('%d.%m')
    curr_time = now.strftime('%H:%M')

    statement = select(Appointment).where(
        Appointment.appointment_date == today,
        Appointment.appointment_time <= curr_time,
        Appointment.procedure_completed == False
    )
    result = await session.exec(statement)
    for appt in result.all():
        try:
            await bot.send_message(appt.user_id, "Спасибо за визит! Пожалуйста, оставьте отзыв:", reply_markup=kb.get_review_start_kb())
            appt.procedure_completed = True
            session.add(appt)
        except: pass

    await session.commit()
    await session.close()