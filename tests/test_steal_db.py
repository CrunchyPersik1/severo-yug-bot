"""«Укради яйцо»: интеграционные тесты на живом Postgres.

Локально пропускаются (нет TEST_DATABASE_URL), в CI поднимается
сервис-контейнер. Проверяют именно SQL: схему, доход, кражу, вывод карт.
"""

from __future__ import annotations

import asyncio
import os
import time

import pytest

from app import steal
from app.cards import card_rows
from app.db import Database
from app.steal_repo import CARRIERS, StealError, StealRepo

DSN = os.getenv("TEST_DATABASE_URL")
UID = 900_777

pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL не задан")


def run(coro):
    return asyncio.run(coro)


async def fresh() -> tuple[Database, StealRepo]:
    db = Database(DSN or "")
    await db.connect()
    await db.init_schema()
    await db.upsert_cards(card_rows())
    await db.ensure_player(UID, "steal_test", "Тест")
    return db, StealRepo(db)


async def cleanup(db: Database) -> None:
    CARRIERS.pop(UID, None)
    async with db.pool.acquire() as con:
        await con.execute("delete from steal_cards where user_id = $1", UID)
        await con.execute("delete from steal_eggs where user_id = $1", UID)
        await con.execute("delete from steal_pets where user_id = $1", UID)
        await con.execute("delete from steal_profile where user_id = $1", UID)
        await con.execute("delete from players where user_id = $1", UID)
    await db.close()


def test_profile_and_state():
    async def scenario():
        db, repo = await fresh()
        try:
            await repo.ensure(UID)
            state = await repo.state(UID)
            assert state["me"]["speed"] == 1
            assert state["me"]["level"] == 1
            assert state["me"]["slots"] == 10
            assert state["me"]["coins"] == 0
            assert len(state["world"]["nests"]) == len(steal.ZONES)
            # в каждом гнезде — яйца со своими приметами
            assert all(
                len(eggs) == steal.NEST_EGGS
                for eggs in state["world"]["nest_eggs"].values()
            )
            assert state["cfg"]["zones"][7]["need"] == 2_500_000_000
        finally:
            await cleanup(db)

    run(scenario())


def test_take_place_and_hatch():
    async def scenario():
        db, repo = await fresh()
        try:
            await repo.ensure(UID)
            taken = await repo.take(UID, 1)
            assert taken["ok"] and taken["zone"] == 1
            # телепорт на ферму сервер не принимает
            with pytest.raises(StealError):
                await repo.place(UID)
            # делаем вид, что игрок честно добежал
            CARRIERS[UID]["at"] -= 60
            placed = await repo.place(UID)
            assert placed["ok"]

            state = await repo.state(UID)
            assert len(state["eggs"]) == 1
            assert state["me"]["stolen"] == 1

            async with db.pool.acquire() as con:
                await con.execute(
                    "update steal_eggs set hatch_at = now() - interval '1 second' "
                    "where user_id = $1",
                    UID,
                )
            born = await repo.hatch(UID)
            assert len(born) == 1
            assert born[0]["zone"] == 1

            state = await repo.state(UID)
            assert len(state["cards"]) == 1
            assert state["cards"][0]["income"] > 0
        finally:
            await cleanup(db)

    run(scenario())


def test_egg_keeps_its_size_and_glow_through_the_farm():
    """Размер и свечение яйца из гнезда переезжают на карту и в доход."""

    async def scenario():
        db, repo = await fresh()
        try:
            await repo.ensure(UID)
            # Ставим в первое гнездо предсказуемый набор примет.
            async with db.pool.acquire() as con:
                await con.execute(
                    "update steal_world set nests = $2::jsonb where server_id = 1",
                    {
                        "1": [
                            {"s": "huge", "g": "rainbow", "x": 0},
                            {"s": "tiny", "g": "none", "x": 0},
                            {"s": "medium", "g": "gold", "x": 0},
                            {"s": "medium", "g": "none", "x": 0},
                            {"s": "medium", "g": "none", "x": 0},
                        ]
                    },
                )
            # Вор выбирает конкретное яйцо — нулевое, огромное радужное.
            taken = await repo.take(UID, 1, 0)
            assert taken["size"] == "huge"
            assert taken["glow"] == "rainbow"
            assert taken["index"] == 0
            CARRIERS[UID]["at"] -= 600
            await repo.place(UID)

            state = await repo.state(UID)
            assert len(state["world"]["nests"]["1"]) == 4
            assert state["eggs"][0]["size"] == "huge"
            assert state["eggs"][0]["glow"] == "rainbow"

            async with db.pool.acquire() as con:
                await con.execute(
                    "update steal_eggs set hatch_at = now() - interval '1 second' "
                    "where user_id = $1",
                    UID,
                )
            born = await repo.hatch(UID)
            assert born[0]["size"] == "huge"
            assert born[0]["glow"] == "rainbow"

            state = await repo.state(UID)
            card = state["cards"][0]
            assert card["size"] == "huge"
            assert card["glow"] == "rainbow"
            # доход = база зоны × 3.2 (огромное) × 10 (радуга)
            base = steal.income_for(steal.zone(1).rarity)
            assert card["income"] == pytest.approx(base * 3.2 * 10)
        finally:
            await cleanup(db)

    run(scenario())


def test_treadmill_and_withdraw():
    async def scenario():
        db, repo = await fresh()
        try:
            await repo.ensure(UID)
            with pytest.raises(StealError):
                await repo.treadmill(UID)

            async with db.pool.acquire() as con:
                await con.execute(
                    "update steal_profile set coins = 100000 where user_id = $1", UID
                )
            up = await repo.treadmill(UID)
            assert up["level"] == 2 and up["speed"] == 2

            # карта на ферме → в коллекцию
            async with db.pool.acquire() as con:
                row = await con.fetchrow(
                    "insert into steal_cards (user_id, card_id, zone) "
                    "values ($1, 'd_garaev', 1) returning id",
                    UID,
                )
            moved = await repo.withdraw(UID, [int(row["id"])])
            assert moved["cards"] == ["d_garaev"]
            assert moved["left"] == 4
            collection = await db.get_collection(UID)
            assert collection.get("d_garaev") == 1

            # лимит 5 в сутки
            async with db.pool.acquire() as con:
                await con.execute(
                    "update steal_profile set withdraw_n = 5, withdraw_day = current_date "
                    "where user_id = $1",
                    UID,
                )
            with pytest.raises(StealError):
                await repo.withdraw(UID, [1])
        finally:
            await cleanup(db)

    run(scenario())


def test_night_closes_zones_and_refills():
    async def scenario():
        db, repo = await fresh()
        try:
            await repo.ensure(UID)
            # сдвигаем ключ ночи, чтобы сработало пополнение
            async with db.pool.acquire() as con:
                await con.execute(
                    "update steal_world set night_key = 0, supers_key = 0 "
                    "where server_id = 1"
                )
            state = await repo.state(UID)
            assert all(
                count == 5 for count in state["world"]["nests"].values()
            )
        finally:
            await cleanup(db)

    run(scenario())


def test_carrier_expires_and_egg_returns():
    async def scenario():
        db, repo = await fresh()
        try:
            await repo.ensure(UID)
            await repo.take(UID, 1)
            CARRIERS[UID]["at"] = time.time() - 1000
            state = await repo.state(UID)
            assert state["me"]["carrying"] is None
            assert UID not in CARRIERS
        finally:
            await cleanup(db)

    run(scenario())
