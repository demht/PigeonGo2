from aiogram.fsm.state import State, StatesGroup


class CreatePigeon(StatesGroup):
    waiting_name = State()


class RenamePigeon(StatesGroup):
    waiting_name = State()


class AdminBroadcast(StatesGroup):
    waiting_text = State()


class AdminGiveCoins(StatesGroup):
    waiting_data = State()


class AdminGiveXP(StatesGroup):
    waiting_data = State()


class AdminGiveItem(StatesGroup):
    waiting_data = State()
