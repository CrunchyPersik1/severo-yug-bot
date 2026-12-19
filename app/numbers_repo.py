"""СевероНомера: крутка, гараж и продажа номеров.

Правила и цены — в numbers.py. Здесь только база: списание 1 000 очков за
крутку, выдача номера в гараж, продажа и профиль (прокрутки, гарантия,
лучший номер). Всё, что двигает очки, идёт одной транзакцией: либо игрок
заплатил и получил номер, либо не изменилось ничего.
"""

from __future__ import annotations

import logging
import random
from typing import Any

import asyncpg

from . import numbers

log = logging.getLogger(__name__)


class NumbersError(Exception):
    """Ошибка, которую можно показать игроку."""


def _fmt(value: int) -> str:
    return f"{int(value):,}".replace(",", " ")


def _plate_view(row: Any) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "text": numbers.plate_text(row["digits"], row["letters"], row["region"]),
        "digits": row["digits"],
        "letters": row["letters"],
        "region": row["region"],
        "rarity": row["rarity"],
        "condition": row["condition"],
        "score": int(row["score"]),
        "price": int(row["price"]),
    }


class NumbersRepo:
    def __init__(self, db: Any) -> None:
        self.db = db
        self.rng = random.Random()

    @property
    def pool(self) -> asyncpg.Pool:
        return self.db._p()

    # ------------------------------------------------------------------ #
    # Профиль и состояние
    # ------------------------------------------------------------------ #

    @staticmethod
    def _profile_view(prof: dict[str, Any]) -> dict[str, Any]:
        dry = int(prof.get("dry") or 0)
        return {
            "spins": int(prof.get("spins") or 0),
            "dry": dry,
            "earned": int(prof.get("earned") or 0),
            "best_plate": prof.get("best_plate"),
            "best_price": int(prof.get("best_price") or 0),
            "best_rarity": prof.get("best_rarity"),
            "pity_left": max(0, numbers.PITY_AFTER - dry),
        }

    async def _profile(self, con: asyncpg.Connection, user_id: int) -> dict[str, Any]:
        row = await con.fetchrow(
            "select spins, dry, earned, best_plate, best_price, best_rarity "
            "from numbers_profile where user_id = $1",
            int(user_id),
        )
        return dict(row) if row is not None else {}

    async def state(self, user_id: int) -> dict[str, Any]:
        """Что показать странице: баланс, гараж, профиль и правила."""
        uid = int(user_id)
        async with self.pool.acquire() as con:
            prof = await self._profile(con, uid)
            rows = await con.fetch(
                "select id, digits, letters, region, rarity, condition, score, price "
                "from numbers_plates where user_id = $1 and sold = false "
                "order by price desc, id desc limit $2",
                uid,
                numbers.GARAGE_SLOTS,
            )
            points = await con.fetchval(
                "select coalesce(bonus_points, 0) from players where user_id = $1",
                uid,
            )
        plates = [_plate_view(row) for row in rows]
        return {
            "points": int(points or 0),
            "plates": plates,
            "slots": numbers.GARAGE_SLOTS,
            "profile": self._profile_view(prof),
            "config": numbers.config(),
        }

    # ------------------------------------------------------------------ #
    # Крутка
    # ------------------------------------------------------------------ #

    async def spin(self, user_id: int) -> dict[str, Any]:
        """Списать 1 000 очков и выдать случайный номер в гараж."""
        uid = int(user_id)
        async with self.pool.acquire() as con:
            async with con.transaction():
                await con.execute(
                    "insert into numbers_profile (user_id) values ($1) "
                    "on conflict (user_id) do nothing",
                    uid,
                )
                prof = await con.fetchrow(
                    "select spins, dry, earned, best_plate, best_price, best_rarity "
                    "from numbers_profile where user_id = $1 for update",
                    uid,
                )
                used = await con.fetchval(
                    "select count(*) from numbers_plates "
                    "where user_id = $1 and sold = false",
                    uid,
                )
                if int(used or 0) >= numbers.GARAGE_SLOTS:
                    raise NumbersError(
                        f"Гараж забит ({numbers.GARAGE_SLOTS} номеров) — "
                        "продай что-нибудь ненужное."
                    )
                paid = await con.fetchrow(
                    "update players set bonus_points = bonus_points - $2 "
                    "where user_id = $1 and bonus_points >= $2 "
                    "returning bonus_points",
                    uid,
                    numbers.SPIN_COST,
                )
                if paid is None:
                    have = await con.fetchval(
                        "select coalesce(bonus_points, 0) from players where user_id = $1",
                        uid,
                    )
                    raise NumbersError(
                        f"Не хватает очков: крутка стоит {_fmt(numbers.SPIN_COST)}, "
                        f"у тебя {_fmt(int(have or 0))}."
                    )
                dry = int(prof["dry"] or 0)
                forced = dry >= numbers.PITY_AFTER
                plate = numbers.roll(self.rng, "rare" if forced else None)
                plate_id = await con.fetchval(
                    "insert into numbers_plates "
                    "(user_id, plate, digits, letters, region, rarity, condition, score, price) "
                    "values ($1, $2, $3, $4, $5, $6, $7, $8, $9) returning id",
                    uid,
                    plate.text,
                    plate.digits,
                    plate.letters,
                    plate.region,
                    plate.rarity,
                    plate.condition,
                    plate.score,
                    plate.price,
                )
                spins = int(prof["spins"] or 0) + 1
                new_dry = 0 if plate.rarity != "common" else dry + 1
                best_price = int(prof["best_price"] or 0)
                best_plate = prof["best_plate"]
                best_rarity = prof["best_rarity"]
                if plate.price > best_price:
                    best_price = plate.price
                    best_plate = plate.text
                    best_rarity = plate.rarity
                await con.execute(
                    "update numbers_profile set spins = $2, dry = $3, "
                    "best_plate = $4, best_price = $5, best_rarity = $6, "
                    "updated_at = now() where user_id = $1",
                    uid,
                    spins,
                    new_dry,
                    best_plate,
                    best_price,
                    best_rarity,
                )
                await self.db.log_points(
                    uid,
                    -numbers.SPIN_COST,
                    "numbers_spin",
                    f"крутка номера ({plate.text})",
                    con,
                )
        fresh = {
            "spins": spins,
            "dry": new_dry,
            "earned": int(prof["earned"] or 0),
            "best_plate": best_plate,
            "best_price": best_price,
            "best_rarity": best_rarity,
        }
        return {
            "plate": _plate_view(
                {
                    "id": plate_id,
                    "digits": plate.digits,
                    "letters": plate.letters,
                    "region": plate.region,
                    "rarity": plate.rarity,
                    "condition": plate.condition,
                    "score": plate.score,
                    "price": plate.price,
                }
            ),
            "balance": int(paid["bonus_points"]),
            "profile": self._profile_view(fresh),
            "pity": forced,
            "garage_used": int(used or 0) + 1,
        }

    # ------------------------------------------------------------------ #
    # Продажа
    # ------------------------------------------------------------------ #

    async def sell(self, user_id: int, plate_id: int) -> dict[str, Any]:
        """Продать один номер из гаража: номер помечается проданным, очки идут на баланс."""
        uid = int(user_id)
        pid = int(plate_id or 0)
        async with self.pool.acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "update numbers_plates set sold = true "
                    "where id = $1 and user_id = $2 and sold = false "
                    "returning id, digits, letters, region, rarity, condition, score, price",
                    pid,
                    uid,
                )
                if row is None:
                    raise NumbersError("Номер уже продан или не найден.")
                price = int(row["price"])
                paid = await con.fetchrow(
                    "update players set bonus_points = bonus_points + $2 "
                    "where user_id = $1 returning bonus_points",
                    uid,
                    price,
                )
                await con.execute(
                    "update numbers_profile set earned = earned + $2, "
                    "updated_at = now() where user_id = $1",
                    uid,
                    price,
                )
                await self.db.log_points(
                    uid,
                    price,
                    "numbers_sell",
                    f"продажа номера {numbers.plate_text(row['digits'], row['letters'], row['region'])}",
                    con,
                )
        return {
            "plate": _plate_view(row),
            "balance": int(paid["bonus_points"]) if paid else 0,
            "amount": price,
        }

    async def sell_junk(self, user_id: int) -> dict[str, Any]:
        """Продать все обычные номера из гаража одной кнопкой."""
        uid = int(user_id)
        async with self.pool.acquire() as con:
            async with con.transaction():
                rows = await con.fetch(
                    "update numbers_plates set sold = true "
                    "where user_id = $1 and sold = false and rarity = 'common' "
                    "returning id, price",
                    uid,
                )
                if not rows:
                    raise NumbersError("Обычных номеров в гараже нет.")
                total = sum(int(row["price"]) for row in rows)
                paid = await con.fetchrow(
                    "update players set bonus_points = bonus_points + $2 "
                    "where user_id = $1 returning bonus_points",
                    uid,
                    total,
                )
                await con.execute(
                    "update numbers_profile set earned = earned + $2, "
                    "updated_at = now() where user_id = $1",
                    uid,
                    total,
                )
                await self.db.log_points(
                    uid,
                    total,
                    "numbers_sell",
                    f"продажа обычных номеров ×{len(rows)}",
                    con,
                )
        return {
            "sold": len(rows),
            "amount": total,
            "balance": int(paid["bonus_points"]) if paid else 0,
        }
