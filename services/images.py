from pathlib import Path

from aiogram.types import FSInputFile

BASE = Path(__file__).resolve().parent.parent / "images"


def _file(path: Path) -> FSInputFile | None:
    if path.exists() and path.stat().st_size > 0:
        return FSInputFile(path)
    return None


def pigeon_image(state: str) -> FSInputFile | None:
    return _file(BASE / "pigeon" / f"{state}.png")


def item_image(code: str) -> FSInputFile | None:
    return _file(BASE / "items" / f"{code}.png")


def outfit_image(code: str) -> FSInputFile | None:
    return _file(BASE / "outfits" / f"{code}.png")


def menu_image(name: str) -> FSInputFile | None:
    return _file(BASE / "menu" / f"{name}.png")


def shop_catalog() -> FSInputFile | None:
    return _file(BASE / "catalog" / "shop_catalog.png")


def section_image(name: str) -> FSInputFile | None:
    return _file(BASE / "menu" / f"{name}.png")
