"""Пассивные эффекты надетого пета.

Один пет на игрока: сервер берёт его эффект и подмешивает в свои расчёты.
Здесь только чтение состояния и множители — никакой выдачи наград.
"""

from __future__ import annotations

from typing import Any

from . import pets


async def equipped(db: Any, user_id: int) -> dict[str, Any] | None:
    row = await db.equipped_pet(int(user_id))
    if not row:
        return None
    pet = pets.get(row["pet_id"])
    if pet is None:
        return None
    return {"id": pet.id, "kind": pet.kind, "level": int(row["level"]),
            "effect": pet.effect(row["level"]), "name": pet.name}


def luck(effects: dict[str, float]) -> float:
    """Общий множитель удачи: «+1000% ко всем шансам» складывается с ultra_luck.

    Котость даёт chance_all = 10.0, то есть шансы умножаются на 11.
    """
    return 1.0 + float(effects.get("chance_all", 0.0)) + float(
        effects.get("ultra_luck", 0.0)
    )


async def multi(db: Any, user_id: int) -> dict[str, float]:
    """{"gems": 0.25, "double_drop": 0.10, ...} для надетого пета."""
    current = await equipped(db, user_id)
    return {current["kind"]: current["effect"]} if current else {}


async def effect_from_pool(pool: Any, user_id: int, kind: str) -> float:
    """Бонус надетого пета без объекта Database: по пулу соединений."""
    async with pool.acquire() as con:
        row = await con.fetchrow(
            "select pet_id, level from pets_owned "
            "where user_id = $1 and equipped order by pet_id limit 1",
            int(user_id),
        )
    if row is None:
        return 0.0
    pet = pets.get(str(row["pet_id"]))
    if pet is None or pet.kind != kind:
        return 0.0
    return float(pet.effect(int(row["level"])))


def scale(base: float, effect: float) -> float:
    """Базовое число с бонусом пета: 100 * (1 + 0.25)."""
    return float(base) * (1.0 + max(0.0, float(effect)))


def bonus_points(bundle: dict[str, Any], effect: float) -> dict[str, Any]:
    """Поднимает очки и Юги в наборе награды, не трогая штучные призы."""
    if effect <= 0:
        return bundle
    out = dict(bundle)
    for key in ("points", "yugi"):
        if out.get(key):
            out[key] = int(round(int(out[key]) * (1.0 + effect)))
    return out
