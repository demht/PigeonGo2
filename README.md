# 🐦 PigeonGo / Голубчик

Telegram-бот в стиле Tamagotchi: пользователь заводит голубя, называет его,
кормит, играет, отправляет гулять, прокачивает уровень, покупает аксессуары,
получает достижения и попадает в глобальный рейтинг.

## Возможности

- создание собственного голубя и случайный характер;
- состояние питомца: здоровье, сытость, настроение, энергия, чистота, привязанность;
- мягкое снижение параметров со временем без смерти питомца;
- кормление с cooldown;
- две мини-игры;
- прогулки со случайными событиями и автоматическим уведомлением;
- 35+ событий прогулки и редкие легендарные события;
- XP, уровни и эволюция голубя;
- магазин и инвентарь;
- экипировка шапок, очков и аксессуаров;
- достижения;
- ежедневные награды на 7 дней;
- рейтинг игроков;
- паспорт голубя и переименование;
- админ-панель, статистика, рассылка, выдача XP/монет;
- поддержка картинок разных состояний голубя;
- SQLite — все данные сохраняются после перезапуска.

## 1. Установка Python

Установи Python 3.11 или новее с python.org.

На Windows при установке поставь галочку:

`Add Python to PATH`

Проверка:

```bash
python --version
```

## 2. Открытие проекта

1. Распакуй папку `PigeonGo`.
2. Открой Visual Studio Code.
3. Выбери `File -> Open Folder`.
4. Укажи папку `PigeonGo`.

## 3. Создание бота через BotFather

1. Открой Telegram.
2. Найди `@BotFather`.
3. Отправь `/newbot`.
4. Введи имя бота.
5. Введи username, который заканчивается на `bot`.
6. BotFather выдаст токен.

Никому не отправляй токен.

## 4. Настройка .env

Скопируй `.env.example` в новый файл `.env`.

Пример:

```env
BOT_TOKEN=1234567890:ABCDEF_YOUR_TOKEN
OWNER_ID=123456789
```

`OWNER_ID` — твой числовой Telegram ID.
Его можно узнать через информационного Telegram-бота, который показывает user ID.

## 5. Виртуальное окружение

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 6. Установка зависимостей

```bash
pip install -r requirements.txt
```

## 7. Запуск

```bash
python bot.py
```

После запуска открой своего бота в Telegram и нажми `/start`.

## Картинки

Папка:

`images/pigeon/`

Поддерживаемые файлы:

- `normal.png`
- `happy.png`
- `sad.png`
- `hungry.png`
- `sleeping.png`
- `dirty.png`
- `angry.png`
- `sick.png`
- `eating.png`
- `playing.png`
- `walking.png`

Если картинки отсутствуют, бот продолжит работать и покажет текстовую карточку.

Рекомендуемый размер: 1024×1024 или 768×768.

## Базовый промт для персонажа

> Cute chubby grey city pigeon game mascot, big expressive eyes, tiny feet,
> grey feathers with subtle green and purple iridescent neck, clean modern
> mobile game cartoon style, soft shading, centered character, simple light
> background, Telegram game asset, consistent character design, square 1:1.

Для каждого состояния добавляй в конец базового промта:

- normal: `calm neutral expression, standing`
- happy: `very happy expression, smiling eyes, tiny joyful pose`
- sad: `sad expression, lowered wings, slightly teary eyes`
- hungry: `hungry expression, looking at a bread crumb`
- sleeping: `sleeping peacefully, eyes closed, small Z symbols`
- dirty: `slightly messy feathers, a little dusty, funny annoyed expression`
- angry: `angry cute expression, puffed chest`
- sick: `tired sick expression, small thermometer, pale mood`
- eating: `happily eating bread crumbs`
- playing: `playing with a tiny colorful ball, energetic pose`
- walking: `walking through a cute city park, adventurous expression`

Важно: сохраняй один и тот же дизайн персонажа, пропорции, цвет глаз и рисунок перьев.

## Структура проекта

```text
PigeonGo/
├── bot.py
├── config.py
├── requirements.txt
├── .env.example
├── README.md
├── database/
│   ├── __init__.py
│   └── db.py
├── handlers/
│   ├── __init__.py
│   ├── start.py
│   ├── main.py
│   ├── games.py
│   └── admin.py
├── keyboards/
│   ├── __init__.py
│   └── common.py
├── services/
│   ├── __init__.py
│   ├── game.py
│   ├── events.py
│   ├── images.py
│   └── notifier.py
├── utils/
│   ├── __init__.py
│   └── states.py
└── images/
    └── pigeon/
```

## Примечание про прогулку

Для демонстрации прогулка длится 60 секунд.

Изменить это можно в `handlers/main.py`:

```python
WALK_SECONDS = 60
```

Например, 20 минут:

```python
WALK_SECONDS = 1200
```

## База данных

Файл `pigeongo.db` создаётся автоматически при первом запуске.
Удаление этого файла сбросит игровые данные.


## 🎨 Готовые арты уже встроены

В этой сборке изображения уже находятся в проекте:

- `images/pigeon/` — состояния голубя;
- `images/items/` — картинки предметов магазина;
- `images/layers/` — прозрачные слои аксессуаров;
- `images/outfits/` — полноценные костюмы;
- `images/menu/` — картинки разделов;
- `images/catalog/shop_catalog.png` — визуальный каталог магазина.

В разделе **«Мой голубь»** бот пытается реально нарисовать надетые аксессуары
поверх голубя с помощью Pillow. Кепка, цилиндр, корона, очки, цепь, шарф и
другие базовые предметы накладываются на персонажа. Полноценные костюмы
используют готовые нарисованные варианты голубя.

В магазине теперь сначала открывается картинка предмета, описание и цена,
а уже потом кнопка покупки.


## 🖼 Новые отдельные арты для разделов

Теперь разделы бота используют не вырезанные иконки, а полноценные отдельные картинки:

- `my_pigeon.png`
- `feed.png`
- `play.png`
- `walk.png`
- `inventory.png`
- `shop.png`
- `achievements.png`
- `rating.png`
- `daily.png`
- `profile.png`

Все они лежат в `images/menu/` и уже подключены в коде.
