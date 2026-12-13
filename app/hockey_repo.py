"""СЮ-Хоккей: комнаты, матчи, ELO и награды.

Комнаты, как в бильярде, живут в памяти: матч до трёх голов длинным не бывает.
В базу пишем только рейтинг, итог матча и выданные награды. Физику считает
сервер — клиент шлёт только целевую позицию своей ракетки.
"""

from __future__ import annotations

import asyncio
import logging
import math
import random
import time
from dataclasses import dataclass, field
from typing import Any

import asyncpg

from . import hockey
from .cards import get_card, image_url, rarity_name
from .webapp import _prefs_clean  # только для чтения выбранной карточки

log = logging.getLogger(__name__)

ROOM_TTL = 30 * 60
DONE_TTL = 3 * 60
MAX_ROOMS = 150
QUIT_GRACE = 5.0


class HockeyError(Exception):
    """Ошибка, которую можно показать игроку."""


# --------------------------------------------------------------------------- #
# Модель
# --------------------------------------------------------------------------- #


@dataclass
class Seat:
    user_id: int
    name: str
    card_id: str = ""
    elo: int = 0
    is_bot: bool = False
    bot_level: dict[str, Any] = field(default_factory=dict)
    connected: bool = False
    left_at: float = 0.0
    elo_before: int = 0
    peak_before: int = 0
    elo_after: int = 0
    delta: int = 0
    outcome: str = ""

    def view(self, me: int) -> dict[str, Any]:
        return {
            "id": self.user_id,
            "name": self.name,
            "card_id": self.card_id,
            "elo": int(self.elo),
            "bot": self.is_bot,
            "me": self.user_id == me,
            "connected": self.connected,
            "delta": self.delta,
            "outcome": self.outcome,
            "level": self.bot_level.get("name", "") if self.is_bot else "",
        }


@dataclass
class Room:
    id: int
    kind: str                       # training | bot | pvp
    seats: list[Seat]
    world: hockey.World
    status: str = "wait"            # wait | play | done
    winner: int = -1
    created: float = field(default_factory=time.time)
    touched: float = field(default_factory=time.time)
    started: float = 0.0
    finished: float = 0.0
    bot_next: dict[int, int] = field(default_factory=dict)
    finished_by: str = ""

    def seat_of(self, user_id: int) -> int:
        for index, seat in enumerate(self.seats):
            if seat.user_id == int(user_id):
                return index
        return -1

    def view(self, me: int) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "status": self.status,
            "winner": self.winner,
            "finished_by": self.finished_by,
            "score": list(self.world.score),
            "my_seat": self.seat_of(me),
            "seats": [seat.view(me) for seat in self.seats],
            "world": self.world.view(),
        }


ROOMS: dict[int, Room] = {}
ROOM_OF: dict[int, int] = {}
NEXT_ID = [1400]


def _now() -> float:
    return time.time()


def _new_id() -> int:
    NEXT_ID[0] += 1
    return NEXT_ID[0]


def _cleanup() -> None:
    now = _now()
    for room_id, room in list(ROOMS.items()):
        dead = now - room.touched > ROOM_TTL
        if room.status == "done" and room.finished and now - room.finished > DONE_TTL:
            dead = True
        if dead:
            ROOMS.pop(room_id, None)
            for seat in room.seats:
                if seat.user_id > 0 and ROOM_OF.get(seat.user_id) == room_id:
                    ROOM_OF.pop(seat.user_id, None)


class HockeyRepo:
    def __init__(self, db: Any) -> None:
        self.db = db
        self.rng = random.Random()
        self.lock = asyncio.Lock()
        self.sockets: dict[int, Any] = {}
        # Отправка кадров отделена от тика: медленный сокет не должен
        # тормозить симуляцию и всех остальных игроков.
        self.senders: dict[int, tuple[asyncio.Queue[dict[str, Any]], asyncio.Task[Any]]] = {}
        self._loop_task: asyncio.Task[Any] | None = None

    @property
    def pool(self) -> asyncpg.Pool:
        return self.db._p()

    def start_loop(self) -> None:
        if self._loop_task is None or self._loop_task.done():
            self._loop_task = asyncio.create_task(self._run(), name="hockey-ticks")

    async def stop_loop(self) -> None:
        if self._loop_task is not None:
            self._loop_task.cancel()
            self._loop_task = None

    async def _run(self) -> None:
        while True:
            try:
                await asyncio.sleep(hockey.TICK)
                _cleanup()
                for room in list(ROOMS.values()):
                    if room.status != "play":
                        continue
                    await self._tick(room)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - один тик не должен ронять сервис
                log.warning("hockey tick", exc_info=True)

    # ------------------------------------------------------------------ #
    # База: рейтинг, карты, награды
    # ------------------------------------------------------------------ #

    async def rating(self, user_id: int) -> dict[str, Any]:
        user_id = int(user_id)
        async with self.pool.acquire() as con:
            await con.execute(
                "insert into hockey_ratings (user_id) values ($1) "
                "on conflict (user_id) do nothing",
                user_id,
            )
            row = await con.fetchrow(
                "select elo, peak, wins, losses, played from hockey_ratings "
                "where user_id = $1",
                user_id,
            )
        if row is None:
            return {"elo": 0, "peak": 0, "wins": 0, "losses": 0, "played": 0}
        return {
            "elo": int(row["elo"]),
            "peak": int(row["peak"]),
            "wins": int(row["wins"]),
            "losses": int(row["losses"]),
            "played": int(row["played"]),
        }

    async def leaderboard(self, limit: int = 20) -> list[dict[str, Any]]:
        limit = max(1, min(50, int(limit or 20)))
        async with self.pool.acquire() as con:
            rows = await con.fetch(
                "select r.user_id, coalesce(p.first_name, 'игрок') as name, "
                "r.elo, r.wins, r.losses, r.peak "
                "from hockey_ratings r "
                "left join players p on p.user_id = r.user_id "
                "order by r.elo desc, r.wins desc limit $1",
                limit,
            )
        return [
            {
                "id": int(row["user_id"]),
                "name": str(row["name"])[:24],
                "elo": int(row["elo"]),
                "wins": int(row["wins"]),
                "losses": int(row["losses"]),
                "peak": int(row["peak"]),
            }
            for row in rows
        ]

    async def my_cards(self, user_id: int) -> list[dict[str, Any]]:
        counts = await self.db.get_collection(int(user_id))
        out: list[dict[str, Any]] = []
        for card_id, count in counts.items():
            if int(count) <= 0:
                continue
            try:
                card = get_card(str(card_id))
            except Exception:  # noqa: BLE001 - битая карта не ломает экран
                continue
            out.append(
                {
                    "card_id": str(card_id),
                    "name": card.display_name,
                    "rarity": card.rarity,
                    "rarity_title": rarity_name(card.rarity),
                    "emoji": card.rarity_emoji,
                    "image": image_url(card.card_id) or "",
                }
            )
        out.sort(key=lambda item: (item["rarity"], item["name"]))
        return out

    async def selected_card(self, user_id: int) -> str:
        try:
            prefs = _prefs_clean(await self.db.get_prefs(int(user_id)))
            return str(prefs.get("hockey_card") or "")
        except Exception:  # noqa: BLE001
            return ""

    async def select_card(self, user_id: int, card_id: str) -> str:
        card_id = str(card_id or "")
        if not card_id:
            await self.db.set_prefs(int(user_id), {"hockey_card": ""})
            return ""
        counts = await self.db.get_collection(int(user_id))
        if int(counts.get(card_id) or 0) <= 0:
            raise HockeyError("Такой карты у тебя нет")
        try:
            card = get_card(card_id)
        except Exception as exc:  # noqa: BLE001
            raise HockeyError("Такой карты нет") from exc
        await self.db.set_prefs(int(user_id), {"hockey_card": card.card_id})
        return card.card_id

    async def earned_rewards(self, user_id: int) -> list[dict[str, Any]]:
        async with self.pool.acquire() as con:
            rows = await con.fetch(
                "select threshold from hockey_rewards where user_id = $1 "
                "order by threshold",
                int(user_id),
            )
        got = {int(row["threshold"]) for row in rows}
        return [dict(item) | {"got": int(item["elo"]) in got} for item in hockey.REWARDS]

    async def _grant_rewards(self, user_id: int, old_peak: int, new_peak: int) -> list[dict[str, Any]]:
        granted: list[dict[str, Any]] = []
        for reward in hockey.REWARDS:
            threshold = int(reward["elo"])
            if old_peak >= threshold or new_peak < threshold:
                continue
            async with self.pool.acquire() as con:
                row = await con.fetchrow(
                    "insert into hockey_rewards (user_id, threshold) values ($1, $2) "
                    "on conflict (user_id, threshold) do nothing returning threshold",
                    int(user_id), threshold,
                )
            if row is None:
                continue
            if reward["kind"] == "gems":
                await self.db.add_crystals(int(user_id), int(reward["value"]))
            elif reward["kind"] == "theme":
                await self.db.grant_theme(int(user_id), str(reward["value"]))
            elif reward["kind"] == "frame":
                await self.db.profile_reward_add(
                    int(user_id), "🏒", str(reward["title"])
                )
            granted.append(dict(reward))
        return granted

    # ------------------------------------------------------------------ #
    # Комнаты
    # ------------------------------------------------------------------ #

    def _open_room(self, user_id: int) -> Room | None:
        room_id = ROOM_OF.get(int(user_id))
        if room_id is None:
            return None
        room = ROOMS.get(room_id)
        if room is None or room.status == "done":
            return None
        return room

    def rooms(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for room in ROOMS.values():
            if room.kind != "pvp" or room.status != "wait":
                continue
            host = room.seats[0]
            out.append(
                {
                    "id": room.id,
                    "name": host.name,
                    "elo": int(host.elo),
                    "card_id": host.card_id,
                }
            )
        out.sort(key=lambda item: item["id"])
        return out

    async def _card_of(self, user_id: int, card_id: str) -> str:
        card_id = str(card_id or "")
        if not card_id:
            return await self.selected_card(user_id)
        counts = await self.db.get_collection(int(user_id))
        if int(counts.get(card_id) or 0) <= 0:
            raise HockeyError("Такой карты у тебя нет")
        return card_id

    async def start(
        self,
        user_id: int,
        name: str,
        *,
        mode: str = "bot",
        card_id: str = "",
    ) -> dict[str, Any]:
        _cleanup()
        user_id = int(user_id)
        if self._open_room(user_id) is not None:
            raise HockeyError("Ты уже в матче — доиграй или выйди.")

        mode = mode if mode in ("training", "bot", "pvp") else "bot"
        rating = await self.rating(user_id)
        chosen = await self._card_of(user_id, card_id)
        seat = Seat(
            user_id=user_id, name=str(name)[:24], card_id=chosen,
            elo=rating["elo"], elo_before=rating["elo"],
            peak_before=rating["peak"],
        )
        seats: list[Seat] = [seat]

        if mode in ("bot", "training"):
            bot_cfg = hockey.bot_for_elo(rating["elo"])
            if mode == "training":
                bot_cfg = dict(hockey.BOT_LEVELS[0])
                bot_cfg["elo"] = rating["elo"]
            bot_name = self.rng.choice(hockey.BOT_NAMES)
            seats.append(
                Seat(
                    user_id=-_new_id(),
                    name=bot_name,
                    elo=int(bot_cfg["elo"]),
                    is_bot=True,
                    bot_level=bot_cfg,
                )
            )

        room = Room(
            id=_new_id(),
            kind=mode,
            seats=seats,
            world=hockey.new_world(self.rng.randint(0, 1), self.rng),
            status="wait" if mode == "pvp" else "play",
            started=0.0 if mode == "pvp" else _now(),
        )
        ROOMS[room.id] = room
        ROOM_OF[user_id] = room.id
        return room.view(user_id)

    async def join(
        self, user_id: int, name: str, room_id: int, card_id: str = ""
    ) -> dict[str, Any]:
        _cleanup()
        user_id = int(user_id)
        if self._open_room(user_id) is not None:
            raise HockeyError("Ты уже в матче — доиграй или выйди.")
        room = ROOMS.get(int(room_id))
        if room is None or room.kind != "pvp":
            raise HockeyError("Комната закрылась")
        if room.status != "wait" or len(room.seats) >= 2:
            raise HockeyError("В этой комнате уже двое")
        if room.seats[0].user_id == user_id:
            raise HockeyError("Это твоя комната — жди соперника")

        rating = await self.rating(user_id)
        chosen = await self._card_of(user_id, card_id)
        seat = Seat(
            user_id=user_id, name=str(name)[:24], card_id=chosen,
            elo=rating["elo"], elo_before=rating["elo"],
            peak_before=rating["peak"],
        )
        room.seats.append(seat)
        room.status = "play"
        room.started = _now()
        room.touched = _now()
        ROOM_OF[user_id] = room.id
        return room.view(user_id)

    async def match(
        self, user_id: int, name: str, card_id: str = ""
    ) -> dict[str, Any]:
        """Простой матчмейкинг: сначала ±150, потом всё шире."""
        _cleanup()
        rating = await self.rating(user_id)
        for window in (150, 300, 600, 1200, 10_000):
            candidates = [
                room for room in ROOMS.values()
                if room.kind == "pvp" and room.status == "wait"
                and room.seats[0].user_id != int(user_id)
                and abs(room.seats[0].elo - rating["elo"]) <= window
            ]
            if candidates:
                candidates.sort(
                    key=lambda r: (
                        abs(r.seats[0].elo - rating["elo"]),
                        -r.touched,
                    )
                )
                return await self.join(user_id, name, candidates[0].id, card_id)
        return await self.start(user_id, name, mode="pvp", card_id=card_id)

    async def state(self, user_id: int) -> dict[str, Any]:
        _cleanup()
        user_id = int(user_id)
        rating = await self.rating(user_id)
        room = self._open_room(user_id)
        payload: dict[str, Any] = {
            "rating": rating,
            "cards": await self.my_cards(user_id),
            "card": await self.selected_card(user_id),
            "rooms": self.rooms(),
            "top": await self.leaderboard(20),
            "rewards": await self.earned_rewards(user_id),
            "config": hockey.config(),
            "room": room.view(user_id) if room is not None else None,
        }
        return payload

    # ------------------------------------------------------------------ #
    # Сокеты и тики
    # ------------------------------------------------------------------ #

    def room_for(self, user_id: int) -> Room | None:
        return self._open_room(int(user_id))

    async def _sender(self, uid: int, ws: Any, queue: asyncio.Queue[dict[str, Any]]) -> None:
        while True:
            message = await queue.get()
            try:
                await asyncio.wait_for(ws.send_json(message), timeout=0.05)
            except Exception:  # noqa: BLE001 - мёртвый сокет не роняет матч
                if self.sockets.get(uid) is ws:
                    self.sockets.pop(uid, None)
                break

    def attach(self, user_id: int, ws: Any) -> None:
        uid = int(user_id)
        old = self.senders.pop(uid, None)
        if old is not None:
            old[1].cancel()
        self.sockets[uid] = ws
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=3)
        task = asyncio.create_task(
            self._sender(uid, ws, queue), name=f"hockey-send-{uid}"
        )
        self.senders[uid] = (queue, task)
        room = self._open_room(uid)
        if room is not None:
            index = room.seat_of(uid)
            if index >= 0:
                room.seats[index].connected = True
                room.seats[index].left_at = 0.0
            room.touched = _now()

    def detach(self, user_id: int) -> None:
        uid = int(user_id)
        self.sockets.pop(uid, None)
        old = self.senders.pop(uid, None)
        if old is not None:
            old[1].cancel()
        room = self._open_room(uid)
        if room is not None:
            index = room.seat_of(uid)
            if index >= 0:
                room.seats[index].connected = False
                room.seats[index].left_at = _now()

    async def broadcast(self, room: Room) -> None:
        world = room.world.view()
        # У каждого игрока свой my_seat, поэтому собираем персонально.
        for seat in room.seats:
            if seat.user_id <= 0:
                continue
            sender = self.senders.get(seat.user_id)
            if sender is None:
                continue
            message = {
                "t": "state",
                "room": room.view(seat.user_id),
                "payload": world,
            }
            queue = sender[0]
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                # Кадр уже устарел — лучше потерять его, чем копить задержку.
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                queue.put_nowait(message)

    async def set_target(self, user_id: int, x: Any, y: Any) -> None:
        room = self._open_room(int(user_id))
        if room is None or room.status != "play":
            return
        index = room.seat_of(int(user_id))
        if index < 0:
            return
        try:
            fx, fy = float(x), float(y)
        except (TypeError, ValueError):
            return
        if not (math.isfinite(fx) and math.isfinite(fy)):
            return
        tx, ty = hockey.clamp_target(index, fx, fy)
        pad = room.world.paddles[index]
        pad.tx, pad.ty = tx, ty
        room.touched = _now()

    async def _tick(self, room: Room) -> None:
        now = _now()
        for index, seat in enumerate(room.seats):
            if seat.is_bot or seat.connected or not seat.left_at:
                continue
            if now - seat.left_at > QUIT_GRACE:
                winner = 1 - index
                await self._finish(room, winner, quit=True)
                return

        # Если человек вышел из аппки, даём ему пять секунд на возврат.
        if any(seat.left_at for seat in room.seats if not seat.is_bot):
            return
        # В живом матче не начинаем, пока оба игрока не подключились.
        if room.kind == "pvp":
            if any(not seat.connected for seat in room.seats):
                return

        world = room.world
        speeds: list[float] = []
        for index, seat in enumerate(room.seats):
            if not seat.is_bot:
                speeds.append(hockey.PADDLE_SPEED)
                continue
            speeds.append(float(seat.bot_level.get("speed", 1.0)) * hockey.BOT_PADDLE_SPEED)
            react = max(1, int(seat.bot_level.get("react", 6)))
            if world.ticks % react == 0 or index not in room.bot_next:
                tx, ty = hockey.bot_target(world, index, seat.bot_level, self.rng)
                pad = world.paddles[index]
                pad.tx, pad.ty = tx, ty
                room.bot_next[index] = world.ticks

        scorer = hockey.step(world, speeds=tuple(speeds), rng=self.rng)
        await self.broadcast(room)
        if scorer >= 0 and world.score[scorer] >= hockey.WIN_SCORE:
            await self._finish(room, scorer)
        elif world.ticks * hockey.TICK >= hockey.MATCH_LIMIT:
            if world.score[0] == world.score[1]:
                await self._finish(room, -1)
            else:
                await self._finish(
                    room, 0 if world.score[0] > world.score[1] else 1
                )

    async def _finish(self, room: Room, winner: int, *, quit: bool = False) -> None:
        if room.status != "play":
            return
        room.status = "done"
        room.winner = winner
        room.finished = _now()
        room.finished_by = "quit" if quit else "score"
        duration = max(1.0, room.finished - (room.started or room.created))
        me_index = 0 if room.seats else -1
        opponents = [1, 0]

        if room.kind != "training":
            async with self.lock:
                async with self.pool.acquire() as con:
                    async with con.transaction():
                        for index, seat in enumerate(room.seats):
                            if seat.is_bot or seat.user_id <= 0:
                                continue
                            other = room.seats[opponents[index]].elo
                            won = winner == index
                            delta = hockey.elo_delta(
                                seat.elo_before, other, won,
                                room.world.score[index],
                                room.world.score[opponents[index]],
                                duration, quit=quit and not won,
                            )
                            seat.delta = delta
                            seat.elo_after = seat.elo_before + delta
                            seat.outcome = "win" if won else "lose"
                            await con.execute(
                                "update hockey_ratings set elo = $2, "
                                "peak = greatest(peak, $2), played = played + 1, "
                                "wins = wins + $3, losses = losses + $4, "
                                "updated_at = now() where user_id = $1",
                                seat.user_id, seat.elo_after,
                                1 if won else 0, 0 if won else 1,
                            )
                            await con.execute(
                                "insert into hockey_matches "
                                "(room_id, user_id, opponent_id, elo_before, elo_after, "
                                " delta, result, score, duration_sec, created_at) "
                                "values ($1, $2, $3, $4, $5, $6, $7, $8, $9, now())",
                                room.id, seat.user_id,
                                room.seats[opponents[index]].user_id,
                                seat.elo_before, seat.elo_after, delta,
                                seat.outcome,
                                f"{room.world.score[index]}:{room.world.score[opponents[index]]}",
                                round(duration, 1),
                            )
                # Награды выдаём вне транзакции: grant_theme/add_crystals сами
                # работают с пулом и не должны вкладывать acquire.
                for index, seat in enumerate(room.seats):
                    if seat.is_bot or seat.user_id <= 0:
                        continue
                    rating = await self.rating(seat.user_id)
                    await self._grant_rewards(
                        seat.user_id, seat.peak_before, rating["peak"]
                    )
                    seat.elo = rating["elo"]
        else:
            for seat in room.seats:
                seat.outcome = "training"
                seat.elo_after = seat.elo_before

        # Клиенту нужен финальный пакет даже если он уже отключился.
        await self.broadcast(room)
        if me_index >= 0:
            log.info(
                "hockey match %s finished: %s:%s winner=%s quit=%s",
                room.id, room.world.score[0], room.world.score[1], winner, quit,
            )

    async def leave(self, user_id: int) -> dict[str, Any]:
        user_id = int(user_id)
        room = self._open_room(user_id)
        if room is None:
            return {"ok": True}
        index = room.seat_of(user_id)
        if index < 0:
            return {"ok": True}
        if room.status == "wait":
            ROOMS.pop(room.id, None)
            ROOM_OF.pop(user_id, None)
            return {"ok": True}
        await self._finish(room, 1 - index, quit=True)
        return {"ok": True}
