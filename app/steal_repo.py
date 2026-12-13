"""«Укради яйцо»: слой базы и состояние мира.

Правила и числа живут в app/steal.py, здесь только Postgres и память
процесса. Позиции игроков в базу не пишем — как в подземелье, это реестр
в памяти (один воркер), база в горячем пути не участвует.
"""

from __future__ import annotations

import json
import math
import random
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from . import steal
from .cards import CARDS
from .cards_d import CARDS_D
from .gacha import day_key

SERVER_ID = 1

# Все карты режима: обе коллекции вместе, учителя не участвуют.
POOL: dict[str, list[str]] = {}
for _card in tuple(CARDS) + tuple(CARDS_D):
    if _card.rarity == steal.TEACHER_RARITY:
        continue
    POOL.setdefault(_card.rarity, []).append(_card.card_id)

CARD_BY_ID = {card.card_id: card for card in tuple(CARDS) + tuple(CARDS_D)}

# Кто что несёт прямо сейчас: user_id -> {zone, super, at, catch_at, speed}
CARRIERS: dict[int, dict[str, Any]] = {}

# Яйца, которые выпали из рук: лежат на земле и доступны любому.
WORLD_EGGS: dict[int, dict[str, Any]] = {}
WORLD_EGG_TTL = 90.0
WORLD_EGG_NEXT = [1]
# Если вкладку закрыли с яйцом в руках, через две минуты оно вернётся в гнездо.
CARRY_TTL = 120.0
# Позиции для других игроков: user_id -> {x, z, yaw, at, egg}
POSITIONS: dict[int, dict[str, Any]] = {}
POS_TTL = 8.0
# Кого держит капкан или кто получил дубиной: user_id -> когда отпустит
STUCK: dict[int, float] = {}
# Когда последний раз били дубиной: user_id -> timestamp
HITS: dict[int, float] = {}


def _json_obj(raw: Any) -> dict[str, Any]:
    """Приводит jsonb к dict.

    asyncpg без кастомного кодекса отдаёт jsonb строкой, а тестовая
    заглушка — уже словарём. Раньше строчку принимали за пустой объект,
    из-за чего гнёзда и бусты админа сбрасывались на каждом запросе.
    """
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            return {}
    return raw if isinstance(raw, dict) else {}


def _clean_admin(raw: Any) -> dict[str, Any]:
    """Админ-состояние мира: дорожка и два временных буста."""
    data = _json_obj(raw)
    out: dict[str, Any] = {"track": bool(data.get("track"))}
    for key in ("income", "rare"):
        item = data.get(key) if isinstance(data.get(key), dict) else {}
        try:
            until = float(item.get("until") or 0.0)
        except (TypeError, ValueError):
            until = 0.0
        try:
            mult = _num(item.get("mult")) or 1.0
        except (TypeError, ValueError):
            mult = 1.0
        out[key] = {
            "mult": max(1.0, min(100.0, mult)),
            "until": max(0.0, until),
        }
    return out


# Один воркер, состояние в памяти; в базу пишем только изменения.
ADMIN_CACHE: dict[str, Any] | None = None


class StealError(Exception):
    """Понятная игроку ошибка режима."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _num(value: Any) -> float:
    return float(value or 0)


def _dec(value: Any) -> Decimal:
    """Деньги в numeric: int/float переводим в Decimal, иначе на 1e24
    asyncpg пытается отправить bigint и падает на переполнении."""
    return Decimal(str(value))


def _clamp_pos(x: Any, z: Any) -> tuple[float, float]:
    """Границы карты те же, что у клиента (10 зон до z=1530).

    Раньше сервер обрезал позицию до z=400 — из-за этого в дальней зоне
    игрок и выпавшее яйцо «телепортировались» к третьей зоне.
    """
    try:
        px = float(x or 0)
        pz = float(z or 0)
    except (TypeError, ValueError):
        px = pz = 0.0
    half = steal.ZONE_W / 2 - 5.0
    return (
        max(-half, min(half, px)),
        max(-13.0, min(steal.world_end(), pz)),
    )


def roll_card(zone_index: int, rng: random.Random | None = None) -> str:
    rng = rng or random
    rarity = steal.zone(zone_index).rarity
    pool = POOL.get(rarity) or POOL["rare"]
    return rng.choice(pool)


def _norm_nests(raw: Any) -> dict[str, list[dict[str, Any]]]:
    """Гнёзда в памяти: {зона: [яйцо, ...]}.

    В базе раньше лежало просто число яиц (`{"1": 5}`), поэтому старую
    запись дочитываем как пять средних яиц без мутации: иначе после
    обновления гнёзда обнулились бы до ближайшей ночи.
    """
    data = _json_obj(raw)
    out: dict[str, list[dict[str, Any]]] = {}
    for item in steal.ZONES:
        key = str(item.index)
        value = data.get(key, 0)
        eggs: list[dict[str, Any]] = []
        if isinstance(value, list):
            for egg in value[: steal.NEST_EGGS]:
                eggs.append(steal.norm_nest_egg(egg))
        else:
            try:
                count = int(value or 0)
            except (TypeError, ValueError):
                count = 0
            count = max(0, min(steal.NEST_EGGS, count))
            eggs = [
                {"s": steal.DEFAULT_EGG_SIZE, "g": steal.DEFAULT_EGG_GLOW, "x": 0}
                for _ in range(count)
            ]
        out[key] = eggs
    return out


class StealRepo:
    def __init__(self, db: Any) -> None:
        self.db = db

    @property
    def pool(self) -> Any:
        return self.db.pool

    # ------------------------------------------------------------------ #
    # Админ-абьюз: общее состояние мира
    # ------------------------------------------------------------------ #

    @staticmethod
    async def _save_admin(con: Any, state: dict[str, Any]) -> None:
        await con.execute(
            "update steal_world set admin = $2::jsonb, updated_at = now() "
            "where server_id = $1",
            SERVER_ID,
            json.dumps(state),
        )

    async def _admin(self, con: Any) -> dict[str, Any]:
        """Возвращает админ-состояние, просроченные бусты снимает сам."""
        global ADMIN_CACHE
        if ADMIN_CACHE is None:
            row = await con.fetchrow(
                "select admin from steal_world where server_id = $1", SERVER_ID
            )
            raw = dict(row or {}).get("admin")
            ADMIN_CACHE = _clean_admin(raw)
        now = time.time()
        changed = False
        for key in ("income", "rare"):
            if ADMIN_CACHE[key]["until"] and ADMIN_CACHE[key]["until"] <= now:
                ADMIN_CACHE[key] = {"mult": 1.0, "until": 0.0}
                changed = True
        if changed:
            await self._save_admin(con, ADMIN_CACHE)
        return ADMIN_CACHE

    async def admin_status(self) -> dict[str, Any]:
        async with self.pool.acquire() as con:
            state = await self._admin(con)
        return {
            "track": state["track"],
            "income": dict(state["income"]),
            "rare": dict(state["rare"]),
        }

    async def admin_action(
        self, user_id: int, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Действие админа. Права проверяет слой API до вызова сюда."""
        action = str(data.get("action") or "")
        async with self.pool.acquire() as con:
            state = await self._admin(con)
            if action == "track":
                state["track"] = bool(data.get("on"))
            elif action in ("income", "rare"):
                minutes = max(1, min(1440, int(data.get("minutes") or 10)))
                mult = max(1.0, min(100.0, float(data.get("mult") or 8.0)))
                state[action] = {
                    "mult": mult,
                    "until": time.time() + minutes * 60.0,
                }
            elif action == "reset":
                kind = str(data.get("kind") or "")
                if kind in ("income", "rare"):
                    state[kind] = {"mult": 1.0, "until": 0.0}
                elif kind in ("track", "all"):
                    state["track"] = False
                    if kind == "all":
                        for key in ("income", "rare"):
                            state[key] = {"mult": 1.0, "until": 0.0}
                else:
                    raise StealError("Неизвестный буст")
            elif action == "spawn":
                await self._spawn_admin_egg(con, user_id, data)
            else:
                raise StealError("Неизвестная команда")
            await self._save_admin(con, state)
        return await self.admin_status()

    async def _spawn_admin_egg(
        self, con: Any, user_id: int, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Яйцо любого вида в гнездо, на землю или сразу на ферму."""
        size = steal.egg_size(data.get("size")).id
        glow = steal.egg_glow(data.get("glow")).id
        mutation = str(data.get("mutation") or "") or None
        if mutation and mutation not in steal.MUTATION_BY_ID:
            mutation = None
        super_egg = bool(data.get("super"))
        egg = {"s": size, "g": glow, "x": 1 if super_egg else 0}
        where = str(data.get("where") or "ground")
        zone = max(1, min(steal.MAX_ZONE, int(data.get("zone") or 1)))

        if where == "nest":
            world = await self._world(con)
            eggs = list(world["nests"].get(str(zone)) or [])
            if len(eggs) >= steal.NEST_EGGS:
                eggs.pop(0)  # админ кладёт своё яйцо поверх oldest
            eggs.append(egg)
            world["nests"][str(zone)] = eggs
            supers = world["supers"]
            if super_egg:
                supers[str(zone)] = True
            else:
                supers.pop(str(zone), None)
            await con.execute(
                "update steal_world set nests = $2::jsonb, supers = $3::jsonb, "
                "updated_at = now() where server_id = $1",
                SERVER_ID,
                json.dumps(world["nests"]),
                json.dumps(supers),
            )
            return {"where": "nest", "zone": zone, "egg": egg}

        if where == "farm":
            profile = await self.ensure(user_id)
            cards = await self._cards(con, user_id)
            await self._accrue(con, profile, cards, await self._pets(con, user_id))
            used = await con.fetchval(
                "select count(*) from steal_eggs "
                "where user_id = $1 and status = 'hatching'",
                user_id,
            )
            if int(used) >= steal.EGG_SLOTS:
                raise StealError("Все места на ферме заняты")
            delay = 0 if data.get("instant") else steal.hatch_seconds(
                zone, super_egg, size
            )
            await con.execute(
                "insert into steal_eggs "
                "(user_id, zone, is_super, mutation, size, glow, hatch_at) "
                "values ($1, $2, $3, $4, $5, $6, now() + $7 * interval '1 second')",
                user_id,
                zone,
                super_egg,
                mutation,
                size,
                glow,
                delay,
            )
            return {"where": "farm", "zone": zone, "egg": egg, "hatch": delay}

        x = max(-steal.ZONE_W / 2.0, min(steal.ZONE_W / 2.0, float(data.get("x") or 0.0)))
        z = max(0.0, min(steal.world_end(), float(data.get("z") or 0.0)))
        WORLD_EGG_NEXT[0] += 1
        egg_id = WORLD_EGG_NEXT[0]
        WORLD_EGGS[egg_id] = {
            "id": egg_id,
            "zone": steal.zone_at_z(z),
            "super": super_egg,
            "mutation": mutation,
            "size": size,
            "glow": glow,
            "x": x,
            "z": z,
            "until": time.time() + steal.ADMIN_EGG_TTL,
            "admin": True,
        }
        return {"where": "ground", "zone": steal.zone_at_z(z), "egg": egg}

    # ------------------------------------------------------------------ #
    # Профиль
    # ------------------------------------------------------------------ #

    async def ensure(self, user_id: int) -> dict[str, Any]:
        async with self.pool.acquire() as con:
            await con.execute(
                "insert into steal_profile (user_id) values ($1) "
                "on conflict (user_id) do nothing",
                int(user_id),
            )
            row = await con.fetchrow(
                "select * from steal_profile where user_id = $1", int(user_id)
            )
        return dict(row)

    async def _save(self, con: Any, user_id: int, **fields: Any) -> None:
        if not fields:
            return
        keys = list(fields)
        sets = ", ".join(f"{key} = ${i + 2}" for i, key in enumerate(keys))
        await con.execute(
            f"update steal_profile set {sets} where user_id = $1",
            int(user_id),
            *[fields[key] for key in keys],
        )

    # ------------------------------------------------------------------ #
    # Доход
    # ------------------------------------------------------------------ #

    async def _cards(self, con: Any, user_id: int) -> list[dict[str, Any]]:
        rows = await con.fetch(
            "select * from steal_cards where user_id = $1 order by id", int(user_id)
        )
        return [dict(row) for row in rows]

    async def _pets(self, con: Any, user_id: int) -> list[dict[str, Any]]:
        rows = await con.fetch(
            "select * from steal_pets where user_id = $1 order by id", int(user_id)
        )
        return [dict(row) for row in rows]

    def _card_income(self, row: dict[str, Any]) -> float:
        card = CARD_BY_ID.get(str(row["card_id"]))
        if card is None:
            return 0.0
        base = steal.income_for(card.rarity)
        mult = steal.mutation_multiplier(row.get("mutation"))
        # Размер и свечение яйца переезжают на карту при вылуплении.
        mult *= steal.egg_size(row.get("size")).income
        mult *= steal.egg_glow(row.get("glow")).income
        return base * mult * (1.0 + _num(row.get("up_income")))

    def _speed(self, profile: dict[str, Any], cards: list[dict[str, Any]]) -> int:
        base = steal.speed_at(int(profile["speed_level"]))
        trained = _num(profile.get("trained"))
        bonus = sum(steal.mutation_speed_bonus(row.get("mutation")) for row in cards)
        bonus += sum(_num(row.get("up_speed")) for row in cards)
        return max(1, int(round((base + trained) * (1.0 + bonus))))

    def _train_rate(self, profile: dict[str, Any]) -> float:
        """Сколько скорости в секунду даёт текущая дорожка.

        Первый уровень — 1 за 0.2 с, дальше каждая покупка удваивает:
        2, 4, 8 за те же 0.2 секунды. Потолка нет — кто стоит, тот и бежит.
        """
        return steal.TRAIN_PER_SECOND * (2 ** (int(profile["speed_level"]) - 1))

    async def _accrue(self, con: Any, profile: dict[str, Any], cards, pets) -> float:
        """Начисляет монеты за время с прошлого визита (не больше 3 суток)."""
        now = _now()
        tick_at = profile["tick_at"] or now
        delta = (now - tick_at).total_seconds()
        delta = max(0.0, min(3 * 24 * 3600, delta))
        per_second = sum(self._card_income(row) for row in cards)
        per_second += sum(_num(row["income"]) for row in pets if row["equipped"])
        # Админский буст дохода действует и на офлайн-начисление.
        per_second *= (await self._admin(con))["income"]["mult"]
        coins = _num(profile["coins"]) + per_second * delta
        await self._save(con, int(profile["user_id"]), coins=_dec(round(coins, 3)), tick_at=now)
        profile["coins"] = coins
        profile["tick_at"] = now
        return per_second

    async def _daily(self, profile: dict[str, Any], cards) -> None:
        """Суточные награды прокачанных мутаций: очки, кейсы, кристаллы.

        Пулер маленький (5 соединений), поэтому награды выдаём ПОСЛЕ того,
        как отпустили своё соединение: иначе два запроса на игрока съедают
        весь пул и всё встаёт.
        """
        today = day_key()
        if profile.get("grant_day") == today:
            return
        points = sum(int(row.get("up_points") or 0) for row in cards)
        cases = sum(int(row.get("up_cases") or 0) for row in cards)
        gems = sum(int(row.get("up_gems") or 0) for row in cards)
        async with self.pool.acquire() as con:
            claimed = await con.fetchval(
                "update steal_profile set grant_day = $2 "
                "where user_id = $1 and (grant_day is null or grant_day <> $2) "
                "returning 1",
                int(profile["user_id"]),
                today,
            )
        if not claimed:
            return
        profile["grant_day"] = today
        if points:
            await self.db.add_points(
                int(profile["user_id"]), points, "steal_mutation", "мутация карты"
            )
        if cases:
            for _ in range(min(50, cases)):
                await self.db.add_case(int(profile["user_id"]), "steal_mutation")
        if gems:
            await self.db.add_crystals(int(profile["user_id"]), gems)

    # ------------------------------------------------------------------ #
    # Мир: ночь, гнёзда, супер-яйца
    # ------------------------------------------------------------------ #

    async def _world(self, con: Any) -> dict[str, Any]:
        state = steal.night_state()
        row = await con.fetchrow(
            "select * from steal_world where server_id = $1 for update", SERVER_ID
        )
        if row is None:
            await con.execute(
                "insert into steal_world (server_id) values ($1) "
                "on conflict (server_id) do nothing",
                SERVER_ID,
            )
            row = await con.fetchrow(
                "select * from steal_world where server_id = $1 for update", SERVER_ID
            )

        nests = _norm_nests(_json_obj(row["nests"]))
        supers = _json_obj(row["supers"])
        last_supers = _json_obj(row["last_supers"])

        admin = await self._admin(con)
        rare_boost = admin["rare"]["mult"]
        changed = False
        if int(row["night_key"]) != state["key"]:
            # Новая ночь: гнёзда полные, яйца роллятся заново.
            # Админский буст перекашивает ролл в сторону огромных яиц
            # и мутаций — именно под это он и включается.
            nests = {
                str(item.index): steal.nest_eggs_for(item.index, boost=rare_boost)
                for item in steal.ZONES
            }
            supers = {}
            last_supers = {}     # отчёт прошлой ночи больше не нужен
            changed = True
            # Ночь ускоряет вылупление: срезаем 6 минут с каждого яйца.
            await con.execute(
                "update steal_eggs set hatch_at = hatch_at - interval '360 seconds' "
                "where status = 'hatching'"
            )
            # Кто был в зоне с яйцом — теряет его: ночью красть нельзя.
            for carrier_id in list(CARRIERS):
                CARRIERS.pop(carrier_id, None)

        if not state["night"] and int(row["supers_key"]) != state["key"]:
            # Ночь кончилась — разбрасываем 1–3 супер-яйца по зонам.
            # Супер-яйцо не висит над зоной флажком: оно лежит в гнезде
            # конкретным яйцом, и его ещё надо унести.
            count = random.randint(1, 3)
            if rare_boost > 1.0:
                count = min(steal.MAX_ZONE, max(count, int(rare_boost) + 1))
            picked = random.sample([item.index for item in steal.ZONES], count)
            supers = {str(index): True for index in picked}
            last_supers = dict(supers)
            for index in picked:
                eggs = nests.get(str(index)) or []
                if not eggs:
                    continue
                target = random.randrange(len(eggs))
                eggs[target]["x"] = 1
                if eggs[target]["s"] == "tiny":
                    eggs[target]["s"] = steal.DEFAULT_EGG_SIZE
                if eggs[target]["g"] == steal.DEFAULT_EGG_GLOW:
                    eggs[target]["g"] = steal.roll_egg_glow(
                        super_egg=True, boost=rare_boost
                    )
            # запоминаем, что именно выпало этой ночью — для отчёта
            await con.execute(
                "update steal_world set last_supers = $2::jsonb where server_id = $1",
                SERVER_ID,
                json.dumps(supers),
            )
            changed = True

        if changed:
            await con.execute(
                "update steal_world set night_key = $2, supers_key = $3, "
                "nests = $4::jsonb, supers = $5::jsonb, last_supers = $6::jsonb, "
                "updated_at = now() where server_id = $1",
                SERVER_ID,
                state["key"],
                state["key"],
                json.dumps(nests),
                json.dumps(supers),
                json.dumps(last_supers),
            )

        return {"nests": nests, "supers": supers, "last_supers": last_supers, **state}

    async def _take_from_nest(
        self, con: Any, zone_index: int, index: int | None = None
    ) -> dict[str, Any]:
        """Забирает конкретное яйцо из гнезда.

        `index` — номер яйца в гнезде: игрок сам выбирает, какое унести.
        Без номера берём последнее (ближнее к краю) — так старый клиент
        и кнопка «взять» без выбора продолжают работать.
        """
        world = await self._world(con)
        nests = world["nests"]
        eggs = list(nests.get(str(zone_index)) or [])
        if not eggs:
            raise StealError("Гнездо пустое — жди ночи")
        if index is None:
            position = len(eggs) - 1
        else:
            position = max(0, min(len(eggs) - 1, int(index)))
        egg = eggs.pop(position)
        nests[str(zone_index)] = eggs
        supers = world["supers"]
        is_super = bool(egg.get("x"))
        if is_super:
            # супер-яйцо унесли — метка зоны больше не нужна
            supers.pop(str(zone_index), None)
        await con.execute(
            "update steal_world set nests = $2::jsonb, supers = $3::jsonb, "
            "updated_at = now() where server_id = $1",
            SERVER_ID,
            json.dumps(nests),
            json.dumps(supers),
        )
        return {
            "super": is_super,
            "index": position,
            "egg": egg,
            "size": steal.egg_size(egg.get("s")).id,
            "glow": steal.egg_glow(egg.get("g")).id,
        }

    async def _return_to_nest(
        self, con: Any, zone_index: int, egg: dict[str, Any] | None = None
    ) -> None:
        """Возвращает яйцо в гнездо: курица догнала или игрок сбежал.

        Если известно, какое именно яйцо несли, — кладём обратно его же,
        вместе с размером, свечением и меткой супер-яйца.
        """
        world = await self._world(con)
        nests = world["nests"]
        eggs = list(nests.get(str(zone_index)) or [])
        if len(eggs) >= steal.NEST_EGGS:
            return
        eggs.append(steal.norm_nest_egg(egg or {}))
        nests[str(zone_index)] = eggs
        supers = world["supers"]
        if egg and egg.get("x"):
            supers[str(zone_index)] = True
        await con.execute(
            "update steal_world set nests = $2::jsonb, supers = $3::jsonb, "
            "updated_at = now() where server_id = $1",
            SERVER_ID,
            json.dumps(nests),
            json.dumps(supers),
        )

    # ------------------------------------------------------------------ #
    # Состояние
    # ------------------------------------------------------------------ #

    async def state(self, user_id: int) -> dict[str, Any]:
        profile = await self.ensure(user_id)
        async with self.pool.acquire() as con:
            cards = await self._cards(con, user_id)
            pets = await self._pets(con, user_id)
            per_second = await self._accrue(con, profile, cards, pets)
            world = await self._world(con)
            eggs = [
                dict(row)
                for row in await con.fetch(
                    "select * from steal_eggs where user_id = $1 and status = 'hatching' "
                    "order by hatch_at",
                    user_id,
                )
            ]
            name = await con.fetchval(
                "select coalesce(nullif(first_name, ''), username, 'игрок') "
                "from players where user_id = $1",
                user_id,
            )
            traps = [
                dict(row)
                for row in await con.fetch(
                    "select id, user_id, x, z from steal_traps "
                    "where active order by id"
                )
            ]
        await self._daily(profile, cards)

        speed = self._speed(profile, cards)
        carrier = CARRIERS.get(user_id)
        if carrier is not None and time.time() - carrier["at"] > CARRY_TTL:
            # вкладку закрыли с яйцом в руках — оно возвращается в гнездо
            CARRIERS.pop(user_id, None)
            async with self.pool.acquire() as con:
                await self._return_to_nest(
                    con, carrier["zone"], carrier.get("egg")
                )
                # гнездо изменилось — перечитываем, иначе клиент увидит
                # старое число яиц до следующего опроса
                world = await self._world(con)
            carrier = None
        nests = world["nests"]
        return {
            "me": {
                "id": int(user_id),
                "name": str(name or "игрок"),
                "coins": _num(profile["coins"]),
                "income": per_second,
                "speed": speed,
                "level": int(profile["speed_level"]),
                "next_cost": steal.treadmill_cost(int(profile["speed_level"])),
                "max_level": steal.TREADMILL_LEVELS,
                "slots": int(profile["farm_slots"]),
                "slot_cost": steal.slot_cost(int(profile["farm_slots"])),
                "stolen": int(profile["stolen"]),
                "caught": int(profile["caught"]),
                "best_card": profile["best_card"],
                "tutorial": bool(profile["tutorial"]),
                "withdraw_left": self._withdraw_left(profile),
                "carrying": None if carrier is None else carrier["zone"],
                "skin": profile.get("skin") or steal.DEFAULT_SKIN,
                "outfit": profile.get("outfit") or steal.DEFAULT_OUTFIT,
                "accessory": profile.get("accessory") or steal.DEFAULT_ACCESSORY,
                "stuck": self.stuck_left(user_id),
                "trained": _num(profile.get("trained")),
                "train_rate": self._train_rate(profile),
            },
            "cards": [
                {
                    "id": int(row["id"]),
                    "card_id": row["card_id"],
                    "name": self._name(row["card_id"]),
                    "rarity": self._rarity(row["card_id"]),
                    "zone": int(row["zone"]),
                    "mutation": row["mutation"],
                    "size": steal.egg_size(row.get("size")).id,
                    "glow": steal.egg_glow(row.get("glow")).id,
                    "income": self._card_income(row),
                    "upgrades": int(row["upgrades"]),
                }
                for row in cards
            ],
            "eggs": [
                {
                    "id": int(row["id"]),
                    "zone": int(row["zone"]),
                    "super": bool(row["is_super"]),
                    "mutation": row["mutation"],
                    "size": steal.egg_size(row.get("size")).id,
                    "glow": steal.egg_glow(row.get("glow")).id,
                    "left": max(
                        0,
                        int((row["hatch_at"] - _now()).total_seconds()),
                    ),
                }
                for row in eggs
            ],
            "pets": [
                {
                    "id": int(row["id"]),
                    "pet_id": row["pet_id"],
                    "income": _num(row["income"]),
                    "equipped": bool(row["equipped"]),
                    "slot": None if row["slot"] is None else int(row["slot"]),
                }
                for row in pets
            ],
            "world_eggs": self.world_eggs(),
            "last_supers": [
                {"zone": int(index), "name": steal.zone(int(index)).title}
                for index in sorted(
                    int(key) for key in (world.get("last_supers") or {})
                )
            ],
            "world": {
                "night": world["night"],
                "left": world["left"],
                "next_in": world["next_in"],
                "key": int(world["key"]),
                "nests": {str(item.index): len(nests.get(str(item.index)) or [])
                          for item in steal.ZONES},
                # Что именно лежит в гнезде: размер, свечение, метка супер-яйца.
                "nest_eggs": {key: list(value) for key, value in nests.items()},
                "supers": sorted(int(z) for z in world["supers"]),
            },
            "others": self.others(user_id),
            "traps": [
                {
                    "id": int(row["id"]),
                    "owner": int(row["user_id"]),
                    "x": float(row["x"]),
                    "z": float(row["z"]),
                }
                for row in traps
            ],
            "cfg": steal.config(),
        }

    def _name(self, card_id: str) -> str:
        card = CARD_BY_ID.get(str(card_id))
        return card.display_name if card else str(card_id)

    def _rarity(self, card_id: str) -> str:
        card = CARD_BY_ID.get(str(card_id))
        return card.rarity if card else "rare"

    def _withdraw_left(self, profile: dict[str, Any]) -> int:
        if profile.get("withdraw_day") != day_key():
            return steal.WITHDRAW_PER_DAY
        return max(0, steal.WITHDRAW_PER_DAY - int(profile["withdraw_n"]))

    # ------------------------------------------------------------------ #
    # Кража
    # ------------------------------------------------------------------ #

    async def take(
        self, user_id: int, zone_index: int, index: int | None = None
    ) -> dict[str, Any]:
        zone_index = max(1, min(steal.MAX_ZONE, int(zone_index)))
        profile = await self.ensure(user_id)
        now = time.time()
        stale = CARRIERS.get(user_id)
        async with self.pool.acquire() as con:
            if stale is not None:
                if now - stale["at"] <= CARRY_TTL:
                    raise StealError("Ты уже несёшь яйцо")
                CARRIERS.pop(user_id, None)
                await self._return_to_nest(con, stale["zone"], stale.get("egg"))
            cards = await self._cards(con, user_id)
            # Проверка скорости: раньше её не было, и со 126 можно было
            # унести яйцо из зоны, где нужно 2.5 млрд
            need = steal.zone(zone_index).need_speed
            if need > 0 and self._speed(profile, cards) < need:
                raise StealError(
                    "Слишком медленный: нужно "
                    + f"{need:,}".replace(",", " ") + " скорости"
                )
            await self._accrue(con, profile, cards, await self._pets(con, user_id))
            world = await self._world(con)
            if world["night"]:
                raise StealError("Ночь — зоны закрыты")
            taken = await self._take_from_nest(con, zone_index, index)

        speed = self._speed(profile, cards)
        delay = steal.catch_delay(speed, zone_index)
        CARRIERS[user_id] = {
            "zone": zone_index,
            "super": taken["super"],
            "egg": taken["egg"],
            "at": now,
            # Раньше здесь висел жёсткий таймер: он отбирал яйцо, даже если
            # курица осталась далеко позади. Теперь ловит только она сама,
            # по позиции — клиент сообщает, когда догнала.
            "catch_at": None,
            "speed": speed,
        }
        return {
            "ok": True,
            "zone": zone_index,
            "super": taken["super"],
            "size": taken["size"],
            "glow": taken["glow"],
            "index": taken["index"],
            "catch_in": delay,
            "travel": round(steal.travel_seconds(zone_index, speed), 2),
        }

    async def place(
        self, user_id: int, x: Any = None, z: Any = None
    ) -> dict[str, Any]:
        carrier = CARRIERS.get(user_id)
        if carrier is None:
            raise StealError("Ты не несёшь яйцо")
        now = time.time()
        elapsed = now - carrier["at"]
        travel = steal.travel_seconds(carrier["zone"], carrier["speed"])
        if elapsed < travel * 0.55:
            raise StealError("Так быстро не добежать")

        catch_at = carrier["catch_at"]
        if catch_at is not None and now > catch_at:
            CARRIERS.pop(user_id, None)
            async with self.pool.acquire() as con:
                await con.execute(
                    "update steal_profile set caught = caught + 1 where user_id = $1",
                    user_id,
                )
                # пойманное яйцо остаётся лежать на земле, а не исчезает
                dropped = self._drop_egg(user_id, carrier, x, z)
            return {
                "ok": False,
                "caught": True,
                "zone": dropped["zone"],
                "x": dropped["x"],
                "z": dropped["z"],
            }

        egg = carrier.get("egg") or {}
        size = steal.egg_size(egg.get("s")).id
        glow = steal.egg_glow(egg.get("g")).id
        async with self.pool.acquire() as con:
            eggs = await con.fetchval(
                "select count(*) from steal_eggs "
                "where user_id = $1 and status = 'hatching'",
                user_id,
            )
            if int(eggs) >= steal.EGG_SLOTS:
                raise StealError("Все места на ферме заняты")
            mutation = steal.roll_mutation(super_egg=bool(carrier["super"]))
            await con.execute(
                "insert into steal_eggs "
                "(user_id, zone, is_super, mutation, size, glow, hatch_at) "
                "values ($1, $2, $3, $4, $5, $6, "
                "now() + $7 * interval '1 second')",
                user_id,
                int(carrier["zone"]),
                bool(carrier["super"]),
                mutation,
                size,
                glow,
                steal.hatch_seconds(
                    int(carrier["zone"]), bool(carrier["super"]), size
                ),
            )
            await con.execute(
                "update steal_profile set stolen = stolen + 1 where user_id = $1",
                user_id,
            )
        CARRIERS.pop(user_id, None)
        return {
            "ok": True,
            "zone": carrier["zone"],
            "super": bool(carrier["super"]),
            "size": size,
            "glow": glow,
        }

    def _drop_egg(
        self,
        user_id: int,
        carrier: dict[str, Any],
        x: Any = None,
        z: Any = None,
    ) -> dict[str, Any]:
        """Положить яйцо на землю там, где игрока догнали.

        Координаты приходят из запроса клиента: сокет может не успеть
        прислать последний кадр, а старый серверный предел z=400 вообще
        переносил яйцо в другую зону. Зона яйца — та, где оно реально
        упало, чтобы время вылупления соответствовало месту.
        """
        pos = POSITIONS.get(int(user_id)) or {}
        px, pz = _clamp_pos(
            pos.get("x") if x is None else x,
            pos.get("z") if z is None else z,
        )
        egg = carrier.get("egg") or {}
        WORLD_EGG_NEXT[0] += 1
        egg_id = WORLD_EGG_NEXT[0]
        dropped = {
            "id": egg_id,
            "zone": max(1, steal.zone_at_z(pz)),
            "from_zone": int(carrier.get("zone") or 1),
            "super": bool(carrier.get("super")),
            "size": steal.egg_size(egg.get("s")).id,
            "glow": steal.egg_glow(egg.get("g")).id,
            "x": px,
            "z": pz,
            "until": time.time() + WORLD_EGG_TTL,
        }
        WORLD_EGGS[egg_id] = dropped
        return dropped

    async def drop(
        self, user_id: int, x: Any = None, z: Any = None
    ) -> dict[str, Any]:
        """Курица догнала: яйцо падает на землю, его может подобрать любой."""
        carrier = CARRIERS.pop(user_id, None)
        if carrier is None:
            raise StealError("Ты не несёшь яйцо")
        dropped = self._drop_egg(user_id, carrier, x, z)
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_profile set caught = caught + 1 where user_id = $1",
                user_id,
            )
        return {
            "ok": True,
            "caught": True,
            "zone": dropped["zone"],
            "x": dropped["x"],
            "z": dropped["z"],
        }

    # ------------------------------------------------------------------ #
    # Прокачка
    # ------------------------------------------------------------------ #

    async def treadmill(self, user_id: int) -> dict[str, Any]:
        profile = await self.ensure(user_id)
        level = int(profile["speed_level"])
        if level >= steal.TREADMILL_LEVELS:
            raise StealError("Дорожка уже максимальная")
        price = steal.treadmill_cost(level)
        async with self.pool.acquire() as con:
            cards = await self._cards(con, user_id)
            await self._accrue(con, profile, cards, await self._pets(con, user_id))
            row = await con.fetchrow(
                "update steal_profile set coins = coins - $2, speed_level = speed_level + 1 "
                "where user_id = $1 and coins >= $2 returning speed_level, coins",
                user_id,
                _dec(price),
            )
        if row is None:
            raise StealError(
                "Не хватает монет: нужно "
                + f"{price:,}".replace(",", " ")
                + ", у тебя "
                + f"{int(_num(profile['coins'])):,}".replace(",", " ")
            )
        return {
            "ok": True,
            "level": int(row["speed_level"]),
            "speed": steal.speed_at(int(row["speed_level"])),
            "coins": _num(row["coins"]),
            "next_cost": steal.treadmill_cost(int(row["speed_level"])),
        }

    async def train(self, user_id: int) -> dict[str, Any]:
        """Стоишь на дорожке — скорость капает сама, без потолка."""
        pos = POSITIONS.get(int(user_id))
        if pos is None:
            raise StealError("Подожди секунду и попробуй снова")
        async with self.pool.acquire() as con:
            admin = await self._admin(con)
        on_plain = math.hypot(
            pos["x"] - steal.TREAD_X, pos["z"] - steal.TREAD_Z
        ) <= steal.TRAIN_RADIUS
        on_admin = admin["track"] and math.hypot(
            pos["x"] - steal.ADMIN_TRACK_X, pos["z"] - steal.ADMIN_TRACK_Z
        ) <= steal.ADMIN_TRACK_RADIUS
        if not on_plain and not on_admin:
            raise StealError("Встань на дорожку")
        profile = await self.ensure(user_id)
        rate = self._train_rate(profile)
        if on_admin:
            rate *= steal.ADMIN_TRACK_MULT
        now = _now()
        last = profile.get("train_at") or now
        delta = max(0.2, min(5.0, (now - last).total_seconds()))
        trained = _num(profile.get("trained")) + rate * delta
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_profile set trained = $2, train_at = now() "
                "where user_id = $1",
                user_id,
                _dec(round(trained, 3)),
            )
            cards = await self._cards(con, user_id)
        profile["trained"] = trained
        return {
            "ok": True,
            "speed": self._speed(profile, cards),
            "trained": trained,
            "rate": rate,
        }

    def world_eggs(self) -> list[dict[str, Any]]:
        now = time.time()
        for egg_id, egg in list(WORLD_EGGS.items()):
            if egg["until"] <= now:
                WORLD_EGGS.pop(egg_id, None)
        return list(WORLD_EGGS.values())

    async def pick_world_egg(self, user_id: int, egg_id: int) -> dict[str, Any]:
        """Подобрать выпавшее яйцо. Успеть может любой, кто рядом."""
        egg = WORLD_EGGS.pop(int(egg_id), None)
        if egg is None:
            raise StealError("Яйцо уже подобрали")
        async with self.pool.acquire() as con:
            eggs = await con.fetchval(
                "select count(*) from steal_eggs where user_id = $1 and status = 'hatching'",
                user_id,
            )
            if int(eggs) >= steal.EGG_SLOTS:
                WORLD_EGGS[int(egg_id)] = egg
                raise StealError("Все места на ферме заняты")
            mutation = steal.roll_mutation(super_egg=bool(egg["super"]))
            size = steal.egg_size(egg.get("size")).id
            glow = steal.egg_glow(egg.get("glow")).id
            await con.execute(
                "insert into steal_eggs "
                "(user_id, zone, is_super, mutation, size, glow, hatch_at) "
                "values ($1, $2, $3, $4, $5, $6, "
                "now() + $7 * interval '1 second')",
                user_id,
                int(egg["zone"]),
                bool(egg["super"]),
                mutation,
                size,
                glow,
                steal.hatch_seconds(int(egg["zone"]), bool(egg["super"]), size),
            )
            await con.execute(
                "update steal_profile set stolen = stolen + 1 where user_id = $1",
                user_id,
            )
        return {
            "ok": True,
            "zone": int(egg["zone"]),
            "super": bool(egg["super"]),
            "size": size,
            "glow": glow,
        }

    async def slot(self, user_id: int) -> dict[str, Any]:
        profile = await self.ensure(user_id)
        slots = int(profile["farm_slots"])
        if slots >= steal.FARM_SLOTS_MAX:
            raise StealError("Загон уже максимальный")
        price = steal.slot_cost(slots)
        async with self.pool.acquire() as con:
            cards = await self._cards(con, user_id)
            await self._accrue(con, profile, cards, await self._pets(con, user_id))
            row = await con.fetchrow(
                "update steal_profile set coins = coins - $2, farm_slots = farm_slots + 1 "
                "where user_id = $1 and coins >= $2 returning farm_slots, coins",
                user_id,
                _dec(price),
            )
        if row is None:
            raise StealError("Не хватает монет фермы")
        return {
            "ok": True,
            "slots": int(row["farm_slots"]),
            "coins": _num(row["coins"]),
            "next_cost": steal.slot_cost(int(row["farm_slots"])),
        }

    # ------------------------------------------------------------------ #
    # Яйца, карты, вывод в коллекцию
    # ------------------------------------------------------------------ #

    async def hatch(
        self, user_id: int, only_id: int | None = None
    ) -> list[dict[str, Any]]:
        """Вылупляет готовые яйца. only_id — одно конкретное яйцо."""
        born: list[dict[str, Any]] = []
        async with self.pool.acquire() as con:
            sql = (
                "select * from steal_eggs where user_id = $1 and status = 'hatching' "
                "and hatch_at <= now()"
            )
            args: list[Any] = [user_id]
            if only_id is not None:
                sql += " and id = $2"
                args.append(int(only_id))
            rows = await con.fetch(sql, *args)
            for row in rows:
                card_id = roll_card(int(row["zone"]))
                mutation = row["mutation"] or steal.roll_mutation(
                    super_egg=bool(row["is_super"])
                )
                size = steal.egg_size(row.get("size")).id
                glow = steal.egg_glow(row.get("glow")).id
                await con.execute(
                    "insert into steal_cards "
                    "(user_id, card_id, zone, mutation, size, glow) "
                    "values ($1, $2, $3, $4, $5, $6)",
                    user_id,
                    card_id,
                    int(row["zone"]),
                    mutation,
                    size,
                    glow,
                )
                await con.execute("delete from steal_eggs where id = $1", int(row["id"]))
                born.append(
                    {
                        "card_id": card_id,
                        "name": self._name(card_id),
                        "rarity": self._rarity(card_id),
                        "zone": int(row["zone"]),
                        "mutation": mutation,
                        "size": size,
                        "glow": glow,
                    }
                )
        return born

    async def withdraw(self, user_id: int, ids: list[int]) -> dict[str, Any]:
        profile = await self.ensure(user_id)
        left = self._withdraw_left(profile)
        if left <= 0:
            raise StealError("На сегодня вывод закончен — 5 карт в сутки")
        ids = [int(item) for item in ids][:left]
        if not ids:
            raise StealError("Нечего выводить")
        moved: list[str] = []
        async with self.pool.acquire() as con:
            rows = await con.fetch(
                "select * from steal_cards where user_id = $1 and id = any($2::bigint[])",
                user_id,
                ids,
            )
            for row in rows:
                # карту кладём в коллекцию тем же соединением: add_card ходит
                # в пул заново, а держать два соединения на игрока нельзя
                await con.execute(
                    "insert into collection (user_id, card_id, count) values ($1, $2, 1) "
                    "on conflict (user_id, card_id) "
                    "do update set count = collection.count + 1",
                    user_id,
                    str(row["card_id"]),
                )
                await con.execute("delete from steal_cards where id = $1", int(row["id"]))
                moved.append(str(row["card_id"]))
            today = day_key()
            used = int(profile["withdraw_n"]) if profile.get("withdraw_day") == today else 0
            await con.execute(
                "update steal_profile set withdraw_day = $2, withdraw_n = $3 "
                "where user_id = $1",
                user_id,
                today,
                used + len(moved),
            )
        if moved:
            from . import levels as levels_mod

            await self.db.grant_xp(user_id, levels_mod.XP_PER_CARD * len(moved))
        return {"ok": True, "cards": moved, "left": max(0, left - len(moved))}

    async def sell_card(self, user_id: int, card_row: int) -> dict[str, Any]:
        """Сдаёт карту с фермы скупщику: монеты фермы за вычетом комиссии.

        Альтернатива выводу в коллекцию (5 карт в сутки): мусорные карты
        выгоднее слить скупщику, чем тратить на них суточный лимит.
        """
        profile = await self.ensure(user_id)
        async with self.pool.acquire() as con:
            row = await con.fetchrow(
                "select * from steal_cards where id = $1 and user_id = $2",
                int(card_row),
                user_id,
            )
            if row is None:
                raise StealError("Карта не найдена")
            income = self._card_income(dict(row))
            price = steal.sell_price(income)
            await con.execute(
                "delete from steal_cards where id = $1 and user_id = $2",
                int(card_row),
                user_id,
            )
            coins = _num(profile["coins"]) + price
            await self._save(
                con,
                user_id,
                coins=_dec(round(coins, 3)),
                tick_at=_now(),
            )
        profile["coins"] = coins
        return {
            "ok": True,
            "price": price,
            "name": self._name(str(row["card_id"])),
        }

    async def mutate(self, user_id: int, card_row: int) -> dict[str, Any]:
        async with self.pool.acquire() as con:
            row = await con.fetchrow(
                "select * from steal_cards where id = $1 and user_id = $2",
                int(card_row),
                user_id,
            )
        if row is None:
            raise StealError("Карта не найдена")
        if not row["mutation"]:
            raise StealError("У карты нет мутации")
        if int(row["upgrades"]) >= steal.MUTATION_UPGRADE_MAX:
            raise StealError("Мутация уже прокачана до предела")
        paid = await self.db.spend_points(user_id, steal.MUTATION_UPGRADE_COST)
        if not paid:
            raise StealError("Не хватает очков")
        outcome = steal.roll_upgrade()
        async with self.pool.acquire() as con:
            if outcome.lose:
                await con.execute(
                    "update steal_cards set mutation = null, upgrades = upgrades + 1 "
                    "where id = $1",
                    int(card_row),
                )
            else:
                await con.execute(
                    "update steal_cards set up_income = up_income + $2, "
                    "up_speed = up_speed + $3, up_points = up_points + $4, "
                    "up_cases = up_cases + $5, up_gems = up_gems + $6, "
                    "upgrades = upgrades + 1 where id = $1",
                    int(card_row),
                    _dec(outcome.income),
                    _dec(outcome.speed),
                    outcome.points,
                    outcome.cases,
                    outcome.gems,
                )
        return {
            "ok": True,
            "outcome": outcome.id,
            "title": outcome.title,
            "lose": outcome.lose,
        }

    # ------------------------------------------------------------------ #
    # Магазин за кристаллы
    # ------------------------------------------------------------------ #

    async def buy_eggs(self, user_id: int, count: int) -> dict[str, Any]:
        count = max(1, min(steal.PREMIUM_EGG_PACK, int(count)))
        if count == steal.PREMIUM_EGG_PACK:
            price = steal.PREMIUM_EGG_PACK_GEMS
        else:
            price = steal.PREMIUM_EGG_GEMS * count
        if not await self.db.spend_crystals(user_id, price):
            raise StealError("Не хватает кристаллов")
        got: list[str] = []
        async with self.pool.acquire() as con:
            for _ in range(count):
                pet = steal.roll_pet()
                await con.execute(
                    "insert into steal_pets (user_id, pet_id, income) values ($1, $2, $3)",
                    user_id,
                    pet.id,
                    pet.income,
                )
                got.append(pet.id)
        return {"ok": True, "pets": got, "price": price}

    async def hatch_all(self, user_id: int) -> dict[str, Any]:
        async with self.pool.acquire() as con:
            left = await con.fetchval(
                "select count(*) from steal_eggs where user_id = $1 "
                "and status = 'hatching'",
                user_id,
            )
        if not int(left):
            raise StealError("На ферме нет яиц")
        if not await self.db.spend_crystals(user_id, steal.HATCH_ALL_GEMS):
            raise StealError("Не хватает кристаллов")
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_eggs set hatch_at = now() where user_id = $1 "
                "and status = 'hatching'",
                user_id,
            )
        return {"ok": True, "born": await self.hatch(user_id)}

    async def hatch_one(self, user_id: int, egg_id: int) -> dict[str, Any]:
        """Вылупить одно конкретное яйцо за кристаллы."""
        egg_id = int(egg_id)
        async with self.pool.acquire() as con:
            found = await con.fetchval(
                "select 1 from steal_eggs where id = $1 and user_id = $2 "
                "and status = 'hatching'",
                egg_id,
                user_id,
            )
        if not found:
            raise StealError("Такое яйцо не найдено")
        if not await self.db.spend_crystals(user_id, steal.HATCH_ONE_GEMS):
            raise StealError("Не хватает кристаллов")
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_eggs set hatch_at = now() where id = $1 "
                "and user_id = $2 and status = 'hatching'",
                egg_id,
                user_id,
            )
        return {
            "ok": True,
            "born": await self.hatch(user_id, only_id=egg_id),
            "price": steal.HATCH_ONE_GEMS,
        }

    async def place_pet(self, user_id: int, pet_row: int, slot: int) -> dict[str, Any]:
        """Ставит пета в клетку на ферме. slot — номер клетки."""
        async with self.pool.acquire() as con:
            profile = await con.fetchrow(
                "select farm_slots from steal_profile where user_id = $1", user_id
            )
            if profile is None:
                raise StealError("Сначала заведи ферму")
            if not 0 <= int(slot) < int(profile["farm_slots"]):
                raise StealError("Такой клетки на ферме нет")
            taken = await con.fetchval(
                "select 1 from steal_pets where user_id = $1 and slot = $2",
                user_id,
                int(slot),
            )
            if taken:
                raise StealError("Клетка занята")
            row = await con.fetchrow(
                "update steal_pets set slot = $3, equipped = true "
                "where id = $1 and user_id = $2 returning id",
                int(pet_row),
                user_id,
                int(slot),
            )
            if row is None:
                raise StealError("Такого пета нет")
        return {"ok": True, "slot": int(slot)}

    async def pick_pet(self, user_id: int, pet_row: int) -> dict[str, Any]:
        """Убирает пета с фермы обратно в инвентарь."""
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_pets set slot = null, equipped = false "
                "where id = $1 and user_id = $2",
                int(pet_row),
                user_id,
            )
        return {"ok": True}

    async def sell_pet(self, user_id: int, pet_row: int) -> dict[str, Any]:
        """Сдаёт пета скупщику: монеты фермы за вычетом комиссии.

        Сдавать можно любого — и лежащего в инвентаре, и стоящего в клетке:
        клетка просто освобождается. Раньше с фермы сдавать было нельзя,
        и приходилось сначала убирать пета вручную.
        """
        profile = await self.ensure(user_id)
        async with self.pool.acquire() as con:
            row = await con.fetchrow(
                "select id, pet_id, income, slot from steal_pets "
                "where id = $1 and user_id = $2",
                int(pet_row),
                user_id,
            )
            if row is None:
                raise StealError("Такого пета нет")
            price = steal.sell_price(_num(row["income"]))
            await con.execute(
                "delete from steal_pets where id = $1 and user_id = $2",
                int(pet_row),
                user_id,
            )
            coins = _num(profile["coins"]) + price
            await self._save(
                con,
                user_id,
                coins=_dec(round(coins, 3)),
                tick_at=_now(),
            )
        profile["coins"] = coins
        pet = steal.FARM_PET_BY_ID.get(str(row["pet_id"]))
        return {
            "ok": True,
            "price": price,
            "title": pet.title if pet else str(row["pet_id"]),
        }

    async def equip_pet(self, user_id: int, pet_row: int, equipped: bool) -> dict[str, Any]:
        async with self.pool.acquire() as con:
            if equipped:
                used = await con.fetchval(
                    "select count(*) from steal_pets where user_id = $1 and equipped",
                    user_id,
                )
                if int(used) >= steal.EQUIPPED_PETS:
                    raise StealError("Больше трёх петов не надеть")
            await con.execute(
                "update steal_pets set equipped = $3 where id = $1 and user_id = $2",
                int(pet_row),
                user_id,
                bool(equipped),
            )
        return {"ok": True}

    # ------------------------------------------------------------------ #
    # Позиции для других игроков
    # ------------------------------------------------------------------ #

    async def move(
        self,
        user_id: int,
        name: str,
        x: float,
        z: float,
        yaw: float,
        skin: str = steal.DEFAULT_SKIN,
        outfit: str = steal.DEFAULT_OUTFIT,
        accessory: str = steal.DEFAULT_ACCESSORY,
        pets: Any = None,
    ) -> dict[str, Any]:
        px, pz = _clamp_pos(x, z)
        clean_pets: list[dict[str, Any]] = []
        if isinstance(pets, list):
            for item in pets[:12]:
                if not isinstance(item, dict):
                    continue
                try:
                    clean_pets.append({
                        "id": int(item.get("id") or 0),
                        "pet_id": str(item.get("pet_id") or "")[:32],
                        "slot": int(item.get("slot") or 0),
                        "income": _num(item.get("income")),
                    })
                except (TypeError, ValueError):
                    continue
        old = POSITIONS.get(user_id) or {}
        POSITIONS[user_id] = {
            "name": name,
            "x": px,
            "z": pz,
            "yaw": float(yaw),
            "at": time.time(),
            "egg": user_id in CARRIERS,
            "skin": steal.skin(skin).id,
            "outfit": steal.outfit(outfit).id,
            "accessory": steal.accessory(accessory).id,
            # питомцы приходят раз в полсекунды вместе с позицией
            "pets": clean_pets or old.get("pets", []),
        }
        if self.stuck_left(user_id) > 0:
            return {"ok": True, "stuck": self.stuck_left(user_id)}
        return await self._check_trap(user_id, px, pz)

    def set_pos(self, user_id: int, name: str, data: dict[str, Any]) -> dict[str, Any]:
        """Быстрое обновление позиции для сокета: только память, без базы.

        Сокет шлёт кадры 15 раз в секунду; ходить в Postgres на каждый кадр
        нельзя — пулер отвечает секундами, да и незачем.
        """
        try:
            x = float(data.get("x") or 0)
            z = float(data.get("z") or 0)
            yaw = float(data.get("yaw") or 0)
        except (TypeError, ValueError):
            return {"ok": False}
        px, pz = _clamp_pos(x, z)
        old = POSITIONS.get(int(user_id)) or {}
        POSITIONS[int(user_id)] = {
            "name": name,
            "x": px,
            "z": pz,
            "yaw": yaw,
            "at": time.time(),
            "egg": int(user_id) in CARRIERS,
            "skin": steal.skin(str(data.get("skin") or "")).id,
            "outfit": steal.outfit(str(data.get("outfit") or "")).id,
            "accessory": steal.accessory(str(data.get("accessory") or "")).id,
            "pets": old.get("pets", []),
        }
        return {"ok": True}

    def stuck_left(self, user_id: int) -> float:
        until = STUCK.get(int(user_id), 0.0)
        return max(0.0, until - time.time())

    async def _check_trap(self, user_id: int, x: float, z: float) -> dict[str, Any]:
        """Наступил на чужой капкан — держит 10 секунд, яйцо возвращается."""
        async with self.pool.acquire() as con:
            row = await con.fetchrow(
                "select id from steal_traps where active and user_id <> $1 "
                "and abs(x - $2) < $3 and abs(z - $4) < $3 "
                "order by id limit 1",
                int(user_id),
                x,
                steal.TRAP_RADIUS,
                z,
            )
            if row is None:
                return {"ok": True}
            await con.execute(
                "update steal_traps set active = false where id = $1", int(row["id"])
            )
            carrier = CARRIERS.pop(int(user_id), None)
            if carrier is not None:
                # капкан тоже роняет яйцо на землю, а не возвращает в гнездо
                self._drop_egg(int(user_id), carrier, x, z)
                await con.execute(
                    "update steal_profile set caught = caught + 1 "
                    "where user_id = $1",
                    int(user_id),
                )
        STUCK[int(user_id)] = time.time() + steal.TRAP_HOLD
        return {
            "ok": True,
            "trap": True,
            "stuck": steal.TRAP_HOLD,
            "dropped": carrier is not None,
        }

    async def place_trap(self, user_id: int) -> dict[str, Any]:
        pos = POSITIONS.get(int(user_id))
        if pos is None:
            raise StealError("Подожди секунду и попробуй снова")
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_traps set active = false where active and armed_at < "
                "now() - interval '600 seconds'"
            )
            used = await con.fetchval(
                "select count(*) from steal_traps where user_id = $1 and active",
                int(user_id),
            )
            if int(used) >= steal.TRAP_COUNT:
                raise StealError("Все капканы уже расставлены")
            await con.execute(
                "insert into steal_traps (user_id, x, z) values ($1, $2, $3)",
                int(user_id),
                pos["x"],
                pos["z"],
            )
        return {"ok": True, "left": steal.TRAP_COUNT - int(used) - 1}

    async def hit(self, user_id: int, target_id: int) -> dict[str, Any]:
        """Удар дубиной: в радиусе 10, перезарядка 3 секунды, яйцо выпадает."""
        now = time.time()
        if now - HITS.get(int(user_id), 0.0) < steal.CLUB_COOLDOWN:
            raise StealError("Дубина ещё не остыла")
        mine = POSITIONS.get(int(user_id))
        target = POSITIONS.get(int(target_id))
        if mine is None or target is None:
            raise StealError("Рядом никого нет")
        dist = math.hypot(mine["x"] - target["x"], mine["z"] - target["z"])
        if dist > steal.CLUB_RANGE:
            raise StealError("Далеко — подойди ближе")
        HITS[int(user_id)] = now
        carrier = CARRIERS.pop(int(target_id), None)
        if carrier is not None:
            self._drop_egg(int(target_id), carrier, target["x"], target["z"])
            async with self.pool.acquire() as con:
                await con.execute(
                    "update steal_profile set caught = caught + 1 "
                    "where user_id = $1",
                    int(target_id),
                )
        STUCK[int(target_id)] = now + 1.2
        return {
            "ok": True,
            "dropped": carrier is not None,
            "range": round(dist, 1),
            "cd": steal.CLUB_COOLDOWN,
        }

    async def set_outfit(self, user_id: int, outfit_id: str) -> dict[str, Any]:
        item = steal.outfit(outfit_id)
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_profile set outfit = $2 where user_id = $1",
                user_id,
                item.id,
            )
        return {"ok": True, "outfit": item.id, "title": item.title}

    async def set_accessory(self, user_id: int, accessory_id: str) -> dict[str, Any]:
        item = steal.accessory(accessory_id)
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_profile set accessory = $2 where user_id = $1",
                user_id,
                item.id,
            )
        return {"ok": True, "accessory": item.id, "title": item.title}

    def others(self, user_id: int) -> list[dict[str, Any]]:
        now = time.time()
        out = []
        for other, data in list(POSITIONS.items()):
            if other == user_id:
                continue
            if now - data["at"] > POS_TTL:
                POSITIONS.pop(other, None)
                continue
            out.append(
                {
                    "id": other,
                    "name": data["name"],
                    "x": data["x"],
                    "z": data["z"],
                    "yaw": data["yaw"],
                    "egg": data["egg"],
                    "skin": data.get("skin") or steal.DEFAULT_SKIN,
                    "outfit": data.get("outfit") or steal.DEFAULT_OUTFIT,
                    "accessory": data.get("accessory") or steal.DEFAULT_ACCESSORY,
                    "pets": list(data.get("pets") or []),
                }
            )
        return out

    async def set_skin(self, user_id: int, skin_id: str) -> dict[str, Any]:
        skin = steal.skin(skin_id)
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_profile set skin = $2 where user_id = $1",
                user_id,
                skin.id,
            )
        return {"ok": True, "skin": skin.id, "title": skin.title}

    async def tutorial(self, user_id: int) -> dict[str, Any]:
        async with self.pool.acquire() as con:
            await con.execute(
                "update steal_profile set tutorial = true where user_id = $1", user_id
            )
        return {"ok": True}
