"""Бильярд: комнаты, ставки и партии.

Всё, что связано с деньгами, живёт здесь. Физика — в `billiards.py`, ручки —
в `billiards_api.py`. Комнаты держим в памяти процесса (как арены подземелья
и босса): партия живёт минуты, в базу пишем только итог — ставку, шары и
выплату. Так дешевле и нечего мигрировать.

Правила партии:
  * на столе пятнадцать шаров: сплошные 1–7 и полосатые 9–15, плюс чёрная
    восьмёрка; у каждого игрока своя ставка против банка;
  * первым законным забитым шаром назначается эмблема — свои семь шаров;
  * законно забил свой шар — бьёшь дальше; фол отдаёт ход и шар в руку;
  * свою группу нужно очистить и только потом забить восьмёрку; ранняя
    или фоловая восьмёрка возвращается на стол и отдаёт сопернику шар в руку;
  * если за 60 ударов восьмёрка так и не упала, считаем по забитым шарам,
    при равенстве — ничья и возврат ставки.
"""

from __future__ import annotations

import logging
import math
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import asyncpg

from . import billiards
from .cards import get_card
from .market import market_price

log = logging.getLogger(__name__)

ROOM_TTL = 45 * 60          # брошенная комната живёт не дольше 45 минут
DONE_TTL = 5 * 60           # итог показываем пять минут и убираем
MAX_ROOMS = 300


class BilliardsError(Exception):
    """Ошибка, которую можно показать игроку."""


# --------------------------------------------------------------------------- #
# Модель
# --------------------------------------------------------------------------- #


@dataclass
class Seat:
    user_id: int
    name: str
    bet_kind: str                  # points | gems | card
    bet: int = 0                   # для points и gems
    card_id: str | None = None     # для card
    card_value: int = 0            # цена карты на момент ставки
    potted: int = 0
    shots: int = 0
    payout: int = 0                # сколько вернули очков/гемов
    outcome: str = ""              # win | lose | draw | double | burn
    cards_back: int = 0            # сколько копий карты вернули
    group: str = ""                # solid | stripe — чья эмблема
    is_bot: bool = False

    def view(self, me: int) -> dict[str, Any]:
        return {
            "id": self.user_id,
            "name": self.name,
            "bot": self.is_bot,
            "me": self.user_id == me,
            "bet_kind": self.bet_kind,
            "bet": self.bet,
            "card_id": self.card_id,
            "card_value": self.card_value,
            "potted": self.potted,
            "shots": self.shots,
            "payout": self.payout,
            "outcome": self.outcome,
            "cards_back": self.cards_back,
            "group": self.group,
        }


@dataclass
class Room:
    id: int
    kind: str                      # bot | pvp | tutorial
    level_id: str
    balls: list[billiards.Ball]
    seats: list[Seat]
    status: str = "play"           # wait | play | done
    turn: int = 0
    shots: int = 0
    created: float = field(default_factory=time.time)
    touched: float = field(default_factory=time.time)
    finished: float = 0.0
    winner: int = -1               # индекс места или -1
    shot_id: int = 0
    last: dict[str, Any] | None = None
    tutorial: bool = False
    ball_in_hand: int = -1         # чей биток надо поставить рукой после фола

    def seat_of(self, user_id: int) -> int:
        for index, seat in enumerate(self.seats):
            if seat.user_id == user_id:
                return index
        return -1

    def view(self, me: int, with_frames: bool = True) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "kind": self.kind,
            "level": self.level_id,
            "status": self.status,
            "turn": self.turn,
            "shots": self.shots,
            "shot_id": self.shot_id,
            "max_shots": billiards.MAX_SHOTS,
            "winner": self.winner,
            "ball_in_hand": self.ball_in_hand,
            "seats": [seat.view(me) for seat in self.seats],
            "balls": [
                [ball.num, round(ball.x, 4), round(ball.y, 4), ball.potted]
                for ball in self.balls
            ],
        }
        mine = self.seat_of(me)
        payload["my_seat"] = mine
        payload["my_turn"] = self.status == "play" and self.turn == mine and mine >= 0
        if with_frames and self.last is not None:
            payload["last"] = self.last
        else:
            payload["last"] = None
        return payload


ROOMS: dict[int, Room] = {}
ROOM_OF: dict[int, int] = {}
NEXT_ID = [700]


def _now() -> float:
    return time.time()


def _cleanup() -> None:
    """Убираем брошенные и доигранные комнаты, чтобы память не текла."""
    now = _now()
    for room_id, room in list(ROOMS.items()):
        dead = now - room.touched > ROOM_TTL
        if room.status == "done" and room.finished and now - room.finished > DONE_TTL:
            dead = True
        if dead:
            ROOMS.pop(room_id, None)
            for seat in room.seats:
                if ROOM_OF.get(seat.user_id) == room_id:
                    ROOM_OF.pop(seat.user_id, None)
    while len(ROOMS) > MAX_ROOMS:
        oldest = min(ROOMS.values(), key=lambda r: r.touched)
        ROOMS.pop(oldest.id, None)
        for seat in oldest.seats:
            if ROOM_OF.get(seat.user_id) == oldest.id:
                ROOM_OF.pop(seat.user_id, None)


def _new_id() -> int:
    NEXT_ID[0] += 1
    return NEXT_ID[0]


# --------------------------------------------------------------------------- #
# Репозиторий
# --------------------------------------------------------------------------- #


class BilliardsRepo:
    def __init__(self, db: Any) -> None:
        self.db = db
        self.rng = random.Random()

    @property
    def pool(self) -> asyncpg.Pool:
        return self.db._p()

    # ------------------------------------------------------------------ #
    # Деньги
    # ------------------------------------------------------------------ #

    async def _vip(self, user_id: int) -> bool:
        async with self.pool.acquire() as con:
            until = await con.fetchval(
                "select vip_until from players where user_id = $1", int(user_id)
            )
        return until is not None and until > datetime.now(timezone.utc)

    async def max_bet(self, user_id: int, currency_id: str) -> int:
        cur = billiards.currency(currency_id)
        if cur.id != "points":
            return cur.max_bet
        return billiards.VIP_MAX_BET if await self._vip(user_id) else cur.max_bet

    async def _take_points(self, con: asyncpg.Connection, user_id: int, bet: int,
                           column: str) -> None:
        row = await con.fetchrow(
            f"update players set {column} = {column} - $2 "
            f"where user_id = $1 and {column} >= $2 returning {column} as left",
            int(user_id),
            int(bet),
        )
        if row is None:
            have = await con.fetchval(
                f"select coalesce({column}, 0) from players where user_id = $1",
                int(user_id),
            )
            title = "очков" if column == "bonus_points" else "гемов"
            raise BilliardsError(
                f"Не хватает {title}: ставишь {int(bet)}, у тебя {int(have or 0)}."
            )

    async def _take_stake(self, seat: Seat) -> None:
        """Списывает ставку. Карта уходит из коллекции — обратно только по итогу."""
        async with self.pool.acquire() as con:
            async with con.transaction():
                if seat.bet_kind == "card":
                    if not seat.card_id:
                        raise BilliardsError("Не выбрана карта для ставки")
                    if not await self.db.take_card(seat.user_id, seat.card_id):
                        raise BilliardsError("Карты уже нет в коллекции")
                    return
                column = "crystals" if seat.bet_kind == "gems" else "bonus_points"
                await self._take_points(con, seat.user_id, seat.bet, column)
                await self.db.log_points(
                    seat.user_id,
                    -int(seat.bet),
                    "billiards_bet",
                    f"ставка в бильярд ({seat.bet_kind})",
                    con,
                )

    async def _give_back(self, seat: Seat, amount: int) -> None:
        amount = int(amount)
        if amount <= 0 or seat.bet_kind == "card":
            return
        async with self.pool.acquire() as con:
            column = "crystals" if seat.bet_kind == "gems" else "bonus_points"
            await con.execute(
                f"update players set {column} = {column} + $2 where user_id = $1",
                int(seat.user_id),
                amount,
            )
            await self.db.log_points(
                seat.user_id,
                amount,
                "billiards_win",
                f"выигрыш в бильярд ({seat.bet_kind})",
                con,
            )
        seat.payout = amount

    async def _settle_card(self, seat: Seat, won: bool, level_id: str) -> None:
        """Карта: победа с броском — две копии, без броска — сгорела и четверть.

        Проигрыш — карта просто сгорает: она уже списана на ставку.
        """
        if not seat.card_id:
            return
        if not won:
            seat.outcome = "burn"
            return
        chance = billiards.card_chance(level_id, _rarity(seat.card_id))
        if self.rng.random() < chance:
            for _ in range(2):
                await self.db.add_card(seat.user_id, seat.card_id, xp=False)
            seat.cards_back = 2
            seat.outcome = "double"
            return
        seat.outcome = "burn"
        consolation = billiards.card_consolation(seat.card_value)
        if consolation > 0:
            await self.db.add_points(
                seat.user_id, consolation, "billiards_card", "утешительный за карту"
            )
            seat.payout = consolation

    # ------------------------------------------------------------------ #
    # Комнаты
    # ------------------------------------------------------------------ #

    def _open_room(self, user_id: int) -> Room | None:
        """Комната игрока. Доигранную тоже отдаём — иначе клиент не покажет итог."""
        room_id = ROOM_OF.get(int(user_id))
        if room_id is None:
            return None
        room = ROOMS.get(room_id)
        if room is None:
            ROOM_OF.pop(int(user_id), None)
            return None
        return room

    def rooms(self) -> list[dict[str, Any]]:
        _cleanup()
        out: list[dict[str, Any]] = []
        for room in sorted(ROOMS.values(), key=lambda r: r.created):
            if room.kind != "pvp" or room.status != "wait":
                continue
            host = room.seats[0]
            out.append(
                {
                    "id": room.id,
                    "host": host.name,
                    "bet_kind": host.bet_kind,
                    "bet": host.bet,
                    "card_id": host.card_id,
                    "card_value": host.card_value,
                }
            )
        return out

    async def my_cards(self, user_id: int) -> list[dict[str, Any]]:
        counts = await self.db.get_collection(int(user_id))
        out: list[dict[str, Any]] = []
        for card_id, count in counts.items():
            if int(count) <= 0:
                continue
            try:
                card = get_card(card_id)
            except Exception:  # noqa: BLE001 - битая карта не должна ломать экран
                continue
            out.append(
                {
                    "card_id": card_id,
                    "name": card.display_name,
                    "rarity": card.rarity,
                    "value": market_price(card),
                    "count": int(count),
                }
            )
        out.sort(key=lambda item: (-item["value"], item["name"]))
        return out

    async def _points(self, user_id: int) -> int:
        async with self.pool.acquire() as con:
            value = await con.fetchval(
                "select coalesce(bonus_points, 0) from players where user_id = $1",
                int(user_id),
            )
        return int(value or 0)

    async def state(self, user_id: int, since: int = -1) -> dict[str, Any]:
        """Что показать клиенту: своя комната (если есть) и открытые столы."""
        _cleanup()
        room = self._open_room(int(user_id))
        payload: dict[str, Any] = {
            "room": None,
            "rooms": self.rooms(),
            "points": await self._points(int(user_id)),
            "gems": await self.db.player_crystals(int(user_id)),
            "config": billiards.config(),
        }
        if room is not None:
            fresh = since < 0 or room.shot_id > since
            payload["room"] = room.view(int(user_id), with_frames=fresh)
        return payload

    async def _bet_from(self, user_id: int, name: str, currency_id: str,
                        bet: int) -> Seat:
        cur = billiards.currency(currency_id)
        bet = int(bet or 0)
        if bet < cur.min_bet:
            raise BilliardsError(f"Минимальная ставка — {cur.min_bet}.")
        top = await self.max_bet(user_id, cur.id)
        if bet > top:
            raise BilliardsError(f"Максимальная ставка — {top}.")
        seat = Seat(user_id=int(user_id), name=str(name)[:32], bet_kind=cur.id, bet=bet)
        await self._take_stake(seat)
        return seat

    async def _bet_card(self, user_id: int, name: str, card_id: str) -> Seat:
        card_id = str(card_id or "")
        if not card_id:
            raise BilliardsError("Не выбрана карта для ставки")
        try:
            card = get_card(card_id)
        except Exception as exc:  # noqa: BLE001
            raise BilliardsError("Такой карты нет") from exc
        seat = Seat(
            user_id=int(user_id),
            name=str(name)[:32],
            bet_kind="card",
            card_id=card_id,
            card_value=market_price(card),
        )
        await self._take_stake(seat)
        return seat

    async def start(
        self,
        user_id: int,
        name: str,
        *,
        mode: str = "bot",
        level: str = billiards.DEFAULT_LEVEL,
        currency_id: str = "points",
        bet: int = 0,
        card_id: str = "",
    ) -> dict[str, Any]:
        """Начать партию с ботом или повесить стол в список ожидания."""
        _cleanup()
        if self._open_room(int(user_id)) is not None:
            raise BilliardsError("Ты уже за столом — доиграй или выйди.")

        mode = "pvp" if mode == "pvp" else "bot"
        cfg = billiards.level(level)

        if currency_id == "card":
            seat = await self._bet_card(user_id, name, card_id)
        else:
            seat = await self._bet_from(user_id, name, currency_id, bet)

        if mode == "bot":
            bot = Seat(user_id=-1, name=f"Бот · {cfg.title}", bet_kind="none",
                       is_bot=True)
            room = Room(
                id=_new_id(),
                kind="bot",
                level_id=cfg.id,
                balls=billiards.new_rack(),
                seats=[seat, bot],
            )
            room.status = "play"
            room.turn = 0
        else:
            room = Room(
                id=_new_id(),
                kind="pvp",
                level_id=cfg.id,
                balls=billiards.new_rack(),
                seats=[seat],
            )
            room.status = "wait"
            room.turn = 0

        ROOMS[room.id] = room
        ROOM_OF[int(user_id)] = room.id
        return room.view(int(user_id))

    async def join(
        self,
        user_id: int,
        name: str,
        room_id: int,
        *,
        currency_id: str = "points",
        bet: int = 0,
        card_id: str = "",
    ) -> dict[str, Any]:
        _cleanup()
        if self._open_room(int(user_id)) is not None:
            raise BilliardsError("Ты уже за столом — доиграй или выйди.")
        room = ROOMS.get(int(room_id))
        if room is None or room.kind != "pvp":
            raise BilliardsError("Стол уже закрыт")
        if room.status != "wait" or len(room.seats) >= 2:
            raise BilliardsError("За этот стол уже сели")
        if room.seats[0].user_id == int(user_id):
            raise BilliardsError("Это твой стол — жди соперника")

        if currency_id == "card":
            seat = await self._bet_card(user_id, name, card_id)
        else:
            seat = await self._bet_from(user_id, name, currency_id, bet)

        room.seats.append(seat)
        room.status = "play"
        room.touched = _now()
        ROOM_OF[int(user_id)] = room.id
        return room.view(int(user_id))

    # ------------------------------------------------------------------ #
    # Ходы
    # ------------------------------------------------------------------ #

    def _auto_place(self, room: Room, seat_index: int) -> None:
        """Бот после фола ставит биток сам — клиенту нечего ждать."""
        x, y = billiards.free_cue_spot(room.balls)
        cue = next((ball for ball in room.balls if ball.num == 0), None)
        if cue is None:
            return
        cue.potted = False
        cue.pocket = -1
        cue.x, cue.y = x, y
        cue.vx = cue.vy = 0.0
        if room.ball_in_hand == seat_index:
            room.ball_in_hand = -1

    def _shot_of(self, room: Room, seat_index: int, angle: float,
                 power: float) -> dict[str, Any]:
        seat = room.seats[seat_index]
        group_before = seat.group
        before = [ball.copy() for ball in room.balls]
        billiards.shoot(room.balls, float(angle), float(power))
        shot = billiards.simulate(room.balls)
        verdict = billiards.judge(before, shot, group_before)
        respot = verdict["respot_eight"]
        if respot:
            # чёрная вернулась на стол — и в кадре она должна стоять там же
            billiards.respot_eight(room.balls)
            shot.final = [(round(b.x, 4), round(b.y, 4)) for b in room.balls]

        seat.shots += 1
        room.shots += 1
        potted = [num for num in shot.potted if num != 0]
        if respot:
            potted = [num for num in potted if num != billiards.EIGHT]
        seat.potted += len(potted)
        if verdict["assign"]:
            seat.group = verdict["assign"]
            # эмблемы делятся: пока стол открыт, вторая группа достаётся сопернику
            other_seat = room.seats[1 - seat_index]
            if not other_seat.group:
                other_seat.group = ("stripe" if seat.group == "solid" else "solid")
        room.shot_id += 1
        payload = {
            "id": room.shot_id,
            "seat": seat_index,
            "frames": shot.frames,
            "final": shot.final,
            "potted": potted,
            "cue": shot.cue_potted,
            "seconds": shot.seconds,
            "eight": billiards.EIGHT in potted,
            "respot": respot,
            "foul": verdict["foul"],
            "assign": verdict["assign"],
            "group": seat.group,
            "keep_turn": verdict["keep_turn"],
        }
        room.last = payload
        room.touched = _now()

        if verdict["foul"]:
            # в обучалке бот не играет — игрок ставит биток себе сам
            room.ball_in_hand = seat_index if room.kind == "tutorial" else 1 - seat_index
        if verdict["win"]:
            self._finish(room, seat_index)
        elif room.status == "play":
            room.turn = seat_index if verdict["keep_turn"] else 1 - seat_index
            if room.kind == "tutorial":
                room.turn = seat_index
        payload["ball_in_hand"] = room.ball_in_hand
        return payload

    def _finish(self, room: Room, winner: int) -> None:
        room.status = "done"
        room.winner = winner
        room.finished = _now()
        room.turn = -1

    def _check_limit(self, room: Room) -> None:
        """Сорок ударов — пора считать по забитым шарам."""
        if room.status != "play" or room.shots < billiards.MAX_SHOTS:
            return
        first, second = room.seats[0], room.seats[1]
        if first.potted > second.potted:
            self._finish(room, 0)
        elif second.potted > first.potted:
            self._finish(room, 1)
        else:
            self._finish(room, -2)      # ничья: ставка возвращается

    async def _settle(self, room: Room) -> None:
        """Считаем деньги один раз, когда партия закончилась."""
        if room.kind == "tutorial":
            room.status = "done"
            return
        for index, seat in enumerate(room.seats):
            if seat.is_bot or seat.bet_kind == "none":
                continue
            won = room.winner == index
            draw = room.winner == -2
            if seat.bet_kind == "card":
                await self._settle_card(seat, won, room.level_id)
            elif draw:
                await self._give_back(seat, seat.bet)
                seat.outcome = "draw"
            else:
                amount = billiards.payout(
                    seat.bet, seat.potted, won, currency_id=seat.bet_kind
                )
                await self._give_back(seat, amount)
                seat.outcome = "win" if won else "lose"
            await self._log(room, seat, won, draw)
        room.status = "done"
        room.touched = _now()

    async def _log(self, room: Room, seat: Seat, won: bool, draw: bool) -> None:
        try:
            async with self.pool.acquire() as con:
                await con.execute(
                    """
                    insert into billiards_log
                        (user_id, kind, bet_value, level, potted, won, outcome, amount)
                    values ($1, $2, $3, $4, $5, $6, $7, $8)
                    """,
                    int(seat.user_id),
                    str(seat.bet_kind),
                    str(seat.card_id or seat.bet),
                    str(room.level_id),
                    int(seat.potted),
                    bool(won),
                    str(seat.outcome or ("draw" if draw else "lose")),
                    int(seat.payout),
                )
        except Exception:  # noqa: BLE001 - журнал не должен ломать игру
            log.warning("Бильярд: не записался итог партии", exc_info=True)

    async def shot(self, user_id: int, angle: float, power: float) -> dict[str, Any]:
        room = self._open_room(int(user_id))
        if room is None:
            raise BilliardsError("Ты не за столом")
        if room.status == "wait":
            raise BilliardsError("Соперник ещё не сел")
        if room.status != "play":
            raise BilliardsError("Партия уже закончилась")
        index = room.seat_of(int(user_id))
        if index < 0:
            raise BilliardsError("Ты не за этим столом")
        if room.turn != index:
            raise BilliardsError("Сейчас не твой ход")
        if room.ball_in_hand == index:
            raise BilliardsError("Фол — сначала поставь биток")

        shots = [self._shot_of(room, index, angle, power)]
        if room.kind == "bot":
            # бот отвечает в том же запросе, чтобы клиент проиграл кадры подряд.
            # Если он забил свой шар, продолжает — до шести ударов в серии.
            bot_index = 1 - index
            while room.status == "play" and room.turn == bot_index and len(shots) < 6:
                if room.ball_in_hand == bot_index:
                    self._auto_place(room, bot_index)
                bot_group = room.seats[bot_index].group
                bot_angle, bot_power = billiards.bot_shot(
                    room.balls, room.level_id, self.rng, bot_group
                )
                shots.append(self._shot_of(room, bot_index, bot_angle, bot_power))
            if room.status == "play" and room.turn == bot_index:
                room.turn = index      # лимит серии — всё равно вернём ход игроку

        self._check_limit(room)
        if room.status == "done":
            await self._settle(room)
        return {
            "shots": shots,
            "room": room.view(int(user_id)),
        }

    async def place(self, user_id: int, x: float, y: float) -> dict[str, Any]:
        """Шар в руку: поставить биток в свободное место после фола."""
        room = self._open_room(int(user_id))
        if room is None:
            raise BilliardsError("Ты не за столом")
        if room.status != "play":
            raise BilliardsError("Партия уже закончилась")
        index = room.seat_of(int(user_id))
        if index < 0 or room.ball_in_hand != index:
            raise BilliardsError("Сейчас не твоя расстановка")
        try:
            x, y = float(x), float(y)
        except (TypeError, ValueError):
            raise BilliardsError("Кривые координаты") from None
        if not math.isfinite(x) or not math.isfinite(y):
            raise BilliardsError("Кривые координаты")
        edge_x = billiards.TABLE_W / 2 - billiards.BALL_R
        edge_y = billiards.TABLE_H / 2 - billiards.BALL_R
        if abs(x) > edge_x or abs(y) > edge_y:
            raise BilliardsError("Биток вне стола")
        for px, py in billiards.POCKETS:
            if math.hypot(x - px, y - py) < billiards.POCKET_R:
                raise BilliardsError("Не ставь биток в лузу")
        for ball in room.balls:
            if ball.potted or ball.num == 0:
                continue
            if math.hypot(x - ball.x, y - ball.y) < billiards.BALL_R * 2 + 0.002:
                raise BilliardsError("Там уже стоит шар")
        cue = next((ball for ball in room.balls if ball.num == 0), None)
        if cue is None:
            raise BilliardsError("Биток не найден")
        cue.potted = False
        cue.pocket = -1
        cue.x, cue.y = x, y
        cue.vx = cue.vy = 0.0
        room.ball_in_hand = -1
        room.touched = _now()
        return room.view(int(user_id))

    async def leave(self, user_id: int) -> dict[str, Any]:
        """Выход: до первого удара ставка возвращается, после — сгорает."""
        room = self._open_room(int(user_id))
        if room is None:
            return {"ok": True}
        index = room.seat_of(int(user_id))
        seat = room.seats[index] if index >= 0 else None

        if room.status == "done":
            # партия уже рассчитана — просто убираем стол
            ROOMS.pop(room.id, None)
            for other in room.seats:
                if ROOM_OF.get(other.user_id) == room.id:
                    ROOM_OF.pop(other.user_id, None)
            return {"ok": True, "refund": False}

        refund = False

        waiting = room.kind == "pvp" and room.status == "wait"
        if seat is not None and not seat.is_bot:
            if waiting or seat.shots == 0:
                if seat.bet_kind == "card" and seat.card_id:
                    await self.db.add_card(seat.user_id, seat.card_id, xp=False)
                elif seat.bet_kind != "none":
                    await self._give_back(seat, seat.bet)
                seat.outcome = "refund"
                refund = True
            else:
                # ушёл с партии — ставка осталась банку
                seat.outcome = "leave"
                await self._log(room, seat, False, False)

        ROOMS.pop(room.id, None)
        for other in room.seats:
            if ROOM_OF.get(other.user_id) == room.id:
                ROOM_OF.pop(other.user_id, None)

        if room.kind == "pvp" and index >= 0 and not refund and len(room.seats) == 2:
            other = room.seats[1 - index]
            if not other.is_bot and other.bet_kind != "none":
                if other.bet_kind == "card":
                    await self._settle_card(other, True, room.level_id)
                else:
                    amount = billiards.payout(
                        other.bet, other.potted, True, currency_id=other.bet_kind
                    )
                    await self._give_back(other, amount)
                    other.outcome = "win"
                await self._log(room, other, True, False)
        return {"ok": True, "refund": refund}

    # ------------------------------------------------------------------ #
    # Обучалка
    # ------------------------------------------------------------------ #

    async def tutorial(self, user_id: int, name: str) -> dict[str, Any]:
        """Бесплатный стол с двумя шарами и восьмёркой, бот не мешает."""
        _cleanup()
        room = self._open_room(int(user_id))
        if room is not None:
            raise BilliardsError("Ты уже за столом")
        seat = Seat(user_id=int(user_id), name=str(name)[:32], bet_kind="none")
        room = Room(
            id=_new_id(),
            kind="tutorial",
            level_id="easy",
            balls=billiards.tutorial_rack(),
            seats=[seat, Seat(user_id=-1, name="Бот · Лёгкий", bet_kind="none",
                              is_bot=True)],
            tutorial=True,
        )
        room.turn = 0
        ROOMS[room.id] = room
        ROOM_OF[int(user_id)] = room.id
        return room.view(int(user_id))


def _rarity(card_id: str) -> str:
    try:
        return str(get_card(card_id).rarity)
    except Exception:  # noqa: BLE001
        return "rare"
