import random
from html import escape

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from database.db import Database
from keyboards.common import bread_grid, games_keyboard, rps_keyboard
from services.game import add_xp, apply_decay, clamp, cooldown_left
from services.images import menu_image

router = Router(name="games")


async def edit_game_message(message: Message, text: str, reply_markup=None) -> None:
    """
    Безопасно обновляет игровое сообщение.
    Игровое меню может быть отправлено как фото с caption, поэтому edit_text()
    для него вызывает TelegramBadRequest: "there is no text in the message to edit".
    """
    if message.photo:
        await message.edit_caption(
            caption=text,
            reply_markup=reply_markup,
        )
    else:
        await message.edit_text(
            text,
            reply_markup=reply_markup,
        )


@router.message(F.text == "🎾 Играть")
async def games_menu(message: Message, db: Database) -> None:
    if not await db.get_pigeon(message.from_user.id):
        await message.answer("Сначала заведи голубя через /start 🐣")
        return
    image = menu_image("play")
    if image:
        await message.answer_photo(image, caption="🎾 <b>Во что играем?</b>", reply_markup=games_keyboard())
    else:
        await message.answer("🎾 <b>Во что играем?</b>", reply_markup=games_keyboard())


@router.callback_query(F.data == "game:bread:start")
async def bread_start(callback: CallbackQuery, db: Database) -> None:
    left = await cooldown_left(db, callback.from_user.id, "game", 10)
    if left:
        await callback.answer(f"Подожди {left} сек.", show_alert=True)
        return
    target = random.randrange(9)
    await edit_game_message(
        callback.message,
        "🍞 <b>Поймай хлеб!</b>\n\nНажми на батон быстрее, чем голубь передумает.",
        reply_markup=bread_grid(target),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("game:bread:"))
async def bread_pick(callback: CallbackQuery, db: Database) -> None:
    parts = callback.data.split(":")
    if len(parts) != 4:
        await callback.answer("Эта кнопка уже устарела.", show_alert=True)
        return
    try:
        picked, target = int(parts[2]), int(parts[3])
    except ValueError:
        await callback.answer("Эта кнопка уже устарела.", show_alert=True)
        return

    p = await apply_decay(db, callback.from_user.id)
    if not p:
        await callback.answer("Сначала заведи голубя.", show_alert=True)
        return

    if picked == target:
        await db.update_pigeon(
            callback.from_user.id,
            coins=p["coins"] + 3,
            mood=clamp(p["mood"] + 5),
            affection=clamp(p["affection"] + 1),
        )
        await db.change_stat(callback.from_user.id, "games", 1)
        levels = await add_xp(db, callback.from_user.id, 5)
        await edit_game_message(
            callback.message,
            "🎯 <b>Поймано!</b>\n\n✨ XP +5\n🪙 Монеты +3\n😊 Настроение +5"
        )
        for text in levels:
            await callback.message.answer(text)
    else:
        await db.change_stat(callback.from_user.id, "games", 1)
        await edit_game_message(
            callback.message,
            f"💨 {escape(p['name'])} оказался быстрее.\n\nБатон исчез."
        )
    await callback.answer()


@router.callback_query(F.data == "game:rps:start")
async def rps_start(callback: CallbackQuery, db: Database) -> None:
    left = await cooldown_left(db, callback.from_user.id, "game", 10)
    if left:
        await callback.answer(f"Подожди {left} сек.", show_alert=True)
        return
    await edit_game_message(
        callback.message,
        "🪨✂️🍞 <b>Камень, ножницы, хлеб</b>\n\n"
        "Камень ломает ножницы.\nНожницы режут хлеб.\nХлеб... отвлекает камень. Не спрашивай.",
        reply_markup=rps_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("game:rps:"))
async def rps_pick(callback: CallbackQuery, db: Database) -> None:
    choice = callback.data.rsplit(":", 1)[-1]
    if choice == "start" or choice not in {"rock", "scissors", "bread"}:
        return

    p = await db.get_pigeon(callback.from_user.id)
    if not p:
        await callback.answer("Сначала заведи голубя.", show_alert=True)
        return

    bot_choice = random.choice(["rock", "scissors", "bread"])
    names = {"rock": "🪨 Камень", "scissors": "✂️ Ножницы", "bread": "🍞 Хлеб"}
    beats = {"rock": "scissors", "scissors": "bread", "bread": "rock"}

    if choice == bot_choice:
        result = "🤝 Ничья!"
        xp = 2
        coins = 0
    elif beats[choice] == bot_choice:
        result = "🏆 Ты победил!"
        xp = 7
        coins = 5
    else:
        result = f"🐦 {escape(p['name'])} победил!"
        xp = 3
        coins = 0

    if coins:
        await db.update_pigeon(callback.from_user.id, coins=p["coins"] + coins)
    await db.change_stat(callback.from_user.id, "games", 1)
    levels = await add_xp(db, callback.from_user.id, xp)

    await edit_game_message(
        callback.message,
        f"Ты: {names[choice]}\n"
        f"{escape(p['name'])}: {names[bot_choice]}\n\n"
        f"{result}\n✨ XP +{xp}"
        + (f"\n🪙 Монеты +{coins}" if coins else "")
    )
    for text in levels:
        await callback.message.answer(text)
    await callback.answer()
