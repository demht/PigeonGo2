from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import aiosqlite


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self.conn: aiosqlite.Connection | None = None

    async def init(self) -> None:
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.execute("PRAGMA foreign_keys = ON")
        await self.conn.execute("PRAGMA journal_mode = WAL")

        await self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                telegram_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                created_at TEXT NOT NULL,
                last_seen TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pigeons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE,
                name TEXT NOT NULL,
                level INTEGER NOT NULL DEFAULT 1,
                xp INTEGER NOT NULL DEFAULT 0,
                coins INTEGER NOT NULL DEFAULT 100,
                health INTEGER NOT NULL DEFAULT 100,
                hunger INTEGER NOT NULL DEFAULT 80,
                mood INTEGER NOT NULL DEFAULT 80,
                energy INTEGER NOT NULL DEFAULT 80,
                cleanliness INTEGER NOT NULL DEFAULT 80,
                affection INTEGER NOT NULL DEFAULT 10,
                character TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_interaction TEXT NOT NULL,
                last_decay TEXT NOT NULL,
                renamed_once INTEGER NOT NULL DEFAULT 0,
                equipped_hat TEXT,
                equipped_glasses TEXT,
                equipped_accessory TEXT,
                equipped_clothes TEXT,
                FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                rarity TEXT NOT NULL,
                price INTEGER NOT NULL DEFAULT 0,
                equip_slot TEXT,
                description TEXT
            );

            CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                item_code TEXT NOT NULL,
                qty INTEGER NOT NULL DEFAULT 1,
                UNIQUE(user_id, item_code),
                FOREIGN KEY(user_id) REFERENCES users(telegram_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS achievements (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_achievements (
                user_id INTEGER NOT NULL,
                achievement_code TEXT NOT NULL,
                unlocked_at TEXT NOT NULL,
                PRIMARY KEY(user_id, achievement_code)
            );

            CREATE TABLE IF NOT EXISTS daily_rewards (
                user_id INTEGER PRIMARY KEY,
                streak INTEGER NOT NULL DEFAULT 0,
                last_claim TEXT
            );

            CREATE TABLE IF NOT EXISTS walks (
                user_id INTEGER PRIMARY KEY,
                started_at TEXT NOT NULL,
                ends_at TEXT NOT NULL,
                finished INTEGER NOT NULL DEFAULT 0,
                notified INTEGER NOT NULL DEFAULT 0,
                event_json TEXT
            );

            CREATE TABLE IF NOT EXISTS statistics (
                user_id INTEGER PRIMARY KEY,
                feedings INTEGER NOT NULL DEFAULT 0,
                walks INTEGER NOT NULL DEFAULT 0,
                games INTEGER NOT NULL DEFAULT 0,
                fights_won INTEGER NOT NULL DEFAULT 0,
                shop_purchases INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS cooldowns (
                user_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                available_at TEXT NOT NULL,
                PRIMARY KEY(user_id, action)
            );
            """
        )

        # Миграция для старой базы: добавляем слот одежды, если проект уже запускался.
        cols = await self.fetchall("PRAGMA table_info(pigeons)")
        col_names = {row["name"] for row in cols}
        if "equipped_clothes" not in col_names:
            await self.conn.execute("ALTER TABLE pigeons ADD COLUMN equipped_clothes TEXT")

        await self.conn.commit()
        await self.seed()

    async def close(self) -> None:
        if self.conn:
            await self.conn.close()

    async def seed(self) -> None:
        items = [
            ("bread", "🍞 Хлеб", "food", "⚪ Обычный", 0, None, "Простой батон. Голубиная классика."),
            ("seeds", "🌻 Семечки", "food", "⚪ Обычный", 10, None, "Любимая закуска."),
            ("corn", "🌽 Кукуруза", "food", "🟢 Необычный", 25, None, "Сытная кукуруза."),
            ("croissant", "🥐 Круассан", "food", "🔵 Редкий", 50, None, "Почти французская жизнь."),
            ("pizza", "🍕 Кусок пиццы", "food", "🟣 Эпический", 100, None, "Роскошный голубиный ужин."),
            ("cap", "🧢 Кепка", "hat", "🟢 Необычный", 250, "hat", "Уличный стиль."),
            ("bow", "🎀 Бантик", "hat", "🟢 Необычный", 350, "hat", "Очень серьёзный бантик."),
            ("cylinder", "🎩 Цилиндр", "hat", "🔵 Редкий", 500, "hat", "Голубь-джентльмен."),
            ("black_glasses", "🕶 Чёрные очки", "glasses", "🔵 Редкий", 700, "glasses", "Выглядит так, будто знает слишком много."),
            ("santa_hat", "🎅 Новогодняя шапка", "hat", "🟣 Эпический", 1000, "hat", "Праздничный уровень крутости."),
            ("gold_chain", "⛓ Золотая цепь", "accessory", "🟣 Эпический", 1500, "accessory", "Район должен знать своего героя."),
            ("crown", "👑 Корона", "hat", "🟡 Легендарный", 3000, "hat", "Для настоящего короля площади."),
            ("king_crown", "👑 Корона голубиного короля", "hat", "🟡 Легендарный", 0, "hat", "Легендарная награда."),
            ("rare_glasses", "✨ Редкие очки", "glasses", "🟣 Эпический", 0, "glasses", "Выпадают из сундуков."),
            ("scarf", "🧣 Шарф", "clothes", "🔵 Редкий", 700, "clothes", "Тёплый шарф для важных прогулок."),
            ("hoodie_full", "🧥 Фиолетовое худи", "clothes", "🔵 Редкий", 1200, "clothes", "Уютный городской стиль."),
            ("jacket", "🧥 Куртка", "clothes", "🔵 Редкий", 1400, "clothes", "Серьёзная куртка для серьёзного голубя."),
            ("suit", "🤵 Костюм", "clothes", "🟣 Эпический", 1800, "clothes", "Деловой голубь."),
            ("gangster", "😎 Бандитский костюм", "clothes", "🟣 Эпический", 2000, "clothes", "Районный авторитет."),
            ("hero_cape", "🦸 Плащ супергероя", "clothes", "🟣 Эпический", 2200, "clothes", "Пора спасать район от пустых кормушек."),
            ("sweater", "🧶 Свитер", "clothes", "🟢 Необычный", 900, "clothes", "Тёпло и модно."),
            ("sailor", "⚓ Тельняшка", "clothes", "🔵 Редкий", 1000, "clothes", "Морской голубь."),
            ("tuxedo", "🎩 Смокинг", "clothes", "🟡 Легендарный", 2500, "clothes", "Максимальный уровень солидности."),
            ("backpack", "🎒 Рюкзак", "clothes", "🔵 Редкий", 1300, "clothes", "Для найденных семечек."),
        ]
        for row in items:
            await self.conn.execute(
                """
                INSERT OR IGNORE INTO items
                (code, name, category, rarity, price, equip_slot, description)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )

        achievements = [
            ("first_bread", "🏆 Первый батон", "Покормить голубя первый раз."),
            ("glutton", "🏆 Обжора", "Покормить голубя 100 раз."),
            ("traveler", "🏆 Путешественник", "Совершить 50 прогулок."),
            ("millionaire", "🏆 Миллионер", "Накопить 10 000 монет."),
            ("revenge", "🏆 Месть голубей", "Отметиться на дорогой машине."),
            ("authority", "🏆 Районный авторитет", "Выиграть 10 голубиных драк."),
            ("legend", "🏆 Живая легенда", "Получить 50 уровень."),
            ("fashion", "🏆 Модник", "Купить 10 аксессуаров."),
            ("golden_bread", "🏆 Золотой батон", "Найти легендарный золотой батон."),
        ]
        for row in achievements:
            await self.conn.execute(
                "INSERT OR IGNORE INTO achievements(code, name, description) VALUES (?, ?, ?)",
                row,
            )
        await self.conn.commit()

    async def execute(self, query: str, params: tuple = ()) -> None:
        await self.conn.execute(query, params)
        await self.conn.commit()

    async def fetchone(self, query: str, params: tuple = ()) -> dict[str, Any] | None:
        cur = await self.conn.execute(query, params)
        row = await cur.fetchone()
        await cur.close()
        return dict(row) if row else None

    async def fetchall(self, query: str, params: tuple = ()) -> list[dict[str, Any]]:
        cur = await self.conn.execute(query, params)
        rows = await cur.fetchall()
        await cur.close()
        return [dict(row) for row in rows]

    async def upsert_user(self, telegram_id: int, username: str | None, first_name: str | None) -> None:
        now = utcnow_iso()
        await self.conn.execute(
            """
            INSERT INTO users(telegram_id, username, first_name, created_at, last_seen)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                last_seen = excluded.last_seen
            """,
            (telegram_id, username, first_name, now, now),
        )
        await self.conn.execute(
            "INSERT OR IGNORE INTO statistics(user_id) VALUES (?)",
            (telegram_id,),
        )
        await self.conn.commit()

    async def get_pigeon(self, user_id: int) -> dict[str, Any] | None:
        return await self.fetchone("SELECT * FROM pigeons WHERE user_id = ?", (user_id,))

    async def create_pigeon(self, user_id: int, name: str, character: str) -> None:
        now = utcnow_iso()
        await self.conn.execute(
            """
            INSERT INTO pigeons
            (user_id, name, character, created_at, last_interaction, last_decay)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, name, character, now, now, now),
        )
        await self.conn.execute(
            "INSERT OR IGNORE INTO daily_rewards(user_id) VALUES (?)",
            (user_id,),
        )
        await self.conn.commit()

    async def update_pigeon(self, user_id: int, **fields: Any) -> None:
        if not fields:
            return
        allowed = {
            "name", "level", "xp", "coins", "health", "hunger", "mood",
            "energy", "cleanliness", "affection", "last_interaction", "last_decay",
            "renamed_once", "equipped_hat", "equipped_glasses", "equipped_accessory", "equipped_clothes",
        }
        clean = {k: v for k, v in fields.items() if k in allowed}
        if not clean:
            return
        clause = ", ".join(f"{k} = ?" for k in clean)
        params = tuple(clean.values()) + (user_id,)
        await self.execute(f"UPDATE pigeons SET {clause} WHERE user_id = ?", params)

    async def change_stat(self, user_id: int, field: str, delta: int = 1) -> None:
        allowed = {"feedings", "walks", "games", "fights_won", "shop_purchases"}
        if field not in allowed:
            return
        await self.execute(
            f"UPDATE statistics SET {field} = {field} + ? WHERE user_id = ?",
            (delta, user_id),
        )

    async def get_stats(self, user_id: int) -> dict[str, Any]:
        row = await self.fetchone("SELECT * FROM statistics WHERE user_id = ?", (user_id,))
        return row or {
            "user_id": user_id,
            "feedings": 0,
            "walks": 0,
            "games": 0,
            "fights_won": 0,
            "shop_purchases": 0,
        }

    async def add_inventory(self, user_id: int, item_code: str, qty: int = 1) -> None:
        await self.conn.execute(
            """
            INSERT INTO inventory(user_id, item_code, qty)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, item_code) DO UPDATE SET qty = qty + excluded.qty
            """,
            (user_id, item_code, qty),
        )
        await self.conn.commit()

    async def inventory(self, user_id: int) -> list[dict[str, Any]]:
        return await self.fetchall(
            """
            SELECT i.item_code, i.qty, it.name, it.category, it.rarity,
                   it.price, it.equip_slot, it.description
            FROM inventory i
            JOIN items it ON it.code = i.item_code
            WHERE i.user_id = ? AND i.qty > 0
            ORDER BY it.category, it.price DESC
            """,
            (user_id,),
        )

    async def get_item(self, code: str) -> dict[str, Any] | None:
        return await self.fetchone("SELECT * FROM items WHERE code = ?", (code,))

    async def shop_items(self) -> list[dict[str, Any]]:
        return await self.fetchall(
            "SELECT * FROM items WHERE price > 0 AND category != 'food' ORDER BY price"
        )

    async def unlock_achievement(self, user_id: int, code: str) -> dict[str, Any] | None:
        existing = await self.fetchone(
            "SELECT 1 FROM user_achievements WHERE user_id = ? AND achievement_code = ?",
            (user_id, code),
        )
        if existing:
            return None
        ach = await self.fetchone("SELECT * FROM achievements WHERE code = ?", (code,))
        if not ach:
            return None
        await self.execute(
            """
            INSERT INTO user_achievements(user_id, achievement_code, unlocked_at)
            VALUES (?, ?, ?)
            """,
            (user_id, code, utcnow_iso()),
        )
        return ach

    async def achievements_for_user(self, user_id: int) -> list[dict[str, Any]]:
        return await self.fetchall(
            """
            SELECT a.code, a.name, a.description,
                   CASE WHEN ua.user_id IS NULL THEN 0 ELSE 1 END AS unlocked
            FROM achievements a
            LEFT JOIN user_achievements ua
              ON ua.achievement_code = a.code AND ua.user_id = ?
            ORDER BY unlocked DESC, a.name
            """,
            (user_id,),
        )

    async def set_cooldown(self, user_id: int, action: str, available_at: str) -> None:
        await self.conn.execute(
            """
            INSERT INTO cooldowns(user_id, action, available_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, action) DO UPDATE SET available_at = excluded.available_at
            """,
            (user_id, action, available_at),
        )
        await self.conn.commit()

    async def get_cooldown(self, user_id: int, action: str) -> str | None:
        row = await self.fetchone(
            "SELECT available_at FROM cooldowns WHERE user_id = ? AND action = ?",
            (user_id, action),
        )
        return row["available_at"] if row else None
