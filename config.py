from dataclasses import dataclass
from os import getenv

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    bot_token: str
    owner_id: int


def load_config() -> Config:
    token = getenv("BOT_TOKEN", "").strip()
    owner_raw = getenv("OWNER_ID", "0").strip()

    if not token:
        raise RuntimeError(
            "BOT_TOKEN не найден. Создай .env по примеру .env.example и вставь токен бота."
        )

    try:
        owner_id = int(owner_raw)
    except ValueError as exc:
        raise RuntimeError("OWNER_ID должен быть числом.") from exc

    return Config(bot_token=token, owner_id=owner_id)
