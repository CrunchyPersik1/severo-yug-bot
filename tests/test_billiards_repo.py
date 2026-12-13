"""Бильярд: комнаты, ставки и расчёт денег на фейковой базе.

Проверяем то, что нельзя проверить физикой: списание ставки, выплату по
итогу, сгорание карты и то, что брошенный стол не оставляет денег «в воздухе».
"""

from __future__ import annotations

import asyncio
import math

from app import billiards as b
from app.billiards_repo import ROOMS, BilliardsError, BilliardsRepo
from app.cards import CARDS_BY_ID, get_card
from app.market import market_price


# --------------------------------------------------------------------------- #
# Заглушка базы
# --------------------------------------------------------------------------- #


class FakeCon:
    def __init__(self, db: "FakeDb") -> None:
        self.db = db

    def transaction(self):
        class _Tx:
            async def __aenter__(self):
                return None

            async def __aexit__(self, *exc):
                return False

        return _Tx()

    async def fetchrow(self, sql: str, *args):
        if "vip_until" in sql:
            return None
        if "as left" in sql:
            column = "gems" if "crystals" in sql else "points"
            user_id, bet = int(args[0]), int(args[1])
            if self.db.money[column].get(user_id, 0) < bet:
                return None
            self.db.money[column][user_id] -= bet
            return {"left": self.db.money[column][user_id]}
        return None

    async def fetchval(self, sql: str, *args):
        if "coalesce(bonus_points" in sql:
            return self.db.money["points"].get(int(args[0]), 0)
        if "coalesce(crystals" in sql:
            return self.db.money["gems"].get(int(args[0]), 0)
        if "vip_until" in sql:
            return None
        return None

    async def execute(self, sql: str, *args):
        if "billiards_log" in sql:
            self.db.logs.append(tuple(args))
        if "points_log" in sql:
            self.db.points_log.append(tuple(args))
        if "update players set" in sql and "+ $2" in sql:
            column = "gems" if "crystals" in sql else "points"
            user_id, amount = int(args[0]), int(args[1])
            self.db.money[column][user_id] = self.db.money[column].get(user_id, 0) + amount
        return "ok"


class FakePool:
    def __init__(self, db: "FakeDb") -> None:
        self.db = db

    def acquire(self):
        db = self.db

        class _Ctx:
            async def __aenter__(self):
                return FakeCon(db)

            async def __aexit__(self, *exc):
                return False

        return _Ctx()


class FakeDb:
    def __init__(self) -> None:
        self.money = {"points": {}, "gems": {}}
        self.cards: dict[int, dict[str, int]] = {}
        self.logs: list[tuple] = []
        self.points_log: list[tuple] = []

    def _p(self):
        return FakePool(self)

    # деньги
    def set_points(self, user_id: int, amount: int) -> None:
        self.money["points"][int(user_id)] = int(amount)

    def set_gems(self, user_id: int, amount: int) -> None:
        self.money["gems"][int(user_id)] = int(amount)

    async def player_crystals(self, user_id: int) -> int:
        return int(self.money["gems"].get(int(user_id), 0))

    async def log_points(self, user_id, amount, source="", detail="", con=None) -> None:
        self.points_log.append((int(user_id), int(amount), source))

    async def add_points(self, user_id, amount, source="", detail="") -> int:
        self.money["points"][int(user_id)] = self.money["points"].get(int(user_id), 0) + int(amount)
        self.points_log.append((int(user_id), int(amount), source))
        return self.money["points"][int(user_id)]

    # карты
    async def get_collection(self, user_id: int) -> dict[str, int]:
        return dict(self.cards.get(int(user_id), {}))

    async def take_card(self, user_id: int, card_id: str) -> bool:
        have = self.cards.get(int(user_id), {}).get(card_id, 0)
        if have <= 0:
            return False
        self.cards[int(user_id)][card_id] = have - 1
        return True

    async def add_card(self, user_id: int, card_id: str, xp: bool = True) -> int:
        bag = self.cards.setdefault(int(user_id), {})
        bag[card_id] = bag.get(card_id, 0) + 1
        return bag[card_id]


def run(coro):
    return asyncio.run(coro)


def clear_rooms() -> None:
    ROOMS.clear()
    import app.billiards_repo as mod

    mod.ROOM_OF.clear()


def some_card() -> str:
    return next(iter(CARDS_BY_ID))


# --------------------------------------------------------------------------- #
# Ставки очками
# --------------------------------------------------------------------------- #


def test_points_bet_is_taken_and_match_settles():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 10_000)
        repo = BilliardsRepo(db)
        room = await repo.start(1, "Тест", mode="bot", level="easy",
                               currency_id="points", bet=1_000)
        assert db.money["points"][1] == 9_000
        assert room["status"] == "play"

        # доводим партию до конца: 60 ударов — предел
        for _ in range(b.MAX_SHOTS):
            state = await repo.state(1)
            if not state["room"] or state["room"]["status"] != "play":
                break
            if state["room"]["ball_in_hand"] == 0:
                x, y = b.free_cue_spot(ROOMS[state["room"]["id"]].balls)
                await repo.place(1, x, y)
                continue
            await repo.shot(1, 0.1, 0.9)

        state = await repo.state(1)
        assert state["room"]["status"] == "done"
        seat = state["room"]["seats"][0]
        assert seat["outcome"] in ("win", "lose", "draw")
        # деньги вернулись или нет, но баланс изменился ровно на выплату
        assert db.money["points"][1] == 9_000 + seat["payout"]
        assert db.logs, "итог партии должен попасть в журнал"

    run(scene())


def test_bet_limits_are_enforced():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 50_000)
        repo = BilliardsRepo(db)
        try:
            await repo.start(1, "Тест", currency_id="points", bet=50)
        except BilliardsError as error:
            assert "Минимальная" in str(error)
        else:
            raise AssertionError("ставка ниже минимума прошла")
        try:
            await repo.start(1, "Тест", currency_id="points", bet=999_999_999)
        except BilliardsError as error:
            assert "Максимальная" in str(error)
        else:
            raise AssertionError("ставка выше максимума прошла")

    run(scene())


def test_not_enough_money_is_a_polite_error():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 500)
        repo = BilliardsRepo(db)
        try:
            await repo.start(1, "Тест", currency_id="points", bet=1_000)
        except BilliardsError as error:
            assert "Не хватает" in str(error)
        else:
            raise AssertionError("списали больше, чем есть")
        assert db.money["points"][1] == 500

    run(scene())


def test_second_room_is_refused_while_one_is_open():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 10_000)
        repo = BilliardsRepo(db)
        await repo.start(1, "Тест", currency_id="points", bet=1_000)
        try:
            await repo.start(1, "Тест", currency_id="points", bet=1_000)
        except BilliardsError as error:
            assert "уже за столом" in str(error)
        else:
            raise AssertionError("у одного игрока две партии")

    run(scene())


def test_leave_before_first_shot_returns_the_stake():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 10_000)
        repo = BilliardsRepo(db)
        await repo.start(1, "Тест", currency_id="points", bet=1_000)
        assert db.money["points"][1] == 9_000
        out = await repo.leave(1)
        assert out["refund"] is True
        assert db.money["points"][1] == 10_000

    run(scene())


def test_leave_after_a_shot_keeps_the_stake():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 10_000)
        repo = BilliardsRepo(db)
        await repo.start(1, "Тест", currency_id="points", bet=1_000)
        await repo.shot(1, 0.0, 0.5)
        out = await repo.leave(1)
        assert out["refund"] is False
        assert db.money["points"][1] == 9_000

    run(scene())


# --------------------------------------------------------------------------- #
# Гемы
# --------------------------------------------------------------------------- #


def test_gems_bet_goes_to_crystals():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_gems(1, 40)
        repo = BilliardsRepo(db)
        await repo.start(1, "Тест", currency_id="gems", bet=20)
        assert db.money["gems"][1] == 20
        assert db.money["points"].get(1, 0) == 0

    run(scene())


def test_gem_win_pays_less_than_double():
    """Гемы не удваиваются по-настоящему — иначе экономика лопнет."""
    assert b.payout(100, 0, won=True, currency_id="gems") == 150
    assert b.payout(100, 0, won=True, currency_id="points") == 200
    assert b.payout(100, 9, won=False, currency_id="gems") == 0


# --------------------------------------------------------------------------- #
# Карты
# --------------------------------------------------------------------------- #


def test_card_is_taken_at_bet_and_burned_on_loss():
    async def scene():
        clear_rooms()
        card = some_card()
        db = FakeDb()
        db.cards[1] = {card: 2}
        repo = BilliardsRepo(db)
        room = await repo.start(1, "Тест", currency_id="card", card_id=card)
        assert db.cards[1][card] == 1, "карта должна уйти в ставку"
        assert room["seats"][0]["card_value"] == market_price(get_card(card))

        # проигрыш: карта просто сгорает
        room_id = room["id"]
        ROOMS[room_id].winner = 1
        await repo._settle(ROOMS[room_id])
        seat = ROOMS[room_id].seats[0]
        assert seat.outcome == "burn"
        assert seat.cards_back == 0
        assert db.cards[1][card] == 1, "сгоревшая карта не возвращается"

    run(scene())


def test_card_doubles_on_a_lucky_roll():
    async def scene():
        clear_rooms()
        card = some_card()
        db = FakeDb()
        db.cards[1] = {card: 1}
        repo = BilliardsRepo(db)
        room = await repo.start(1, "Тест", level="expert", currency_id="card",
                                card_id=card)
        assert db.cards[1].get(card, 0) == 0
        ROOMS[room["id"]].winner = 0
        await repo._settle(ROOMS[room["id"]])
        seat = ROOMS[room["id"]].seats[0]
        # бросок честный: либо две копии, либо сгорела и утешительные очки
        assert seat.outcome in ("double", "burn")
        if seat.outcome == "double":
            assert seat.cards_back == 2
            assert db.cards[1][card] == 2
        else:
            assert seat.cards_back == 0
            assert db.cards[1].get(card, 0) == 0
            assert seat.payout > 0     # четверть цены очками

    run(scene())


def test_card_without_collection_is_refused():
    async def scene():
        clear_rooms()
        db = FakeDb()
        repo = BilliardsRepo(db)
        try:
            await repo.start(1, "Тест", currency_id="card", card_id=some_card())
        except BilliardsError as error:
            assert "Карты" in str(error) or "карт" in str(error)
        else:
            raise AssertionError("поставили карту, которой нет")

    run(scene())


# --------------------------------------------------------------------------- #
# Комната на двоих
# --------------------------------------------------------------------------- #


def test_pvp_room_waits_for_second_player_and_alternates_turns():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 10_000)
        db.set_points(2, 10_000)
        repo = BilliardsRepo(db)

        room = await repo.start(1, "Первый", mode="pvp", currency_id="points", bet=1_000)
        assert room["status"] == "wait"
        assert [r["id"] for r in repo.rooms()] == [room["id"]]

        joined = await repo.join(2, "Второй", room["id"], currency_id="points", bet=2_000)
        assert joined["status"] == "play"
        assert len(joined["seats"]) == 2
        assert repo.rooms() == []

        after = await repo.shot(1, 0.0, 0.7)
        assert after["room"]["turn"] == 1
        assert after["room"]["my_turn"] is False

        try:
            await repo.shot(1, 0.0, 0.7)
        except BilliardsError as error:
            assert "не твой ход" in str(error)
        else:
            raise AssertionError("ударил два раза подряд")

        after2 = await repo.shot(2, 0.2, 0.6)
        assert after2["room"]["turn"] == 0

    run(scene())


def test_leaving_pvp_pays_the_opponent():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 10_000)
        db.set_points(2, 10_000)
        repo = BilliardsRepo(db)
        room = await repo.start(1, "Первый", mode="pvp", currency_id="points", bet=1_000)
        await repo.join(2, "Второй", room["id"], currency_id="points", bet=1_000)
        await repo.shot(1, 0.0, 0.7)
        await repo.leave(1)
        # второй получил ставку вдвойне за победу
        assert db.money["points"][2] >= 10_000

    run(scene())


def test_pvp_host_can_cancel_before_anyone_sits():
    async def scene():
        clear_rooms()
        db = FakeDb()
        db.set_points(1, 10_000)
        repo = BilliardsRepo(db)
        await repo.start(1, "Первый", mode="pvp", currency_id="points", bet=1_000)
        out = await repo.leave(1)
        assert out["refund"] is True
        assert db.money["points"][1] == 10_000

    run(scene())


# --------------------------------------------------------------------------- #
# Правила восьмёрки в комнате
# --------------------------------------------------------------------------- #


async def _pvp_table(balls):
    """Стол на двоих с заданной расстановкой и деньгами на ставку."""
    clear_rooms()
    db = FakeDb()
    db.set_points(1, 10_000)
    db.set_points(2, 10_000)
    repo = BilliardsRepo(db)
    room = await repo.start(1, "Первый", mode="pvp", currency_id="points", bet=1_000)
    await repo.join(2, "Второй", room["id"], currency_id="points", bet=1_000)
    current = ROOMS[room["id"]]
    current.balls = balls
    return repo, db, current


def test_first_pot_assigns_both_groups_and_keeps_the_turn():
    async def scene():
        repo, _db, room = await _pvp_table([
            b.Ball(0, 0.0, 0.18), b.Ball(1, 0.0, 0.40),
            b.Ball(9, 0.5, -0.3), b.Ball(b.EIGHT, 0.6, 0.3),
        ])
        await repo.shot(1, math.pi / 2, 0.55)
        assert room.seats[0].group == "solid"
        assert room.seats[1].group == "stripe"
        assert room.turn == 0               # свой шар — бьёшь дальше
        assert room.status == "play"

    run(scene())


def test_early_eight_returns_to_the_table_and_gives_ball_in_hand():
    async def scene():
        repo, _db, room = await _pvp_table([
            b.Ball(0, 0.0, 0.18), b.Ball(b.EIGHT, 0.0, 0.40),
            b.Ball(1, 0.5, 0.3),
        ])
        out = await repo.shot(1, math.pi / 2, 0.55)
        shot = out["shots"][0]
        assert shot["respot"] is True
        assert shot["foul"] == "Восьмёрку рано"
        assert b.EIGHT not in shot["potted"]
        assert room.status == "play"
        assert room.winner == -1
        assert room.ball_in_hand == 1
        eight = next(ball for ball in room.balls if ball.num == b.EIGHT)
        assert not eight.potted
        assert math.hypot(eight.x - b.FOOT_SPOT[0], eight.y - b.FOOT_SPOT[1]) < 0.2

    run(scene())


def test_clean_eight_after_the_group_is_clear_wins():
    async def scene():
        repo, _db, room = await _pvp_table([
            b.Ball(0, 0.0, 0.18), b.Ball(b.EIGHT, 0.0, 0.40),
        ])
        room.seats[0].group = "solid"
        room.seats[1].group = "stripe"
        await repo.shot(1, math.pi / 2, 0.55)
        assert room.status == "done"
        assert room.winner == 0
        assert room.seats[0].outcome == "win"

    run(scene())


def test_foul_gives_the_opponent_ball_in_hand():
    async def scene():
        repo, _db, room = await _pvp_table([
            b.Ball(0, 1.02, 0.47), b.Ball(1, -0.5, -0.2),
        ])
        out = await repo.shot(1, math.pi / 4, 0.4)
        assert out["shots"][0]["cue"] is True
        assert out["shots"][0]["foul"] == "Биток в лузе"
        assert room.ball_in_hand == 1
        assert room.turn == 1
        try:
            await repo.shot(2, 0.0, 0.5)
        except BilliardsError as error:
            assert "поставь биток" in str(error)
        else:
            raise AssertionError("удар без расстановки после фола")

        placed = await repo.place(2, -0.55, 0.2)
        assert placed["ball_in_hand"] == -1
        assert room.balls[0].x == -0.55
        await repo.shot(2, 0.0, 0.5)
        assert room.shots == 2

    run(scene())


# --------------------------------------------------------------------------- #
# Обучалка
# --------------------------------------------------------------------------- #


def test_tutorial_is_free_and_has_two_solids_and_eight():
    async def scene():
        clear_rooms()
        db = FakeDb()
        repo = BilliardsRepo(db)
        room = await repo.tutorial(1, "Тест")
        assert room["kind"] == "tutorial"
        assert room["my_turn"] is True
        on_table = [ball for ball in room["balls"] if not ball[3]]
        assert len(on_table) == 4          # биток + два сплошных + восьмёрка
        assert any(ball[0] == b.EIGHT for ball in room["balls"])
        # денег не тронули
        assert not db.logs
        assert db.money["points"].get(1, 0) == 0

    run(scene())
