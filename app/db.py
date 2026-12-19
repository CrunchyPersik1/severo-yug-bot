"""Слой доступа к PostgreSQL (Supabase) на asyncpg.

Ничего не хранится в памяти и на диске Render: всё состояние боёв — в таблице battles.
"""

from __future__ import annotations

import json
import logging
import ssl as ssl_module
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import asyncpg

from .items import ACCESSORIES as _ACCESSORIES
from .market import sum_bonus as _sum_bonus

log = logging.getLogger(__name__)

_STRIP_PARAMS = {"sslmode", "pgbouncer", "connection_limit", "ssl", "application_name"}


class _NotEnough(Exception):
    """Внутренний сигнал: не хватает валюты. Транзакция покупки откатится."""

    def __init__(self, have: int, need: int, currency: str) -> None:
        super().__init__(f"не хватает: есть {have}, нужно {need} ({currency})")
        self.have = have
        self.need = need
        self.currency = currency


def _json_list(value: Any) -> list[str]:
    """asyncpg отдаёт jsonb строкой — достаём список карт."""
    if not value:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def as_json_dict(value: Any) -> dict[str, Any]:
    """asyncpg отдаёт jsonb строкой — приводим к словарю безопасно."""
    if not value:
        return {}
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return dict(value) if isinstance(value, dict) else {}


def prepare_dsn(database_url: str) -> tuple[str, Any, int]:
    """Чистит DSN от параметров, которые не понимает asyncpg.

    Возвращает (dsn, ssl_arg, statement_cache_size).
    Supabase-пулер не поддерживает prepared statements -> кеш отключаем.
    """
    parts = urlsplit(database_url)
    host = (parts.hostname or "").lower()
    port = parts.port

    sslmode = ""
    kept: list[tuple[str, str]] = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key.lower() == "sslmode":
            sslmode = value.lower()
            continue
        if key.lower() in _STRIP_PARAMS:
            continue
        kept.append((key, value))

    dsn = urlunsplit(parts._replace(query=urlencode(kept)))

    is_local = host in {"localhost", "127.0.0.1", "::1", "postgres"}
    pooler = "pooler.supabase" in host or port == 6543

    if sslmode in {"disable", "allow"} or is_local:
        ssl_arg: Any = False
    elif sslmode in {"verify-ca", "verify-full"}:
        ssl_arg = ssl_module.create_default_context()
    else:
        context = ssl_module.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl_module.CERT_NONE
        ssl_arg = context

    return dsn, ssl_arg, 0 if pooler else 100


# PvP: после стольких боёв с одним и тем же соперником — бан на неделю.
# Считаем с запасом на одну лишнюю игру (проверка «больше N» в SQL).
PVP_PAIR_LIMIT = 5
PVP_BAN_DAYS = 7


class Database:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self.pool: asyncpg.Pool | None = None

    # ------------------------------------------------------------------ #
    # Жизненный цикл
    # ------------------------------------------------------------------ #

    async def connect(self) -> None:
        dsn, ssl_arg, statement_cache = prepare_dsn(self._dsn)
        self.pool = await asyncpg.create_pool(
            dsn,
            ssl=ssl_arg,
            min_size=1,
            max_size=5,
            max_inactive_connection_lifetime=120,
            command_timeout=30,
            statement_cache_size=statement_cache,
        )
        log.info("Postgres pool создан (ssl=%s, cache=%s)", bool(ssl_arg), statement_cache)

    async def close(self) -> None:
        if self.pool is not None:
            await self.pool.close()
            self.pool = None

    def _p(self) -> asyncpg.Pool:
        if self.pool is None:
            raise RuntimeError("Пул БД не создан")
        return self.pool

    async def ping(self) -> bool:
        """Дешёвая проверка живости БД. Заодно не даёт Supabase уснуть."""
        async with self._p().acquire() as con:
            return bool(await con.fetchval("select 1"))

    async def init_schema(self) -> None:
        """Применяет schema.sql (idempotent)."""
        import pathlib

        sql_path = pathlib.Path(__file__).resolve().parent.parent / "schema.sql"
        sql = sql_path.read_text(encoding="utf-8")
        async with self._p().acquire() as con:
            await con.execute(sql)
        log.info("Схема БД актуальна")

    async def upsert_cards(self, cards: list[dict[str, Any]]) -> None:
        async with self._p().acquire() as con:
            await con.executemany(
                """
                insert into cards (card_id, name, rarity, points, hp, atk,
                                   ability_name, ability_cd, ability, surname)
                values ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10)
                on conflict (card_id) do update set
                    name = excluded.name,
                    rarity = excluded.rarity,
                    points = excluded.points,
                    hp = excluded.hp,
                    atk = excluded.atk,
                    ability_name = excluded.ability_name,
                    ability_cd = excluded.ability_cd,
                    ability = excluded.ability,
                    surname = excluded.surname
                """,
                cards,
            )

    async def purge_missing_cards(self, known_ids: list[str]) -> None:
        """Убирает из базы карты, которых больше нет в коде.

        Раньше удалённая из каталога карта (например, «Стринги») оставалась
        у игроков в collection/inventory, и просмотр профиля падал на get_card().
        """
        if not known_ids:
            return
        async with self._p().acquire() as con:
            async with con.transaction():
                await con.execute(
                    "delete from market where card_id is not null "
                    "and not (card_id = any($1::text[]))",
                    known_ids,
                )
                await con.execute(
                    "delete from inventory where not (card_id = any($1::text[]))",
                    known_ids,
                )
                await con.execute(
                    "delete from collection where not (card_id = any($1::text[]))",
                    known_ids,
                )
                await con.execute(
                    "delete from casino_lost where not (card_id = any($1::text[]))",
                    known_ids,
                )
                removed = await con.execute(
                    "delete from cards where not (card_id = any($1::text[]))",
                    known_ids,
                )
        log.info("Устаревшие карты вычищены: %s", removed)

    # ------------------------------------------------------------------ #
    # Игроки и коллекция
    # ------------------------------------------------------------------ #

    async def ensure_player(self, user_id: int, username: str | None, first_name: str | None) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                """
                insert into players (user_id, username, first_name, last_seen)
                values ($1, $2, $3, now())
                on conflict (user_id) do update set
                    -- не затираем сохранённое пустыми значениями: профиль можно
                    -- открыть по @username, где имени под рукой нет
                    username = coalesce(excluded.username, players.username),
                    first_name = coalesce(excluded.first_name, players.first_name),
                    last_seen = now(),
                    updated_at = now()
                """,
                user_id,
                username,
                first_name,
            )
        # Дневные бонусы VIP начисляются сами при первом действии дня,
        # а не только когда игрок откроет /vip. Не VIP — сразу выход.
        try:
            await self.vip_daily(user_id)
        except Exception:  # noqa: BLE001
            pass

    async def touch_presence(self, user_id: int) -> None:
        """Отмечает игрока в сети, но не чаще раза в 20 секунд.

        Вызывается из бота: мини-аппки и так пишут last_seen через
        ensure_player на каждом запросе.
        """
        async with self._p().acquire() as con:
            await con.execute(
                """
                update players set last_seen = now()
                 where user_id = $1
                   and (last_seen is null
                        or last_seen < now() - interval '20 seconds')
                """,
                int(user_id),
            )

    async def claim_daily(self, user_id: int, day: Any, limit: int = 1) -> int | None:
        """Атомарно тратит одну попытку. Возвращает остаток или None, если нельзя.

        При смене дня счётчик обнуляется, а лимит возвращается к дефолтному.
        """
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                update players
                   set drop_uses = case when last_drop_day = $2 then drop_uses + 1 else 1 end,
                       drop_limit = case when last_drop_day = $2 then drop_limit else $3 end,
                       last_drop_day = $2,
                       updated_at = now()
                 where user_id = $1
                   and (last_drop_day is distinct from $2 or drop_uses < drop_limit)
                returning drop_limit - drop_uses as left
                """,
                user_id,
                day,
                int(limit),
            )
        return None if row is None else int(row["left"])

    async def grant_drop_limit(
        self, user_id: int, day: Any, amount: int, default_limit: int = 1
    ) -> int:
        """Выдаёт дополнительные попытки «Северо-Юг» на текущие сутки.

        Если день ещё не начинался, сначала выставляем обычный лимит, потом
        добавляем к нему amount. Возвращает, сколько попыток осталось.
        """
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select last_drop_day, drop_uses, drop_limit "
                    "from players where user_id = $1 for update",
                    user_id,
                )
                if row is None:
                    return int(amount)
                if row["last_drop_day"] != day:
                    uses, limit = 0, int(default_limit)
                else:
                    uses = int(row["drop_uses"])
                    limit = int(row["drop_limit"])
                new_limit = limit + int(amount)
                await con.execute(
                    """
                    update players
                       set last_drop_day = $2,
                           drop_uses = $3,
                           drop_limit = $4,
                           updated_at = now()
                     where user_id = $1
                    """,
                    user_id,
                    day,
                    uses,
                    new_limit,
                )
                return max(0, new_limit - uses)

    async def grant_boss_rewards(
        self,
        drop_day: Any,
        spin_day: Any,
        drops: int,
        spins: int,
        cases: int,
    ) -> int:
        """Награда всем за рейд-босса: крутки, спины и кейсы.

        Возвращает, скольким игрокам выдали.
        """
        async with self._p().acquire() as con:
            async with con.transaction():
                await con.execute(
                    """
                    update players
                       set last_drop_day = $1::date,
                           drop_uses = 0,
                           drop_limit = drop_limit + $3::integer,
                           roulette_day = $2::date,
                           roulette_uses = 0,
                           roulette_limit = roulette_limit + $4::integer,
                           updated_at = now()
                    """,
                    drop_day,
                    spin_day,
                    int(drops),
                    int(spins),
                )
                if int(cases) > 0:
                    await con.execute(
                        """
                        insert into cases (user_id, source)
                        select p.user_id, 'boss' from players p
                        cross join generate_series(1, $1::integer)
                        """,
                        int(cases),
                    )
                total = await con.fetchval("select count(*) from players")
        return int(total or 0)

    async def player_drop_state(
        self, user_id: int, day: Any, default_limit: int = 1
    ) -> dict[str, Any]:
        """Сколько попыток «Северо-Юг» осталось на эти игровые сутки."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select last_drop_day, drop_uses, drop_limit from players "
                "where user_id = $1",
                int(user_id),
            )
        if row is None or row["last_drop_day"] != day:
            return {"left": int(default_limit), "limit": int(default_limit)}
        limit = int(row["drop_limit"] or default_limit)
        uses = int(row["drop_uses"] or 0)
        return {"left": max(0, limit - uses), "limit": limit}

    async def claim_roulette(self, user_id: int, day: Any, limit: int = 1) -> int | None:
        """Атомарно тратит один спин рулетки. Возвращает остаток или None."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                update players
                   set roulette_uses = case when roulette_day = $2 then roulette_uses + 1 else 1 end,
                       roulette_limit = case when roulette_day = $2 then roulette_limit else $3 end,
                       roulette_day = $2,
                       updated_at = now()
                 where user_id = $1
                   and (roulette_day is distinct from $2 or roulette_uses < roulette_limit)
                returning roulette_limit - roulette_uses as left
                """,
                user_id,
                day,
                int(limit),
            )
        return None if row is None else int(row["left"])

    async def roulette_left(self, user_id: int, day: Any, limit: int = 1) -> int:
        """Сколько спинов рулетки осталось на текущие сутки."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select roulette_day, roulette_uses, roulette_limit "
                "from players where user_id = $1",
                user_id,
            )
        if row is None:
            return 0
        if row["roulette_day"] != day:
            return int(limit)
        return max(0, int(row["roulette_limit"]) - int(row["roulette_uses"]))

    async def player_points(self, user_id: int) -> int:
        """Очки игрока по базе — без маркета и кэшей."""
        async with self._p().acquire() as con:
            return int(
                await con.fetchval(
                    "select coalesce(bonus_points, 0) from players "
                    "where user_id = $1::bigint",
                    int(user_id),
                )
                or 0
            )

    async def spend_points(self, user_id: int, amount: int) -> bool:
        """Списать очки, только если их хватает. False — не хватило."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "update players set bonus_points = bonus_points - $2 "
                "where user_id = $1 and bonus_points >= $2 "
                "returning bonus_points",
                int(user_id),
                int(amount),
            )
            return row is not None

    async def grant_spin_limit(
        self, user_id: int, day: Any, amount: int, default_limit: int = 1
    ) -> int:
        """Выдаёт дополнительные спины рулетки на текущие сутки."""
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select roulette_day, roulette_uses, roulette_limit "
                    "from players where user_id = $1 for update",
                    user_id,
                )
                if row is None:
                    return int(amount)
                if row["roulette_day"] != day:
                    uses, limit = 0, int(default_limit)
                else:
                    uses = int(row["roulette_uses"])
                    limit = int(row["roulette_limit"])
                new_limit = limit + int(amount)
                await con.execute(
                    """
                    update players
                       set roulette_day = $2,
                           roulette_uses = $3,
                           roulette_limit = $4,
                           updated_at = now()
                     where user_id = $1
                    """,
                    user_id,
                    day,
                    uses,
                    new_limit,
                )
                return max(0, new_limit - uses)

    async def get_setting(self, key: str) -> str | None:
        async with self._p().acquire() as con:
            return await con.fetchval(
                "select value from app_settings where key = $1", str(key)
            )

    async def set_setting(self, key: str, value: str) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "insert into app_settings (key, value) values ($1, $2) "
                "on conflict (key) do update set value = excluded.value",
                str(key),
                str(value),
            )

    async def reset_progress(self, user_id: int) -> None:
        """Полный сброс прогресса: коллекции, экономики и активностей.

        Аккаунт остаётся, логи (game_log, points_log, shop_log, promo_uses)
        не трогаем — иначе потеряется история и можно будет повторно
        активировать промокоды.
        """
        uid = int(user_id)
        wipe = (
            "collection",
            "inventory",
            "cases",
            "card_packs",
            "case_limits",
            "accessories",
            "pets_owned",
            "eggs_owned",
            "incubator",
            "incubator_upgrades",
            "yugi",
            "yugi_buildings",
            "yugi_flags",
            "yugi_upgrades",
            "stock_holdings",
            "stock_reroll",
            "event_players",
            "event_quests",
            "santa_bought",
            "santa_levels",
            "santa_progress",
            "kopilka",
            "daily_reward",
            "drops",
            "quest_claim",
            "mega_quest",
            "profile_tags",
            "profile_rewards",
            "casino_lost",
            "gem_drops",
            "numbers_plates",
            "numbers_profile",
            "numbers_upgrades",
        )
        async with self._p().acquire() as con:
            async with con.transaction():
                for table in wipe:
                    await con.execute(
                        f"delete from {table} where user_id = $1", uid
                    )
                await con.execute(
                    """
                    update players
                       set bonus_points = 0,
                           crystals = 0,
                           xp = 0,
                           wins = 0,
                           losses = 0,
                           draws = 0,
                           kills = 0,
                           favorite_card = null,
                           rating = 5.0,
                           rating_today = 0,
                           vip_until = null,
                           vip_day = null,
                           rewarded_level = 0,
                           drop_uses = 0,
                           roulette_uses = 0,
                           casino_uses = 0,
                           crystal_uses = 0,
                           updated_at = now()
                     where user_id = $1
                    """,
                    uid,
                )
                # строки настроек может не быть вообще — тогда INSERT
                await con.execute(
                    """
                    insert into player_prefs (user_id, prefs)
                    values ($1, jsonb_build_object(
                                   'pinned', '""'::jsonb,
                                   'dungeon_reset_ask', 'true'::jsonb))
                    on conflict (user_id) do update
                       set prefs = jsonb_set(
                             jsonb_set(coalesce(player_prefs.prefs, '{}'::jsonb),
                                       '{pinned}', '""'::jsonb, true),
                             '{dungeon_reset_ask}', 'true'::jsonb, true)
                    """,
                    uid,
                )

    async def log_points(
        self,
        user_id: int,
        amount: int,
        source: str,
        detail: str = "",
        con: Any = None,
    ) -> None:
        """Журнал начислений и списаний: чтобы потом отвечать «откуда очки»."""
        try:
            query = (
                "insert into points_log (user_id, amount, source, detail) "
                "values ($1, $2, $3, $4)"
            )
            args = (int(user_id), int(amount), str(source)[:40], str(detail)[:200])
            if con is not None:
                await con.execute(query, *args)
                return
            async with self._p().acquire() as own:
                await own.execute(query, *args)
        except Exception:  # noqa: BLE001 - журнал не должен ломать игру
            pass

    async def add_points(
        self, user_id: int, amount: int, source: str = "add_points", detail: str = ""
    ) -> int:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                update players set bonus_points = bonus_points + $2
                 where user_id = $1
                returning bonus_points
                """,
                user_id,
                int(amount),
            )
            await self.log_points(user_id, int(amount), source, detail, con)
        return int(row["bonus_points"]) if row else 0

    async def add_case(self, user_id: int, source: str = "roulette") -> int:
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "insert into cases (user_id, source) values ($1, $2) returning id",
                user_id,
                source,
            )
        return int(value)

    # ----------------------------------------------------------------- #
    # Кристаллы, спины пачкой и настройки игрока
    # ----------------------------------------------------------------- #

    async def player_crystals(self, user_id: int) -> int:
        """Баланс кристаллов."""
        async with self._p().acquire() as con:
            return int(
                await con.fetchval(
                    "select coalesce(crystals, 0) from players where user_id = $1::bigint",
                    int(user_id),
                )
                or 0
            )

    async def add_crystals(self, user_id: int, amount: int) -> int:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                update players set crystals = greatest(0, crystals + $2)
                 where user_id = $1
                returning crystals
                """,
                int(user_id),
                int(amount),
            )
        return int(row["crystals"]) if row else 0

    async def spend_crystals(self, user_id: int, amount: int) -> bool:
        """Списать кристаллы, только если их хватает."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "update players set crystals = crystals - $2 "
                "where user_id = $1 and crystals >= $2 "
                "returning crystals",
                int(user_id),
                int(amount),
            )
            return row is not None

    async def claim_roulette_many(
        self, user_id: int, day: Any, count: int, limit: int = 1
    ) -> int | None:
        """Атомарно тратит несколько спинов классической рулетки.

        Возвращает остаток или None, если спинов не хватает на всю пачку.
        Частичного списания нет: либо крутится всё запрошенное, либо ничего.
        """
        count = max(1, int(count))
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select roulette_day, roulette_uses, roulette_limit "
                    "from players where user_id = $1 for update",
                    int(user_id),
                )
                if row is None:
                    return None
                if row["roulette_day"] != day:
                    uses, hard_limit = 0, int(limit)
                else:
                    uses = int(row["roulette_uses"])
                    hard_limit = int(row["roulette_limit"])
                if uses + count > hard_limit:
                    return None
                uses += count
                await con.execute(
                    """
                    update players
                       set roulette_day = $2,
                           roulette_uses = $3,
                           roulette_limit = $4,
                           updated_at = now()
                     where user_id = $1
                    """,
                    int(user_id),
                    day,
                    uses,
                    hard_limit,
                )
                return hard_limit - uses

    async def claim_crystal_spins(
        self,
        user_id: int,
        day: Any,
        count: int,
        price: int,
        free_per_day: int = 1,
    ) -> dict[str, Any]:
        """Спины кристальной рулетки: сначала бесплатный, потом за очки.

        Всё в одной транзакции с блокировкой строки игрока: два нажатия подряд
        не могут списать один и тот же спин или увести очки в минус.
        """
        count = max(1, int(count))
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select crystal_day, crystal_uses, "
                    "coalesce(bonus_points, 0) as points "
                    "from players where user_id = $1 for update",
                    int(user_id),
                )
                if row is None:
                    return {"ok": False, "error": "Игрок не найден"}
                if row["crystal_day"] != day:
                    uses = 0
                    free_left = int(free_per_day)
                else:
                    uses = int(row["crystal_uses"])
                    free_left = max(0, int(free_per_day) - uses)
                free_used = min(free_left, count)
                paid = count - free_used
                cost = paid * max(0, int(price))
                if cost > int(row["points"]):
                    return {
                        "ok": False,
                        "error": f"Не хватает очков: нужно {cost} за {paid} спин",
                        "need": cost,
                        "points": int(row["points"]),
                    }
                await con.execute(
                    """
                    update players
                       set crystal_day = $2,
                           crystal_uses = $3,
                           bonus_points = bonus_points - $4,
                           updated_at = now()
                     where user_id = $1
                    """,
                    int(user_id),
                    day,
                    uses + count,
                    cost,
                )
                return {
                    "ok": True,
                    "free_used": free_used,
                    "paid": paid,
                    "cost": cost,
                    "free_left": max(0, int(free_per_day) - (uses + count)),
                }

    async def crystal_spins_left(
        self, user_id: int, day: Any, free_per_day: int = 1
    ) -> int:
        """Сколько бесплатных спинов кристальной рулетки осталось."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select crystal_day, crystal_uses from players where user_id = $1",
                int(user_id),
            )
        if row is None or row["crystal_day"] != day:
            return int(free_per_day)
        return max(0, int(free_per_day) - int(row["crystal_uses"]))

    # ----------------------------------------------------------------- #
    # Новый магазин: покупки, ежедневка, мегаквест, кристаллы с мобов
    # ----------------------------------------------------------------- #

    async def shop_purchased(
        self, user_id: int, scope: str, item_ids: list[str]
    ) -> set[str]:
        """Что из этого списка игрок уже покупал (акции одноразовые)."""
        if not item_ids:
            return set()
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select item_id from shop_purchase "
                "where user_id = $1 and scope = $2 and item_id = any($3::text[])",
                int(user_id),
                str(scope),
                [str(i) for i in item_ids],
            )
        return {str(row["item_id"]) for row in rows}

    async def buy_offer(
        self,
        user_id: int,
        *,
        scope: str,
        item_id: str,
        period: int,
        price: int,
        currency: str,
        bundle: dict[str, Any],
    ) -> dict[str, Any]:
        """Покупка акции или пака: отметить, списать, выдать — одной транзакцией.

        Возвращает {"ok", "granted", "balance", "crystals"}; при нехватке
        валюты или повторной покупке — {"ok": False, "error"}.
        """
        from . import bundles as bundles_mod

        async with self._p().acquire() as con:
            async with con.transaction():
                added = await con.fetchval(
                    """
                    insert into shop_purchase (user_id, scope, item_id, period, price, currency)
                    values ($1, $2, $3, $4, $5, $6)
                    on conflict (user_id, scope, item_id) do nothing
                    returning user_id
                    """,
                    int(user_id),
                    str(scope),
                    str(item_id),
                    int(period),
                    int(price),
                    str(currency),
                )
                if added is None:
                    return {"ok": False, "error": "Этот товар уже куплен"}

                column = "crystals" if currency == "gems" else "bonus_points"
                row = await con.fetchrow(
                    f"update players set {column} = {column} - $2 "
                    f"where user_id = $1 and {column} >= $2 "
                    f"returning {column} as left, bonus_points, crystals",
                    int(user_id),
                    int(price),
                )
                if row is None:
                    # транзакция откатится сама: отметка о покупке не останется
                    have = await con.fetchval(
                        f"select coalesce({column}, 0) from players where user_id = $1",
                        int(user_id),
                    )
                    raise _NotEnough(int(have or 0), int(price), str(currency))
                granted = await bundles_mod.grant(self, con, user_id, bundle)
        return {
            "ok": True,
            "granted": granted,
            "balance": int(row["bonus_points"]),
            "crystals": int(row["crystals"]),
        }

    async def add_card_packs(self, user_id: int, count: int, source: str = "shop") -> int:
        """Кладёт в инвентарь купленные паки карточек."""
        count = max(0, int(count))
        if count <= 0:
            return 0
        async with self._p().acquire() as con:
            await con.execute(
                "insert into card_packs (user_id, source) "
                "select $1, $2 from generate_series(1, $3::integer)",
                int(user_id),
                str(source),
                count,
            )
            return int(
                await con.fetchval(
                    "select count(*) from card_packs where user_id = $1 and not opened",
                    int(user_id),
                )
                or 0
            )

    async def card_packs(self, user_id: int, limit: int = 20) -> list[int]:
        """Неоткрытые паки: id по порядку покупки."""
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select id from card_packs where user_id = $1 and not opened "
                "order by id limit $2",
                int(user_id),
                max(1, int(limit)),
            )
        return [int(row["id"]) for row in rows]

    async def open_card_pack(self, user_id: int, pack_id: int) -> bool:
        """Отмечает пак открытым. False — его уже открыли или он не ваш."""
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "update card_packs set opened = true "
                "where id = $1 and user_id = $2 and not opened returning id",
                int(pack_id),
                int(user_id),
            )
        return value is not None

    async def chat_setting(self, chat_id: int, key: str) -> str | None:
        """Настройка конкретного чата: группы или лички (chat_id = id игрока)."""
        async with self._p().acquire() as con:
            return await con.fetchval(
                "select value from chat_settings where chat_id = $1 and key = $2",
                int(chat_id),
                str(key),
            )

    async def set_chat_setting(self, chat_id: int, key: str, value: str) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "insert into chat_settings (chat_id, key, value, updated_at) "
                "values ($1, $2, $3, now()) "
                "on conflict (chat_id, key) do update "
                "set value = excluded.value, updated_at = now()",
                int(chat_id),
                str(key),
                str(value),
            )

    async def chats_alerts_off(self, key: str = "alerts_stocks") -> set[int]:
        """Кто выключил уведомления у себя: id групп и id личек."""
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select chat_id from chat_settings where key = $1 and value = '0'",
                str(key),
            )
        return {int(row["chat_id"]) for row in rows}

    # ----------------------------------------------------------------- #
    # Питомцы, инкубатор и ивент Санты
    # ----------------------------------------------------------------- #

    async def pets_owned(self, user_id: int) -> list[dict[str, Any]]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select pet_id, level, equipped from pets_owned "
                "where user_id = $1 order by level desc, pet_id",
                int(user_id),
            )
        return [
            {"pet_id": str(r["pet_id"]), "level": int(r["level"]), "equipped": bool(r["equipped"])}
            for r in rows
        ]

    # ----------------------------------------------------------------- #
    # Адвент-календарь
    # ----------------------------------------------------------------- #

    # ----------------------------------------------------------------- #
    # Подписки
    # ----------------------------------------------------------------- #

    async def follow(self, follower_id: int, target_id: int) -> bool:
        if int(follower_id) == int(target_id):
            return False
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "insert into follows (follower_id, target_id) values ($1, $2) "
                "on conflict do nothing returning 1",
                int(follower_id),
                int(target_id),
            )
        return row is not None

    async def unfollow(self, follower_id: int, target_id: int) -> bool:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "delete from follows where follower_id = $1 and target_id = $2 "
                "returning 1",
                int(follower_id),
                int(target_id),
            )
        return row is not None

    async def social(self, user_id: int) -> dict[str, int]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select (select count(*) from follows where target_id = $1) as followers, "
                "(select count(*) from follows where follower_id = $1) as following",
                int(user_id),
            )
        return {"followers": int(row["followers"]), "following": int(row["following"])}

    async def is_following(self, follower_id: int, target_id: int) -> bool:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select 1 from follows where follower_id = $1 and target_id = $2",
                int(follower_id),
                int(target_id),
            )
        return row is not None

    async def follow_list(self, user_id: int, kind: str) -> list[dict[str, Any]]:
        """Кто подписан на игрока или на кого подписан он."""
        column = "follower_id" if kind == "followers" else "target_id"
        other = "target_id" if kind == "followers" else "follower_id"
        async with self._p().acquire() as con:
            rows = await con.fetch(
                f"select p.user_id, p.first_name, p.username, f.created_at "
                f"from follows f join players p on p.user_id = f.{column} "
                f"where f.{other} = $1 order by f.created_at desc limit 100",
                int(user_id),
            )
        return [
            {
                "id": int(r["user_id"]),
                "name": r["first_name"] or r["username"] or "игрок",
            }
            for r in rows
        ]

    async def set_hide_social(self, user_id: int, hidden: bool) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update players set hide_social = $2 where user_id = $1",
                int(user_id),
                bool(hidden),
            )

    async def player_number(self, user_id: int) -> int:
        """Порядковый номер регистрации: 1 у самого первого игрока."""
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "select count(*) from players p2 where p2.created_at <= "
                "(select created_at from players where user_id = $1)",
                int(user_id),
            )
        return int(value or 0)

    async def advent_claimed(self, user_id: int) -> set[int]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select day from advent_claims where user_id = $1", int(user_id)
            )
        return {int(row["day"]) for row in rows}

    async def advent_mark(self, user_id: int, day: int) -> bool:
        """Отмечает день как забранный. False — уже был забран."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "insert into advent_claims (user_id, day) values ($1, $2) "
                "on conflict do nothing returning 1",
                int(user_id),
                int(day),
            )
        return row is not None

    async def add_pet(self, user_id: int, pet_id: str, level: int = 1, source: str = "egg") -> bool:
        """Выдаёт пета. False — он уже есть (тогда поднимаем уровень)."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                insert into pets_owned (user_id, pet_id, level, source)
                values ($1, $2, $3, $4)
                on conflict (user_id, pet_id) do update
                   set level = greatest(pets_owned.level, excluded.level)
                returning (xmax = 0) as fresh
                """,
                int(user_id),
                str(pet_id),
                max(1, int(level)),
                str(source),
            )
        return bool(row["fresh"]) if row else False

    async def equip_pet(self, user_id: int, pet_id: str | None) -> bool:
        """Надеть одного пета (или снять всех пустым id)."""
        async with self._p().acquire() as con:
            async with con.transaction():
                await con.execute(
                    "update pets_owned set equipped = false where user_id = $1",
                    int(user_id),
                )
                if not pet_id:
                    return True
                row = await con.fetchrow(
                    "update pets_owned set equipped = true "
                    "where user_id = $1 and pet_id = $2 returning pet_id",
                    int(user_id),
                    str(pet_id),
                )
                return row is not None

    async def equipped_pet(self, user_id: int) -> dict[str, Any] | None:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select pet_id, level from pets_owned "
                "where user_id = $1 and equipped order by pet_id limit 1",
                int(user_id),
            )
        if row is None:
            return None
        return {"pet_id": str(row["pet_id"]), "level": int(row["level"])}

    async def add_eggs(self, user_id: int, egg_id: str, count: int = 1) -> int:
        count = max(0, int(count))
        if count <= 0:
            return 0
        async with self._p().acquire() as con:
            await con.execute(
                "insert into eggs_owned (user_id, egg_id) "
                "select $1, $2 from generate_series(1, $3::integer)",
                int(user_id),
                str(egg_id),
                count,
            )
            return int(
                await con.fetchval(
                    "select count(*) from eggs_owned where user_id = $1 and not used",
                    int(user_id),
                )
                or 0
            )

    async def egg_count(self, user_id: int, egg_id: str | None = None) -> int:
        sql = "select count(*) from eggs_owned where user_id = $1 and not used"
        args: list[Any] = [int(user_id)]
        if egg_id:
            sql += " and egg_id = $2"
            args.append(str(egg_id))
        async with self._p().acquire() as con:
            return int(await con.fetchval(sql, *args) or 0)

    async def take_egg(self, user_id: int, egg_id: str) -> bool:
        """Списывает одно яйцо из инвентаря под инкубацию."""
        async with self._p().acquire() as con:
            row = await con.fetchval(
                "update eggs_owned set used = true where id = ("
                "  select id from eggs_owned where user_id = $1 and egg_id = $2 and not used "
                "  order by id limit 1 for update skip locked"
                ") returning id",
                int(user_id),
                str(egg_id),
            )
        return row is not None

    async def incubator(self, user_id: int) -> list[dict[str, Any]]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select slot, egg_id, started_at, ready_at, hatched from incubator "
                "where user_id = $1 order by slot",
                int(user_id),
            )
        return [
            {
                "slot": int(r["slot"]),
                "egg_id": str(r["egg_id"]),
                "started_at": r["started_at"],
                "ready_at": r["ready_at"],
                "hatched": bool(r["hatched"]),
            }
            for r in rows
        ]

    async def incubator_put(self, user_id: int, slot: int, egg_id: str, seconds: int) -> bool:
        """Ставит яйцо в клетку. False — клетка занята."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                insert into incubator (user_id, slot, egg_id, ready_at)
                values ($1, $2, $3, now() + make_interval(secs => $4))
                on conflict (user_id, slot) do update
                   set egg_id = excluded.egg_id,
                       started_at = now(),
                       ready_at = excluded.ready_at,
                       hatched = false
                 where incubator.hatched
                returning slot
                """,
                int(user_id),
                int(slot),
                str(egg_id),
                int(seconds),
            )
        return row is not None

    async def incubator_hatch(self, user_id: int, slot: int) -> bool:
        """Забирает готовое яйцо. False — ещё не готово."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "update incubator set hatched = true "
                "where user_id = $1 and slot = $2 and not hatched and ready_at <= now() "
                "returning slot",
                int(user_id),
                int(slot),
            )
        return row is not None

    async def incubator_upgrades(self, user_id: int) -> dict[str, int]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select kind, level from incubator_upgrades where user_id = $1",
                int(user_id),
            )
        return {str(r["kind"]): int(r["level"]) for r in rows}

    async def incubator_upgrade(self, user_id: int, kind: str, price: int, max_level: int) -> int | None:
        """Покупает уровень прокачки клетки. None — нет денег или максимум."""
        async with self._p().acquire() as con:
            async with con.transaction():
                current = await con.fetchval(
                    "select coalesce(level, 0) from incubator_upgrades "
                    "where user_id = $1 and kind = $2",
                    int(user_id),
                    str(kind),
                )
                level = int(current or 0)
                if level >= int(max_level):
                    return None
                row = await con.fetchrow(
                    "update players set bonus_points = bonus_points - $2 "
                    "where user_id = $1 and bonus_points >= $2 returning user_id",
                    int(user_id),
                    int(price),
                )
                if row is None:
                    return None
                await con.execute(
                    "insert into incubator_upgrades (user_id, kind, level) values ($1, $2, 1) "
                    "on conflict (user_id, kind) do update set level = incubator_upgrades.level + 1",
                    int(user_id),
                    str(kind),
                )
        return level + 1

    async def santa_progress(self, user_id: int) -> dict[str, Any]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select story_done, choice, levels_done from santa_progress where user_id = $1",
                int(user_id),
            )
            cleared = await con.fetch(
                "select level from santa_levels where user_id = $1 order by level",
                int(user_id),
            )
        if row is None:
            return {"story_done": False, "choice": None, "levels_done": 0,
                    "cleared": [int(r["level"]) for r in cleared]}
        return {
            "story_done": bool(row["story_done"]),
            "choice": row["choice"],
            "levels_done": int(row["levels_done"]),
            "cleared": [int(r["level"]) for r in cleared],
        }

    async def santa_choose(self, user_id: int, choice_id: str) -> bool:
        """Записывает решение из сюжетки. False — уже выбирал."""
        async with self._p().acquire() as con:
            async with con.transaction():
                current = await con.fetchval(
                    "select choice from santa_progress where user_id = $1 for update",
                    int(user_id),
                )
                if current is not None:
                    return False
                await con.execute(
                    """
                    insert into santa_progress (user_id, story_done, choice)
                    values ($1, true, $2)
                    on conflict (user_id) do update
                       set story_done = true, choice = $2, updated_at = now()
                    """,
                    int(user_id),
                    str(choice_id),
                )
        return True

    async def santa_clear_level(self, user_id: int, level: int) -> bool:
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "insert into santa_levels (user_id, level) values ($1, $2) "
                    "on conflict (user_id, level) do nothing returning level",
                    int(user_id),
                    int(level),
                )
                if row is None:
                    return False
                await con.execute(
                    "update santa_progress set levels_done = levels_done + 1, updated_at = now() "
                    "where user_id = $1",
                    int(user_id),
                )
        return True

    async def santa_bought(self, user_id: int, season: int, item_ids: list[str]) -> set[str]:
        if not item_ids:
            return set()
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select item_id from santa_bought "
                "where user_id = $1 and season = $2 and item_id = any($3::text[])",
                int(user_id),
                int(season),
                [str(i) for i in item_ids],
            )
        return {str(r["item_id"]) for r in rows}

    async def santa_buy(
        self, user_id: int, season: int, item_id: str, price: int, currency: str
    ) -> dict[str, Any]:
        """Покупка у Санты: отметить, списать, выдать — одной транзакцией."""
        column = "crystals" if currency == "gems" else "bonus_points"
        async with self._p().acquire() as con:
            async with con.transaction():
                added = await con.fetchval(
                    "insert into santa_bought (user_id, season, item_id, price, currency) "
                    "values ($1, $2, $3, $4, $5) "
                    "on conflict (user_id, season, item_id) do nothing returning user_id",
                    int(user_id),
                    int(season),
                    str(item_id),
                    int(price),
                    str(currency),
                )
                if added is None:
                    return {"ok": False, "error": "Этот товар уже куплен в этом сезоне"}
                row = await con.fetchrow(
                    f"update players set {column} = {column} - $2 "
                    f"where user_id = $1 and {column} >= $2 "
                    f"returning bonus_points, crystals",
                    int(user_id),
                    int(price),
                )
                if row is None:
                    raise _NotEnough(0, int(price), str(currency))
        return {
            "ok": True,
            "points": int(row["bonus_points"]),
            "gems": int(row["crystals"]),
        }

    async def grant_bundle(self, user_id: int, bundle: dict[str, Any]) -> list[str]:
        """Выдаёт набор наград отдельной транзакцией (ежедневка, мегаквест)."""
        from . import bundles as bundles_mod

        async with self._p().acquire() as con:
            async with con.transaction():
                return await bundles_mod.grant(self, con, int(user_id), bundle)

    async def daily_state(self, user_id: int) -> dict[str, Any]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select day, streak from daily_reward where user_id = $1",
                int(user_id),
            )
        if row is None:
            return {"day": None, "streak": 0}
        return {"day": row["day"], "streak": int(row["streak"])}

    async def daily_claim(self, user_id: int, day: Any) -> int | None:
        """Забирает ежедневную награду. None — уже забирали сегодня."""
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select day, streak from daily_reward where user_id = $1 for update",
                    int(user_id),
                )
                if row is not None and row["day"] == day:
                    return None
                if row is None:
                    streak = 1
                else:
                    previous = row["day"]
                    gap = (day - previous).days if previous is not None else 99
                    streak = int(row["streak"]) + 1 if gap == 1 else 1
                await con.execute(
                    """
                    insert into daily_reward (user_id, day, streak, claimed_at)
                    values ($1, $2, $3, now())
                    on conflict (user_id) do update
                       set day = excluded.day,
                           streak = excluded.streak,
                           claimed_at = now()
                    """,
                    int(user_id),
                    day,
                    streak,
                )
        return streak

    async def mega_claimed(self, user_id: int, week: str) -> bool:
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "select 1 from mega_quest where user_id = $1 and week = $2",
                int(user_id),
                str(week),
            )
        return value is not None

    async def mega_progress(self, user_id: int, sql: str, since: Any) -> int:
        """Сколько из цели сделано: SQL берётся из app/mega.py."""
        async with self._p().acquire() as con:
            value = await con.fetchval(sql, int(user_id), since)
        return int(value or 0)

    async def mega_claim(self, user_id: int, week: str) -> bool:
        """Отмечает награду мегаквеста. False — уже забирали."""
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "insert into mega_quest (user_id, week) values ($1, $2) "
                "on conflict (user_id, week) do nothing returning user_id",
                int(user_id),
                str(week),
            )
        return value is not None

    async def last_gem_drop(self, user_id: int) -> Any:
        async with self._p().acquire() as con:
            return await con.fetchval(
                "select max(created_at) from gem_drops where user_id = $1",
                int(user_id),
            )

    async def add_gem_drop(self, user_id: int, amount: int, zone: int) -> int:
        """Выдаёт кристаллы и пишет их в журнал (журнал же держит кулдаун)."""
        async with self._p().acquire() as con:
            async with con.transaction():
                await con.execute(
                    "insert into gem_drops (user_id, amount, zone) values ($1, $2, $3)",
                    int(user_id),
                    int(amount),
                    int(zone),
                )
                row = await con.fetchrow(
                    "update players set crystals = crystals + $2 where user_id = $1 "
                    "returning crystals",
                    int(user_id),
                    int(amount),
                )
        return int(row["crystals"]) if row else 0

    async def exchange_points_for_gems(
        self, user_id: int, gems: int, rate: int
    ) -> dict[str, Any]:
        """Обмен очков на кристаллы по курсу. Гемы за гемы не продаются."""
        gems = max(0, int(gems))
        price = gems * max(1, int(rate))
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "update players set bonus_points = bonus_points - $2 "
                    "where user_id = $1 and bonus_points >= $2 "
                    "returning bonus_points",
                    int(user_id),
                    price,
                )
                if row is None:
                    have = await con.fetchval(
                        "select coalesce(bonus_points, 0) from players where user_id = $1",
                        int(user_id),
                    )
                    return {
                        "ok": False,
                        "error": f"Не хватает очков: нужно {price}, у тебя {int(have or 0)}",
                    }
                crystals = await con.fetchval(
                    "update players set crystals = crystals + $2 where user_id = $1 "
                    "returning crystals",
                    int(user_id),
                    gems,
                )
        return {
            "ok": True,
            "gems": gems,
            "price": price,
            "balance": int(row["bonus_points"]),
            "crystals": int(crystals or 0),
        }

    async def get_prefs(self, user_id: int) -> dict[str, Any]:
        """Настройки игрока. Пусто — значит всё по умолчанию."""
        async with self._p().acquire() as con:
            raw = await con.fetchval(
                "select prefs from player_prefs where user_id = $1",
                int(user_id),
            )
        return as_json_dict(raw)

    async def set_prefs(self, user_id: int, patch: dict[str, Any]) -> dict[str, Any]:
        """Сливает патч с настройками игрока и возвращает целый словарь."""
        async with self._p().acquire() as con:
            async with con.transaction():
                await con.execute(
                    "insert into player_prefs (user_id) values ($1) "
                    "on conflict (user_id) do nothing",
                    int(user_id),
                )
                current = await con.fetchval(
                    "select prefs from player_prefs where user_id = $1 for update",
                    int(user_id),
                )
                merged = as_json_dict(current)
                merged.update(
                    {str(key): value for key, value in (patch or {}).items()}
                )
                await con.execute(
                    "update player_prefs set prefs = $2::jsonb, updated_at = now() "
                    "where user_id = $1",
                    int(user_id),
                    json.dumps(merged),
                )
        return merged

    async def user_cases(
        self,
        user_id: int,
        include_listed: bool = False,
        include_opened: bool = False,
    ) -> list[dict[str, Any]]:
        """По умолчанию — только закрытые кейсы, которые не на рынке.

        Открытый кейс остаётся в таблице как история, но игроку не показывается
        и повторно открыть его нельзя.
        """
        query = "select id, opened, listed, source, created_at from cases where user_id = $1"
        if not include_listed:
            query += " and listed = false"
        if not include_opened:
            query += " and opened = false"
        query += " order by id"
        async with self._p().acquire() as con:
            rows = await con.fetch(query, user_id)
        return [dict(row) for row in rows]



    # ------------------------------------------------------------------ #
    # Кликер: здания
    # ------------------------------------------------------------------ #

    async def yugi_golden_tick(self, user_id: int) -> dict[str, Any]:
        """Золотая печенька: показать новую или сообщить про активную."""
        from datetime import datetime, timedelta, timezone
        import random

        now = datetime.now(timezone.utc)
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select golden_until, frenzy_until, click_until from yugi "
                "where user_id = $1",
                user_id,
            )
            if row is None:
                return {"active": False, "frenzy": False, "click": False}
            until = row["golden_until"]
            if until is not None and until > now:
                return {
                    "active": True,
                    "until": until.isoformat(),
                    "frenzy": bool(row["frenzy_until"] and row["frenzy_until"] > now),
                    "click": bool(row["click_until"] and row["click_until"] > now),
                }
            # шанс появления на каждый опрос (~раз в 5-10 минут игры)
            # Котость множит и его: 8% × удача, но не больше 95%
            try:
                from . import petfx

                luck = 1.0 + await petfx.effect_from_pool(
                    self._p(), user_id, "chance_all"
                )
            except Exception:  # noqa: BLE001
                luck = 1.0
            if random.random() < min(0.95, 0.08 * luck):
                new_until = now + timedelta(seconds=13)
                await con.execute(
                    "update yugi set golden_until = $2 where user_id = $1",
                    user_id,
                    new_until,
                )
                return {"active": True, "until": new_until.isoformat(),
                        "frenzy": False, "click": False}
        return {"active": False, "frenzy": False, "click": False}

    async def yugi_golden_catch(self, user_id: int) -> dict[str, Any] | None:
        """Поймал печеньку: случайный бафф на сервере."""
        from datetime import datetime, timedelta, timezone
        import random

        now = datetime.now(timezone.utc)
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select golden_until, balance, total, frenzy_until, click_until "
                    "from yugi where user_id = $1 for update",
                    user_id,
                )
                if row is None:
                    return None
                until = row["golden_until"]
                if until is None or until <= now:
                    return None
                roll = random.random()
                await con.execute(
                    "update yugi set golden_until = null where user_id = $1", user_id
                )
                if roll < 0.45:
                    when = now + timedelta(seconds=77)
                    await con.execute(
                        "update yugi set frenzy_until = $2 where user_id = $1",
                        user_id, when,
                    )
                    return {"kind": "frenzy", "seconds": 77}
                if roll < 0.75:
                    when = now + timedelta(seconds=13)
                    await con.execute(
                        "update yugi set click_until = $2 where user_id = $1",
                        user_id, when,
                    )
                    return {"kind": "click", "seconds": 13}
                bonus = max(50, int(float(row["balance"]) * 0.15))
                await con.execute(
                    "update yugi set balance = balance + $2, total = total + $2 "
                    "where user_id = $1",
                    user_id, float(bonus),
                )
                return {"kind": "lucky", "bonus": bonus}

    async def yugi_chips_count(self, user_id: int) -> int:
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "select yugi_chips from players where user_id = $1", user_id
            )
        return int(value or 0)

    async def yugi_tree(self, user_id: int) -> list[str]:
        async with self._p().acquire() as con:
            raw = await con.fetchval("select yugi_tree from players where user_id = $1", user_id)
        import json

        return [str(x) for x in (json.loads(raw) if isinstance(raw, str) else list(raw or []))]

    async def yugi_ascend(self, user_id: int) -> dict[str, int] | None:
        """Вознесение: фишки за прожитое, обнуление прогресса."""
        from . import yugi as ymod

        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select yugi_chips, yugi_resets from players where user_id = $1 for update",
                    user_id,
                )
                total = await con.fetchval(
                    "select coalesce(total, 0) from yugi where user_id = $1 for update",
                    user_id,
                )
                gain = ymod.ascend_chips(float(total or 0))
                if gain < 1:
                    return None
                chips = int(row["yugi_chips"] or 0) + gain
                resets = int(row["yugi_resets"] or 0) + 1
                await con.execute(
                    "update players set yugi_chips = $2, yugi_resets = $3 where user_id = $1",
                    user_id,
                    chips,
                    resets,
                )
                await con.execute(
                    "update yugi set balance = 0, total = 0, taps = 0, "
                    "buildings = '{}'::jsonb, upgrades = '[]'::jsonb where user_id = $1",
                    user_id,
                )
        return {"gain": gain, "chips": chips, "resets": resets}

    async def yugi_buy_tree(self, user_id: int, node_id: str) -> int | None:
        """Покупка узла древа за фишки. None — нет фишек или уже куплен."""
        import json

        from . import yugi as ymod

        spec = ymod.TREE_BY_ID.get(node_id)
        if spec is None:
            return None
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select yugi_chips, yugi_tree from players where user_id = $1 for update",
                    user_id,
                )
                if row is None:
                    return None
                raw = row["yugi_tree"]
                tree = json.loads(raw) if isinstance(raw, str) else list(raw or [])
                if node_id in [str(x) for x in tree]:
                    return None
                cost = int(spec["cost"])
                chips = int(row["yugi_chips"] or 0)
                if chips < cost:
                    return None
                tree.append(node_id)
                await con.execute(
                    "update players set yugi_chips = yugi_chips - $2, yugi_tree = $3::jsonb "
                    "where user_id = $1",
                    user_id,
                    cost,
                    json.dumps(tree),
                )
        return cost

    async def yugi_buy_upgrade(self, user_id: int, upgrade_id: str) -> int | None:
        """Покупка апгрейда за Юги. None — нет денег, уже куплен или не дорос."""
        import json

        from . import yugi as ymod

        spec = ymod.UPGRADES_BY_ID.get(upgrade_id)
        if spec is None:
            return None
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select balance, buildings, upgrades from yugi "
                    "where user_id = $1 for update",
                    user_id,
                )
                if row is None:
                    return None
                raw_up = row["upgrades"]
                ups = json.loads(raw_up) if isinstance(raw_up, str) else list(raw_up or [])
                if upgrade_id in [str(x) for x in ups]:
                    return None
                raw_b = row["buildings"]
                owned = json.loads(raw_b) if isinstance(raw_b, str) else dict(raw_b or {})
                need = int(spec.get("need") or 0)
                target = spec.get("building")
                if need and target and int(owned.get(target, 0) or 0) < need:
                    return None
                cost = int(spec["cost"])
                if float(row["balance"]) < float(cost):
                    return None
                ups.append(upgrade_id)
                await con.execute(
                    "update yugi set balance = balance - $2, upgrades = $3::jsonb "
                    "where user_id = $1",
                    user_id,
                    float(cost),
                    json.dumps(ups),
                )
        return cost

    async def yugi_buildings(self, user_id: int) -> dict[str, int]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select building_id, count from yugi_buildings where user_id = $1",
                user_id,
            )
        return {str(r["building_id"]): int(r["count"]) for r in rows}

    async def yugi_buy_building(self, user_id: int, building_id: str, count: int = 1) -> int | None:
        """Покупка здания за Юги. None — не хватило баланса.

        Здания уже описаны в app/yugi.py (цена, рост, производство) и
        лежат в yugi.buildings как jsonb.
        """
        import json

        from . import yugi as ymod

        spec = ymod.BUILDINGS_BY_ID.get(building_id)
        if spec is None:
            return None
        count = max(1, min(100, int(count)))
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select balance, buildings from yugi where user_id = $1 for update",
                    user_id,
                )
                if row is None:
                    return None
                raw = row["buildings"]
                owned_map = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
                owned = int(owned_map.get(building_id, 0) or 0)
                cost = sum(
                    ymod.building_cost(spec, owned + i) for i in range(count)
                )
                if float(row["balance"]) < float(cost):
                    return None
                owned_map[building_id] = owned + count
                await con.execute(
                    "update yugi set balance = balance - $2, buildings = $3::jsonb "
                    "where user_id = $1",
                    user_id,
                    float(cost),
                    json.dumps(owned_map),
                )
        return int(cost)

    async def _case_limit(self, con: Any, user_id: int, now: Any) -> dict[str, Any]:
        from . import cases as cases_mod

        row = await con.fetchrow(
            "select day, used, last_at from case_limits where user_id = $1", user_id
        )
        if row is None or row["day"] != now.date():
            return {"used": 0, "last_at": None, "wait": 0, "left": cases_mod.OPEN_PER_DAY}
        last = row["last_at"]
        wait = 0
        if last is not None:
            passed = (now - last).total_seconds()
            if passed < cases_mod.OPEN_COOLDOWN_SECONDS:
                wait = int(cases_mod.OPEN_COOLDOWN_SECONDS - passed) + 1
        used = int(row["used"])
        return {
            "used": used,
            "last_at": last,
            "wait": wait,
            "left": max(0, cases_mod.OPEN_PER_DAY - used),
        }

    async def case_limit(self, user_id: int) -> dict[str, Any]:
        """Можно ли открыть кейс: сколько ждать и сколько осталось на сутки."""
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        async with self._p().acquire() as con:
            return await self._case_limit(con, user_id, now)

    async def buy_case_d(self, user_id: int, price: int) -> bool:
        """Покупка кейса «7Д класс». False — не хватает очков."""
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "update players set bonus_points = bonus_points - $2 "
                    "where user_id = $1 and bonus_points >= $2 returning user_id",
                    user_id,
                    int(price),
                )
                if row is None:
                    return False
                await con.execute(
                    "insert into cases (user_id, source) values ($1, 'case_d')",
                    user_id,
                )
        return True

    async def _case_bump(self, con: Any, user_id: int, now: Any) -> None:
        await con.execute(
            "insert into case_limits (user_id, day, used, last_at) "
            "values ($1, $2, 1, $3) "
            "on conflict (user_id) do update set "
            "  day = excluded.day, "
            "  used = case when case_limits.day = excluded.day "
            "              then case_limits.used + 1 else 1 end, "
            "  last_at = excluded.last_at",
            user_id,
            now.date(),
            now,
        )

    async def open_case(self, user_id: int, case_id: int) -> bool:
        """Помечает кейс открытым. False — кейса нет, он открыт или на продаже.

        Лимитов тут НЕТ: ограничение стоит на ОБМЕНЕ Югов на кейсы
        (см. yugi_buy_cases), а не на открытии.
        """
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                update cases set opened = true, opened_at = now()
                 where id = $1 and user_id = $2 and opened = false and listed = false
                returning id
                """,
                int(case_id),
                user_id,
            )
        return row is not None

    async def add_card(
        self, user_id: int, card_id: str, xp: bool = True
    ) -> int:
        from . import levels as levels_mod

        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                insert into collection (user_id, card_id, count)
                values ($1, $2, 1)
                on conflict (user_id, card_id) do update set count = collection.count + 1
                returning count
                """,
                user_id,
                card_id,
            )
            count = int(row["count"])
            if xp:
                await self.grant_xp(user_id, levels_mod.XP_PER_CARD, con=con)
            return count

    # ------------------------------------------------------------------ #
    # Уровни
    # ------------------------------------------------------------------ #

    async def grant_xp(self, user_id: int, amount: int, con: Any = None) -> int:
        """Начисляет опыт. Награды за уровни выдаются лениво (apply_pending_levels)."""
        amount = int(amount)
        if amount == 0:
            return 0
        # Пет Одди добавляет процент к опыту: считается один раз на начисление.
        try:
            from . import petfx

            bonus = await petfx.effect_from_pool(self._p(), user_id, "xp")
            if bonus > 0:
                amount = int(round(amount * (1.0 + bonus)))
        except Exception:  # noqa: BLE001 - опыт важнее бонуса
            pass
        query = (
            "update players set xp = xp + $2::integer, updated_at = now() "
            "where user_id = $1 returning xp"
        )
        if con is not None:
            row = await con.fetchrow(query, user_id, amount)
        else:
            async with self._p().acquire() as own:
                row = await own.fetchrow(query, user_id, amount)
        return int(row["xp"]) if row else 0

    async def grant_shares(self, user_id: int, amount: int) -> int:
        """Выдаёт акции случайной компании в пределах лимита на монету."""
        import random as _random

        from . import stocks as stocks_mod

        amount = max(0, int(amount))
        if amount <= 0:
            return 0
        slug = str(_random.choice(list(stocks_mod.STOCKS))["slug"])
        async with self._p().acquire() as con:
            async with con.transaction():
                stock = await con.fetchrow(
                    "select id, price from stocks where slug = $1 for update", slug
                )
                if stock is None:
                    return 0
                row = await con.fetchrow(
                    "select shares from stock_holdings "
                    "where user_id = $1 and stock_id = $2",
                    user_id,
                    int(stock["id"]),
                )
                have = int(row["shares"]) if row else 0
                give = max(0, min(amount, stocks_mod.MAX_PER_STOCK - have))
                if give <= 0:
                    return 0
                await con.execute(
                    """
                    insert into stock_holdings (user_id, stock_id, shares, spent)
                    values ($1, $2, $3, $4)
                    on conflict (user_id, stock_id) do update
                       set shares = stock_holdings.shares + $3,
                           spent = stock_holdings.spent + $4
                    """,
                    user_id,
                    int(stock["id"]),
                    give,
                    int(stock["price"]) * give,
                )
        return give

    async def _grant_level_rewards(self, user_id: int, level: int) -> list[str]:
        import random as _random

        from . import levels as levels_mod
        from .cards import CARDS_BY_RARITY, SECRET_CARD_IDS
        from .gacha import DROPS_PER_DAY, day_key
        from .roulette import SPINS_PER_DAY, roulette_day_key

        lines: list[str] = []
        for reward in levels_mod.rewards_for(level):
            kind = reward["kind"]
            if kind == "points":
                await self.add_points(user_id, int(reward["amount"]))
            elif kind == "drops":
                await self.grant_drop_limit(
                    user_id, day_key(), int(reward["amount"]), DROPS_PER_DAY
                )
            elif kind == "spins":
                await self.grant_spin_limit(
                    user_id,
                    roulette_day_key(),
                    int(reward["amount"]),
                    SPINS_PER_DAY,
                )
            elif kind == "cases":
                for _ in range(int(reward["amount"])):
                    await self.add_case(user_id, "level")
            elif kind == "card":
                pool = [
                    card
                    for card in CARDS_BY_RARITY.get(str(reward["rarity"]), [])
                    if card.card_id not in SECRET_CARD_IDS
                ]
                if pool:
                    await self.add_card(
                        user_id, _random.choice(pool).card_id, xp=False
                    )
            elif kind == "shares":
                await self.grant_shares(user_id, int(reward["amount"]))
            lines.append(levels_mod.describe(reward))
        return lines

    async def apply_pending_levels(self, user_id: int) -> dict:
        """Выдаёт награды за все неотыгранные уровни игрока."""
        from . import levels as levels_mod

        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select xp, rewarded_level from players "
                    "where user_id = $1 for update",
                    user_id,
                )
                if row is None:
                    return {"levels": [], "rewards": [], "level": 1}
                target = levels_mod.level_from_xp(int(row["xp"]))
                start = int(row["rewarded_level"] or 1)
                if target <= start:
                    return {"levels": [], "rewards": [], "level": target}
                await con.execute(
                    "update players set rewarded_level = $2, updated_at = now() "
                    "where user_id = $1",
                    user_id,
                    target,
                )
        gained = list(range(start + 1, target + 1))
        rewards: list[str] = []
        for level in gained:
            rewards.extend(await self._grant_level_rewards(user_id, level))
        return {"levels": gained, "rewards": rewards, "level": target}

    async def add_drop(self, user_id: int, chat_id: int | None, card_id: str, day: Any) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "insert into drops (user_id, chat_id, card_id, day_key) values ($1, $2, $3, $4)",
                user_id,
                chat_id,
                card_id,
                day,
            )

    async def get_collection(self, user_id: int) -> dict[str, int]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select card_id, count from collection where user_id = $1", user_id
            )
        return {row["card_id"]: int(row["count"]) for row in rows}

    async def collection_points(self, user_id: int) -> int:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                select coalesce(sum(c.points), 0) as points, count(*) as unique_cards,
                       coalesce(sum(col.count), 0) as total_cards
                  from collection col
                  join cards c on c.card_id = col.card_id
                 where col.user_id = $1
                """,
                user_id,
            )
        return int(row["points"])

    async def get_card_kills(self, user_id: int) -> dict[str, int]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select card_id, kills from collection where user_id = $1", user_id
            )
        return {row["card_id"]: int(row["kills"]) for row in rows}

    async def collection_stats(self, user_id: int) -> dict[str, int]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                select coalesce(sum(c.points), 0) as points,
                       count(col.card_id) as unique_cards,
                       coalesce(sum(col.count), 0) as total_cards,
                       coalesce(sum(col.kills), 0) as card_kills
                  from collection col
                  join cards c on c.card_id = col.card_id
                 where col.user_id = $1
                """,
                user_id,
            )
            bonus = await con.fetchval(
                "select coalesce(bonus_points, 0) from players where user_id = $1", user_id
            )
            # улучшенные копии живут в inventory и в прошлую сумму не попадали
            inv_points = await con.fetchval(
                """
                select coalesce(sum(c.points), 0)
                  from inventory i join cards c on c.card_id = i.card_id
                 where i.user_id = $1
                """,
                user_id,
            )
        bonus = int(bonus or 0)
        points = int(row["points"]) + int(inv_points or 0)
        # Очки — единая валюта: баланс и есть счёт игрока, а points — справочная
        # стоимость коллекции (за неё очки уже начислены при выпадении).
        return {
            "points": points,
            "bonus": bonus,
            "total": max(0, bonus),
            "unique_cards": int(row["unique_cards"]),
            "total_cards": int(row["total_cards"]),
            "card_kills": int(row["card_kills"]),
        }

    async def touch_chat(self, chat_id: int, kind: str, title: str | None = None) -> None:
        """Запоминает чат — из него потом идёт админская рассылка."""
        async with self._p().acquire() as con:
            await con.execute(
                """
                insert into chats (chat_id, kind, title) values ($1, $2, $3)
                on conflict (chat_id) do update
                   set kind = excluded.kind,
                       title = coalesce(excluded.title, chats.title),
                       last_seen = now(),
                       left_at = null
                """,
                chat_id,
                kind,
                title,
            )

    async def mark_chat_left(self, chat_id: int) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update chats set left_at = now() where chat_id = $1", chat_id
            )

    async def broadcast_players(self) -> list[int]:
        """Все игроки для рассылки в личку.

        Кому бот не писал раньше, Telegram не даст написать первым —
        такие просто посчитаются как «не дошло».
        """
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select user_id from players "
                "where not dm_blocked "
                "order by last_seen desc nulls last"
            )
        return [int(row["user_id"]) for row in rows]

    async def mark_dm_blocked(self, user_id: int) -> None:
        """Бот не смог написать в личку: больше не пытаемся."""
        async with self._p().acquire() as con:
            await con.execute(
                "update players set dm_blocked = true where user_id = $1",
                int(user_id),
            )

    async def broadcast_targets(self) -> list[int]:
        """Живые группы и супергруппы. Лички в рассылку не попадают."""
        async with self._p().acquire() as con:
            rows = await con.fetch(
                """
                select chat_id from chats
                 where left_at is null and kind in ('group', 'supergroup')
                 order by last_seen desc
                """
            )
        return [int(row["chat_id"]) for row in rows]

    async def market_alerts_off(self) -> set[int]:
        """Кто выключил уведомления о бирже в личке."""
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select user_id from player_prefs "
                "where (prefs->>'market_alerts')::boolean is false"
            )
        return {int(row["user_id"]) for row in rows}

    async def all_player_ids(self) -> list[int]:
        """Все игроки — для личных оповещений (биржа и т.п.)."""
        async with self._p().acquire() as con:
            rows = await con.fetch("select user_id from players")
        return [int(row["user_id"]) for row in rows]

    async def chat_count(self) -> dict[str, int]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                select count(*) filter (where left_at is null) as alive,
                       count(*) as total
                  from chats where kind in ('group', 'supergroup')
                """
            )
        return {"alive": int(row["alive"]), "total": int(row["total"])}

    async def player_profile(self, user_id: int) -> dict[str, Any] | None:
        """Полный профиль: статистика, активность и любимая карта."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                select p.user_id, p.username, p.first_name,
                       p.wins, p.losses, p.draws, p.kills, p.bonus_points,
                       p.favorite_card, p.xp,
                       coalesce(sum(c.points), 0) as card_points,
                       count(col.card_id) as unique_cards,
                       coalesce(sum(col.count), 0) as total_cards,
                       coalesce(sum(col.kills), 0) as card_kills,
                       coalesce((select sum(c2.points) from inventory i
                                  join cards c2 on c2.card_id = i.card_id
                                 where i.user_id = p.user_id), 0) as inv_points,
                       (select count(*) from inventory i2
                         where i2.user_id = p.user_id) as upgraded,
                       (select count(*) from drops d
                         where d.user_id = p.user_id) as drops,
                       (select count(*) from casino_log cl
                         where cl.user_id = p.user_id) as casino_bets,
                       (select count(*) from shop_log sl
                         where sl.user_id = p.user_id) as shop_buys,
                       (select count(*) from history h
                         where h.buyer_id = p.user_id or h.seller_id = p.user_id)
                         as market_deals,
                       (select count(*) from gifts g
                         where g.sender_id = p.user_id) as gifts_sent,
                       (select count(*) from referrals r
                         where r.referrer_id = p.user_id) as invited,
                       (select count(*) from promo_uses pu
                         where pu.user_id = p.user_id) as promos
                  from players p
                  left join collection col on col.user_id = p.user_id
                  left join cards c on c.card_id = col.card_id
                 where p.user_id = $1
                 group by p.user_id
                """,
                user_id,
            )
            if row is None:
                return None
            rank = await con.fetchval(
                "select count(*) + 1 from players where wins > $1", int(row["wins"])
            )
            favorite = await con.fetchrow(
                """
                select card_id, sum(kills) as kills, sum(copies) as copies
                  from (
                        select card_id, kills, collection.count::int as copies
                          from collection where user_id = $1
                        union all
                        select card_id, 0 as kills, 1 as copies
                          from inventory where user_id = $1
                       ) t
                 group by card_id
                 order by kills desc, copies desc, card_id
                 limit 1
                """,
                user_id,
            )
            # Ручной выбор важнее автоматического.
            chosen = row["favorite_card"] or (favorite["card_id"] if favorite else None)
            card_stats = None
            if chosen:
                card_stats = await con.fetchrow(
                    """
                    select
                        coalesce((select c0.kills from collection c0
                                   where c0.user_id = $1 and c0.card_id = $2), 0)
                            as kills,
                        coalesce((select c1.count from collection c1
                                   where c1.user_id = $1 and c1.card_id = $2), 0)
                        + coalesce((select count(*) from inventory i
                                     where i.user_id = $1 and i.card_id = $2), 0)
                            as copies
                    """,
                    user_id,
                    chosen,
                )
        profile = dict(row)
        profile["card_points"] = int(profile["card_points"]) + int(profile["inv_points"])
        profile["rank"] = int(rank or 1)
        profile["total"] = max(0, int(profile["bonus_points"]))
        profile["upgraded"] = int(profile["upgraded"] or 0)
        for key in (
            "drops",
            "casino_bets",
            "shop_buys",
            "market_deals",
            "gifts_sent",
            "invited",
            "promos",
        ):
            profile[key] = int(profile.get(key) or 0)
        profile["favorite_card_id"] = chosen
        profile["favorite_manual"] = bool(row["favorite_card"])
        profile["favorite_kills"] = int(card_stats["kills"] or 0) if card_stats else 0
        profile["favorite_copies"] = int(card_stats["copies"] or 0) if card_stats else 0
        return profile

    async def set_favorite_card(self, user_id: int, card_id: str) -> None:
        """Ручной выбор любимой карты (перебивает автоматическую)."""
        async with self._p().acquire() as con:
            await con.execute(
                "update players set favorite_card = $2, updated_at = now() "
                "where user_id = $1",
                user_id,
                card_id,
            )

    async def rating(self, limit: int = 10) -> list[dict[str, Any]]:
        """Рейтинг PvP по числу выигранных боёв."""
        async with self._p().acquire() as con:
            rows = await con.fetch(
                """
                select user_id, username, first_name, wins, losses, draws, kills
                  from players
                 where wins + losses + draws > 0
                 order by wins desc, kills desc, losses asc
                 limit $1
                """,
                limit,
            )
        return [dict(row) for row in rows]

    async def top_players(self, limit: int = 10) -> list[dict[str, Any]]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                """
                select p.user_id, p.username, p.first_name, p.wins, p.kills,
                       greatest(p.bonus_points, 0) as points,
                       coalesce(sum(c.points), 0) as card_points,
                       p.bonus_points,
                       count(col.card_id) as unique_cards
                  from players p
                  left join collection col on col.user_id = p.user_id
                  left join cards c on c.card_id = col.card_id
                 group by p.user_id, p.username, p.first_name, p.bonus_points,
                          p.wins, p.kills
                having greatest(p.bonus_points, 0) > 0 or count(col.card_id) > 0
                 order by points desc, unique_cards desc
                 limit $1
                """,
                limit,
            )
        return [dict(row) for row in rows]

    async def apply_battle_result(
        self,
        winner_id: int,
        loser_id: int,
        draw: bool = False,
        winner_card_id: str | None = None,
        loser_card_id: str | None = None,
        stake: int = 0,
    ) -> None:
        """Итог боя одной транзакцией: победы/поражения, убийства и передача очков."""
        async with self._p().acquire() as con:
            async with con.transaction():
                if draw:
                    await con.execute(
                        "update players set draws = draws + 1 where user_id = any($1::bigint[])",
                        [winner_id, loser_id],
                    )
                    return
                # Награда за победу — кейс 7Г, а не очки.
                await con.execute(
                    "update players set wins = wins + 1, kills = kills + 1 "
                    "where user_id = $1",
                    winner_id,
                )
                await con.execute(
                    "insert into cases (user_id, source) values ($1, 'battle')",
                    winner_id,
                )
                # Петы: Лео добавляет очки за победу, Дик иногда даёт лишний кейс
                try:
                    from . import petfx

                    points_bonus = await petfx.effect_from_pool(
                        self._p(), winner_id, "pvp_points"
                    )
                    if points_bonus > 0:
                        await con.execute(
                            "update players set bonus_points = bonus_points + $2 "
                            "where user_id = $1",
                            winner_id,
                            int(round(4000 * (1.0 + points_bonus))),
                        )
                    case_bonus = await petfx.effect_from_pool(
                        self._p(), winner_id, "pvp_case"
                    )
                    if case_bonus > 0 and __import__("random").random() < case_bonus:
                        await con.execute(
                            "insert into cases (user_id, source) values ($1, 'pet_dik')",
                            winner_id,
                        )
                except Exception:  # noqa: BLE001
                    pass
                await con.execute(
                    "update players set losses = losses + 1, pvp_streak = 0 "
                    "where user_id = $1",
                    loser_id,
                )

                # Стрик побед и награды за него: 3 подряд — 5 кейсов, 10 — 15.
                streak = int(
                    await con.fetchval(
                        "update players set pvp_streak = pvp_streak + 1 "
                        "where user_id = $1 returning pvp_streak",
                        winner_id,
                    )
                    or 0
                )
                if streak == 3:
                    await con.execute(
                        "insert into cases (user_id, source) "
                        "select $1, 'pvp_streak' from generate_series(1, 5)",
                        winner_id,
                    )
                elif streak == 10:
                    await con.execute(
                        "insert into cases (user_id, source) "
                        "select $1, 'pvp_streak' from generate_series(1, 15)",
                        winner_id,
                    )

                # Античит: одна и та же пара не может драться больше 10 раз.
                a, b = (winner_id, loser_id) if winner_id < loser_id else (loser_id, winner_id)
                fights = int(
                    await con.fetchval(
                        "insert into pvp_pairs (a_id, b_id, fights) values ($1, $2, 1) "
                        "on conflict (a_id, b_id) do update "
                        "set fights = pvp_pairs.fights + 1 "
                        "returning fights",
                        a,
                        b,
                    )
                    or 0
                )
                if fights > PVP_PAIR_LIMIT:
                    # Обоим: стрик аннулируется, минус 250 000 очков (можно
                    # в минус) и сгорают ВСЕ кейсы, а не только заработанные.
                    for cheater in (winner_id, loser_id):
                        await con.execute(
                            "update players set pvp_streak = 0, "
                            "bonus_points = bonus_points - 250000, "
                            "pvp_ban_until = now() + ($2 || ' days')::interval "
                            "where user_id = $1",
                            cheater,
                            str(PVP_BAN_DAYS),
                        )
                        await con.execute(
                            "delete from cases where user_id = $1 and opened = false",
                            cheater,
                        )
                    await con.execute(
                        "delete from pvp_pairs where a_id = $1 and b_id = $2", a, b
                    )
                if winner_card_id:
                    await con.execute(
                        "update collection set kills = kills + 1 where user_id = $1 and card_id = $2",
                        winner_id,
                        winner_card_id,
                    )

    async def apply_team_result(
        self, winners: list[int], losers: list[int]
    ) -> None:
        """Итог командного боя: +1 победа победителям, +1 поражение проигравшим.

        Ничья/остановка передаёт пустые списки — тогда ничего не меняется.
        """
        winners = [int(uid) for uid in (winners or [])]
        losers = [int(uid) for uid in (losers or [])]
        if not winners and not losers:
            return
        async with self._p().acquire() as con:
            async with con.transaction():
                if winners:
                    await con.execute(
                        "update players set wins = wins + 1 "
                        "where user_id = any($1::bigint[])",
                        winners,
                    )
                if losers:
                    await con.execute(
                        "update players set losses = losses + 1 "
                        "where user_id = any($1::bigint[])",
                        losers,
                    )

    # ------------------------------------------------------------------ #
    # Бои
    # ------------------------------------------------------------------ #

    async def pvp_ban_until(self, user_id: int):
        """До какого времени закрыт PvP; None — можно драться."""
        async with self._p().acquire() as con:
            return await con.fetchval(
                "select pvp_ban_until from players where user_id = $1 "
                "and pvp_ban_until is not null and pvp_ban_until > now()",
                int(user_id),
            )

    async def create_battle(self, battle_id: str, chat_id: int, challenger_id: int, opponent_id: int, state: dict[str, Any]) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                """
                insert into battles (battle_id, chat_id, challenger_id, opponent_id, state, status)
                values ($1, $2, $3, $4, $5::jsonb, 'choosing')
                """,
                battle_id,
                chat_id,
                challenger_id,
                opponent_id,
                json.dumps(state),
            )

    async def get_battle(self, battle_id: str) -> dict[str, Any] | None:
        async with self._p().acquire() as con:
            row = await con.fetchrow("select * from battles where battle_id = $1", battle_id)
        return self._row_to_battle(row)

    async def mutate_battle(
        self,
        battle_id: str,
        mutator: Callable[[dict[str, Any], dict[str, Any]], tuple[Any, dict[str, Any] | None]],
    ) -> tuple[dict[str, Any] | None, Any]:
        """Транзакционно меняет бой. mutator(row, state) -> (result, extra_columns)."""
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select * from battles where battle_id = $1 for update", battle_id
                )
                if row is None:
                    return None, None
                battle = self._row_to_battle(row)
                assert battle is not None
                state = battle["state"]
                result, extra = mutator(battle, state)
                extra = extra or {}
                await con.execute(
                    """
                    update battles
                       set state = $2::jsonb,
                           status = $3,
                           winner_id = $4,
                           turn_no = $5,
                           message_id = coalesce($6, message_id),
                           chat_id = coalesce($7, chat_id),
                           pick_a_chat = coalesce($8, pick_a_chat),
                           pick_a_msg = coalesce($9, pick_a_msg),
                           pick_b_chat = coalesce($10, pick_b_chat),
                           pick_b_msg = coalesce($11, pick_b_msg),
                           version = version + 1,
                           updated_at = now()
                     where battle_id = $1
                    """,
                    battle_id,
                    json.dumps(state),
                    extra.get("status", battle["status"]),
                    extra.get("winner_id", battle["winner_id"]),
                    extra.get("turn_no", state.get("turn_no", battle["turn_no"])),
                    extra.get("message_id"),
                    extra.get("chat_id"),
                    extra.get("pick_a_chat"),
                    extra.get("pick_a_msg"),
                    extra.get("pick_b_chat"),
                    extra.get("pick_b_msg"),
                )
                battle.update(extra)
                battle["state"] = state
                battle["version"] = int(battle.get("version") or 0) + 1
                return battle, result

    async def stale_battles(self, choosing_seconds: int, active_seconds: int) -> list[dict[str, Any]]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                """
                select * from battles
                 where (status = 'choosing' and updated_at < now() - make_interval(secs => $1))
                    or (status = 'active'   and updated_at < now() - make_interval(secs => $2))
                 order by updated_at
                 limit 50
                """,
                float(choosing_seconds),
                float(active_seconds),
            )
        return [b for b in (self._row_to_battle(row) for row in rows) if b is not None]

    # ------------------------------------------------------------------ #
    # Ивент и копилка
    # ------------------------------------------------------------------ #

    async def event_row(self) -> dict[str, Any]:
        async with self._p().acquire() as con:
            row = await con.fetchrow("select * from game_event where id = 1")
        return (
            dict(row)
            if row
            else {
                "active": False,
                "clicker": False,
                "happy_until": None,
                "happy_boost": 1.0,
                "started_at": None,
            }
        )

    async def start_event(self) -> None:
        async with self._p().acquire() as con:
            async with con.transaction():
                await con.execute(
                    "update game_event set active = true, started_at = now() where id = 1"
                )
                await con.execute("delete from kopilka")

    async def stop_event(self) -> dict[str, Any]:
        """Выключает ивент и раздаёт всю копилку одной транзакцией."""
        async with self._p().acquire() as con:
            async with con.transaction():
                rows = await con.fetch(
                    """
                    select * from kopilka
                     where granted = false
                       and (points > 0 or drops > 0 or spins > 0 or cases > 0
                            or cards <> '[]'::jsonb)
                     for update
                    """
                )
                totals = {"points": 0, "drops": 0, "spins": 0, "cases": 0, "cards": 0}
                for row in rows:
                    user_id = int(row["user_id"])
                    await con.execute(
                        """
                        update players
                           set bonus_points = bonus_points + $2,
                               drop_limit = drop_limit + $3,
                               roulette_limit = roulette_limit + $4
                         where user_id = $1
                        """,
                        user_id,
                        int(row["points"]),
                        int(row["drops"]),
                        int(row["spins"]),
                    )
                    if int(row["cases"]):
                        await con.execute(
                            """
                            insert into cases (user_id, source)
                            select $1, 'kopilka' from generate_series(1, $2)
                            """,
                            user_id,
                            int(row["cases"]),
                        )
                    for card_id in _json_list(row["cards"]):
                        await con.execute(
                            """
                            insert into collection (user_id, card_id, count)
                            values ($1, $2, 1)
                            on conflict (user_id, card_id)
                            do update set count = collection.count + 1
                            """,
                            user_id,
                            str(card_id),
                        )
                    totals["points"] += int(row["points"])
                    totals["drops"] += int(row["drops"])
                    totals["spins"] += int(row["spins"])
                    totals["cases"] += int(row["cases"])
                    totals["cards"] += len(_json_list(row["cards"]))
                await con.execute(
                    "update kopilka set granted = true where granted = false"
                )
                await con.execute(
                    "update game_event set active = false, happy_until = null where id = 1"
                )
        return {"players": len(rows), **totals}

    async def set_clicker(self, on: bool) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update game_event set clicker = $1 where id = 1", bool(on)
            )

    async def start_happy(self, boost: float, until: Any, chat_id: Any = None) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update game_event set happy_until = $1, happy_boost = $2, "
                "happy_chat = $3, happy_announced = false where id = 1",
                until,
                float(boost),
                chat_id,
            )

    async def set_happy_chat(self, chat_id: int) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update game_event set happy_chat = $1 where id = 1", chat_id
            )

    async def mark_happy_done(self) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update game_event set happy_announced = true where id = 1"
            )

    async def take_card(self, user_id: int, card_id: str) -> bool:
        """Забирает одну копию карты. False — карты не было."""
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "update collection set count = count - 1 "
                    "where user_id = $1 and card_id = $2 and count > 0 returning count",
                    user_id,
                    card_id,
                )
                if row is None:
                    return False
                await con.execute(
                    "delete from collection where user_id = $1 and card_id = $2 "
                    "and count <= 0",
                    user_id,
                    card_id,
                )
        return True

    # ------------------------------------------------------------------ #
    # VIP-подписка
    # ------------------------------------------------------------------ #

    async def vip_info(self, user_id: int) -> dict[str, Any]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select vip_until, vip_day from players where user_id = $1", user_id
            )
        if row is None or row["vip_until"] is None:
            return {"active": False, "until": None}
        from datetime import datetime, timezone

        until = row["vip_until"]
        return {"active": until > datetime.now(timezone.utc), "until": until}

    async def vip_active(self, user_id: int) -> bool:
        return bool((await self.vip_info(user_id))["active"])

    async def vip_set(self, user_id: int, days: int) -> Any:
        """Продлевает VIP на days дней (считая от текущего срока, если он жив)."""
        days = max(1, min(3650, int(days)))
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "update players set vip_until = "
                "greatest(coalesce(vip_until, now()), now()) + ($2 || ' days')::interval "
                "where user_id = $1 returning vip_until",
                user_id,
                str(days),
            )
        return row["vip_until"] if row else None

    async def vip_daily(self, user_id: int) -> dict[str, int] | None:
        """Дневные бонусы VIP: 5 дропов, 5 спинов, 2 кейса. Один раз в сутки."""
        from datetime import datetime, timezone

        from .gacha import DROPS_PER_DAY, day_key
        from .roulette import SPINS_PER_DAY, roulette_day_key

        info = await self.vip_info(user_id)
        if not info["active"]:
            return None
        today = datetime.now(timezone.utc).date()
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select vip_day from players where user_id = $1 for update", user_id
                )
                if row is None or row["vip_day"] == today:
                    return None
                await con.execute(
                    "update players set vip_day = $2 where user_id = $1", user_id, today
                )
        # Не «прибавляем к текущему», иначе лимиты копятся стопкой
        # (админские 5 + VIP 5 → 10, а с прошлых дней ещё больше).
        # Ставим «не меньше, чем обычный лимит + бонус», с потолком 100.
        async with self._p().acquire() as con:
            await con.execute(
                """
                update players set
                    drop_uses = case when last_drop_day = $2 then drop_uses else 0 end,
                    drop_limit = least(100, greatest(
                        case when last_drop_day = $2 then drop_limit else $3 end,
                        $3 + $4)),
                    last_drop_day = $2,
                    updated_at = now()
                 where user_id = $1
                """,
                user_id,
                day_key(),
                DROPS_PER_DAY,
                5,
            )
            await con.execute(
                """
                update players set
                    roulette_uses = case when roulette_day = $2 then roulette_uses else 0 end,
                    roulette_limit = least(100, greatest(
                        case when roulette_day = $2 then roulette_limit else $3 end,
                        $3 + $4)),
                    roulette_day = $2,
                    updated_at = now()
                 where user_id = $1
                """,
                user_id,
                roulette_day_key(),
                SPINS_PER_DAY,
                5,
            )
        async with self._p().acquire() as con:
            await con.execute(
                "insert into cases (user_id, source) "
                "select $1, 'vip' from generate_series(1, 2)",
                user_id,
            )
        return {"drops": 5, "spins": 5, "cases": 2}

    # ------------------------------------------------------------------ #
    # Бан
    # ------------------------------------------------------------------ #

    async def play_progress(self, user_id: int) -> dict[str, int]:
        """Уровень и исторический пик очков — для правил открытия 7Д."""
        from . import unlocks

        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select xp, peak_points, bonus_points from players where user_id = $1",
                int(user_id),
            )
        xp = int(row["xp"] or 0) if row else 0
        peak = int(max(row["peak_points"] or 0, row["bonus_points"] or 0)) if row else 0
        return {"level": unlocks.level_of(xp), "peak": peak}

    async def player_title(self, user_id: int) -> dict[str, Any] | None:
        """Последний выданный титул (светящаяся плашка в профиле)."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select title, season, glow, granted_at from player_titles "
                "where user_id = $1 and active order by granted_at desc limit 1",
                int(user_id),
            )
        if row is None:
            return None
        return {
            "title": row["title"],
            "season": row["season"],
            "glow": bool(row["glow"]),
        }

    async def is_banned(self, user_id: int) -> bool:
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "select banned from players where user_id = $1", user_id
            )
        return bool(value)

    async def set_ban(self, user_id: int, on: bool, reason: str = "") -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update players set banned = $2, ban_reason = $3, "
                "banned_at = case when $2 then now() else null end "
                "where user_id = $1",
                user_id,
                bool(on),
                reason[:200],
            )

    async def ban_info(self, user_id: int) -> dict[str, Any]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select banned, ban_reason, first_name, username from players "
                "where user_id = $1",
                user_id,
            )
        return dict(row) if row else {}

    # ------------------------------------------------------------------ #
    # Профили
    # ------------------------------------------------------------------ #

    async def profile_get(self, user_id: int) -> dict[str, Any]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select bio, status, banner, music, avatar, deco from profiles "
                "where user_id = $1",
                user_id,
            )
        if row is None:
            return {"bio": "", "status": "", "banner": "sunset", "music": "",
                    "avatar": "", "deco": "sakura"}
        return {
            "bio": str(row["bio"] or ""),
            "status": str(row["status"] or ""),
            "banner": str(row["banner"] or "sunset"),
            "music": str(row["music"] or ""),
            "avatar": str(row["avatar"] or ""),
            "deco": str(row["deco"] or "sakura"),
        }

    async def profile_save(
        self, user_id: int, bio: str, status: str, banner: str, music: str,
        avatar: str = "", deco: str = "sakura",
    ) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "insert into profiles "
                "(user_id, bio, status, banner, music, avatar, deco, updated_at) "
                "values ($1, $2, $3, $4, $5, $6, $7, now()) "
                "on conflict (user_id) do update set bio = excluded.bio, "
                "status = excluded.status, banner = excluded.banner, "
                "music = excluded.music, avatar = excluded.avatar, "
                "deco = excluded.deco, updated_at = now()",
                user_id,
                bio,
                status,
                banner,
                music,
                avatar,
                deco,
            )

    async def profile_rewards(self, user_id: int) -> list[dict[str, Any]]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select id, icon, text from profile_rewards where user_id = $1 "
                "order by id",
                user_id,
            )
        return [dict(row) for row in rows]

    async def profile_reward_add(self, user_id: int, icon: str, text: str) -> int:
        async with self._p().acquire() as con:
            return int(
                await con.fetchval(
                    "insert into profile_rewards (user_id, icon, text) "
                    "values ($1, $2, $3) returning id",
                    user_id,
                    icon,
                    text,
                )
                or 0
            )

    async def profile_reward_del(self, reward_id: int) -> None:
        async with self._p().acquire() as con:
            await con.execute("delete from profile_rewards where id = $1", int(reward_id))

    async def profile_tags(self, user_id: int) -> list[str]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select tag from profile_tags where user_id = $1 order by created_at",
                user_id,
            )
        return [str(row["tag"]) for row in rows]

    async def profile_tag_set(self, user_id: int, tag: str, on: bool) -> None:
        async with self._p().acquire() as con:
            if on:
                await con.execute(
                    "insert into profile_tags (user_id, tag) values ($1, $2) "
                    "on conflict do nothing",
                    user_id,
                    tag,
                )
            else:
                await con.execute(
                    "delete from profile_tags where user_id = $1 and tag = $2",
                    user_id,
                    tag,
                )

    async def profile_find(self, query: str, limit: int = 12) -> list[dict[str, Any]]:
        """Поиск игроков по нику или юзернейму."""
        clean = (query or "").strip().lstrip("@")
        if len(clean) < 2:
            return []
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select user_id, first_name, username, xp from players "
                "where first_name ilike $1 or username ilike $1 "
                "order by coalesce(xp, 0) desc limit $2",
                f"%{clean}%",
                int(limit),
            )
        return [dict(row) for row in rows]

    # ------------------------------------------------------------------ #
    # Недельный ивент «Звёздочка»
    # ------------------------------------------------------------------ #

    async def event_state(self) -> dict[str, Any]:
        async with self._p().acquire() as con:
            row = await con.fetchrow("select * from event_week where id = 1")
        return dict(row) if row else {"active": False, "started_at": None, "ends_at": None}

    async def event_start(self, started: Any, ends: Any, title: str = "") -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update event_week set active = true, started_at = $1, ends_at = $2, "
                "title = $3 where id = 1",
                started, ends, title,
            )

    async def event_stop(self) -> None:
        async with self._p().acquire() as con:
            await con.execute("update event_week set active = false where id = 1")

    async def event_ensure(self, user_id: int, day: int) -> None:
        """Создаёт квесты дня. Базовая точка — текущий счётчик игрока."""
        from . import event_week as ev

        async with self._p().acquire() as con:
            async with con.transaction():
                await con.execute(
                    "insert into event_players (user_id) values ($1) on conflict do nothing",
                    user_id,
                )
                have = await con.fetchval(
                    "select count(*) from event_quests where user_id = $1 and day = $2",
                    user_id,
                    day,
                )
                if have:
                    return
                for slot, source in enumerate(ev.ORDER):
                    baseline = int(await con.fetchval(ev.SOURCES[source], user_id) or 0)
                    await con.execute(
                        "insert into event_quests "
                        "(user_id, day, slot, source, need, baseline) "
                        "values ($1,$2,$3,$4,$5,$6) on conflict do nothing",
                        user_id,
                        day,
                        slot,
                        source,
                        ev.need_for(source, day),
                        baseline,
                    )

    async def event_quests(self, user_id: int) -> list[dict[str, Any]]:
        from . import event_week as ev

        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select * from event_quests where user_id = $1 order by day, slot",
                user_id,
            )
            out = []
            for row in rows:
                source = str(row["source"])
                sql = ev.SOURCES.get(source)
                current = int(await con.fetchval(sql, user_id) or 0) if sql else 0
                progress = max(0, current - int(row["baseline"]))
                need = int(row["need"])
                out.append(
                    {
                        "id": int(row["id"]),
                        "day": int(row["day"]),
                        "slot": int(row["slot"]),
                        "source": source,
                        "title": ev.TITLES.get(source, source),
                        "need": need,
                        "progress": min(progress, need),
                        "done": progress >= need,
                        "claimed": bool(row["claimed"]),
                    }
                )
            return out

    async def event_claim(self, user_id: int, quest_id: int) -> dict[str, Any] | None:
        from . import event_week as ev

        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select * from event_quests where id = $1 and user_id = $2 "
                    "for update",
                    int(quest_id),
                    user_id,
                )
                if row is None or row["claimed"]:
                    return None
                sql = ev.SOURCES.get(str(row["source"]))
                current = int(await con.fetchval(sql, user_id) or 0) if sql else 0
                if current - int(row["baseline"]) < int(row["need"]):
                    return None
                await con.execute(
                    "update event_quests set claimed = true where id = $1", int(quest_id)
                )
                reward = ev.reward_for(int(row["day"]), int(row["slot"]))
                if reward.get("points"):
                    await con.execute(
                        "update players set bonus_points = bonus_points + $2 "
                        "where user_id = $1",
                        user_id,
                        int(reward["points"]),
                    )
                if reward.get("cases"):
                    await con.execute(
                        "insert into cases (user_id, source) "
                        "select $1, 'event' from generate_series(1, $2)",
                        user_id,
                        int(reward["cases"]),
                    )
                done = int(
                    await con.fetchval(
                        "update event_players set done_count = done_count + 1 "
                        "where user_id = $1 returning done_count",
                        user_id,
                    )
                    or 0
                )
                unlocked = False
                if done >= ev.NEED:
                    row2 = await con.fetchrow(
                        "update event_players set main_unlocked = true "
                        "where user_id = $1 and main_unlocked = false returning user_id",
                        user_id,
                    )
                    unlocked = row2 is not None
        return {"reward": reward, "done": done, "unlocked": unlocked}

    async def event_player(self, user_id: int) -> dict[str, Any]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select * from event_players where user_id = $1", user_id
            )
        return dict(row) if row else {
            "done_count": 0, "main_unlocked": False, "main_done": False,
            "given_drops": 0, "given_roulette": 0, "last_grant_day": 0,
            "main_drops": 0, "main_roulette": 0, "main_cases": 0, "main_points": 0,
        }

    async def event_grant_daily(self, user_id: int, day: int) -> int:
        """Выдаёт +3/+3 разом, но не чаще раза в день. 0 — уже выдавали."""
        from . import event_week as ev

        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select last_grant_day from event_players where user_id = $1 "
                    "for update",
                    user_id,
                )
                last = int(row["last_grant_day"]) if row else 0
                if last >= day:
                    return 0
                await con.execute(
                    "update event_players set last_grant_day = $2, "
                    "given_drops = given_drops + $3, given_roulette = given_roulette + $4 "
                    "where user_id = $1",
                    user_id,
                    day,
                    ev.DAILY_DROPS,
                    ev.DAILY_ROULETTE,
                )
                await con.execute(
                    "update players set drop_limit = drop_limit + $2 where user_id = $1",
                    user_id,
                    ev.DAILY_DROPS,
                )
        return ev.DAILY_DROPS

    async def event_contribute(
        self, user_id: int, drops: int, roulette: int, cases: int, points: int
    ) -> dict[str, Any] | None:
        """Кладёт ресурсы в копилку Звёздочки. None — не хватило."""
        from . import event_week as ev

        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select * from event_players where user_id = $1 for update", user_id
                )
                if row is None or not row["main_unlocked"] or row["main_done"]:
                    return None
                need_d = max(0, ev.MAIN_DROPS - int(row["main_drops"]))
                need_r = max(0, ev.MAIN_ROULETTE - int(row["main_roulette"]))
                need_c = max(0, ev.MAIN_CASES - int(row["main_cases"]))
                need_p = max(0, ev.MAIN_POINTS - int(row["main_points"]))
                take_d = min(max(0, int(drops)), need_d)
                take_r = min(max(0, int(roulette)), need_r)
                take_c = min(max(0, int(cases)), need_c)
                take_p = min(max(0, int(points)), need_p)
                if not (take_d or take_r or take_c or take_p):
                    return None
                player = await con.fetchrow(
                    "select drop_limit, roulette_limit, bonus_points from players "
                    "where user_id = $1 for update",
                    user_id,
                )
                if player is None:
                    return None
                if take_d > int(player["drop_limit"]):
                    return None
                if take_r > int(player["roulette_limit"]):
                    return None
                if take_p > int(player["bonus_points"]):
                    return None
                have_cases = int(
                    await con.fetchval(
                        "select count(*) from cases where user_id = $1", user_id
                    )
                    or 0
                )
                if take_c > have_cases:
                    return None
                await con.execute(
                    "update players set drop_limit = drop_limit - $2, "
                    "roulette_limit = roulette_limit - $3, "
                    "bonus_points = bonus_points - $4 where user_id = $1",
                    user_id,
                    take_d,
                    take_r,
                    take_p,
                )
                if take_c:
                    await con.execute(
                        "delete from cases where id in ("
                        " select id from cases where user_id = $1 order by id limit $2)",
                        user_id,
                        take_c,
                    )
                updated = await con.fetchrow(
                    "update event_players set "
                    "main_drops = main_drops + $2, main_roulette = main_roulette + $3, "
                    "main_cases = main_cases + $4, main_points = main_points + $5 "
                    "where user_id = $1 returning *",
                    user_id,
                    take_d,
                    take_r,
                    take_c,
                    take_p,
                )
                done = (
                    int(updated["main_drops"]) >= ev.MAIN_DROPS
                    and int(updated["main_roulette"]) >= ev.MAIN_ROULETTE
                    and int(updated["main_cases"]) >= ev.MAIN_CASES
                    and int(updated["main_points"]) >= ev.MAIN_POINTS
                )
                if done:
                    await con.execute(
                        "update event_players set main_done = true where user_id = $1",
                        user_id,
                    )
        return dict(updated, **{"complete": done})

    # ------------------------------------------------------------------ #
    # Юга-кликер
    # ------------------------------------------------------------------ #

    @staticmethod
    def _yugi_state(row: Any) -> dict[str, Any]:
        import json

        raw_up = row["upgrades"]
        return {
            "balance": float(row["balance"]),
            "total": float(row["total"]),
            "taps": int(row["taps"]),
            "cases": int(row["cases"]),
            "buildings": {
                str(k): int(v) for k, v in as_json_dict(row["buildings"]).items()
            },
            "upgrades": [
                str(x)
                for x in (json.loads(raw_up) if isinstance(raw_up, str) else list(raw_up or []))
            ],
            "tokens": float(row["tap_tokens"]),
            "window_at": row["tap_window_at"],
        }

    async def _yugi_save(self, con: Any, user_id: int, state: dict[str, Any]) -> None:
        import json

        await con.execute(
            "update yugi set balance = $2, total = $3, taps = $4, cases = $5, "
            "buildings = $6::jsonb, upgrades = $7::jsonb, "
            "tap_tokens = $8, tap_window_at = $9, updated_at = now() "
            "where user_id = $1",
            user_id,
            float(state["balance"]),
            float(state["total"]),
            int(state["taps"]),
            int(state["cases"]),
            json.dumps(state["buildings"], ensure_ascii=False),
            json.dumps(state["upgrades"], ensure_ascii=False),
            float(state.get("tokens", 0)),
            state.get("window_at"),
        )

    async def _yugi_lock(self, con: Any, user_id: int) -> Any:
        """Строка под блокировкой: параллельные запросы выстроятся в очередь."""
        row = await con.fetchrow(
            "select * from yugi where user_id = $1 for update", user_id
        )
        if row is None:
            row = await con.fetchrow(
                "insert into yugi (user_id) values ($1) returning *", user_id
            )
        return row

    async def _yugi_offline(
        self, row: Any, state: dict[str, Any], now: Any
    ) -> dict[str, Any]:
        """Досчитывает доход, пока игрока не было."""
        from . import yugi as yugi_mod

        elapsed = max(
            0.0,
            min(
                (now - row["updated_at"]).total_seconds(),
                yugi_mod.OFFLINE_CAP_SECONDS,
            ),
        )
        gain = yugi_mod.per_second(state["buildings"], state["upgrades"]) * elapsed
        state["total"], state["balance"] = yugi_mod.add_earned(
            state["total"], state["balance"], gain
        )
        return state

    async def yugi_tap(self, user_id: int, count: int) -> dict[str, Any]:
        """Атомарный тап: офлайн, античит и запись под ОДНОЙ блокировкой.

        Раньше было чтение-правка-запись в разных запросах, и параллельный
        запрос затирал чужие начисления — деньги «исчезали».
        """
        from datetime import datetime, timezone

        from . import yugi as yugi_mod

        now = datetime.now(timezone.utc)
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await self._yugi_lock(con, user_id)
                state = self._yugi_state(row)
                state = await self._yugi_offline(row, state, now)
                available = yugi_mod.tap_bucket(
                    row["tap_window_at"], row["tap_tokens"], now
                )
                accepted, tokens_left, dropped = yugi_mod.tap_take(available, count)
                gain = yugi_mod.tap_power(state["upgrades"]) * accepted
                # Пет Патейто: процент к Югам за тап
                try:
                    from . import petfx

                    bonus = await petfx.effect_from_pool(self._p(), user_id, "yugi")
                    if bonus > 0:
                        gain = gain * (1.0 + bonus)
                except Exception:  # noqa: BLE001
                    pass
                state["total"], state["balance"] = yugi_mod.add_earned(
                    state["total"], state["balance"], gain
                )
                state["taps"] += accepted
                state["tokens"] = tokens_left
                state["window_at"] = now
                await self._yugi_save(con, user_id, state)
        state["accepted"] = accepted
        state["dropped"] = dropped
        return state

    async def yugi_spend(
        self, user_id: int, *, building: str = "", upgrade: str = ""
    ) -> tuple[dict[str, Any] | None, float]:
        """Атомарная покупка: цену считаем ВНУТРИ блокировки.

        Иначе двое одновременных запросов купили бы по старой цене.
        Возвращает (состояние или None, цена).
        """
        from datetime import datetime, timezone

        from . import yugi as yugi_mod

        now = datetime.now(timezone.utc)
        cost = 0.0
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await self._yugi_lock(con, user_id)
                state = self._yugi_state(row)
                state = await self._yugi_offline(row, state, now)
                if building:
                    spec = yugi_mod.BUILDINGS_BY_ID.get(building)
                    if spec is None:
                        return None, 0.0
                    have = int(state["buildings"].get(building, 0))
                    cost = yugi_mod.building_cost(spec, have)
                    if state["balance"] < cost:
                        return None, cost
                    state["balance"] -= cost
                    state["buildings"][building] = have + 1
                elif upgrade:
                    spec = yugi_mod.UPGRADES_BY_ID.get(upgrade)
                    if spec is None or upgrade in state["upgrades"]:
                        return None, 0.0
                    cost = float(spec["cost"])
                    if state["balance"] < cost:
                        return None, cost
                    state["balance"] -= cost
                    state["upgrades"].append(upgrade)
                else:
                    return None, 0.0
                await self._yugi_save(con, user_id, state)
        return state, cost

    async def yugi_buy_cases(self, user_id: int, count: int, cost: float) -> dict[str, Any] | None:
        """Обмен Югов на кейс. Суточный лимит есть, минутного кулдауна нет."""
        from datetime import datetime, timezone

        if int(count) != 1:
            return None
        now = datetime.now(timezone.utc)
        async with self._p().acquire() as con:
            async with con.transaction():
                # Суточный лимит остаётся, минутный кулдаун убран.
                limit = await self._case_limit(con, user_id, now)
                if limit["left"] <= 0:
                    return None
                row = await self._yugi_lock(con, user_id)
                state = self._yugi_state(row)
                state = await self._yugi_offline(row, state, now)
                if state["balance"] < float(cost):
                    return None
                state["balance"] -= float(cost)
                state["cases"] += int(count)
                await self._yugi_save(con, user_id, state)
                await con.execute(
                    "insert into cases (user_id, source) "
                    "select $1, 'yugi' from generate_series(1, $2)",
                    user_id,
                    1,
                )
                await self._case_bump(con, user_id, now)
        return state

    async def yugi_load(self, user_id: int) -> dict[str, Any]:
        """Читает состояние и досчитывает офлайн-доход (не больше 8 часов)."""
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await self._yugi_lock(con, user_id)
                state = self._yugi_state(row)
                state = await self._yugi_offline(row, state, now)
                await self._yugi_save(con, user_id, state)
        return state

    async def yugi_write(self, user_id: int, state: dict[str, Any]) -> None:
        import json

        async with self._p().acquire() as con:
            await con.execute(
                "update yugi set balance = $2, total = $3, taps = $4, cases = $5, "
                "buildings = $6::jsonb, upgrades = $7::jsonb, "
                "tap_tokens = $8, tap_window_at = $9, updated_at = now() "
                "where user_id = $1",
                user_id,
                float(state["balance"]),
                float(state["total"]),
                int(state["taps"]),
                int(state["cases"]),
                json.dumps(state["buildings"], ensure_ascii=False),
                json.dumps(state["upgrades"], ensure_ascii=False),
                float(state.get("tokens", 0)),
                state.get("window_at"),
            )

    async def yugi_flag(self, user_id: int, asked: int, accepted: int) -> None:
        """Журнал перебора: сколько тапов запросили и сколько засчитали."""
        async with self._p().acquire() as con:
            await con.execute(
                "insert into yugi_flags (user_id, asked, accepted) values ($1, $2, $3)",
                user_id,
                int(asked),
                int(accepted),
            )

    # ------------------------------------------------------------------ #
    # Деп-коины
    # ------------------------------------------------------------------ #

    async def dep_rate(self) -> float:
        """Текущий курс: сколько очков дают за один деп-коин."""
        from . import depcoins as dep_mod

        async with self._p().acquire() as con:
            value = await con.fetchval(
                "select dep_rate from stocks where slug = $1", dep_mod.DEP_SLUG
            )
        return float(value or dep_mod.DEP_BASE_RATE)

    async def dep_balance(self, user_id: int) -> float:
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "select dep_coins from players where user_id = $1", user_id
            )
        return float(value or 0)

    async def dep_add(self, user_id: int, amount: float) -> float:
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "update players set dep_coins = greatest(0, dep_coins + $2) "
                "where user_id = $1 returning dep_coins",
                user_id,
                float(amount),
            )
        return float(value or 0)

    async def dep_spend(self, user_id: int, amount: float) -> float | None:
        """Списывает деп-коины. None — не хватило."""
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "update players set dep_coins = dep_coins - $2 "
                "where user_id = $1 and dep_coins >= $2 returning dep_coins",
                user_id,
                float(amount),
            )
        return float(value) if value is not None else None

    async def drift_state(self, user_id: int) -> int:
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "select drift_streak from players where user_id = $1", user_id
            )
        return int(value or 0)

    # ------------------------------------------------------------------ #
    # Стили мини-аппок
    # ------------------------------------------------------------------ #

    async def owned_themes(self, user_id: int) -> list[str]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select theme_id from player_themes where user_id = $1", user_id
            )
        return [str(row["theme_id"]) for row in rows]

    async def grant_theme(self, user_id: int, theme_id: str) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "insert into player_themes (user_id, theme_id) values ($1, $2) "
                "on conflict do nothing",
                user_id,
                theme_id,
            )

    async def current_theme(self, user_id: int) -> str:
        async with self._p().acquire() as con:
            value = await con.fetchval(
                "select theme from players where user_id = $1", user_id
            )
        return str(value or "")

    async def set_theme(self, user_id: int, theme_id: str) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update players set theme = $2 where user_id = $1", user_id, theme_id
            )

    async def level_top(self, limit: int = 10) -> list[dict[str, Any]]:
        """Топ по уровням. Уровень не хранится — считается из опыта."""
        from . import levels as levels_mod

        async with self._p().acquire() as con:
            rows = await con.fetch(
                """
                select p.user_id, p.first_name, p.username,
                       coalesce(p.xp, 0) as xp,
                       (select count(*) from collection c
                         where c.user_id = p.user_id) as cards
                  from players p
                 order by coalesce(p.xp, 0) desc
                 limit $1
                """,
                int(limit),
            )
        out = []
        for row in rows:
            item = dict(row)
            item["level"] = levels_mod.level_from_xp(int(item["xp"]))
            out.append(item)
        return out

    # ------------------------------------------------------------------ #
    # Скупщик
    # ------------------------------------------------------------------ #

    async def sell_to_buyer(self, user_id: int, card_id: str, price: int) -> bool:
        """Скупщик забирает одну копию из стака и платит сразу."""
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "update collection set count = count - 1 "
                    "where user_id = $1 and card_id = $2 and count > 0 returning count",
                    user_id,
                    card_id,
                )
                if row is None:
                    return False
                await con.execute(
                    "delete from collection where user_id = $1 and card_id = $2 "
                    "and count <= 0",
                    user_id,
                    card_id,
                )
                await con.execute(
                    "update players set bonus_points = bonus_points + $2 where user_id = $1",
                    user_id,
                    int(price),
                )
                await con.execute(
                    "insert into buyer_log (user_id, card_id, price) values ($1, $2, $3)",
                    user_id,
                    card_id,
                    int(price),
                )
        return True

    async def sell_inventory_to_buyer(
        self, user_id: int, inventory_id: int, card_id: str, price: int
    ) -> bool:
        """Скупщик забирает улучшенную копию целиком."""
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "delete from inventory where id = $1 and user_id = $2 returning id",
                    int(inventory_id),
                    user_id,
                )
                if row is None:
                    return False
                await con.execute(
                    "update players set bonus_points = bonus_points + $2 where user_id = $1",
                    user_id,
                    int(price),
                )
                await con.execute(
                    "insert into buyer_log (user_id, card_id, price) values ($1, $2, $3)",
                    user_id,
                    card_id,
                    int(price),
                )
        return True

    async def sell_duplicates(
        self, user_id: int, entries: list[tuple[str, int, int]]
    ) -> int:
        """Продаёт лишние копии: по одной карте оставляем, остальное скупщику.

        entries — [(card_id, сколько продать, цена за штуку)].
        """
        paid = 0
        async with self._p().acquire() as con:
            async with con.transaction():
                for card_id, count, unit in entries:
                    count = int(count)
                    if count <= 0:
                        continue
                    row = await con.fetchrow(
                        "update collection set count = count - $3 "
                        "where user_id = $1 and card_id = $2 and count >= $3 returning count",
                        user_id,
                        card_id,
                        count,
                    )
                    if row is None:
                        continue
                    total = unit * count
                    paid += total
                    await con.execute(
                        "insert into buyer_log (user_id, card_id, price) "
                        "values ($1, $2, $3)",
                        user_id,
                        card_id,
                        int(total),
                    )
                if paid:
                    await con.execute(
                        "update players set bonus_points = bonus_points + $2 "
                        "where user_id = $1",
                        user_id,
                        int(paid),
                    )
        return paid

    async def run_upgrade(
        self,
        user_id: int,
        from_card: str,
        to_card: str,
        chance: float,
        won: bool,
        boost: int = 0,
    ) -> dict[str, Any]:
        """Одна транзакция: списать улучшение, забрать карту, выдать новую.

        Плюс считает дрифт-комбо: три проигрыша подряд выдают Эльвиру.
        """
        from . import depcoins as dep_mod

        boost = max(0, min(dep_mod.MAX_BOOSTS, int(boost)))
        granted_drift = False
        streak = 0
        async with self._p().acquire() as con:
            async with con.transaction():
                if boost:
                    cost = dep_mod.BOOST_PRICE * boost
                    paid = await con.fetchval(
                        "update players set dep_coins = dep_coins - $2 "
                        "where user_id = $1 and dep_coins >= $2 returning dep_coins",
                        user_id,
                        float(cost),
                    )
                    if paid is None:
                        return {"ok": False, "error": "Не хватает деп-коинов"}
                row = await con.fetchrow(
                    "update collection set count = count - 1 "
                    "where user_id = $1 and card_id = $2 and count > 0 returning count",
                    user_id,
                    from_card,
                )
                if row is None:
                    return {"ok": False, "error": "Этой карты у тебя уже нет."}
                await con.execute(
                    "delete from collection where user_id = $1 and card_id = $2 "
                    "and count <= 0",
                    user_id,
                    from_card,
                )
                if won:
                    await con.execute(
                        """
                        insert into collection (user_id, card_id, count)
                        values ($1, $2, 1)
                        on conflict (user_id, card_id)
                        do update set count = collection.count + 1
                        """,
                        user_id,
                        to_card,
                    )
                await con.execute(
                    "insert into upgrader_log "
                    "(user_id, from_card, to_card, chance, won) values ($1,$2,$3,$4,$5)",
                    user_id,
                    from_card,
                    to_card,
                    float(chance),
                    bool(won),
                )
                # Дрифт-комбо: три проигрыша подряд — и приезжает Эльвира.
                if won:
                    await con.execute(
                        "update players set drift_streak = 0 where user_id = $1", user_id
                    )
                else:
                    streak = int(
                        await con.fetchval(
                            "update players set drift_streak = drift_streak + 1 "
                            "where user_id = $1 returning drift_streak",
                            user_id,
                        )
                        or 0
                    )
                    if streak >= dep_mod.DRIFT_NEEDED:
                        await con.execute(
                            "update players set drift_streak = 0 where user_id = $1",
                            user_id,
                        )
                        # Эльвира выдаётся РОВНО ОДИН РАЗ за всё время.
                        # Флаг, а не проверка коллекции: иначе её можно было
                        # слить скупщику и выбить заново — и так бесконечно.
                        first_time = await con.fetchrow(
                            "update players set drift_granted = true "
                            "where user_id = $1 and drift_granted = false "
                            "returning user_id",
                            user_id,
                        )
                        if first_time is not None:
                            await con.execute(
                                """
                                insert into collection (user_id, card_id, count)
                                values ($1, $2, 1)
                                on conflict (user_id, card_id)
                                do update set count = collection.count + 1
                                """,
                                user_id,
                                dep_mod.DRIFT_CARD_ID,
                            )
                            granted_drift = True
                        streak = 0
        return {"ok": True, "streak": streak, "drift": granted_drift}

    async def log_upgrade(
        self, user_id: int, from_card: str, to_card: str, chance: float, won: bool
    ) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "insert into upgrader_log (user_id, from_card, to_card, chance, won) "
                "values ($1, $2, $3, $4, $5)",
                user_id,
                from_card,
                to_card,
                float(chance),
                bool(won),
            )

    async def kopilka_tap(
        self,
        user_id: int,
        points: int = 0,
        drops: int = 0,
        spins: int = 0,
        cases: int = 0,
        cards: list[str] | None = None,
    ) -> dict[str, Any]:
        """Один клик. Всё складывается, ничего не выдаётся."""
        payload = json.dumps([str(card) for card in (cards or [])])
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                insert into kopilka (user_id, clicks, points, drops, spins, cases, cards)
                values ($1, 1, $2, $3, $4, $5, $6::jsonb)
                on conflict (user_id) do update
                   set clicks = kopilka.clicks + 1,
                       points = kopilka.points + $2,
                       drops = kopilka.drops + $3,
                       spins = kopilka.spins + $4,
                       cases = kopilka.cases + $5,
                       cards = kopilka.cards || $6::jsonb,
                       granted = false,
                       updated_at = now()
                returning clicks, points, drops, spins, cases, cards
                """,
                user_id,
                int(points),
                int(drops),
                int(spins),
                int(cases),
                payload,
            )
        result = {key: row[key] for key in ("clicks", "points", "drops", "spins", "cases")}
        result["cards"] = _json_list(row["cards"])
        return result

    async def kopilka_me(self, user_id: int) -> dict[str, int]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select * from kopilka where user_id = $1", user_id
            )
            points = int(row["points"]) if row else 0
            rank = await con.fetchval(
                "select count(*) + 1 from kopilka where points > $1", points
            )
            total = await con.fetchval("select count(*) from kopilka")
        if row is None:
            return {
                "clicks": 0,
                "points": 0,
                "drops": 0,
                "spins": 0,
                "cases": 0,
                "cards": [],
                "rank": 1,
                "players": int(total or 0),
            }
        data = {key: int(row[key]) for key in ("clicks", "points", "drops", "spins", "cases")}
        data["cards"] = _json_list(row["cards"])
        data["rank"] = int(rank or 1)
        data["players"] = int(total or 0)
        return data

    async def kopilka_common(self) -> dict[str, Any]:
        """Общая копилка: сколько натапали ВСЕ вместе. Столько получит каждый."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                select coalesce(sum(clicks), 0) as clicks,
                       coalesce(sum(points), 0) as points,
                       coalesce(sum(drops), 0) as drops,
                       coalesce(sum(spins), 0) as spins,
                       coalesce(sum(cases), 0) as cases,
                       count(*) as players
                  from kopilka
                """
            )
            cards = await con.fetch("select cards from kopilka")
        all_cards: list[str] = []
        for item in cards:
            all_cards.extend(_json_list(item["cards"]))
        return {
            "clicks": int(row["clicks"]),
            "points": int(row["points"]),
            "drops": int(row["drops"]),
            "spins": int(row["spins"]),
            "cases": int(row["cases"]),
            "cards": all_cards,
            "players": int(row["players"]),
        }

    async def kopilka_top(self, limit: int = 5) -> list[dict[str, Any]]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                """
                select k.user_id, k.clicks, k.points, p.first_name, p.username
                  from kopilka k join players p on p.user_id = k.user_id
                 order by k.points desc limit $1
                """,
                int(limit),
            )
        return [dict(row) for row in rows]

    async def kopilka_total(self) -> dict[str, int]:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select coalesce(sum(points), 0) as points, count(*) as players "
                "from kopilka where points > 0 and granted = false"
            )
        return {"points": int(row["points"]), "players": int(row["players"])}

    async def claim_casino(self, user_id: int, day: Any, limit: int = 25) -> int | None:
        """Списывает крутку казино. None — на сегодня круток не осталось."""
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select casino_day, casino_uses, casino_limit from players "
                    "where user_id = $1 for update",
                    user_id,
                )
                if row is None:
                    return 0
                if row["casino_day"] != day:
                    await con.execute(
                        "update players set casino_day = $2, casino_uses = 0, "
                        "casino_limit = $3 where user_id = $1",
                        user_id,
                        day,
                        limit,
                    )
                    uses, cap = 0, limit
                else:
                    uses = int(row["casino_uses"])
                    cap = max(int(row["casino_limit"]), limit)
                if uses >= cap:
                    return None
                await con.execute(
                    "update players set casino_uses = casino_uses + 1 where user_id = $1",
                    user_id,
                )
                return max(0, cap - uses - 1)

    async def casino_left(self, user_id: int, day: Any, limit: int = 25) -> int:
        """Сколько круток осталось. Ничего не списывает."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select casino_day, casino_uses, casino_limit from players where user_id = $1",
                user_id,
            )
        if row is None or row["casino_day"] != day:
            return limit
        cap = max(int(row["casino_limit"]), limit)
        return max(0, cap - int(row["casino_uses"]))

    async def casino_stats(self, user_id: int) -> dict[str, int]:
        """Итоги казино игрока: сколько поставил, вернул, выиграл и слил.

        Ставки картами считаются отдельно — у них нет очкового баланса.
        bet_value для очковых ставок — число, поэтому фильтр по bet_kind
        не даёт кастовать card_id.
        """
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                select
                    count(*) filter (where bet_kind = 'points') as point_bets,
                    coalesce(sum(bet_value::bigint)
                             filter (where bet_kind = 'points'), 0) as staked,
                    coalesce(sum(amount)
                             filter (where bet_kind = 'points'), 0) as returned,
                    coalesce(sum(case when amount >= bet_value::bigint
                                      then amount - bet_value::bigint else 0 end)
                             filter (where bet_kind = 'points'), 0) as won_points,
                    coalesce(sum(case when amount < bet_value::bigint
                                      then bet_value::bigint - amount else 0 end)
                             filter (where bet_kind = 'points'), 0) as lost_points,
                    count(*) filter (where bet_kind = 'card') as card_bets,
                    count(*) filter (where bet_kind = 'card' and won) as card_wins,
                    count(*) filter (where bet_kind = 'card' and outcome = 'delete')
                        as card_deleted
                  from casino_log
                 where user_id = $1
                """,
                user_id,
            )
        return {key: int(value or 0) for key, value in dict(row).items()}

    async def buy_casino_spin(
        self, user_id: int, day: Any, price: int, limit: int = 25
    ) -> int | None:
        """Покупает одну крутку казино: атомарно списывает очки и поднимает лимит.

        Возвращает, сколько круток осталось на сегодня, или None, если очков
        не хватает. Важно: покупка сразу проставляет дату, иначе первый же
        claim_casino сбрасывал купленную крутку к дефолтному лимиту.
        """
        async with self._p().acquire() as con:
            async with con.transaction():
                row = await con.fetchrow(
                    "select casino_day, casino_uses, casino_limit, bonus_points "
                    "from players where user_id = $1 for update",
                    user_id,
                )
                if row is None or int(row["bonus_points"]) < int(price):
                    return None
                if row["casino_day"] != day:
                    uses, cap = 0, int(limit)
                else:
                    uses = int(row["casino_uses"])
                    cap = max(int(row["casino_limit"]), int(limit))
                await con.execute(
                    """
                    update players
                       set bonus_points = bonus_points - $2,
                           casino_day = $3,
                           casino_uses = $4,
                           casino_limit = $5,
                           updated_at = now()
                     where user_id = $1
                    """,
                    user_id,
                    int(price),
                    day,
                    uses,
                    cap + 1,
                )
                return cap + 1 - uses

    async def redeem_promo(self, user_id: int, code: str) -> bool:
        """True — промокод принят, False — уже использован."""
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "insert into promo_uses (user_id, code) values ($1, $2) "
                "on conflict do nothing returning user_id",
                user_id,
                code,
            )
        return row is not None

    # ------------------------------------------------------------------ #
    # Реферальные ссылки
    # ------------------------------------------------------------------ #

    async def latest_ref_link(self, user_id: int) -> dict[str, Any] | None:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                "select * from ref_links where owner_id = $1 "
                "order by created_at desc, id desc limit 1",
                user_id,
            )
        return dict(row) if row else None

    async def insert_ref_link(
        self, user_id: int, code: str, max_uses: int = 25
    ) -> dict[str, Any]:
        """Создаёт ссылку. ValueError — такой код уже занят."""
        async with self._p().acquire() as con:
            try:
                row = await con.fetchrow(
                    """
                    insert into ref_links (code, owner_id, max_uses)
                    values ($1, $2, $3) returning *
                    """,
                    code,
                    user_id,
                    int(max_uses),
                )
            except asyncpg.UniqueViolationError as error:
                raise ValueError("код ссылки уже занят") from error
        assert row is not None
        return dict(row)

    async def claim_referral(
        self, referred_id: int, code: str
    ) -> dict[str, Any] | None:
        """Фиксирует переход по ссылке. None — ссылка не работает или человек уже приглашён."""
        async with self._p().acquire() as con:
            async with con.transaction():
                already = await con.fetchval(
                    "select 1 from referrals where referred_id = $1", referred_id
                )
                if already:
                    return None
                link = await con.fetchrow(
                    "select * from ref_links where code = $1 for update", code
                )
                if link is None or not link["active"]:
                    return None
                if int(link["uses"]) >= int(link["max_uses"]):
                    return None
                if int(link["owner_id"]) == int(referred_id):
                    return None
                await con.execute(
                    """
                    insert into referrals (referred_id, referrer_id, link_id)
                    values ($1, $2, $3)
                    """,
                    referred_id,
                    int(link["owner_id"]),
                    int(link["id"]),
                )
                uses = int(link["uses"]) + 1
                active = uses < int(link["max_uses"])
                await con.execute(
                    "update ref_links set uses = $2, active = $3 where id = $1",
                    int(link["id"]),
                    uses,
                    active,
                )
                return {
                    "owner_id": int(link["owner_id"]),
                    "uses": uses,
                    "max_uses": int(link["max_uses"]),
                    "exhausted": not active,
                }

    async def my_accessories(self, user_id: int) -> list[dict[str, Any]]:
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select id, item_id, card_id from accessories "
                "where user_id = $1 order by item_id, id",
                user_id,
            )
        out = []
        for row in rows:
            item = next(
                (i for i in _ACCESSORIES if i.id == int(row["item_id"])), None
            )
            out.append(
                {
                    "id": int(row["id"]),
                    "item_id": int(row["item_id"]),
                    "card_id": row["card_id"],
                    "name": item.name if item else str(row["item_id"]),
                    "summary": item.summary if item else "",
                    "bonus": dict(item.bonus) if item else {},
                }
            )
        return out

    async def attach_accessory(self, user_id: int, acc_id: int, card_id: str) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update accessories set card_id = $3 where id = $1 and user_id = $2",
                int(acc_id),
                user_id,
                card_id,
            )

    async def detach_accessory(self, user_id: int, acc_id: int) -> None:
        async with self._p().acquire() as con:
            await con.execute(
                "update accessories set card_id = null where id = $1 and user_id = $2",
                int(acc_id),
                user_id,
            )

    async def accessory_bonus(self, user_id: int, card_id: str) -> dict[str, int]:
        """Сумма процентов всех аксессуаров, надетых на эту карту."""
        async with self._p().acquire() as con:
            rows = await con.fetch(
                "select item_id from accessories where user_id = $1 and card_id = $2",
                user_id,
                card_id,
            )
        bonus: dict[str, int] = {}
        for row in rows:
            item = next(
                (i for i in _ACCESSORIES if i.id == int(row["item_id"])), None
            )
            if item is not None:
                bonus = _sum_bonus(bonus, item.bonus)
        return bonus

    async def find_active_team_battles(self, user_id: int) -> list[dict[str, Any]]:
        """Активные командные бои, где игрок участник — для команды «стоп»."""
        async with self._p().acquire() as con:
            rows = await con.fetch(
                """
                select b.* from battles b
                 where b.status in ('choosing', 'active')
                   and exists (
                       select 1 from jsonb_array_elements(b.state->'participants') p
                        where (p->>'user_id')::bigint = $1
                   )
                 order by b.updated_at desc
                """,
                user_id,
            )
        return [b for b in (self._row_to_battle(row) for row in rows) if b is not None]

    async def user_active_battles(self, user_id: int) -> int:
        async with self._p().acquire() as con:
            row = await con.fetchrow(
                """
                select count(*) as n from battles
                 where status in ('choosing', 'active')
                   and (challenger_id = $1 or opponent_id = $1)
                """,
                user_id,
            )
        return int(row["n"])

    @staticmethod
    def _row_to_battle(row: asyncpg.Record | None) -> dict[str, Any] | None:
        if row is None:
            return None
        battle = dict(row)
        state = battle.get("state")
        if isinstance(state, str):
            battle["state"] = json.loads(state)
        return battle
