"""Адвент-календарь: дни, награды и выдача."""

from __future__ import annotations

import asyncio
from datetime import date

from app import advent


class FakeDb:
    def __init__(self):
        self.claimed: set[int] = set()
        self.calls: list[tuple] = []

    async def advent_claimed(self, user_id):
        return set(self.claimed)

    async def advent_mark(self, user_id, day):
        if int(day) in self.claimed:
            return False
        self.claimed.add(int(day))
        return True

    async def add_points(self, user_id, amount, source="", detail=""):
        self.calls.append(("points", int(amount)))

    async def add_crystals(self, user_id, amount):
        self.calls.append(("crystals", int(amount)))

    async def add_case(self, user_id, source="roulette"):
        self.calls.append(("case", source))

    async def add_eggs(self, user_id, egg_id, count=1):
        self.calls.append(("eggs", egg_id, int(count)))

    async def grant_spin_limit(self, user_id, day, amount, default_limit=1):
        self.calls.append(("spins", int(amount)))

    async def add_pet(self, user_id, pet_id, level=1, source="egg"):
        self.calls.append(("pet", pet_id))


def test_window_is_fourth_to_thirty_first():
    assert advent.START == date(2026, 12, 4)
    assert advent.END == date(2026, 12, 31)
    assert advent.TOTAL == 28
    assert advent.day_number(date(2026, 12, 4)) == 1
    assert advent.day_number(date(2026, 12, 5)) == 2
    assert advent.day_number(date(2026, 12, 31)) == 28
    assert advent.day_number(date(2026, 12, 3)) == 0
    assert advent.day_number(date(2027, 1, 1)) == 0


def test_every_day_has_a_reward():
    for day in range(1, advent.TOTAL + 1):
        assert advent.reward(day), day
        assert advent.reward_text(day) != "ничего", day


def test_rewards_grow_towards_the_end():
    first = advent.reward(1).get("points", 0)
    last = advent.reward(28).get("points", 0)
    assert last > first * 100          # финал жирный
    assert advent.reward(28)["crystals"] >= 200
    assert advent.reward(28)["pets"] == ("mani",)


def test_state_marks_days_done_open_locked():
    data = advent.state({1, 2})
    assert data["total"] == 28
    assert data["days"][0]["status"] == "done"
    by_day = {item["day"]: item["status"] for item in data["days"]}
    assert by_day[1] == "done"
    assert by_day[2] == "done"
    # всё, что после сегодняшнего, закрыто
    assert by_day[28] in ("locked", "open")


def test_claim_gives_every_open_day_once():
    db = FakeDb()
    first = asyncio.run(advent.claim(db, 1))
    assert first["ok"] is True
    assert first["days"], "ничего не выдали"
    again = asyncio.run(advent.claim(db, 1))
    assert again["days"] == [], "выдали повторно"
    # очки точно начислились
    assert any(call[0] == "points" for call in db.calls)


def test_claim_outside_window():
    db = FakeDb()
    original = advent.day_number
    try:
        advent.day_number = lambda moment=None: 0
        result = asyncio.run(advent.claim(db, 1))
        assert result["ok"] is False
    finally:
        advent.day_number = original
