"""СевероНомера: правила, крутка, продажа и подключение к хабу."""

from __future__ import annotations

import asyncio
import inspect
import pathlib
import random

from app import numbers, numbers_upgrades
from app.numbers_repo import NumbersError, NumbersRepo, _plate_view
from app.numbers_page import NUMBERS_PAGE

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(coro):
    return asyncio.run(coro)


# --------------------------------------------------------------------------- #
# Правила
# --------------------------------------------------------------------------- #


def test_digits_score_matches_russian_plate_lore():
    assert numbers.digits_score("777") == 100
    assert numbers.digits_score("888") == 95
    assert numbers.digits_score("666") == 90
    assert numbers.digits_score("000") == 90
    assert numbers.digits_score("111") == 72
    assert numbers.digits_score("007") == 60
    assert numbers.digits_score("100") == 58
    assert numbers.digits_score("123") == 52
    assert numbers.digits_score("001") == 46
    assert numbers.digits_score("135") == 40
    assert numbers.digits_score("101") == 36
    assert numbers.digits_score("010") == 28
    assert numbers.digits_score("771") == 20
    assert numbers.digits_score("482") == 0


def test_letters_score_blatnye_series_and_repeats():
    assert numbers.letters_score("АМР") == 100
    assert numbers.letters_score("ЕКХ") == 100
    assert numbers.letters_score("ООО") == 88
    assert numbers.letters_score("ААА") == 56
    assert numbers.letters_score("АВА") == 28
    assert numbers.letters_score("ААВ") == 14
    assert numbers.letters_score("КМН") == 0


def test_regions_are_split_into_tiers():
    assert numbers.region_tier("777") == "elite"
    assert numbers.region_tier("799") == "elite"
    assert numbers.region_tier("77") == "nice"
    assert numbers.region_tier("78") == "nice"
    assert numbers.region_tier("66") == "good"
    assert numbers.region_tier("23") == "good"
    assert numbers.region_tier("55") == "common"


def test_beauty_is_plain_sum_of_three_parts():
    assert numbers.beauty("777", "АМР", "777") == 100 + 100 + 100
    assert numbers.beauty("482", "КМН", "55") == 0
    assert numbers.beauty("123", "ААВ", "77") == 52 + 14 + 56


def test_rarity_thresholds_cover_all_six_tiers():
    table = (
        (0, "common"), (44, "common"),
        (45, "rare"), (69, "rare"),
        (70, "epic"), (99, "epic"),
        (100, "mythic"), (124, "mythic"),
        (125, "legendary"), (149, "legendary"),
        (150, "secret"), (300, "secret"),
    )
    for score, expected in table:
        assert numbers.rarity_for(score) == expected, score


def test_condition_multiplier_changes_price_in_right_order():
    prices = {
        cond: numbers.price_for(120, cond)[1]
        for cond in numbers.CONDITIONS
    }
    assert prices["new"] > prices["old"] > prices["shabby"] > prices["killed"]
    assert prices["killed"] > 0


def test_price_grows_inside_rarity_and_jumps_between_tiers():
    _, low = numbers.price_for(45, "new")
    _, high = numbers.price_for(69, "new")
    assert high > low
    assert numbers.price_for(44, "new")[1] < low
    assert numbers.rarity_for(69) == "rare"
    assert numbers.price_for(150, "new")[1] > numbers.price_for(149, "new")[1]


def test_generated_plates_are_valid_russian_format():
    rng = random.Random(4242)
    valid_regions = set(
        numbers.REGION_ELITE + numbers.REGION_NICE
        + numbers.REGION_GOOD + numbers.REGION_COMMON
    )
    for _ in range(600):
        plate = numbers.roll(rng)
        assert len(plate.digits) == 3 and plate.digits.isdigit()
        assert len(plate.letters) == 3
        assert set(plate.letters) <= set(numbers.LETTERS)
        assert plate.region in valid_regions
        assert plate.rarity in numbers.RARITY_ORDER
        assert plate.condition in numbers.CONDITIONS
        assert plate.text == f"{plate.letters[0]}{plate.digits}{plate.letters[1:]} {plate.region}"
        assert plate.price > 0


def test_guaranteed_roll_never_returns_common(monkeypatch):
    seen = []
    common = numbers.evaluate("482", "КМН", "55", "new")
    rare = numbers.evaluate("100", "КМН", "55", "new")

    def fake_raw(rng, mods=None):
        seen.append(1)
        return common if len(seen) == 1 else rare

    monkeypatch.setattr(numbers, "_raw_roll", fake_raw)
    plate = numbers.roll(random.Random(7), "rare")
    assert plate.rarity == "rare"
    assert len(seen) >= 2


def test_economy_pays_back_around_ninety_percent_with_pity():
    rng = random.Random(12345)
    dry = 0
    total = 0
    count = 30_000
    for _ in range(count):
        plate = numbers.roll(rng, "rare" if dry >= numbers.PITY_AFTER else None)
        total += plate.price
        dry = 0 if plate.rarity != "common" else dry + 1
    rtp = total / count / numbers.SPIN_COST
    assert 0.86 < rtp < 1.0, rtp


def test_config_exposes_everything_the_page_needs():
    cfg = numbers.config()
    assert cfg["cost"] == 1000
    assert cfg["slots"] == 16
    assert cfg["pity_after"] == 10
    assert [r["id"] for r in cfg["rarities"]] == list(numbers.RARITY_ORDER)
    assert [c["id"] for c in cfg["conditions"]] == list(numbers.CONDITIONS)
    assert "АМР" in cfg["series"]


# --------------------------------------------------------------------------- #
# Репозиторий на фейковой базе
# --------------------------------------------------------------------------- #


class FakeDb:
    def __init__(self, points: int = 20000) -> None:
        self.players = {1: {"bonus_points": int(points)}}
        self.profiles: dict[int, dict] = {}
        self.plates: dict[int, dict] = {}
        self.upgrades: dict[int, dict[str, int]] = {}
        self.next_id = 1
        self.logs: list[tuple] = []

    def _p(self):
        db = self

        class _Pool:
            def acquire(self):
                class _Ctx:
                    async def __aenter__(self):
                        return FakeCon(db)

                    async def __aexit__(self, *exc):
                        return False

                return _Ctx()

        return _Pool()

    async def log_points(self, uid, amount, kind, text, con=None):
        self.logs.append((int(uid), int(amount), kind, text))


class FakeCon:
    def __init__(self, db: FakeDb) -> None:
        self.db = db

    def transaction(self):
        class _Tx:
            async def __aenter__(self):
                return None

            async def __aexit__(self, *exc):
                return False

        return _Tx()

    async def fetchrow(self, sql: str, *args):
        db = self.db
        if "from numbers_profile where user_id" in sql:
            return dict(db.profiles.get(int(args[0]), {})) or None
        if "bonus_points = bonus_points - $2" in sql:
            uid = int(args[0])
            row = db.players.get(uid)
            if row is None or row["bonus_points"] < int(args[1]):
                return None
            row["bonus_points"] -= int(args[1])
            return dict(row)
        if "bonus_points = bonus_points + $2" in sql:
            uid = int(args[0])
            row = db.players.setdefault(uid, {"bonus_points": 0})
            row["bonus_points"] += int(args[1])
            return dict(row)
        if "update numbers_plates set sold = true" in sql and "returning id, digits" in sql:
            pid, uid = int(args[0]), int(args[1])
            row = db.plates.get(pid)
            if row is None or row["user_id"] != uid or row["sold"]:
                return None
            row["sold"] = True
            return dict(row)
        return None

    async def fetchval(self, sql: str, *args):
        db = self.db
        if "select count(*) from numbers_plates" in sql:
            return sum(
                1 for row in db.plates.values()
                if row["user_id"] == int(args[0]) and not row["sold"]
            )
        if "coalesce(bonus_points, 0) from players" in sql:
            row = db.players.get(int(args[0]))
            return int(row["bonus_points"]) if row else 0
        if "insert into numbers_plates" in sql:
            pid = db.next_id
            db.next_id += 1
            db.plates[pid] = {
                "id": pid, "user_id": int(args[0]), "plate": args[1],
                "digits": args[2], "letters": args[3], "region": args[4],
                "rarity": args[5], "condition": args[6], "score": int(args[7]),
                "price": int(args[8]), "sold": False,
            }
            return pid
        return None

    async def fetch(self, sql: str, *args):
        db = self.db
        if "from numbers_upgrades where user_id" in sql:
            return [
                {"upgrade_id": key, "level": value}
                for key, value in db.upgrades.get(int(args[0]), {}).items()
            ]
        if "from numbers_plates where user_id" in sql and "order by price desc" in sql:
            rows = [
                row for row in db.plates.values()
                if row["user_id"] == int(args[0]) and not row["sold"]
            ]
            rows.sort(key=lambda row: (-row["price"], -row["id"]))
            return [dict(row) for row in rows[: int(args[1])]]
        if "update numbers_plates set sold = true" in sql and "returning id, price" in sql:
            out = []
            for row in db.plates.values():
                if (row["user_id"] == int(args[0]) and not row["sold"]
                        and row["rarity"] == "common"):
                    row["sold"] = True
                    out.append({"id": row["id"], "price": row["price"]})
            return out
        return []

    async def execute(self, sql: str, *args):
        db = self.db
        if "insert into numbers_profile" in sql:
            db.profiles.setdefault(int(args[0]), {
                "spins": 0, "dry": 0, "earned": 0,
                "best_plate": None, "best_price": 0, "best_rarity": None,
                "auto_enabled": False, "auto_sell": "",
            })
        elif "insert into numbers_upgrades" in sql:
            db.upgrades.setdefault(int(args[0]), {})[str(args[1])] = int(args[2])
        elif "update numbers_plates set sold = true where id = $1" in sql:
            row = db.plates.get(int(args[0]))
            if row is not None:
                row["sold"] = True
        elif "update numbers_profile set auto_enabled" in sql:
            row = db.profiles.setdefault(int(args[0]), {})
            row["auto_enabled"] = bool(args[1])
            row["auto_sell"] = str(args[2] or "")
        elif "update numbers_profile set spins" in sql:
            row = db.profiles.setdefault(int(args[0]), {})
            row.update({
                "spins": int(args[1]), "dry": int(args[2]), "earned": int(args[3]),
                "best_plate": args[4], "best_price": int(args[5]),
                "best_rarity": args[6],
            })
        elif "update numbers_profile set earned" in sql:
            row = db.profiles.setdefault(int(args[0]), {})
            row["earned"] = row.get("earned", 0) + int(args[1])
        return "ok"


def make_repo(points: int = 20000) -> tuple[NumbersRepo, FakeDb]:
    db = FakeDb(points)
    return NumbersRepo(db), db


def test_spin_charges_points_and_fills_garage():
    repo, db = make_repo()
    data = run(repo.spin(1))
    assert data["balance"] == 19000
    assert data["garage_used"] == 1
    assert data["plate"]["text"]
    assert data["profile"]["spins"] == 1
    assert len(db.logs) == 1
    assert db.logs[0][1] == -1000
    assert db.logs[0][2] == "numbers_spin"

    state = run(repo.state(1))
    assert state["points"] == 19000
    assert state["slots"] == 16
    assert len(state["plates"]) == 1
    assert state["profile"]["pity_left"] == 10 - state["profile"]["dry"]


def test_spin_without_points_does_not_touch_garage():
    repo, db = make_repo(500)
    try:
        run(repo.spin(1))
    except NumbersError as error:
        assert "Не хватает очков" in str(error)
    else:
        raise AssertionError("крутка без очков должна падать")
    assert db.plates == {}
    assert db.players[1]["bonus_points"] == 500
    assert db.logs == []


def test_sell_credits_price_and_marks_plate_sold():
    repo, db = make_repo()
    spun = run(repo.spin(1))
    plate_id = spun["plate"]["id"]
    sold = run(repo.sell(1, plate_id))
    assert sold["amount"] == spun["plate"]["price"]
    assert sold["balance"] == 19000 + sold["amount"]
    assert db.plates[plate_id]["sold"] is True
    assert run(repo.state(1))["plates"] == []
    assert db.profiles[1]["earned"] == sold["amount"]
    assert db.logs[-1][2] == "numbers_sell"
    try:
        run(repo.sell(1, plate_id))
    except NumbersError as error:
        assert "уже продан" in str(error)
    else:
        raise AssertionError("повторная продажа должна падать")


def test_sell_junk_takes_only_common_plates(monkeypatch):
    repo, db = make_repo()
    common = numbers.evaluate("482", "КМН", "55", "new")
    rare = numbers.evaluate("100", "КМН", "55", "new")
    seq = iter((common, rare))
    monkeypatch.setattr(
        numbers, "roll",
        lambda rng, min_rarity=None, mods=None: next(seq),
    )
    run(repo.spin(1))
    run(repo.spin(1))
    assert len(db.plates) == 2
    result = run(repo.sell_junk(1))
    assert result["sold"] == 1
    assert result["amount"] == common.price
    assert sum(1 for row in db.plates.values() if row["sold"]) == 1
    assert any(row["rarity"] == "rare" and not row["sold"] for row in db.plates.values())
    try:
        run(repo.sell_junk(1))
    except NumbersError as error:
        assert "Обычных номеров" in str(error)
    else:
        raise AssertionError("пустая распродажа должна падать")


def test_garage_full_blocks_spin():
    repo, db = make_repo(1_000_000)
    for pid in range(numbers.GARAGE_SLOTS):
        db.plates[pid + 1] = {
            "id": pid + 1, "user_id": 1, "plate": "А482КМ 55",
            "digits": "482", "letters": "КМН", "region": "55",
            "rarity": "common", "condition": "new", "score": 0,
            "price": 150, "sold": False,
        }
    db.next_id = numbers.GARAGE_SLOTS + 1
    try:
        run(repo.spin(1))
    except NumbersError as error:
        assert "Гараж забит" in str(error)
    else:
        raise AssertionError("полный гараж должен блокировать крутку")
    assert db.players[1]["bonus_points"] == 1_000_000


def test_pity_forces_rare_after_ten_dry_spins(monkeypatch):
    repo, db = make_repo(1_000_000)
    common = numbers.evaluate("482", "КМН", "55", "new")
    rare = numbers.evaluate("100", "КМН", "55", "new")
    seen = []

    def fake_roll(rng, min_rarity=None, mods=None):
        seen.append(min_rarity)
        return rare if min_rarity == "rare" else common

    monkeypatch.setattr(numbers, "roll", fake_roll)
    for _ in range(10):
        result = run(repo.spin(1))
        assert result["pity"] is False
    assert result["profile"]["dry"] == 10
    assert result["profile"]["pity_left"] == 0
    forced = run(repo.spin(1))
    assert forced["pity"] is True
    assert seen[-1] == "rare"
    assert forced["plate"]["rarity"] == "rare"
    assert forced["profile"]["dry"] == 0
    assert run(repo.state(1))["profile"]["pity_left"] == 10


def test_best_plate_tracks_highest_price(monkeypatch):
    repo, db = make_repo()
    low = numbers.evaluate("482", "КМН", "55", "new")
    high = numbers.evaluate("777", "АМР", "77", "new")
    seq = iter((low, high, low))
    monkeypatch.setattr(numbers, "roll", lambda rng, min_rarity=None, mods=None: next(seq))
    run(repo.spin(1))
    run(repo.spin(1))
    run(repo.spin(1))
    profile = db.profiles[1]
    assert profile["best_plate"] == high.text
    assert profile["best_price"] == high.price
    assert profile["best_rarity"] == high.rarity


def test_plate_view_uses_single_plate_text_format():
    view = _plate_view({
        "id": "7", "digits": "777", "letters": "АМР", "region": "77",
        "rarity": "epic", "condition": "new", "score": 256, "price": 9999,
    })
    assert view["id"] == 7
    assert view["text"] == "А777МР 77"
    assert view["price"] == 9999


# --------------------------------------------------------------------------- #
# Подключение к игре
# --------------------------------------------------------------------------- #


def test_page_calls_all_four_endpoints_with_init_data():
    text = NUMBERS_PAGE
    for path in (
        "/api/numbers/state", "/api/numbers/spin",
        "/api/numbers/sell", "/api/numbers/sell_junk",
    ):
        assert f'"{path}"' in text, path
    assert "X-Telegram-Init-Data" in text
    for element in ("spinBtn", "junkBtn", "garage", "tree", "autoToggle", "pity", "bal"):
        assert f'id="{element}"' in text, element
    assert "cdn" not in text.lower()
    # единственный внешний адрес — официальный SDK Telegram, без CDN-зависимостей
    assert text.count("https://") == 1
    assert 'src="https://telegram.org/js/telegram-web-app.js"' in text


def test_hub_and_action_log_know_about_numbers():
    from app import webapp

    paths = [section.get("path") for section in webapp.HUB_SECTIONS]
    assert "/numbers" in paths
    section = next(s for s in webapp.HUB_SECTIONS if s.get("path") == "/numbers")
    assert section["title"] == "СевероНомера"
    assert section["group"] == "play"
    assert pathlib.Path(ROOT / "images" / "hub" / "numbers.png").is_file()
    for path in ("/api/numbers/spin", "/api/numbers/sell", "/api/numbers/sell_junk"):
        assert path in webapp._ACTIONS


def test_router_schema_and_reset_are_wired():
    from app import numbers_api
    from app.db import Database

    paths = {route.path for route in numbers_api.router.routes}
    assert "/numbers" in paths
    assert {"/api/numbers/state", "/api/numbers/spin",
            "/api/numbers/sell", "/api/numbers/sell_junk"} <= paths

    schema = (ROOT / "schema.sql").read_text(encoding="utf-8")
    assert "create table if not exists numbers_profile" in schema
    assert "create table if not exists numbers_plates" in schema
    assert "numbers_plates_user_idx" in schema

    source = inspect.getsource(Database.reset_progress)
    assert '"numbers_plates"' in source
    assert '"numbers_profile"' in source


# --------------------------------------------------------------------------- #
# Дерево улучшений, авто и новая сцена
# --------------------------------------------------------------------------- #


def test_upgrade_effects_stack_and_are_bounded():
    eff = numbers_upgrades.effects({
        "garage1": 1, "garage2": 1, "speed1": 1, "speed2": 1,
        "multi1": 1, "luck1": 1, "sell1": 1, "pity1": 1,
    })
    assert eff["garage_slots"] == 4
    assert round(eff["spin_speed"], 4) == round(0.80 * 0.75, 4)
    assert eff["spins_per_click"] == 2
    assert eff["score_bonus"] == 2
    assert eff["sell_bonus"] == 0.12
    assert eff["pity_reduction"] == 2
    assert eff["auto_unlock"] == 0


def test_upgrade_tree_has_center_and_six_branches():
    tree = numbers_upgrades.tree_state({}, 1_000_000)
    assert len(tree) == len(numbers_upgrades.UPGRADES)
    center = next(node for node in tree if node["id"] == "core")
    assert (center["q"], center["r"]) == (0, 0)
    assert center["state"] == "owned"
    branches = {node["branch"] for node in tree} - {"core"}
    assert {"garage", "speed", "multi", "luck", "cond", "region", "sell", "pity", "auto"} <= branches
    garage1 = next(node for node in tree if node["id"] == "garage1")
    assert garage1["cost"] == 8000


def test_purchase_requires_previous_node_and_points():
    owned = {}
    try:
        numbers_upgrades.purchase(owned, "garage2", 1_000_000)
    except numbers_upgrades.UpgradeError as error:
        assert "предыдущее" in str(error)
    else:
        raise AssertionError("ветвь без родителя не должна покупаться")
    levels, cost = numbers_upgrades.purchase(owned, "garage1", 1_000_000)
    assert levels["garage1"] == 1
    assert cost == 8000
    try:
        numbers_upgrades.purchase(levels, "sell1", 100)
    except numbers_upgrades.UpgradeError as error:
        assert "Не хватает" in str(error)
    else:
        raise AssertionError("покупка без очков не должна проходить")


def test_buying_garage_upgrade_expands_slots_immediately():
    repo, db = make_repo()
    run(repo.buy_upgrade(1, "garage1"))
    state = run(repo.state(1))
    assert state["slots"] == numbers.GARAGE_SLOTS + 2
    assert state["owned"]["garage1"] == 1
    assert state["points"] == 20000 - 8000
    assert state["tree"]
    assert any(log[2] == "numbers_upgrade" for log in db.logs)


def test_multi_spin_charges_for_every_roll(monkeypatch):
    repo, db = make_repo()
    run(repo.buy_upgrade(1, "multi1"))
    common = numbers.evaluate("482", "КМН", "55", "new")
    seq = iter((common, common, common))
    monkeypatch.setattr(
        numbers, "roll",
        lambda rng, min_rarity=None, mods=None: next(seq),
    )
    data = run(repo.spin(1))
    assert data["balance"] == 20000 - 15000 - 2000
    assert len(data["plates"]) == 2
    assert data["profile"]["spins"] == 2
    assert data["garage_used"] == 2
    assert len(db.logs) == 2


def test_sell_bonus_applies_to_manual_and_junk_sales(monkeypatch):
    repo, db = make_repo()
    run(repo.buy_upgrade(1, "sell1"))
    common = numbers.evaluate("482", "КМН", "55", "new")
    monkeypatch.setattr(
        numbers, "roll",
        lambda rng, min_rarity=None, mods=None: common,
    )
    spun = run(repo.spin(1))
    expected = int(round(common.price * 1.12))
    sold = run(repo.sell(1, spun["plate"]["id"]))
    assert sold["amount"] == expected
    assert sold["balance"] == 20000 - 9000 - 1000 + expected


def test_pity_upgrade_shortens_the_guarantee(monkeypatch):
    repo, db = make_repo(1_000_000)
    run(repo.buy_upgrade(1, "pity1"))
    run(repo.buy_upgrade(1, "pity2"))
    state = run(repo.state(1))
    assert state["profile"]["pity_left"] == 6
    common = numbers.evaluate("482", "КМН", "55", "new")
    seen = []
    monkeypatch.setattr(
        numbers, "roll",
        lambda rng, min_rarity=None, mods=None: (
            seen.append(min_rarity) or common
        ),
    )
    for _ in range(6):
        run(repo.spin(1))
    forced = run(repo.spin(1))
    assert forced["pity"] is True
    assert seen[-1] == "rare"


def test_auto_settings_require_upgrades_and_sell_chosen_rarities(monkeypatch):
    repo, db = make_repo(200000)
    try:
        run(repo.set_auto(1, True, []))
    except numbers_upgrades.UpgradeError as error:
        assert "Автопрокрут" in str(error)
    else:
        raise AssertionError("авто без улучшения не должно включаться")
    run(repo.buy_upgrade(1, "auto1"))
    run(repo.buy_upgrade(1, "auto2"))
    settings = run(repo.set_auto(1, True, ["common", "rare"]))
    assert settings["auto_sell"] == ["common", "rare"]
    common = numbers.evaluate("482", "КМН", "55", "new")
    monkeypatch.setattr(
        numbers, "roll",
        lambda rng, min_rarity=None, mods=None: common,
    )
    data = run(repo.spin(1))
    assert data["sold"] and data["sold"][0]["rarity"] == "common"
    assert data["plates"] == []
    assert data["balance"] == 200000 - 25000 - 55000 - 1000 + common.price
    assert run(repo.state(1))["plates"] == []


def test_new_page_has_inline_result_and_hex_tree_without_modal():
    text = NUMBERS_PAGE
    assert 'id="sheet"' not in text
    assert 'id="resultActions"' in text
    assert 'id="sellNow"' in text
    assert 'id="tree"' in text
    assert 'id="treeNodes"' in text
    assert "hexPoints" in text and "animateReveal" in text
    assert "/api/numbers/upgrade" in text
    assert "/api/numbers/auto" in text
    assert "var(--bg" in text  # страница следует теме игрока
    assert "disableVerticalSwipes" in text
    assert "tg.platform" in text


def test_tree_is_a_separate_scrollable_screen():
    text = NUMBERS_PAGE
    assert 'id="treeOpen"' in text and 'id="treeBack"' in text
    assert "tree-mode" in text and "showTreeView" in text
    # дерево шире экрана: листаем колесом и перетаскиванием
    assert 'tw.addEventListener("wheel"' in text
    assert 'tw.addEventListener("pointermove"' in text
    assert "tw.scrollLeft += e.deltaY" in text
    assert "min-width:720px" in text


def test_spin_is_long_random_and_shows_every_plate():
    text = NUMBERS_PAGE
    assert "Math.max(10000, Math.min(15000, 12000" in text
    assert 'node.classList.add("flash")' in text
    assert "Math.floor(Math.random() * 7)" in text
    assert "prepareRollPlates" in text
    assert "animateReveal(all, false" in text
    assert "holder.multi" in text
