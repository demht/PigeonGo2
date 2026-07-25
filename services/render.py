from __future__ import annotations

from pathlib import Path

from PIL import Image
from aiogram.types import FSInputFile

BASE = Path(__file__).resolve().parent.parent
IMG = BASE / "images"
CACHE = BASE / "runtime_render"
CACHE.mkdir(exist_ok=True)

# Позиции рассчитаны под 768x768 арты проекта.
LAYER_CONFIG = {
    "cap": ("hat", 290, (239, 58)),
    "cylinder": ("hat", 300, (234, 35)),
    "santa_hat": ("hat", 300, (234, 45)),
    "crown": ("hat", 290, (239, 48)),
    "king_crown": ("hat", 290, (239, 48)),
    "black_glasses": ("glasses", 300, (234, 205)),
    "rare_glasses": ("glasses", 300, (234, 205)),
    "gold_chain": ("accessory", 330, (219, 365)),
    "scarf": ("clothes", 380, (194, 345)),
    "hoodie": ("clothes", 510, (129, 300)),
    # Бантик логичнее носить на шее.
    "bow": ("accessory", 190, (289, 320)),
}

FULL_OUTFITS = {
    "hoodie_full", "jacket", "suit", "gangster", "hero_cape",
    "sweater", "sailor", "tuxedo", "backpack",
}


def _overlay(base: Image.Image, code: str) -> None:
    cfg = LAYER_CONFIG.get(code)
    layer_path = IMG / "layers" / f"{code}.png"
    if not cfg or not layer_path.exists():
        return
    _, width, (x, y) = cfg
    layer = Image.open(layer_path).convert("RGBA")
    ratio = width / layer.width
    layer = layer.resize((width, max(1, int(layer.height * ratio))), Image.Resampling.LANCZOS)
    base.alpha_composite(layer, (x, y))


def render_pigeon(pigeon: dict, state: str) -> FSInputFile | None:
    clothes = pigeon.get("equipped_clothes")

    # Для полноценных костюмов используем уже нарисованного голубя в одежде.
    if clothes in FULL_OUTFITS:
        outfit = IMG / "outfits" / f"{clothes}.png"
        if outfit.exists():
            base = Image.open(outfit).convert("RGBA")
        else:
            base = None
    else:
        base = None

    if base is None:
        source = IMG / "pigeon" / f"{state}.png"
        if not source.exists():
            source = IMG / "pigeon" / "normal.png"
        if not source.exists():
            return None
        base = Image.open(source).convert("RGBA")

        # scarf/hoodie layer can be worn on state images.
        if clothes:
            _overlay(base, clothes)

    for field in ("equipped_hat", "equipped_glasses", "equipped_accessory"):
        code = pigeon.get(field)
        if code:
            _overlay(base, code)

    # If nothing equipped, avoid unnecessary cache file.
    if not any(
        pigeon.get(k)
        for k in ("equipped_hat", "equipped_glasses", "equipped_accessory", "equipped_clothes")
    ):
        return FSInputFile(IMG / "pigeon" / f"{state}.png")

    out = CACHE / f"{pigeon['user_id']}_{state}.png"
    white = Image.new("RGBA", base.size, (255,255,255,255))
    white.alpha_composite(base)
    white.convert("RGB").save(out, "PNG")
    return FSInputFile(out)
