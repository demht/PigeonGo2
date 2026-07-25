from __future__ import annotations

import asyncio
import json
import random
from datetime import datetime, timezone
from html import escape

from aiogram import Bot

from database.db import Database
from services.events import WALK_EVENTS, LEGENDARY_EVENTS
from services.game import add_xp, clamp, check_progress_achievements


async def complete_walk(db: Database, user_id: int) -> tuple[str, list[str], list[dict]] | None:
    walk = await db.fetchone("SELECT * FROM walks WHERE user_id = ?", (user_id,))
    if not walk or walk["finished"]:
        return None

    now = datetime.now(timezone.utc)
    if datetime.fromisoformat(walk["ends_at"]) > now:
        return None

    p = await db.get_pigeon(user_id)
    if not p:
        return None

    # 0.5% легендарное событие.
    event = random.choice(LEGENDARY_EVENTS) if random.random() < 0.005 else random.choice(WALK_EVENTS)

    updates = {
        "health": clamp(p["health"] + int(event.get("health", 0))),
        "hunger": clamp(p["hunger"] + int(event.get("hunger", 0))),
        "mood": clamp(p["mood"] + int(event.get("mood", 0))),
        "energy": clamp(p["energy"] + int(event.get("energy", 0))),
        "cleanliness": clamp(p["cleanliness"] + int(event.get("cleanliness", 0))),
        "coins": max(0, p["coins"] + int(event.get("coins", 0))),
        "affection": clamp(p["affection"] + 2),
    }
    await db.update_pigeon(user_id, **updates)

    if event.get("item"):
        await db.add_inventory(user_id, event["item"], int(event.get("item_qty", 1)))
    if event.get("fight_win"):
        await db.change_stat(user_id, "fights_won", int(event["fight_win"]))
    if event.get("achievement"):
        await db.unlock_achievement(user_id, event["achievement"])

    await db.change_stat(user_id, "walks", 1)

    xp = 10 + int(event.get("xp", 0))
    lvl_messages = await add_xp(db, user_id, xp)
    achievements = await check_progress_achievements(db, user_id)

    await db.execute(
        "UPDATE walks SET finished = 1, event_json = ? WHERE user_id = ?",
        (json.dumps(event, ensure_ascii=False), user_id),
    )

    text = f"🌳 <b>{escape(p['name'])} вернулся с прогулки!</b>\n\n🐦 {escape(p['name'])} {event['text']}\n\n✨ XP +{xp}"
    if event.get("coins"):
        text += f"\n🪙 Монеты +{event['coins']}"
    return text, lvl_messages, achievements


async def walk_notifier(bot: Bot, db: Database) -> None:
    while True:
        try:
            rows = await db.fetchall(
                "SELECT * FROM walks WHERE finished = 0 AND notified = 0"
            )
            now = datetime.now(timezone.utc)
            for walk in rows:
                if datetime.fromisoformat(walk["ends_at"]) <= now:
                    result = await complete_walk(db, walk["user_id"])
                    if not result:
                        continue
                    text, level_messages, achievements = result
                    try:
                        await bot.send_message(walk["user_id"], text)
                        for msg in level_messages:
                            await bot.send_message(walk["user_id"], msg)
                        for ach in achievements:
                            await bot.send_message(
                                walk["user_id"],
                                f"🏆 <b>Новое достижение!</b>\n\n{ach['name']}\n{ach['description']}",
                            )
                        await db.execute(
                            "UPDATE walks SET notified = 1 WHERE user_id = ?",
                            (walk["user_id"],),
                        )
                    except Exception:
                        # Если пользователь заблокировал бота — просто не падаем.
                        pass
        except Exception:
            pass
        await asyncio.sleep(10)
