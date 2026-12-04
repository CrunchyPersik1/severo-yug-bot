"""Магазин: то, что продаёт сама игра — учителя, наборы и аксессуары.

Цены считаются ТОЛЬКО на сервере: с клиента приходит лишь sku, иначе
любой мог бы купить учителя за один балл.
"""

from __future__ import annotations

import json

import logging
import random
from dataclasses import dataclass
from datetime import date
from typing import Any

import asyncpg

from . import levels as levels_mod
from .cards import CARDS, SECRET_CARD_IDS, get_card
from .db import Database
from .items import ACCESSORIES, Item
from .market import market_price
from . import themes as themes_mod
from .market_repo import MarketRepo

log = logging.getLogger(__name__)

PACK_AUTUMN_SKU = "pack:autumn"
PACK_AUTUMN_PRICE = 200_000
PACK_AUTUMN_CARDS: tuple[str, ...] = ("misya", "misha")
PACK_AUTUMN_ACCESSORY = 1  # Сердечко

ACCESSORY_PRICE = 60_000

# Учителя в магазине меняются каждый день: шесть случайных из каталога.
# Купить конкретного «по заказу» нельзя — витрина дня она и есть витрина дня.
TEACHERS_PER_DAY = 6


def teachers_of_day(day: date | None = None) -> list:
    # Учителя убраны из игры: витрина пустая, но функция остаётся —
    # её дергает магазин и старые тесты.
    return []


def _teachers_legacy(day: date | None = None) -> list:
    day = day or date.today()
    pool = [
        card
        for card in CARDS
        if card.rarity == "teacher" and card.card_id not in SECRET_CARD_IDS
    ]
    rng = random.Random(int(day.toordinal()))
    return rng.sample(pool, k=min(TEACHERS_PER_DAY, len(pool)))


class ShopError(Exception):
    """Ошибку можно показать игроку."""


CASE_D_SKU = "case_d"
CASE_ULTRA_SKU = "case_ultra"
CASE_ULTRA_PRICE = 15_000


@dataclass(frozen=True)
class ShopEntry:
    sku: str
    kind: str  # card | pack | accessory | case_d
    title: str
    subtitle: str
    price: int
    payload: dict[str, Any]


def accessory_item(item_id: int) -> Item:
    for item in ACCESSORIES:
        if item.id == item_id:
            return item
    raise ShopError(f"Аксессуара {item_id} нет.")


def catalog(day: date | None = None) -> list[ShopEntry]:
    """Ассортимент магазина. Учителя — только сегодняшние, по цене."""
    entries: list[ShopEntry] = []
    for card in teachers_of_day(day):
        entries.append(
            ShopEntry(
                sku=f"card:{card.card_id}",
                kind="card",
                title=card.display_name,
                subtitle=(
                    f"{card.description} · {card.ability.name}"
                    if card.description
                    else card.ability.name
                ),
                price=market_price(card),
                payload={"card_id": card.card_id},
            )
        )
    entries.sort(key=lambda entry: entry.price)

    pack_names = " + ".join(get_card(cid).display_name for cid in PACK_AUTUMN_CARDS)
    entries.append(
        ShopEntry(
            sku=PACK_AUTUMN_SKU,
            kind="pack",
            title="Осенний набор",
            subtitle=f"{pack_names} и Сердечко для Миши",
            price=PACK_AUTUMN_PRICE,
            payload={
                "cards": list(PACK_AUTUMN_CARDS),
                "accessory": PACK_AUTUMN_ACCESSORY,
            },
        )
    )

    # Кейс новой коллекции «7Д». VIP-подписчику цена ниже на 100 000.
    entries.append(
        ShopEntry(
            sku=CASE_D_SKU,
            kind="case_d",
            title="Кейс «7Д класс»",
            subtitle="27 карт второго класса · VIP — 250 000",
            price=350_000,
            payload={},
        )
    )

    # Кейс «Ультра»: дорогой, внутри две ультры и пустота.
    entries.append(
        ShopEntry(
            sku=CASE_ULTRA_SKU,
            kind="case_ultra",
            title="Кейс «Ультра»",
            subtitle="0.01% ультра · Садыков или Лера",
            price=CASE_ULTRA_PRICE,
            payload={},
        )
    )

    # Оружейные кейсы подземелья: платим очки, получаем ствол в сумку героя.
    from . import dungeon_case as wcase_mod

    for case in wcase_mod.CASES:
        entries.append(
            ShopEntry(
                sku=case["sku"],
                kind="weapon_case",
                title=case["title"],
                subtitle=case["subtitle"],
                price=case["price"],
                payload={"bonus": case["bonus"]},
            )
        )

    for item in ACCESSORIES:
        entries.append(
            ShopEntry(
                sku=f"acc:{item.id}",
                kind="accessory",
                title=item.name,
                subtitle=item.summary,
                price=ACCESSORY_PRICE,
                payload={"item_id": item.id},
            )
        )

    for theme in themes_mod.shop_entries():
        entries.append(
            ShopEntry(
                sku=f"theme:{theme.id}",
                kind="theme",
                title=f"Стиль «{theme.name}»",
                subtitle="Меняет оформление всех мини-аппок",
                price=theme.price,
                payload={"theme_id": theme.id},
            )
        )
    return entries


def find(sku: str, day: date | None = None) -> ShopEntry:
    for entry in catalog(day):
        if entry.sku == sku:
            return entry
    raise ShopError("Такого товара нет в магазине (учителя меняются каждый день).")


class ShopRepo:
    def __init__(self, db: Database, market: MarketRepo) -> None:
        self.db = db
        self.market = market

    @property
    def pool(self) -> asyncpg.Pool:
        return self.db._p()

    async def balance(self, user_id: int) -> int:
        return await self.market.balance(user_id)

    async def my_accessories(self, user_id: int) -> list[dict[str, Any]]:
        async with self.pool.acquire() as con:
            rows = await con.fetch(
                "select id, item_id, card_id from accessories "
                "where user_id = $1 order by id",
                user_id,
            )
        out = []
        for row in rows:
            item = accessory_item(int(row["item_id"]))
            out.append(
                {
                    "id": int(row["id"]),
                    "item_id": item.id,
                    "name": item.name,
                    "summary": item.summary,
                    "card_id": row["card_id"],
                }
            )
        return out

    async def buy(self, user_id: int, sku: str) -> dict[str, Any]:
        """Покупка. Цена берётся из каталога, а не из запроса."""
        entry = find(sku)
        # Кейс «7Д класс» VIP-подписчику дешевле: 350 000 -> 250 000.
        price = entry.price
        if entry.kind == "case_d":
            async with self.pool.acquire() as con:
                vip = await con.fetchval(
                    "select 1 from players where user_id = $1 "
                    "and vip_until is not null and vip_until > now()",
                    user_id,
                )
            if vip:
                price = entry.price - 100_000
        async with self.pool.acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    """
                    update players set bonus_points = bonus_points - $2
                     where user_id = $1 and bonus_points >= $2
                    returning bonus_points
                    """,
                    user_id,
                    price,
                )
                if row is None:
                    balance = await con.fetchval(
                        "select coalesce(bonus_points, 0) from players where user_id = $1",
                        user_id,
                    )
                    raise ShopError(
                        f"Не хватает очков: нужно {price}, "
                        f"у тебя {int(balance or 0)}."
                    )
                if entry.kind == "case_d":
                    await con.execute(
                        "insert into cases (user_id, source) values ($1, 'case_d')",
                        user_id,
                    )
                    granted = ["кейс «7Д класс»"]
                elif entry.kind == "weapon_case":
                    granted = [
                        await self._grant_weapon_case(con, user_id, entry)
                    ]
                elif entry.kind == "case_ultra":
                    await con.execute(
                        "insert into cases (user_id, source) values ($1, 'ultra')",
                        user_id,
                    )
                    granted = ["кейс «Ультра»"]
                else:
                    granted = await self._grant(con, user_id, entry)
                await con.execute(
                    "update players set xp = xp + $2::integer where user_id = $1",
                    user_id,
                    levels_mod.XP_PURCHASE,
                )
                await con.execute(
                    "insert into shop_log (user_id, sku, price) values ($1, $2, $3)",
                    user_id,
                    entry.sku,
                    entry.price,
                )
        log.info("Игрок %s купил %s за %s", user_id, entry.sku, entry.price)
        return {
            "entry": entry,
            "balance": int(row["bonus_points"]),
            "granted": granted,
        }

    async def _grant_weapon_case(
        self, con: asyncpg.Connection, user_id: int, entry: ShopEntry
    ) -> str:
        """Кейс оружия: ролл по уровню героя, ствол в сумку, надеть если сильнее."""
        from . import dungeon_case as wcase_mod

        hero = await con.fetchrow(
            "select level, weapon, bag from dungeon_hero where user_id = $1",
            user_id,
        )
        level = int(hero["level"] or 1) if hero else 1
        weapon = wcase_mod.roll(level, int(entry.payload.get("bonus") or 0))
        # bag из jsonb приходит строкой: list("["sword…") разобрал бы её по буквам
        raw_bag = hero["bag"] if hero else None
        if isinstance(raw_bag, str):
            try:
                bag = list(json.loads(raw_bag or "[]"))
            except ValueError:
                bag = []
        else:
            bag = list(raw_bag or [])
        current = str(hero["weapon"]) if hero and hero["weapon"] else ""
        if weapon["id"] not in bag:
            bag.append(weapon["id"])
        equipped = current
        old = wcase_mod.stats(current) if current else None
        if old is None or int(weapon["dmg"]) > int(old["dmg"]):
            equipped = weapon["id"]
        await con.execute(
            """
            insert into dungeon_hero (user_id, weapon, bag)
            values ($1, $2, $3::jsonb)
            on conflict (user_id) do update
               set weapon = excluded.weapon, bag = excluded.bag
            """,
            user_id,
            equipped,
            json.dumps(bag),
        )
        return (
            f"{weapon['name']} (урон {weapon['dmg']}, "
            f"дальн. {weapon['range']})"
        )

    async def _grant(
        self, con: asyncpg.Connection, user_id: int, entry: ShopEntry
    ) -> list[str]:
        granted: list[str] = []
        if entry.kind == "card":
            card_id = str(entry.payload["card_id"])
            await self._add_card(con, user_id, card_id)
            granted.append(get_card(card_id).display_name)
        elif entry.kind == "pack":
            for card_id in entry.payload["cards"]:
                await self._add_card(con, user_id, str(card_id))
                granted.append(get_card(str(card_id)).display_name)
            item_id = int(entry.payload["accessory"])
            await self._add_accessory(con, user_id, item_id)
            granted.append(accessory_item(item_id).name)
        elif entry.kind == "theme":
            theme_id = str(entry.payload["theme_id"])
            theme = themes_mod.get(theme_id)
            await con.execute(
                "insert into player_themes (user_id, theme_id) values ($1, $2) "
                "on conflict do nothing",
                user_id,
                theme_id,
            )
            # сразу включаем — купил, значит хочет видеть
            await con.execute(
                "update players set theme = $2 where user_id = $1", user_id, theme_id
            )
            granted.append(f"стиль «{theme.name}»")
        else:
            item_id = int(entry.payload["item_id"])
            await self._add_accessory(con, user_id, item_id)
            granted.append(accessory_item(item_id).name)
        return granted

    @staticmethod
    async def _add_card(con: asyncpg.Connection, user_id: int, card_id: str) -> None:
        """Кладёт карту в коллекцию БЕЗ начисления очков — за неё уже заплачено."""
        await con.execute(
            """
            insert into collection (user_id, card_id, count) values ($1, $2, 1)
            on conflict (user_id, card_id) do update set count = collection.count + 1
            """,
            user_id,
            card_id,
        )

    @staticmethod
    async def _add_accessory(con: asyncpg.Connection, user_id: int, item_id: int) -> None:
        await con.execute(
            "insert into accessories (user_id, item_id) values ($1, $2)",
            user_id,
            int(item_id),
        )
