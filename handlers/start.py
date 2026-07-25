import random
from html import escape

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database.db import Database
from keyboards.common import main_menu, start_keyboard
from services.game import CHARACTERS, pigeon_card, apply_decay
from utils.states import CreatePigeon

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, db: Database) -> None:
    await db.upsert_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
    )
    pigeon = await db.get_pigeon(message.from_user.id)
    if pigeon:
        pigeon = await apply_decay(db, message.from_user.id)
        await message.answer(
            f"🐦 С возвращением!\n\n{pigeon_card(pigeon)}",
            reply_markup=main_menu(),
        )
        return

    await message.answer(
        "🐦 <b>Добро пожаловать в «Голубчик»!</b>\n\n"
        "На улице ты встретил маленького одинокого голубя...\n\n"
        "Кажется, теперь он твой.",
        reply_markup=start_keyboard(),
    )


@router.callback_query(F.data == "adopt")
async def adopt(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    await db.upsert_user(
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.first_name,
    )
    if await db.get_pigeon(callback.from_user.id):
        await callback.answer("У тебя уже есть голубь 🐦", show_alert=True)
        return

    await state.set_state(CreatePigeon.waiting_name)
    await callback.message.answer("🐦 Как назовём твоего нового друга?")
    await callback.answer()


@router.message(CreatePigeon.waiting_name)
async def set_name(message: Message, state: FSMContext, db: Database) -> None:
    name = (message.text or "").strip()
    if not 2 <= len(name) <= 20:
        await message.answer("Имя должно быть длиной от 2 до 20 символов.")
        return
    if "\n" in name:
        await message.answer("Давай короткое имя в одну строку 🙂")
        return

    character = random.choice(CHARACTERS)
    await db.create_pigeon(message.from_user.id, name, character)
    await state.clear()

    await message.answer(
        f"🎉 <b>Поздравляем!</b>\n\n"
        f"Теперь <b>{escape(name)}</b> живёт у тебя.\n\n"
        "Береги его, корми и не забывай выпускать гулять ❤️\n\n"
        f"🎭 Характер: {character}",
        reply_markup=main_menu(),
    )
