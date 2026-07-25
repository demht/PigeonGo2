from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def start_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🐣 Забрать голубя", callback_data="adopt")]
        ]
    )


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🐦 Мой голубь"), KeyboardButton(text="🍞 Покормить")],
            [KeyboardButton(text="🎾 Играть"), KeyboardButton(text="🌳 Прогулка")],
            [KeyboardButton(text="🎒 Инвентарь"), KeyboardButton(text="🛒 Магазин")],
            [KeyboardButton(text="🏆 Достижения"), KeyboardButton(text="📊 Рейтинг")],
            [KeyboardButton(text="🎁 Ежедневный подарок"), KeyboardButton(text="👤 Профиль")],
            [KeyboardButton(text="⚙️ Настройки")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выбери, чем заняться с голубем 🐦",
    )


def feed_keyboard() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    foods = [
        ("🍞 Хлеб — 0", "feed:bread"),
        ("🌻 Семечки — 10", "feed:seeds"),
        ("🌽 Кукуруза — 25", "feed:corn"),
        ("🥐 Круассан — 50", "feed:croissant"),
        ("🍕 Пицца — 100", "feed:pizza"),
    ]
    for text, data in foods:
        b.button(text=text, callback_data=data)
    b.adjust(1)
    return b.as_markup()


def games_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🍞 Поймай хлеб", callback_data="game:bread:start")],
            [InlineKeyboardButton(text="🪨✂️🍞 Камень, ножницы, хлеб", callback_data="game:rps:start")],
        ]
    )


def rps_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="🪨 Камень", callback_data="game:rps:rock"),
            InlineKeyboardButton(text="✂️ Ножницы", callback_data="game:rps:scissors"),
            InlineKeyboardButton(text="🍞 Хлеб", callback_data="game:rps:bread"),
        ]]
    )


def bread_grid(target: int) -> InlineKeyboardMarkup:
    rows = []
    for row in range(3):
        buttons = []
        for col in range(3):
            idx = row * 3 + col
            buttons.append(
                InlineKeyboardButton(
                    text="🍞" if idx == target else "⬜",
                    callback_data=f"game:bread:{idx}:{target}",
                )
            )
        rows.append(buttons)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def shop_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for item in items:
        b.button(
            text=f"{item['name']} — {item['price']} 🪙",
            callback_data=f"item:{item['code']}",
        )
    b.adjust(1)
    return b.as_markup()


def inventory_keyboard(items: list[dict]) -> InlineKeyboardMarkup | None:
    b = InlineKeyboardBuilder()
    count = 0
    for item in items:
        if item.get("equip_slot"):
            b.button(text=f"✅ Надеть {item['name']}", callback_data=f"equip:{item['item_code']}")
            count += 1
    if count:
        b.button(text="❌ Снять всё", callback_data="equip:clear")
        b.adjust(1)
        return b.as_markup()
    return None


def settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Изменить имя", callback_data="rename")],
            [InlineKeyboardButton(text="📕 Паспорт голубя", callback_data="passport")],
        ]
    )


def admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📊 Статистика", callback_data="admin:stats")],
            [InlineKeyboardButton(text="👥 Пользователи", callback_data="admin:users")],
            [InlineKeyboardButton(text="📢 Рассылка", callback_data="admin:broadcast")],
            [InlineKeyboardButton(text="🎁 Выдать монеты", callback_data="admin:givecoins")],
            [InlineKeyboardButton(text="⭐ Выдать XP", callback_data="admin:givexp")],
            [InlineKeyboardButton(text="🎒 Выдать предмет", callback_data="admin:giveitem")],
        ]
    )


def item_preview_keyboard(code: str, price: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"🛒 Купить — {price} 🪙", callback_data=f"buy:{code}")],
            [InlineKeyboardButton(text="⬅️ Назад в магазин", callback_data="shop:back")],
        ]
    )
