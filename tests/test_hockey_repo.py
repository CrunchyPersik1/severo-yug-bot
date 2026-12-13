"""СЮ-Хоккей: комнаты, ELO и награды на фейковой базе."""

from __future__ import annotations

import asyncio

from app import hockey as h
from app.hockey_repo import ROOMS, ROOM_OF, HockeyError, HockeyRepo


def run(coro):
    return asyncio.run(coro)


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
        if "select elo, peak, wins" in sql:
            user_id = int(args[0])
            row = self.db.ratings.get(user_id)
            if row is None:
                return None
            return dict(row)
        if "hockey_rewards" in sql and "returning threshold" in sql:
            user_id, threshold = int(args[0]), int(args[1])
            key = (user_id, threshold)
            if key in self.db.rewards:
                return None
            self.db.rewards.add(key)
            return {"threshold": threshold}
        return None

    async def fetch(self, sql: str, *args):
        if "from hockey_ratings r" in sql:
            rows = []
            for user_id, row in self.db.ratings.items():
                rows.append(
                    {
                        "user_id": user_id,
                        "name": self.db.names.get(user_id, "игрок"),
                        "elo": row["elo"],
                        "wins": row["wins"],
                        "losses": row["losses"],
                        "peak": row["peak"],
                    }
                )
            rows.sort(key=lambda item: (-item["elo"], -item["wins"]))
            return rows[: int(args[0])]
        if "select threshold from hockey_rewards" in sql:
            return [
                {"threshold": threshold}
                for user_id, threshold in sorted(self.db.rewards)
                if user_id == int(args[0])
            ]
        return []

    async def execute(self, sql: str, *args):
        if "insert into hockey_ratings" in sql:
            user_id = int(args[0])
            self.db.ratings.setdefault(
                user_id,
                {"elo": 0, "peak": 0, "wins": 0, "losses": 0, "played": 0},
            )
        elif "update hockey_ratings" in sql:
            user_id = int(args[0])
            row = self.db.ratings.setdefault(
                user_id,
                {"elo": 0, "peak": 0, "wins": 0, "losses": 0, "played": 0},
            )
            row["elo"] = int(args[1])
            row["peak"] = max(int(row["peak"]), int(args[1]))
            row["wins"] += int(args[2])
            row["losses"] += int(args[3])
            row["played"] += 1
        elif "insert into hockey_matches" in sql:
            self.db.matches.append(tuple(args))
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
        self.ratings: dict[int, dict[str, int]] = {}
        self.names: dict[int, str] = {}
        self.matches: list[tuple] = []
        self.rewards: set[tuple[int, int]] = set()
        self.cards: dict[int, dict[str, int]] = {}
        self.prefs: dict[int, dict] = {}
        self.gems: dict[int, int] = {}
        self.themes: list[tuple[int, str]] = []
        self.frames: list[tuple[int, str, str]] = []

    def _p(self):
        return FakePool(self)

    async def get_collection(self, user_id: int):
        return dict(self.cards.get(int(user_id), {}))

    async def get_prefs(self, user_id: int):
        return dict(self.prefs.get(int(user_id), {}))

    async def set_prefs(self, user_id: int, patch: dict):
        prefs = self.prefs.setdefault(int(user_id), {})
        prefs.update(patch)
        return dict(prefs)

    async def player_crystals(self, user_id: int):
        return int(self.gems.get(int(user_id), 0))

    async def add_crystals(self, user_id: int, amount: int):
        self.gems[int(user_id)] = self.gems.get(int(user_id), 0) + int(amount)
        return self.gems[int(user_id)]

    async def grant_theme(self, user_id: int, theme_id: str):
        self.themes.append((int(user_id), str(theme_id)))

    async def profile_reward_add(self, user_id: int, icon: str, text: str):
        self.frames.append((int(user_id), str(icon), str(text)))
        return len(self.frames)


def make_repo() -> tuple[HockeyRepo, FakeDb]:
    ROOMS.clear()
    ROOM_OF.clear()
    db = FakeDb()
    return HockeyRepo(db), db


def test_bot_room_scores_and_settles_full_elo():
    repo, db = make_repo()
    room = run(repo.start(1, "Персик", mode="bot"))
    assert room["status"] == "play"
    assert room["seats"][1]["bot"] is True

    live = ROOMS[room["id"]]
    live.world.score = [3, 0]
    run(repo._finish(live, 0))
    rating = db.ratings[1]
    assert rating["elo"] > 0
    assert rating["wins"] == 1
    assert len(db.matches) == 1
    assert db.matches[0][6] == "win"


def test_training_does_not_change_elo():
    repo, db = make_repo()
    data = run(repo.start(1, "Персик", mode="training"))
    live = ROOMS[data["id"]]
    live.world.score = [0, 3]
    run(repo._finish(live, 1))
    assert db.ratings[1]["elo"] == 0
    assert db.ratings[1]["wins"] == 0
    assert db.matches == []


def test_pvp_room_waits_and_matchmaking_finds_it():
    repo, db = make_repo()
    first = run(repo.start(1, "Первый", mode="pvp"))
    assert first["status"] == "wait"
    second = run(repo.match(2, "Второй"))
    assert second["status"] == "play"
    live = ROOMS[second["id"]]
    assert [seat.user_id for seat in live.seats] == [1, 2]


def test_quit_is_a_loss_with_bigger_penalty():
    repo, db = make_repo()
    data = run(repo.start(3, "Игрок", mode="bot"))
    live = ROOMS[data["id"]]
    live.seats[0].elo_before = 500
    live.seats[1].elo = 500
    live.world.score = [0, 1]
    run(repo._finish(live, 1, quit=True))
    quit_delta = db.matches[0][5]

    ROOMS.clear(); ROOM_OF.clear()
    repo2, db2 = make_repo()
    data2 = run(repo2.start(3, "Игрок", mode="bot"))
    live2 = ROOMS[data2["id"]]
    live2.seats[0].elo_before = 500
    live2.seats[1].elo = 500
    live2.world.score = [0, 1]
    run(repo2._finish(live2, 1))
    normal_delta = db2.matches[0][5]
    assert quit_delta < normal_delta < 0


def test_rewards_granted_once_by_peak():
    repo, db = make_repo()
    granted = run(repo._grant_rewards(7, 90, 320))
    assert {item["elo"] for item in granted} == {100, 300}
    assert db.gems[7] == 5
    assert db.themes == [(7, "hockey_ice")]
    again = run(repo._grant_rewards(7, 90, 320))
    assert again == []
    assert db.gems[7] == 5


def test_card_selection_requires_ownership_and_is_visual_only():
    repo, db = make_repo()
    try:
        run(repo.select_card(1, "amir_1"))
    except HockeyError:
        pass
    else:
        raise AssertionError("карту нет в инвентаре — должна быть ошибка")

    db.cards[1] = {"amir_1": 2}
    assert run(repo.select_card(1, "amir_1")) == "amir_1"
    assert db.prefs[1]["hockey_card"] == "amir_1"
    data = run(repo.start(1, "Персик", mode="bot"))
    assert data["seats"][0]["card_id"] == "amir_1"


def test_set_target_clamps_to_own_half():
    repo, db = make_repo()
    data = run(repo.start(1, "Персик", mode="bot"))
    live = ROOMS[data["id"]]
    run(repo.set_target(1, 1000, -1000))
    pad = live.world.paddles[0]
    assert pad.tx < 0
    assert pad.ty >= -(h.HALF_H - h.PAD_R - 0.006) - 1e-6
