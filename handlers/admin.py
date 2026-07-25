from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database.db import Database
from keyboards.common import admin_keyboard
from services.game import add_xp
from utils.states import AdminBroadcast, AdminGiveCoins, AdminGiveXP, AdminGiveItem

router = Router(name="admin")


def is_owner(user_id: int, owner_id: int) -> bool:
    return owner_id != 0 and user_id == owner_id


@router.message(Command("admin"))
async def admin(message: Message, owner_id: int) -> None:
    if not is_owner(message.from_user.id, owner_id):
        return
    await message.answer("🛠 <b>Админ-панель</b>", reply_markup=admin_keyboard())


@router.callback_query(F.data == "admin:stats")
async def admin_stats(callback: CallbackQuery, db: Database, owner_id: int) -> None:
    if not is_owner(callback.from_user.id, owner_id):
        return
    users = await db.fetchone("SELECT COUNT(*) AS c FROM users")
    pigeons = await db.fetchone("SELECT COUNT(*) AS c FROM pigeons")
    avg = await db.fetchone("SELECT ROUND(AVG(level), 2) AS v FROM pigeons")
    walks = await db.fetchone("SELECT COALESCE(SUM(walks), 0) AS c FROM statistics")
    today = await db.fetchone(
        "SELECT COUNT(*) AS c FROM users WHERE date(last_seen) = date('now')"
    )
    await callback.message.answer(
        "📊 <b>Статистика</b>\n\n"
        f"👥 Пользователей: {users['c']}\n"
        f"🔥 Активных сегодня: {today['c']}\n"
        f"🐦 Голубей: {pigeons['c']}\n"
        f"⭐ Средний уровень: {avg['v'] or 0}\n"
        f"🌳 Прогулок: {walks['c']}"
    )
    await callback.answer()


@router.callback_query(F.data == "admin:users")
async def admin_users(callback: CallbackQuery, db: Database, owner_id: int) -> None:
    if not is_owner(callback.from_user.id, owner_id):
        return
    rows = await db.fetchall(
        """
        SELECT u.telegram_id, u.username, p.name, p.level
        FROM users u
        LEFT JOIN pigeons p ON p.user_id = u.telegram_id
        ORDER BY u.created_at DESC
        LIMIT 30
        """
    )
    lines = ["👥 <b>Последние пользователи</b>\n"]
    for r in rows:
        lines.append(
            f"<code>{r['telegram_id']}</code> · @{r['username'] or '—'} · "
            f"{r['name'] or 'без голубя'} · LVL {r['level'] or 0}"
        )
    await callback.message.answer("\n".join(lines))
    await callback.answer()


@router.callback_query(F.data == "admin:broadcast")
async def broadcast_start(callback: CallbackQuery, state: FSMContext, owner_id: int) -> None:
    if not is_owner(callback.from_user.id, owner_id):
        return
    await state.set_state(AdminBroadcast.waiting_text)
    await callback.message.answer("📢 Отправь текст рассылки.")
    await callback.answer()


@router.message(AdminBroadcast.waiting_text)
async def broadcast_send(message: Message, state: FSMContext, db: Database, owner_id: int) -> None:
    if not is_owner(message.from_user.id, owner_id):
        return
    rows = await db.fetchall("SELECT telegram_id FROM users")
    ok = 0
    for r in rows:
        try:
            await message.bot.send_message(r["telegram_id"], message.text or "")
            ok += 1
        except Exception:
            pass
    await state.clear()
    await message.answer(f"✅ Рассылка завершена. Доставлено: {ok}/{len(rows)}")


@router.callback_query(F.data == "admin:givecoins")
async def givecoins_start(callback: CallbackQuery, state: FSMContext, owner_id: int) -> None:
    if not is_owner(callback.from_user.id, owner_id):
        return
    await state.set_state(AdminGiveCoins.waiting_data)
    await callback.message.answer("Формат: <code>TELEGRAM_ID СУММА</code>")
    await callback.answer()


@router.message(AdminGiveCoins.waiting_data)
async def givecoins_finish(message: Message, state: FSMContext, db: Database, owner_id: int) -> None:
    if not is_owner(message.from_user.id, owner_id):
        return
    try:
        user_id, amount = map(int, (message.text or "").split())
    except Exception:
        await message.answer("Неверный формат. Пример: <code>123456789 500</code>")
        return
    p = await db.get_pigeon(user_id)
    if not p:
        await message.answer("У пользователя нет голубя.")
        await state.clear()
        return
    await db.update_pigeon(user_id, coins=max(0, p["coins"] + amount))
    await state.clear()
    await message.answer("✅ Монеты выданы.")


@router.callback_query(F.data == "admin:givexp")
async def givexp_start(callback: CallbackQuery, state: FSMContext, owner_id: int) -> None:
    if not is_owner(callback.from_user.id, owner_id):
        return
    await state.set_state(AdminGiveXP.waiting_data)
    await callback.message.answer("Формат: <code>TELEGRAM_ID XP</code>")
    await callback.answer()


@router.message(AdminGiveXP.waiting_data)
async def givexp_finish(message: Message, state: FSMContext, db: Database, owner_id: int) -> None:
    if not is_owner(message.from_user.id, owner_id):
        return
    try:
        user_id, amount = map(int, (message.text or "").split())
    except Exception:
        await message.answer("Неверный формат. Пример: <code>123456789 100</code>")
        return
    if not await db.get_pigeon(user_id):
        await message.answer("У пользователя нет голубя.")
        await state.clear()
        return
    await add_xp(db, user_id, max(0, amount))
    await state.clear()
    await message.answer("✅ XP выдан.")



@router.callback_query(F.data == "admin:giveitem")
async def giveitem_start(callback: CallbackQuery, state: FSMContext, owner_id: int) -> None:
    if not is_owner(callback.from_user.id, owner_id):
        return
    await state.set_state(AdminGiveItem.waiting_data)
    await callback.message.answer(
        "Формат: <code>TELEGRAM_ID ITEM_CODE КОЛИЧЕСТВО</code>\n\n"
        "Например: <code>123456789 crown 1</code>"
    )
    await callback.answer()


@router.message(AdminGiveItem.waiting_data)
async def giveitem_finish(message: Message, state: FSMContext, db: Database, owner_id: int) -> None:
    if not is_owner(message.from_user.id, owner_id):
        return
    try:
        raw_user_id, item_code, raw_qty = (message.text or "").split()
        user_id = int(raw_user_id)
        qty = max(1, int(raw_qty))
    except Exception:
        await message.answer(
            "Неверный формат. Пример: <code>123456789 crown 1</code>"
        )
        return

    if not await db.get_pigeon(user_id):
        await message.answer("У пользователя нет голубя.")
        await state.clear()
        return

    item = await db.get_item(item_code)
    if not item:
        await message.answer("Предмет с таким ITEM_CODE не найден.")
        return

    await db.add_inventory(user_id, item_code, qty)
    await state.clear()
    await message.answer(f"✅ Выдано: {item['name']} ×{qty}")
