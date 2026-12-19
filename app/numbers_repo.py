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

from . import numbers, numbers_upgrades

log = logging.getLogger(__name__)


class NumbersError(Exception):
    """Ошибка, которую можно показать игроку."""


# ошибки покупки улучшений — тот же публичный тип, что и у круток
UpgradeError = numbers_upgrades.UpgradeError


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
    def _profile_view(prof: dict[str, Any], mods: dict[str, Any] | None = None) -> dict[str, Any]:
        dry = int(prof.get("dry") or 0)
        mods = mods or {}
        threshold = max(3, numbers.PITY_AFTER - int(mods.get("pity_reduction", 0)))
        return {
            "spins": int(prof.get("spins") or 0),
            "dry": dry,
            "earned": int(prof.get("earned") or 0),
            "best_plate": prof.get("best_plate"),
            "best_price": int(prof.get("best_price") or 0),
            "best_rarity": prof.get("best_rarity"),
            "pity_left": max(0, threshold - dry),
            "auto_enabled": bool(prof.get("auto_enabled")),
            "auto_sell": str(prof.get("auto_sell") or ""),
        }

    async def _profile(self, con: asyncpg.Connection, user_id: int) -> dict[str, Any]:
        row = await con.fetchrow(
            "select spins, dry, earned, best_plate, best_price, best_rarity, "
            "auto_enabled, auto_sell from numbers_profile where user_id = $1",
            int(user_id),
        )
        return dict(row) if row is not None else {}

    async def _upgrades(self, con: asyncpg.Connection, uid: int) -> dict[str, int]:
        rows = await con.fetch(
            "select upgrade_id, level from numbers_upgrades where user_id = $1",
            uid,
        )
        return {str(row["upgrade_id"]): int(row["level"]) for row in rows}

    async def state(self, user_id: int) -> dict[str, Any]:
        """Что показать странице: баланс, гараж, профиль и правила."""
        uid = int(user_id)
        async with self.pool.acquire() as con:
            prof = await self._profile(con, uid)
            owned = await self._upgrades(con, uid)
            mods = numbers_upgrades.effects(owned)
            slots = numbers.GARAGE_SLOTS + int(mods["garage_slots"])
            rows = await con.fetch(
                "select id, digits, letters, region, rarity, condition, score, price "
                "from numbers_plates where user_id = $1 and sold = false "
                "order by price desc, id desc limit $2",
                uid,
                slots,
            )
            points = await con.fetchval(
                "select coalesce(bonus_points, 0) from players where user_id = $1",
                uid,
            )
        plates = [_plate_view(row) for row in rows]
        return {
            "points": int(points or 0),
            "plates": plates,
            "slots": slots,
            "profile": self._profile_view(prof, mods),
            "mods": mods,
            "owned": owned,
            "tree": numbers_upgrades.tree_state(owned, int(points or 0)),
            "config": numbers.config(),
        }

    # ------------------------------------------------------------------ #
    # Крутка
    # ------------------------------------------------------------------ #

    @staticmethod
    def _sale_price(price: int, mods: dict[str, Any]) -> int:
        return max(10, int(round(int(price) * (1 + float(mods.get("sell_bonus", 0))))))

    async def spin(self, user_id: int) -> dict[str, Any]:
        """Списать очки и выдать один или несколько номеров.

        Количество круток, бонусы к красоте, порог гарантии и авто-слив
        зависят от купленного дерева улучшений. Всё в одной транзакции.
        """
        uid = int(user_id)
        async with self.pool.acquire() as con:
            async with con.transaction():
                await con.execute(
                    "insert into numbers_profile (user_id) values ($1) "
                    "on conflict (user_id) do nothing",
                    uid,
                )
                prof = await con.fetchrow(
                    "select spins, dry, earned, best_plate, best_price, best_rarity, "
                    "auto_enabled, auto_sell from numbers_profile "
                    "where user_id = $1 for update",
                    uid,
                )
                owned = await self._upgrades(con, uid)
                mods = numbers_upgrades.effects(owned)
                slots = numbers.GARAGE_SLOTS + int(mods["garage_slots"])
                count = max(1, int(mods["spins_per_click"]))
                used = int(await con.fetchval(
                    "select count(*) from numbers_plates "
                    "where user_id = $1 and sold = false",
                    uid,
                ) or 0)
                auto_sell = {
                    item.strip() for item in str(prof.get("auto_sell") or "").split(",")
                    if item.strip()
                }
                if not auto_sell and used + count > slots:
                    raise NumbersError(
                        f"Гараж забит ({slots} номеров) — продай что-нибудь ненужное."
                    )
                charge = numbers.SPIN_COST * count
                paid = await con.fetchrow(
                    "update players set bonus_points = bonus_points - $2 "
                    "where user_id = $1 and bonus_points >= $2 "
                    "returning bonus_points",
                    uid,
                    charge,
                )
                if paid is None:
                    have = await con.fetchval(
                        "select coalesce(bonus_points, 0) from players where user_id = $1",
                        uid,
                    )
                    raise NumbersError(
                        f"Не хватает очков: крутка стоит {_fmt(charge)}, "
                        f"у тебя {_fmt(int(have or 0))}."
                    )
                dry = int(prof["dry"] or 0)
                threshold = max(3, numbers.PITY_AFTER - int(mods["pity_reduction"]))
                best_price = int(prof["best_price"] or 0)
                best_plate = prof["best_plate"]
                best_rarity = prof["best_rarity"]
                earned = int(prof["earned"] or 0)
                views: list[dict[str, Any]] = []
                sold_views: list[dict[str, Any]] = []
                all_views: list[dict[str, Any]] = []
                pity = False
                auto_total = 0
                for _ in range(count):
                    forced = dry >= threshold
                    pity = pity or forced
                    plate = numbers.roll(self.rng, "rare" if forced else None, mods)
                    plate_id = await con.fetchval(
                        "insert into numbers_plates "
                        "(user_id, plate, digits, letters, region, rarity, condition, score, price) "
                        "values ($1, $2, $3, $4, $5, $6, $7, $8, $9) returning id",
                        uid, plate.text, plate.digits, plate.letters, plate.region,
                        plate.rarity, plate.condition, plate.score, plate.price,
                    )
                    view = _plate_view({
                        "id": plate_id, "digits": plate.digits, "letters": plate.letters,
                        "region": plate.region, "rarity": plate.rarity,
                        "condition": plate.condition, "score": plate.score,
                        "price": plate.price,
                    })
                    dry = 0 if plate.rarity != "common" else dry + 1
                    if plate.price > best_price:
                        best_price = plate.price
                        best_plate = plate.text
                        best_rarity = plate.rarity
                    if plate.rarity in auto_sell:
                        amount = self._sale_price(plate.price, mods)
                        await con.execute(
                            "update numbers_plates set sold = true where id = $1",
                            plate_id,
                        )
                        auto_total += amount
                        earned += amount
                        sold_views.append({**view, "sold": True, "sale": amount})
                        all_views.append(sold_views[-1])
                    else:
                        views.append(view)
                        all_views.append(view)
                # если авто-режим включён, а гараж переполнен — сливаем самые
                # дешёвые из свежих номеров, чтобы не терять редкие находки
                excess = used + len(views) - slots
                if excess > 0:
                    views.sort(key=lambda item: item["price"])
                    for view in views[:excess]:
                        await con.execute(
                            "update numbers_plates set sold = true where id = $1",
                            view["id"],
                        )
                        amount = self._sale_price(view["price"], mods)
                        auto_total += amount
                        earned += amount
                        sold_views.append({**view, "sold": True, "sale": amount})
                        all_views = [item for item in all_views if item["id"] != view["id"]]
                        all_views.append(sold_views[-1])
                    views = views[excess:]
                spins = int(prof["spins"] or 0) + count
                if auto_total:
                    await con.execute(
                        "update players set bonus_points = bonus_points + $2 "
                        "where user_id = $1",
                        uid, auto_total,
                    )
                await con.execute(
                    "update numbers_profile set spins = $2, dry = $3, earned = $4, "
                    "best_plate = $5, best_price = $6, best_rarity = $7, "
                    "updated_at = now() where user_id = $1",
                    uid, spins, dry, earned,
                    best_plate, best_price, best_rarity,
                )
                await self.db.log_points(
                    uid, -charge, "numbers_spin",
                    f"крутка номеров ×{count}", con,
                )
                if auto_total:
                    await self.db.log_points(
                        uid, auto_total, "numbers_sell",
                        f"автопродажа номеров ×{len(sold_views)}", con,
                    )
        fresh = {
            "spins": spins, "dry": dry, "earned": earned,
            "best_plate": best_plate, "best_price": best_price,
            "best_rarity": best_rarity,
            "auto_enabled": bool(prof.get("auto_enabled")),
            "auto_sell": str(prof.get("auto_sell") or ""),
        }
        return {
            "plate": views[-1] if views else (sold_views[-1] if sold_views else None),
            "plates": views,
            "sold": sold_views,
            "all_plates": all_views,
            "balance": int(paid["bonus_points"]) + auto_total,
            "profile": self._profile_view(fresh, mods),
            "pity": pity,
            "garage_used": used + len(views),
            "slots": slots,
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
                owned = await self._upgrades(con, uid)
                mods = numbers_upgrades.effects(owned)
                price = self._sale_price(int(row["price"]), mods)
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
                owned = await self._upgrades(con, uid)
                mods = numbers_upgrades.effects(owned)
                total = sum(self._sale_price(int(row["price"]), mods) for row in rows)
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

    # ------------------------------------------------------------------ #
    # Дерево улучшений и авто-режим
    # ------------------------------------------------------------------ #

    async def buy_upgrade(self, user_id: int, upgrade_id: str) -> dict[str, Any]:
        """Купить узел дерева: очки списываются, эффект применяется сразу."""
        uid = int(user_id)
        async with self.pool.acquire() as con:
            async with con.transaction():
                await con.execute(
                    "insert into numbers_profile (user_id) values ($1) "
                    "on conflict (user_id) do nothing",
                    uid,
                )
                owned = await self._upgrades(con, uid)
                have = int(await con.fetchval(
                    "select coalesce(bonus_points, 0) from players where user_id = $1",
                    uid,
                ) or 0)
                levels, cost = numbers_upgrades.purchase(owned, upgrade_id, have)
                paid = await con.fetchrow(
                    "update players set bonus_points = bonus_points - $2 "
                    "where user_id = $1 and bonus_points >= $2 returning bonus_points",
                    uid, cost,
                )
                if paid is None:
                    raise UpgradeError("Не хватает очков на улучшение.")
                await con.execute(
                    "insert into numbers_upgrades (user_id, upgrade_id, level) "
                    "values ($1, $2, $3) on conflict (user_id, upgrade_id) "
                    "do update set level = $3, bought_at = now()",
                    uid, upgrade_id, levels[upgrade_id],
                )
                await self.db.log_points(
                    uid, -cost, "numbers_upgrade",
                    f"улучшение «{numbers_upgrades.UPGRADES[upgrade_id].title}»",
                    con,
                )
        mods = numbers_upgrades.effects(levels)
        return {
            "balance": int(paid["bonus_points"]),
            "owned": levels,
            "mods": mods,
            "slots": numbers.GARAGE_SLOTS + int(mods["garage_slots"]),
            "tree": numbers_upgrades.tree_state(levels, int(paid["bonus_points"])),
        }

    async def set_auto(self, user_id: int, enabled: bool,
                       sell: list[str] | None) -> dict[str, Any]:
        """Включить автопрокрут и выбрать редкости для авто-слива."""
        uid = int(user_id)
        clean = sorted({
            str(item).strip() for item in (sell or [])
            if str(item).strip() in numbers.RARITY_ORDER
        })
        async with self.pool.acquire() as con:
            async with con.transaction():
                owned = await self._upgrades(con, uid)
                mods = numbers_upgrades.effects(owned)
                if enabled and not mods["auto_unlock"]:
                    raise UpgradeError("Сначала купи улучшение «Автопрокрут».")
                if clean and not mods["autosell_unlock"]:
                    raise UpgradeError("Сначала купи улучшение «Автопродажа».")
                await con.execute(
                    "insert into numbers_profile (user_id) values ($1) "
                    "on conflict (user_id) do nothing",
                    uid,
                )
                await con.execute(
                    "update numbers_profile set auto_enabled = $2, auto_sell = $3, "
                    "updated_at = now() where user_id = $1",
                    uid, 1 if enabled else 0, ",".join(clean),
                )
        return {
            "auto_enabled": bool(enabled),
            "auto_sell": clean,
        }
