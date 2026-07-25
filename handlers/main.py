from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database.db import Database, utcnow_iso
from keyboards.common import (
    feed_keyboard, inventory_keyboard, main_menu, settings_keyboard, shop_keyboard,
    item_preview_keyboard,
)
from services.game import (
    apply_decay, check_progress_achievements, feed, pigeon_card, choose_state,
    xp_needed, evolution, add_xp,
)
from services.images import pigeon_image, item_image, menu_image, section_image
from services.render import render_pigeon
from utils.states import RenamePigeon

router = Router(name="main")


async def ensure_pigeon(message: Message, db: Database) -> dict | None:
    p = await db.get_pigeon(message.from_user.id)
    if not p:
        await message.answer("🐣 Сначала заведи голубя через /start")
        return None
    return await apply_decay(db, message.from_user.id)


async def send_achievement_messages(message: Message, achievements: list[dict]) -> None:
    for ach in achievements:
        await message.answer(
            f"🏆 <b>Новое достижение!</b>\n\n{ach['name']}\n{ach['description']}"
        )


@router.message(F.text == "🐦 Мой голубь")
async def my_pigeon(message: Message, db: Database) -> None:
    p = await ensure_pigeon(message, db)
    if not p:
        return

    intro = section_image("my_pigeon")
    if intro:
        await message.answer_photo(
            intro,
            caption="🐦 <b>Твой голубь</b>\n\nЗдесь ты можешь посмотреть состояние питомца.",
        )

    state = choose_state(p)
    image = render_pigeon(p, state)
    if image:
        await message.answer_photo(image, caption=pigeon_card(p), reply_markup=main_menu())
    else:
        await message.answer(pigeon_card(p), reply_markup=main_menu())


@router.message(F.text == "🍞 Покормить")
async def feed_menu(message: Message, db: Database) -> None:
    if not await ensure_pigeon(message, db):
        return
    text = (
        "🍞 <b>Чем кормим?</b>\n\n"
        "Хлеб — бесплатно · +10 сытости\n"
        "Семечки — 10 🪙 · +20\n"
        "Кукуруза — 25 🪙 · +35\n"
        "Круассан — 50 🪙 · +25, настроение +20\n"
        "Пицца — 100 🪙 · +50, настроение +30"
    )
    image = menu_image("feed")
    if image:
        await message.answer_photo(image, caption=text, reply_markup=feed_keyboard())
    else:
        await message.answer(text, reply_markup=feed_keyboard())


@router.callback_query(F.data.startswith("feed:"))
async def feed_action(callback: CallbackQuery, db: Database) -> None:
    code = callback.data.split(":", 1)[1]
    text, levels, achievements = await feed(db, callback.from_user.id, code)
    image = pigeon_image("eating")
    if image:
        await callback.message.answer_photo(image, caption=text)
    else:
        await callback.message.answer(text)
    for msg in levels:
        await callback.message.answer(msg)
    for ach in achievements:
        await callback.message.answer(
            f"🏆 <b>Новое достижение!</b>\n\n{ach['name']}\n{ach['description']}"
        )
    await callback.answer()


@router.message(F.text == "🌳 Прогулка")
async def walk(message: Message, db: Database) -> None:
    p = await ensure_pigeon(message, db)
    if not p:
        return

    current = await db.fetchone("SELECT * FROM walks WHERE user_id = ?", (message.from_user.id,))
    now = datetime.now(timezone.utc)
    if current and not current["finished"] and datetime.fromisoformat(current["ends_at"]) > now:
        left = int((datetime.fromisoformat(current["ends_at"]) - now).total_seconds())
        await message.answer(f"🌳 {escape(p['name'])} уже гуляет. Вернётся примерно через {left} сек.")
        return

    # Короткое время удобно для демо. Можно изменить WALK_SECONDS в одном месте.
    WALK_SECONDS = 60
    ends = now + timedelta(seconds=WALK_SECONDS)
    await db.execute(
        """
        INSERT INTO walks(user_id, started_at, ends_at, finished, notified, event_json)
        VALUES (?, ?, ?, 0, 0, NULL)
        ON CONFLICT(user_id) DO UPDATE SET
            started_at=excluded.started_at,
            ends_at=excluded.ends_at,
            finished=0,
            notified=0,
            event_json=NULL
        """,
        (message.from_user.id, now.isoformat(), ends.isoformat()),
    )
    image = menu_image("walk")
    text = (
        f"🌳 <b>{escape(p['name'])} ушёл гулять!</b>\n\n"
        "Вернётся примерно через минуту.\n"
        "Бот сам пришлёт событие, когда прогулка закончится."
    )
    if image:
        await message.answer_photo(image, caption=text)
    else:
        await message.answer(text)


@router.message(F.text == "🛒 Магазин")
async def shop(message: Message, db: Database) -> None:
    if not await ensure_pigeon(message, db):
        return
    items = await db.shop_items()
    text = (
        "🛒 <b>Магазин одежды и аксессуаров</b>\n\n"
        "Теперь тут есть шапки, очки, цепи, худи, костюмы и другие вещи.\n"
        "Нажми на предмет — бот покажет его картинку и описание."
    )
    image = menu_image("shop")
    if image:
        await message.answer_photo(image, caption=text, reply_markup=shop_keyboard(items))
    else:
        await message.answer(text, reply_markup=shop_keyboard(items))




@router.callback_query(F.data == "shop:back")
async def shop_back(callback: CallbackQuery, db: Database) -> None:
    items = await db.shop_items()
    text = "🛒 <b>Магазин одежды и аксессуаров</b>"
    image = menu_image("shop")
    if image:
        await callback.message.answer_photo(
            image,
            caption=text,
            reply_markup=shop_keyboard(items),
        )
    else:
        await callback.message.answer(
            text,
            reply_markup=shop_keyboard(items),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("item:"))
async def item_preview(callback: CallbackQuery, db: Database) -> None:
    code = callback.data.split(":", 1)[1]
    item = await db.get_item(code)
    if not item or item["price"] <= 0:
        await callback.answer("Предмет не найден.", show_alert=True)
        return

    text = (
        f"{item['name']}\\n"
        f"{item['rarity']}\\n\\n"
        f"{item['description'] or ''}\\n\\n"
        f"💰 Цена: <b>{item['price']} 🪙</b>"
    )
    image = item_image(code)
    if image:
        await callback.message.answer_photo(
            image,
            caption=text,
            reply_markup=item_preview_keyboard(code, item["price"]),
        )
    else:
        await callback.message.answer(
            text,
            reply_markup=item_preview_keyboard(code, item["price"]),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("buy:"))
async def buy(callback: CallbackQuery, db: Database) -> None:
    code = callback.data.split(":", 1)[1]
    item = await db.get_item(code)
    p = await db.get_pigeon(callback.from_user.id)
    if not item or not p or item["price"] <= 0:
        await callback.answer("Товар не найден.", show_alert=True)
        return
    if p["coins"] < item["price"]:
        await callback.answer("Не хватает монет 🪙", show_alert=True)
        return

    await db.update_pigeon(callback.from_user.id, coins=p["coins"] - item["price"])
    await db.add_inventory(callback.from_user.id, code, 1)
    await db.change_stat(callback.from_user.id, "shop_purchases", 1)
    achievements = await check_progress_achievements(db, callback.from_user.id)

    purchase_text = (
        f"✅ <b>Куплено!</b>\n\n{item['name']}\n{item['rarity']}\n\n"
        f"🪙 -{item['price']} монет\n"
        "🎒 Предмет уже в инвентаре."
    )
    image = item_image(code)
    if image:
        await callback.message.answer_photo(image, caption=purchase_text)
    else:
        await callback.message.answer(purchase_text)
    for ach in achievements:
        await callback.message.answer(
            f"🏆 <b>Новое достижение!</b>\n\n{ach['name']}\n{ach['description']}"
        )
    await callback.answer()


@router.message(F.text == "🎒 Инвентарь")
async def inventory(message: Message, db: Database) -> None:
    p = await ensure_pigeon(message, db)
    if not p:
        return
    items = await db.inventory(message.from_user.id)
    if not items:
        await message.answer("🎒 Инвентарь пока пуст.")
        return
    lines = ["🎒 <b>Инвентарь</b>\n"]
    for item in items:
        lines.append(f"{item['rarity']} {item['name']} ×{item['qty']}")
    async def equip_name(code):
        if not code:
            return "—"
        item = await db.get_item(code)
        return item["name"] if item else str(code)

    hat_name = await equip_name(p.get("equipped_hat"))
    glasses_name = await equip_name(p.get("equipped_glasses"))
    accessory_name = await equip_name(p.get("equipped_accessory"))
    clothes_name = await equip_name(p.get("equipped_clothes"))

    lines.append(
        "\n<b>Сейчас надето:</b>\n"
        f"🎩 {hat_name}\n"
        f"👓 {glasses_name}\n"
        f"⛓ {accessory_name}\n"
        f"👕 {clothes_name}"
    )
    image = menu_image("inventory")
    if image:
        await message.answer_photo(image, caption="\n".join(lines), reply_markup=inventory_keyboard(items))
    else:
        await message.answer("\n".join(lines), reply_markup=inventory_keyboard(items))


@router.callback_query(F.data.startswith("equip:"))
async def equip(callback: CallbackQuery, db: Database) -> None:
    code = callback.data.split(":", 1)[1]
    p = await db.get_pigeon(callback.from_user.id)
    if not p:
        await callback.answer("Сначала заведи голубя.", show_alert=True)
        return

    if code == "clear":
        await db.update_pigeon(
            callback.from_user.id,
            equipped_hat=None,
            equipped_glasses=None,
            equipped_accessory=None,
            equipped_clothes=None,
        )
        await callback.answer("Все аксессуары сняты.")
        return

    item = await db.get_item(code)
    inv = await db.fetchone(
        "SELECT qty FROM inventory WHERE user_id = ? AND item_code = ? AND qty > 0",
        (callback.from_user.id, code),
    )
    if not item or not inv or not item["equip_slot"]:
        await callback.answer("Этого предмета нет в инвентаре.", show_alert=True)
        return

    field = {
        "hat": "equipped_hat",
        "glasses": "equipped_glasses",
        "accessory": "equipped_accessory",
        "clothes": "equipped_clothes",
    }.get(item["equip_slot"])
    if not field:
        await callback.answer("Этот предмет нельзя надеть.", show_alert=True)
        return

    await db.update_pigeon(callback.from_user.id, **{field: code})
    await callback.answer(f"Надето: {item['name']}", show_alert=True)


@router.message(F.text == "🏆 Достижения")
async def achievements(message: Message, db: Database) -> None:
    if not await ensure_pigeon(message, db):
        return
    rows = await db.achievements_for_user(message.from_user.id)
    text = ["🏆 <b>Достижения</b>\n"]
    for row in rows:
        marker = "✅" if row["unlocked"] else "🔒"
        text.append(f"{marker} {row['name']}\n   {row['description']}")
    image = menu_image("achievements")
    if image:
        await message.answer_photo(image, caption="\n\n".join(text))
    else:
        await message.answer("\n\n".join(text))


@router.message(F.text == "📊 Рейтинг")
async def leaderboard(message: Message, db: Database) -> None:
    if not await ensure_pigeon(message, db):
        return
    rows = await db.fetchall(
        """
        SELECT p.user_id, p.name, p.level, p.xp
        FROM pigeons p
        ORDER BY p.level DESC, p.xp DESC
        LIMIT 10
        """
    )
    all_rows = await db.fetchall(
        "SELECT user_id FROM pigeons ORDER BY level DESC, xp DESC"
    )
    place = next((i + 1 for i, r in enumerate(all_rows) if r["user_id"] == message.from_user.id), None)

    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>ТОП ГОЛУБЕЙ</b>\n"]
    for i, row in enumerate(rows):
        prefix = medals[i] if i < 3 else f"{i + 1}."
        lines.append(f"{prefix} {escape(row['name'])} — LVL {row['level']}")
    if place:
        p = await db.get_pigeon(message.from_user.id)
        lines.append(f"\n📍 Ваше место: #{place}\n🐦 {escape(p['name'])} — LVL {p['level']}")
    image = menu_image("rating")
    if image:
        await message.answer_photo(image, caption="\n".join(lines))
    else:
        await message.answer("\n".join(lines))


@router.message(F.text == "🎁 Ежедневный подарок")
async def daily(message: Message, db: Database) -> None:
    p = await ensure_pigeon(message, db)
    if not p:
        return
    row = await db.fetchone("SELECT * FROM daily_rewards WHERE user_id = ?", (message.from_user.id,))
    now = datetime.now(timezone.utc)
    last = datetime.fromisoformat(row["last_claim"]) if row and row["last_claim"] else None

    if last and now - last < timedelta(hours=24):
        left = timedelta(hours=24) - (now - last)
        hours = max(0, int(left.total_seconds() // 3600))
        minutes = max(0, int((left.total_seconds() % 3600) // 60))
        await message.answer(f"⏳ Следующий подарок через {hours} ч. {minutes} мин.")
        return

    streak = 1
    if row and last and now - last <= timedelta(hours=48):
        streak = (row["streak"] % 7) + 1

    rewards = {
        1: ("🪙 50 монет", 50, None, 0),
        2: ("🪙 100 монет", 100, None, 0),
        3: ("🪙 150 монет", 150, None, 0),
        4: ("🌻 3 семечки", 0, "seeds", 3),
        5: ("🪙 250 монет", 250, None, 0),
        6: ("✨ Редкие очки", 0, "rare_glasses", 1),
        7: ("💎 Супер-сундук: 500 монет + Корона!", 500, "crown", 1),
    }
    label, coins, item, qty = rewards[streak]
    if coins:
        await db.update_pigeon(message.from_user.id, coins=p["coins"] + coins)
    if item:
        await db.add_inventory(message.from_user.id, item, qty)

    await db.execute(
        """
        INSERT INTO daily_rewards(user_id, streak, last_claim)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET streak=excluded.streak, last_claim=excluded.last_claim
        """,
        (message.from_user.id, streak, now.isoformat()),
    )
    text = f"🎁 <b>Ежедневная награда — день {streak}</b>\n\n{label}"
    image = menu_image("daily")
    if image:
        await message.answer_photo(image, caption=text)
    else:
        await message.answer(text)


@router.message(F.text == "👤 Профиль")
async def profile(message: Message, db: Database) -> None:
    p = await ensure_pigeon(message, db)
    if not p:
        return
    stats = await db.get_stats(message.from_user.id)
    ach = await db.achievements_for_user(message.from_user.id)
    unlocked = sum(int(x["unlocked"]) for x in ach)
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(p["created_at"])).days
    text = (
        "👤 <b>Профиль</b>\n\n"
        f"🐦 Голубь: {escape(p['name'])}\n"
        f"⭐ Уровень: {p['level']}\n"
        f"✨ XP: {p['xp']}\n"
        f"🪙 Монеты: {p['coins']}\n\n"
        f"📅 Вместе: {age} дней\n"
        f"🍞 Кормлений: {stats['feedings']}\n"
        f"🌳 Прогулок: {stats['walks']}\n"
        f"🎮 Игр: {stats['games']}\n\n"
        f"🏆 Достижений: {unlocked}/{len(ach)}"
    )
    image = menu_image("profile")
    if image:
        await message.answer_photo(image, caption=text)
    else:
        await message.answer(text)


@router.message(F.text == "⚙️ Настройки")
async def settings(message: Message, db: Database) -> None:
    if not await ensure_pigeon(message, db):
        return
    await message.answer("⚙️ <b>Настройки голубя</b>", reply_markup=settings_keyboard())


@router.callback_query(F.data == "passport")
async def passport(callback: CallbackQuery, db: Database) -> None:
    p = await db.get_pigeon(callback.from_user.id)
    if not p:
        await callback.answer("Сначала заведи голубя.", show_alert=True)
        return
    user = await db.fetchone("SELECT * FROM users WHERE telegram_id = ?", (callback.from_user.id,))
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(p["created_at"])).days
    username = f"@{user['username']}" if user and user["username"] else "без username"
    created = datetime.fromisoformat(p["created_at"]).strftime("%d.%m.%Y")
    await callback.message.answer(
        "📕 <b>ПАСПОРТ ГОЛУБЯ</b>\n\n"
        f"Имя: {escape(p['name'])}\n"
        "Порода: Городской батонный голубь\n"
        f"Возраст: {age} дней\n"
        f"Характер: {p['character']}\n"
        f"Уровень: {p['level']} · {evolution(p['level'])}\n"
        f"Дата появления: {created}\n"
        f"Владелец: {escape(username)}"
    )
    await callback.answer()


@router.callback_query(F.data == "rename")
async def rename_start(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    p = await db.get_pigeon(callback.from_user.id)
    if not p:
        await callback.answer("Сначала заведи голубя.", show_alert=True)
        return
    price = 0 if not p["renamed_once"] else 500
    await state.set_state(RenamePigeon.waiting_name)
    await callback.message.answer(
        f"✏️ Напиши новое имя.\n\nСтоимость: {price} 🪙"
    )
    await callback.answer()


@router.message(RenamePigeon.waiting_name)
async def rename_finish(message: Message, state: FSMContext, db: Database) -> None:
    name = (message.text or "").strip()
    if not 2 <= len(name) <= 20 or "\n" in name:
        await message.answer("Имя должно быть от 2 до 20 символов и в одну строку.")
        return
    p = await db.get_pigeon(message.from_user.id)
    if not p:
        await state.clear()
        return

    price = 0 if not p["renamed_once"] else 500
    if p["coins"] < price:
        await message.answer("🪙 Не хватает 500 монет.")
        await state.clear()
        return

    await db.update_pigeon(
        message.from_user.id,
        name=name,
        coins=p["coins"] - price,
        renamed_once=1,
    )
    await state.clear()
    await message.answer(f"✅ Теперь голубя зовут <b>{escape(name)}</b>!", reply_markup=main_menu())
