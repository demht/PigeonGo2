from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from html import escape

from database.db import Database, utcnow_iso


CHARACTERS = [
    "😇 Добряк", "😎 Наглый", "🤪 Безумный", "😴 Ленивый",
    "👑 Аристократ", "😡 Злой", "🥺 Скромный", "🧠 Умный",
]

FOODS = {
    "bread": {"name": "🍞 Хлеб", "price": 0, "hunger": 10, "mood": 0},
    "seeds": {"name": "🌻 Семечки", "price": 10, "hunger": 20, "mood": 2},
    "corn": {"name": "🌽 Кукуруза", "price": 25, "hunger": 35, "mood": 4},
    "croissant": {"name": "🥐 Круассан", "price": 50, "hunger": 25, "mood": 20},
    "pizza": {"name": "🍕 Кусок пиццы", "price": 100, "hunger": 50, "mood": 30},
}

FEED_REPLIES = [
    "{name} посмотрел на еду...\n\n...и уничтожил её за 0.7 секунды.",
    "{name} схватил кусок и убежал под стол.\n\nКажется, делиться он не собирается.",
    "{name} сделал вид, что не голоден. Через секунду еды уже не было.",
    "{name} кивнул. Похоже, это голубиное «спасибо».",
    "{name} съел всё и теперь смотрит так, будто это была только закуска.",
]


def clamp(value: int, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, value))


def xp_needed(level: int) -> int:
    return 100 + (level - 1) * 125


def evolution(level: int) -> str:
    if level <= 5:
        return "🐣 Новичок"
    if level <= 10:
        return "🐦 Дворовый голубь"
    if level <= 20:
        return "😎 Районный голубь"
    if level <= 30:
        return "💪 Авторитет"
    if level <= 50:
        return "👑 Король площади"
    return "🌟 Легендарный голубь"


def affection_title(value: int) -> str:
    if value < 20:
        return "Кто ты вообще?"
    if value < 40:
        return "Знакомый"
    if value < 60:
        return "Друг"
    if value < 80:
        return "Лучший друг"
    if value < 100:
        return "Семья"
    return "❤️ Ты мой человек"


async def apply_decay(db: Database, user_id: int) -> dict | None:
    p = await db.get_pigeon(user_id)
    if not p:
        return None

    now = datetime.now(timezone.utc)
    last = datetime.fromisoformat(p["last_decay"])
    hours = int((now - last).total_seconds() // 3600)
    if hours <= 0:
        return p

    # Мягкое падение параметров. Даже после долгого отсутствия питомец не умирает.
    hunger_drop = min(hours * 2, 60)
    energy_drop = min(hours, 45)
    mood_drop = min(hours, 35)
    clean_drop = min(hours, 50)

    await db.update_pigeon(
        user_id,
        hunger=clamp(p["hunger"] - hunger_drop, 5, 100),
        energy=clamp(p["energy"] - energy_drop, 5, 100),
        mood=clamp(p["mood"] - mood_drop, 5, 100),
        cleanliness=clamp(p["cleanliness"] - clean_drop, 5, 100),
        last_decay=now.isoformat(),
    )
    return await db.get_pigeon(user_id)


async def add_xp(db: Database, user_id: int, amount: int) -> list[str]:
    p = await db.get_pigeon(user_id)
    if not p:
        return []

    xp = p["xp"] + amount
    level = p["level"]
    coins = p["coins"]
    messages = []

    while xp >= xp_needed(level):
        xp -= xp_needed(level)
        level += 1
        coins += 100
        await db.add_inventory(user_id, "seeds", 3)
        messages.append(
            f"🎉 <b>LEVEL UP!</b>\n\n🐦 {escape(p['name'])} достиг {level} уровня!\n"
            "🎁 Награда: 🪙 +100 монет и 🌻 +3 семечки"
        )

    await db.update_pigeon(user_id, xp=xp, level=level, coins=coins)

    if level >= 50:
        await db.unlock_achievement(user_id, "legend")
    return messages


async def check_progress_achievements(db: Database, user_id: int) -> list[dict]:
    unlocked = []
    p = await db.get_pigeon(user_id)
    stats = await db.get_stats(user_id)
    checks = [
        ("first_bread", stats["feedings"] >= 1),
        ("glutton", stats["feedings"] >= 100),
        ("traveler", stats["walks"] >= 50),
        ("millionaire", bool(p and p["coins"] >= 10000)),
        ("authority", stats["fights_won"] >= 10),
        ("legend", bool(p and p["level"] >= 50)),
        ("fashion", stats["shop_purchases"] >= 10),
    ]
    for code, ok in checks:
        if ok:
            ach = await db.unlock_achievement(user_id, code)
            if ach:
                unlocked.append(ach)
    return unlocked


def choose_state(p: dict) -> str:
    if p["health"] < 35:
        return "sick"
    if p["hunger"] < 30:
        return "hungry"
    if p["energy"] < 20:
        return "sleeping"
    if p["cleanliness"] < 25:
        return "dirty"
    if p["mood"] < 30:
        return "sad"
    if p["mood"] > 80:
        return "happy"
    return "normal"


def pigeon_card(p: dict) -> str:
    age_days = max(
        0,
        (datetime.now(timezone.utc) - datetime.fromisoformat(p["created_at"])).days,
    )
    return (
        f"🐦 <b>{escape(p['name'])}</b>\n\n"
        f"⭐ Уровень: <b>{p['level']}</b> · {evolution(p['level'])}\n"
        f"✨ XP: {p['xp']} / {xp_needed(p['level'])}\n\n"
        f"❤️ Здоровье: {p['health']}%\n"
        f"🍗 Сытость: {p['hunger']}%\n"
        f"😊 Настроение: {p['mood']}%\n"
        f"⚡ Энергия: {p['energy']}%\n"
        f"🧼 Чистота: {p['cleanliness']}%\n"
        f"❤️ Привязанность: {p['affection']}% — {affection_title(p['affection'])}\n\n"
        f"🪙 Монеты: <b>{p['coins']}</b>\n"
        f"📅 Возраст: {age_days} дн.\n"
        f"🎭 Характер: {p['character']}"
    )


async def cooldown_left(db: Database, user_id: int, action: str, seconds: int) -> int:
    now = datetime.now(timezone.utc)
    raw = await db.get_cooldown(user_id, action)
    if raw:
        available = datetime.fromisoformat(raw)
        if available > now:
            return max(1, int((available - now).total_seconds()))
    await db.set_cooldown(user_id, action, (now + timedelta(seconds=seconds)).isoformat())
    return 0


async def feed(db: Database, user_id: int, code: str) -> tuple[str, list[str], list[dict]]:
    p = await apply_decay(db, user_id)
    if not p or code not in FOODS:
        return "Не удалось покормить голубя.", [], []

    left = await cooldown_left(db, user_id, "feed", 5)
    if left:
        return f"⏳ Голубь ещё жуёт. Подожди {left} сек.", [], []

    food = FOODS[code]
    if p["coins"] < food["price"]:
        return "🪙 Не хватает монет.", [], []

    if p["character"] == "👑 Аристократ" and code == "bread" and random.random() < 0.25:
        return (
            f"👑 {escape(p['name'])} посмотрел на обычный хлеб с явным осуждением.\n"
            "Сегодня он требует что-нибудь посолиднее.",
            [],
            [],
        )

    await db.update_pigeon(
        user_id,
        coins=p["coins"] - food["price"],
        hunger=clamp(p["hunger"] + food["hunger"]),
        mood=clamp(p["mood"] + food["mood"]),
        affection=clamp(p["affection"] + 1),
        last_interaction=utcnow_iso(),
    )
    await db.change_stat(user_id, "feedings", 1)
    lvl = await add_xp(db, user_id, 2)
    ach = await check_progress_achievements(db, user_id)

    text = random.choice(FEED_REPLIES).format(name=escape(p["name"]))
    text += f"\n\n🍗 Сытость +{food['hunger']}"
    if food["mood"]:
        text += f"\n😊 Настроение +{food['mood']}"
    text += "\n✨ XP +2"
    return text, lvl, ach
