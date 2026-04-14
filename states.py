from aiogram.fsm.state import State, StatesGroup

class BookingStates(StatesGroup):
    choosing_service = State()
    choosing_date = State()
    choosing_time = State()
    entering_phone = State()

class ReviewStates(StatesGroup):
    waiting_for_text = State()