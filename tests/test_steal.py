"""«Укради яйцо»: правила режима и страница.

Чистые функции без базы: зоны, дорожка, мутации, ночь, курица.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from app import steal
from app.steal_page import STEAL_PAGE
from app.steal_repo import StealRepo, roll_card

# --------------------------------------------------------------------------- #
# Зоны
# --------------------------------------------------------------------------- #


def test_eight_zones_from_rare_to_ultra():
    assert len(steal.ZONES) == 10
    assert [z.rarity for z in steal.ZONES] == [
        "rare", "superrare", "epic", "mythic",
        "legendary", "secret", "ultimate", "ultra", "ultra", "ultra",
    ]
    assert steal.TEACHER_RARITY not in [z.rarity for z in steal.ZONES]


def test_speed_thresholds_match_spec():
    assert [z.need_speed for z in steal.ZONES] == [
        0, 700, 2_500, 15_000, 250_000, 2_500_000, 250_000_000, 2_500_000_000,
        25_000_000_000, 1_500_000_000_000,
    ]


def test_income_matches_spec():
    assert [z.income for z in steal.ZONES] == [
        20, 250, 1_000, 12_500, 1_500_000, 150_000_000, 600_000_000, 2_500_000_000,
        10_000_000_000, 500_000_000_000,
    ]
    assert steal.income_for("rare") == 20
    assert steal.income_for("teacher") == 0
    assert steal.income_for("нет такой") == 0


def test_zone_center_and_lookup():
    # зона — квадрат: центр стоит на полшага от её начала
    assert steal.zone_center(1) == steal.ZONE_START + steal.ZONE_GAP / 2
    assert steal.zone_center(8) == steal.ZONE_START + 7.5 * steal.ZONE_GAP
    assert steal.zone_at_z(0) == 0
    assert steal.zone_at_z(steal.FARM_Z) == 0
    assert steal.zone_at_z(steal.ZONE_START - 0.5) == 0
    assert steal.zone_at_z(steal.ZONE_START + 0.5) == 1
    for item in steal.ZONES:
        assert steal.zone_at_z(steal.zone_center(item.index)) == item.index
    # за дальним краем коридора зон больше нет
    assert steal.zone_at_z(steal.world_end() + 500) == steal.MAX_ZONE
    assert steal.world_end() > steal.zone_center(steal.MAX_ZONE)


def test_zones_are_big_squares():
    """Зона — крупный квадрат 150 × 150, а не узкая кишка с гнездом в центре."""
    assert steal.ZONE_GAP == steal.ZONE_W == 150.0
    assert steal.ZONE_GAP >= 120 and steal.ZONE_W >= 120


def test_corridor_is_long_enough_to_run():
    """Раньше вся карта пробегалась за полсекунды: 8 зон по 44 шага."""
    top = steal.move_speed(steal.speed_at(steal.TREADMILL_LEVELS))
    run = steal.world_end() / top
    assert 10 < run < 60
    # и пешком с нулевой дорожки до последней зоны — не мгновенно
    assert steal.travel_seconds(steal.MAX_ZONE, 1) > 120


def test_nest_is_off_center_but_inside_zone():
    """Гнездо стоит сбоку: к нему надо свернуть, центр зоны не занят."""
    for item in steal.ZONES:
        x, z = steal.nest_offset(item.index)
        assert abs(x) > 20, "гнездо слишком близко к дорожке"
        assert abs(x) < steal.ZONE_W / 2 - 8
        assert abs(z) < steal.ZONE_GAP / 2 - 8
        assert (x, z) != (0.0, 0.0)
    # стороны чередуются, чтобы зоны не выглядели одинаково
    assert steal.nest_offset(1)[0] > 0 > steal.nest_offset(2)[0]


# --------------------------------------------------------------------------- #
# Дорожка
# --------------------------------------------------------------------------- #


def test_treadmill_doubles_speed():
    assert steal.speed_at(1) == 1
    assert steal.speed_at(2) == 2
    assert steal.speed_at(11) == 1024
    assert steal.speed_at(33) == 2 ** 32


def test_treadmill_covers_the_last_zone():
    """Последняя зона должна открываться максимальным уровнем, а не висеть
    недостижимой: раньше дорожка кончалась на 2^32 при пороге 250 млрд."""
    top = steal.speed_at(steal.TREADMILL_LEVELS)
    assert top >= steal.ZONES[-1].need_speed
    assert steal.level_for_zone(steal.MAX_ZONE) == steal.TREADMILL_LEVELS
    # но и впритык не упирается: следующий уровень был бы лишним
    assert steal.speed_at(steal.TREADMILL_LEVELS - 1) < steal.ZONES[-1].need_speed


def test_levels_open_zones_in_order():
    levels = [steal.level_for_zone(z.index) for z in steal.ZONES]
    assert len(levels) == len(steal.ZONES)
    assert levels[0] == 1
    # каждая следующая зона открывается позже предыдущей
    assert levels == sorted(levels)


def test_treadmill_price_from_thousand_to_septillion():
    assert steal.treadmill_cost(1) == 1_000
    assert steal.treadmill_cost(steal.TREADMILL_LEVELS) == 10 ** 24
    costs = [steal.treadmill_cost(n) for n in range(1, steal.TREADMILL_LEVELS)]
    assert costs == sorted(costs)
    assert costs[1] > costs[0] * 3          # растёт резко, а не на проценты


def test_move_speed_is_logarithmic():
    slow = steal.move_speed(1)
    fast = steal.move_speed(1024)
    assert slow == 4.0
    assert 20 < fast < 30                    # не улетает за кадр
    assert steal.move_speed(2 ** 32) < 80
    # даже на максимуме дорожки бег остаётся в разумных пределах
    assert steal.move_speed(steal.speed_at(steal.TREADMILL_LEVELS)) < 120


# --------------------------------------------------------------------------- #
# Курица
# --------------------------------------------------------------------------- #


def test_first_zone_is_always_safe():
    assert steal.catch_delay(0, 1) is None
    assert steal.catch_delay(1, 1) is None


def test_below_threshold_gets_caught():
    delay = steal.catch_delay(0, 2)
    assert delay is not None and delay > 0
    # чем ближе к порогу, тем позже догоняют
    assert steal.catch_delay(600, 2) > steal.catch_delay(0, 2)


def test_at_threshold_is_safe():
    for zone in steal.ZONES[1:]:
        assert steal.catch_delay(zone.need_speed, zone.index) is None
        assert steal.catch_delay(zone.need_speed * 3, zone.index) is None


def test_travel_time_grows_with_distance():
    assert steal.travel_seconds(1, 1) < steal.travel_seconds(8, 1)
    assert steal.travel_seconds(1, 1024) < steal.travel_seconds(1, 1)


# --------------------------------------------------------------------------- #
# Мутации
# --------------------------------------------------------------------------- #


def test_mutations_cover_six_types_plus_two():
    ids = [m.id for m in steal.MUTATIONS]
    for need in ("wavy", "sharp", "stretched", "flattened", "huge", "tiny"):
        assert need in ids
    assert len(ids) >= 8


def test_huge_is_rarest_and_strongest():
    huge = steal.MUTATION_BY_ID["huge"]
    assert huge.weight == min(m.weight for m in steal.MUTATIONS)
    assert huge.income == max(m.income for m in steal.MUTATIONS)
    assert huge.income >= 10


def test_mutation_roll_can_return_none():
    rng = random.Random(1)
    rolls = [steal.roll_mutation(rng) for _ in range(400)]
    assert None in rolls
    assert any(rolls)


def test_super_egg_almost_always_mutates():
    rng = random.Random(7)
    rolls = [steal.roll_mutation(rng, super_egg=True) for _ in range(200)]
    assert sum(1 for item in rolls if item) > 180


def test_mutation_multiplier_and_speed():
    assert steal.mutation_multiplier(None) == 1.0
    assert steal.mutation_multiplier("huge") == 10.0
    assert steal.mutation_multiplier("нет такой") == 1.0
    assert steal.mutation_speed_bonus("tiny") > 0


# --------------------------------------------------------------------------- #
# Прокачка мутации
# --------------------------------------------------------------------------- #


def test_upgrade_pool_has_a_jackpot():
    points = [item for item in steal.UPGRADE_OUTCOMES if item.points]
    assert len(points) == 1
    assert points[0].points == 100_000
    # 1 на 200 000 — самый редкий исход
    assert points[0].weight == min(item.weight for item in steal.UPGRADE_OUTCOMES)
    assert points[0].weight / steal.UPGRADE_TOTAL_WEIGHT < 0.00002


def test_upgrade_can_burn_mutation():
    lose = [item for item in steal.UPGRADE_OUTCOMES if item.lose]
    assert lose and lose[0].weight > 0


def test_upgrade_roll_returns_known_outcome():
    rng = random.Random(3)
    for _ in range(50):
        assert steal.roll_upgrade(rng).id in {i.id for i in steal.UPGRADE_OUTCOMES}


# --------------------------------------------------------------------------- #
# Ночь
# --------------------------------------------------------------------------- #


def test_night_every_five_minutes_for_fifteen_seconds():
    assert steal.NIGHT_EVERY == 300
    assert steal.NIGHT_LENGTH == 15
    start = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    assert steal.night_state(start)["night"] is True
    assert steal.night_state(start + timedelta(seconds=14))["night"] is True
    assert steal.night_state(start + timedelta(seconds=15))["night"] is False
    assert steal.night_state(start + timedelta(seconds=200))["next_in"] == 100


def test_night_key_changes_once_per_period():
    start = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    a = steal.night_state(start)
    b = steal.night_state(start + timedelta(seconds=299))
    c = steal.night_state(start + timedelta(seconds=300))
    assert a["key"] == b["key"]
    assert c["key"] == a["key"] + 1


# --------------------------------------------------------------------------- #
# Экономика фермы
# --------------------------------------------------------------------------- #


def test_slot_price_grows():
    prices = [steal.slot_cost(n) for n in range(10, 20)]
    assert prices == sorted(prices)
    assert prices[0] == steal.SLOT_FIRST
    assert prices[-1] > prices[0] * 100


def test_pets_have_income_and_weights():
    assert len(steal.FARM_PETS) == 7
    assert all(pet.income > 0 for pet in steal.FARM_PETS)
    top = max(steal.FARM_PETS, key=lambda p: p.income)
    assert top.weight == min(p.weight for p in steal.FARM_PETS)


def test_config_has_everything_the_page_needs():
    cfg = steal.config()
    assert len(cfg["zones"]) == 10
    assert len(cfg["treadmill"]["costs"]) == steal.TREADMILL_LEVELS
    assert len(cfg["treadmill"]["speeds"]) == steal.TREADMILL_LEVELS
    assert cfg["world"]["egg_slots"] == 3
    assert cfg["world"]["farm_slots"] == 10
    assert cfg["prices"]["premium_egg"] == 99
    assert cfg["prices"]["pack_gems"] == 3_399


# --------------------------------------------------------------------------- #
# Карты режима
# --------------------------------------------------------------------------- #


def test_card_pool_has_every_zone_and_no_teachers():
    from app import cards, cards_d

    pool: dict[str, list[str]] = {}
    for card in tuple(cards.CARDS) + tuple(cards_d.CARDS_D):
        if card.rarity == steal.TEACHER_RARITY:
            continue
        pool.setdefault(card.rarity, []).append(card.card_id)

    for zone in steal.ZONES:
        assert pool.get(zone.rarity), f"нет карт редкости {zone.rarity}"
    assert "teacher" not in pool


def test_roll_card_returns_card_of_zone_rarity():
    from app import cards, cards_d

    by_id = {c.card_id: c for c in tuple(cards.CARDS) + tuple(cards_d.CARDS_D)}
    rng = random.Random(5)
    for zone in steal.ZONES:
        for _ in range(5):
            card = by_id[roll_card(zone.index, rng)]
            assert card.rarity == zone.rarity


# --------------------------------------------------------------------------- #
# Страница
# --------------------------------------------------------------------------- #


def test_page_is_a_full_screen_3d_app():
    assert "three.min.js" in STEAL_PAGE
    assert "requestAnimationFrame" in STEAL_PAGE
    assert "/api/steal/take" in STEAL_PAGE
    assert "/api/steal/place" in STEAL_PAGE
    assert "PerspectiveCamera" in STEAL_PAGE


def test_page_has_all_hud_buttons():
    for anchor in ('id="bShop"', 'id="bEggs"', 'id="bPets"', 'id="joy"',
                   'id="club"', 'id="trap1"', 'id="trap5"', 'id="act"'):
        assert anchor in STEAL_PAGE


def test_page_hides_3d_when_three_is_missing():
    assert 'typeof THREE === "undefined"' in STEAL_PAGE
    assert 'id="fallback"' in STEAL_PAGE


def test_right_vector_matches_screen():
    # Вправо на экране — это cross(вперёд, вверх) = (-cos, 0, sin).
    # С (+cos, -sin) стик вправо уводил игрока влево.
    assert "const rx = -Math.cos(CAM.yaw), rz = Math.sin(CAM.yaw);" in STEAL_PAGE


def test_swipe_does_not_collapse_miniapp():
    # камера крутится пальцем, и свайп вниз не должен сворачивать мини-аппку
    assert "disableVerticalSwipes" in STEAL_PAGE
    assert 'closest(".sheet,textarea,input,.scroll")' in STEAL_PAGE


# --------------------------------------------------------------------------- #
# Скины и декор
# --------------------------------------------------------------------------- #


def test_skins_catalog():
    ids = [item.id for item in steal.SKINS]
    assert len(ids) >= 6
    assert len(ids) == len(set(ids))
    assert steal.DEFAULT_SKIN in ids
    # неизвестный id не роняет, а отдаёт классику
    assert steal.skin("нет такого").id == steal.DEFAULT_SKIN
    assert steal.skin(None).id == steal.DEFAULT_SKIN


def test_config_has_skins():
    cfg = steal.config()
    assert len(cfg["skins"]) == len(steal.SKINS)
    for item in cfg["skins"]:
        assert item["body"].startswith("#") and len(item["body"]) == 7
        assert item["legs"].startswith("#")
        assert item["accent"].startswith("#")


def test_page_has_skin_picker_and_rounded_avatar():
    assert 'id="bSkin"' in STEAL_PAGE
    assert "/api/steal/skin" in STEAL_PAGE
    assert "function makeAvatar" in STEAL_PAGE
    # уже не кубики: капсулы для тела и конечностей, сфера для головы
    assert "CapsuleGeometry" in STEAL_PAGE
    assert "SphereGeometry(0.62, 20, 16)" in STEAL_PAGE
    assert "function rebuildAvatar" in STEAL_PAGE


def test_every_zone_has_its_own_decor():
    assert "function decorateZone" in STEAL_PAGE
    # декор рисуется инстансами: сотни предметов, десяток вызовов отрисовки
    assert "function buildProps" in STEAL_PAGE
    assert "new THREE.InstancedMesh(def.geo(), mat, list.length)" in STEAL_PAGE
    assert "mesh.setColorAt(i, color.setHex(p.color))" in STEAL_PAGE
    # и раскладывается по зонам своим генератором
    assert "PROP_ORIGIN_Z = z.z" in STEAL_PAGE
    assert "CFG.zones.forEach(decorateZone)" in STEAL_PAGE


def test_farm_shows_pets_with_income_labels():
    # как в референсе: крупные петы в загоне, над каждым «+$доход»
    assert "function makeCreature" in STEAL_PAGE
    assert "function addLabel" in STEAL_PAGE
    assert "function cash" in STEAL_PAGE
    assert 'id="labels"' in STEAL_PAGE
    assert 'id="plate"' in STEAL_PAGE
    assert 'id="timer"' in STEAL_PAGE


def test_world_is_bright_and_fenced():
    # зелёный газон и белый штакетник вместо тёмного коридора
    assert "0x6bbf4a" in STEAL_PAGE
    assert "function buildFences" in STEAL_PAGE
    assert "InstancedMesh" in STEAL_PAGE


# --------------------------------------------------------------------------- #
# Камера, прыжок, одежда, дубина и капканы
# --------------------------------------------------------------------------- #


def test_camera_can_tilt_and_zoom():
    assert "CAM.pitch" in STEAL_PAGE
    assert "CAM.dist = Math.max(5, Math.min(" in STEAL_PAGE
    assert "mine.length >= 2" in STEAL_PAGE            # пинч двумя пальцами


def test_jump_exists():
    assert 'id="jump"' in STEAL_PAGE
    assert "function doJump" in STEAL_PAGE
    assert "P.vy -= 26 * dt" in STEAL_PAGE


def test_outfits_and_accessories_catalog():
    assert len(steal.OUTFITS) >= 6
    assert len(steal.ACCESSORIES) >= 5
    assert steal.outfit("нет такого").id == steal.DEFAULT_OUTFIT
    assert steal.accessory("нет такого").id == steal.DEFAULT_ACCESSORY
    cfg = steal.config()
    assert len(cfg["outfits"]) == len(steal.OUTFITS)
    assert len(cfg["accessories"]) == len(steal.ACCESSORIES)
    assert any(item["stripes"] for item in cfg["outfits"])


def test_wardrobe_endpoints_on_page():
    for anchor in ("/api/steal/outfit", "/api/steal/accessory",
                   'id="outfitBody"', 'id="accBody"'):
        assert anchor in STEAL_PAGE


def test_club_and_traps_are_wired():
    cfg = steal.config()["world"]
    assert cfg["club_range"] == steal.CLUB_RANGE
    assert cfg["trap_hold"] == steal.TRAP_HOLD
    assert "function swingClub" in STEAL_PAGE
    assert "function placeTrap" in STEAL_PAGE
    assert "/api/steal/hit" in STEAL_PAGE
    assert "/api/steal/trap" in STEAL_PAGE
    assert "function syncTraps" in STEAL_PAGE


def test_speed_upgrade_shortcut_on_chip():
    assert 'id="spdUp"' in STEAL_PAGE
    assert "/api/steal/treadmill" in STEAL_PAGE


def test_map_is_bigger_than_before():
    assert steal.ZONE_GAP >= 44
    assert steal.ZONE_START >= 30


def test_sell_price_takes_commission():
    assert steal.sell_price(5_000) == 255_000          # минута дохода минус 15%
    assert steal.sell_price(500_000_000) == 25_500_000_000
    assert steal.sell_price(0) == 1                    # за нулевого всё равно дадут
    # чем доходнее пет, тем дороже: цена растёт линейно
    assert steal.sell_price(100_000) == steal.sell_price(5_000) * 20
    # комиссия действительно снимается
    assert steal.sell_price(10_000) < 10_000 * steal.BUYER_SECONDS


def test_buyer_is_in_config_and_on_page():
    cfg = steal.config()["buyer"]
    assert cfg["commission"] == steal.BUYER_COMMISSION
    assert cfg["seconds"] == steal.BUYER_SECONDS
    assert cfg["x"] == steal.BUYER_X and cfg["z"] == steal.BUYER_Z
    for anchor in ("function buildBuyer", "/api/steal/pet/sell", "data-sell"):
        assert anchor in STEAL_PAGE


def test_buyer_takes_cards_too():
    """Скупщик берёт и карты с фермы — не только петов."""
    import inspect

    from app import steal_api

    source = inspect.getsource(StealRepo.sell_card)
    assert "delete from steal_cards" in source
    assert "sell_price" in source
    assert "/api/steal/card/sell" in inspect.getsource(steal_api)
    for anchor in ('data-cardsell', "/api/steal/card/sell", "Карты на ферме · "):
        assert anchor in STEAL_PAGE
    # цена карты считается по её доходу, как и у пета
    assert steal.sell_price(1_500_000) == 76_500_000


def test_sell_pet_works_for_placed_pet():
    """Сдавать можно и с фермы: клетка просто освобождается."""
    import inspect

    source = inspect.getsource(StealRepo.sell_pet)
    assert "delete from steal_pets" in source
    assert "убери его в инвентарь" not in source
    assert "StealError" in source          # «такого пета нет» остаётся
    page = STEAL_PAGE
    assert "на ферме, клетка " in page
    assert "data-sell" in page


def test_night_report_reads_world_row_not_a_ghost():
    """Отчёт после ночи: раньше в state() брали row["last_supers"] там, где
    переменной row нет, и /api/steal падал с NameError при каждой загрузке."""
    import inspect

    state = inspect.getsource(StealRepo.state)
    assert 'row["last_supers"]' not in state
    assert 'world.get("last_supers")' in state
    assert "steal.zone(int(index)).title" in state

    world = inspect.getsource(StealRepo._world)
    assert '"last_supers": last_supers' in world
    # у зоны есть title, а не name
    assert steal.zone(1).title == "Редкие"
    assert not hasattr(steal.zone(1), "name")


def test_repo_does_not_keep_positions_in_database():
    import inspect

    source = inspect.getsource(StealRepo.move)
    assert "insert" not in source.lower()
    assert "update" not in source.lower()


# --------------------------------------------------------------------------- #
# Время вылупления, модель-скины и сокет
# --------------------------------------------------------------------------- #


def test_hatch_time_depends_on_zone():
    first = steal.hatch_seconds(1)
    last = steal.hatch_seconds(8)
    assert 10 <= first <= 30          # первая лока — полминуты
    assert last == 3 * 3600           # последняя — три часа
    assert first < steal.hatch_seconds(4) < last
    # супер-яйца ждать дольше всех
    for _ in range(20):
        assert 6 * 3600 <= steal.hatch_seconds(1, super_egg=True) <= 8 * 3600


def test_hatch_table_in_config():
    world = steal.config()["world"]
    assert len(world["hatch"]) == len(steal.ZONES)
    assert world["hatch"][0] == 20
    assert world["hatch_super"] == [6 * 3600, 8 * 3600]


def test_hatch_one_price_in_config_and_page():
    assert steal.HATCH_ONE_GEMS == 40
    assert steal.config()["prices"]["hatch_one"] == 40
    assert "data-hatch=" in STEAL_PAGE
    assert "/api/steal/egg/hatch_one" in STEAL_PAGE


def test_hatch_one_spends_gems_and_hatches_only_chosen_egg():
    import asyncio

    user, egg_id = 991_003, 77
    calls: list[tuple] = []

    class Con:
        async def fetchval(self, sql, *args):
            calls.append(("fetchval", sql, args))
            return 1

        async def fetch(self, sql, *args):
            calls.append(("fetch", sql, args))
            if "id = $2" in sql:
                assert args == (user, egg_id)
                return [{
                    "id": egg_id, "zone": 1, "is_super": False,
                    "mutation": "none", "size": "medium", "glow": "none",
                }]
            return []

        async def execute(self, sql, *args):
            calls.append(("execute", sql, args))
            return None

    class Pool:
        @staticmethod
        def acquire():
            class Ctx:
                async def __aenter__(self):
                    return Con()

                async def __aexit__(self, *args):
                    return None

            return Ctx()

    class Db:
        def __init__(self):
            self.pool = Pool()
            self.spent: list[tuple] = []

        async def spend_crystals(self, uid, amount):
            self.spent.append((uid, amount))
            return True

    db = Db()
    result = asyncio.run(StealRepo(db).hatch_one(user, egg_id))
    assert result["price"] == 40
    assert len(result["born"]) == 1 and result["born"][0]["zone"] == 1
    assert db.spent == [(user, 40)]
    assert any(sql.startswith("update steal_eggs set hatch_at") and args == (egg_id, user)
               for kind, sql, args in calls if kind == "execute")
    assert any("id = $2" in sql for kind, sql, args in calls if kind == "fetch")


def test_new_cards_are_visible_even_with_more_cards_than_slots():
    # раньше ферма рисовала cards.slice(0, slots) — 12-я карта просто не появлялась
    assert "slice(0, Math.max(30, slots))" in STEAL_PAGE
    assert '"Вылупилось: "' in STEAL_PAGE


def test_ready_made_skins():
    ids = {item.id for item in steal.SKINS}
    assert "tyler-durden" in ids
    assert "macdonald" in ids
    models = {item.id: item.model for item in steal.SKINS if item.model}
    assert models["tyler-durden"].endswith("tyler.json")
    assert models["macdonald"].endswith("macdonald.json")
    cfg = {item["id"]: item for item in steal.config()["skins"]}
    assert cfg["tyler-durden"]["model"]


def test_speed_panel_and_pinch_guard():
    assert 'id="sheetSpeed"' in STEAL_PAGE
    assert "function renderSpeed" in STEAL_PAGE
    # пинч считается только по пальцам, которые легли на сцену
    assert "const canvasIds = {};" in STEAL_PAGE
    assert "Object.keys(canvasIds).length >= 2" in STEAL_PAGE


def test_realtime_socket_exists():
    assert "/ws/steal" in STEAL_PAGE
    assert "function connectWs" in STEAL_PAGE
    assert "new WebSocket(" in STEAL_PAGE


def test_treadmill_is_a_thing_in_the_world():
    # дорожка стоит на ферме: встал и стоишь, скорость капает сама
    assert "function buildTreadmill" in STEAL_PAGE
    assert "const TREAD = {" in STEAL_PAGE
    assert "/api/steal/train" in STEAL_PAGE
    assert "function updateTreadLabel" in STEAL_PAGE
    assert "стоишь на дорожке" in STEAL_PAGE


def test_training_rate_is_one_per_two_tenths():
    assert steal.TRAIN_PER_SECOND == 5.0        # 1 скорость за 0.2 секунды
    world = steal.config()["world"]
    assert world["train_rate"] == 5.0
    assert world["train_radius"] == 3.0


def test_training_has_no_cap():
    # потолка нет: кто стоит, тот и обгоняет
    from app.steal_repo import StealRepo

    repo = object.__new__(StealRepo)
    profile = {"speed_level": 3, "trained": 9999}
    assert StealRepo._speed(repo, profile, []) == steal.speed_at(3) + 9999


def test_rate_doubles_with_every_treadmill_level():
    from app.steal_repo import StealRepo

    repo = object.__new__(StealRepo)
    rates = [StealRepo._train_rate(repo, {"speed_level": n}) for n in (1, 2, 3, 4)]
    # 1, 2, 4, 8 за те же 0.2 секунды
    assert rates == [5.0, 10.0, 20.0, 40.0]


def test_steal_has_back_button_and_speed_hint():
    assert 'id="bBack"' in STEAL_PAGE
    assert 'id="need"' in STEAL_PAGE
    assert "🔒 нужно" in STEAL_PAGE


def test_chicken_runs_at_the_speed_you_need():
    # курица не должна быть медленнее игрока на слабой зоне
    assert "const zoneSpeed = CFG.world.move_base" in STEAL_PAGE
    assert "sp = safe ? zoneSpeed * 0.78 : zoneSpeed;" in STEAL_PAGE


def test_socket_sends_real_position_not_zeros():
    # others() исключает самого игрока: если искать себя в этом списке,
    # всем уходили нули и люди «стояли на спавне»
    import inspect

    from app import steal_api

    source = inspect.getsource(steal_api.ws_steal)
    assert "me = POSITIONS.get(uid)" in source
    assert "repo.others(uid)" not in source


def test_player_holds_a_club_and_swings():
    assert "бита в правой руке" in STEAL_PAGE
    assert "armR.add(bat)" in STEAL_PAGE
    assert "P.swing = 0.34" in STEAL_PAGE
    assert "player.userData.armR.rotation.x = -Math.sin(k * Math.PI) * 2.5" in STEAL_PAGE


def test_pets_live_in_inventory_until_placed():
    # петы не встают на ферму сами: у них есть слот, null — инвентарь
    assert "slot" in STEAL_PAGE
    assert "/api/steal/pet/place" in STEAL_PAGE
    assert "/api/steal/pet/pick" in STEAL_PAGE
    assert "Тапни по свободной клетке" in STEAL_PAGE
    assert "function handleFarmTap" in STEAL_PAGE
    assert "function buildPetPads" in STEAL_PAGE


def test_eggs_differ_by_zone_and_super_glows():
    assert "EGG_SKINS" in STEAL_PAGE
    assert len(__import__("re").findall(r"\{body: 0x", STEAL_PAGE)) >= 8
    assert "egg.super ? 0xffd76a" in STEAL_PAGE
    assert "m.userData.aura.rotation.z" in STEAL_PAGE


def test_dropped_egg_lands_on_ground_for_anyone():
    from app import steal_repo

    assert hasattr(steal_repo, "WORLD_EGGS")
    assert "pick_world_egg" in dir(steal_repo.StealRepo)
    assert "world_eggs" in dir(steal_repo.StealRepo)


def test_dropped_egg_stays_where_you_were_caught():
    """Поймали в другой зоне — яйцо должно лежать там, а не исчезнуть."""
    import asyncio

    from app import steal_repo

    class Con:
        async def execute(self, *args, **kwargs):
            return None

    class Pool:
        @staticmethod
        def acquire():
            class Ctx:
                async def __aenter__(self):
                    return Con()

                async def __aexit__(self, *args):
                    return None

            return Ctx()

    class Db:
        def __init__(self):
            self.pool = Pool()

    repo = StealRepo(Db())
    user = 991_002
    steal_repo.CARRIERS[user] = {
        "zone": 1,
        "super": False,
        "egg": {"s": "huge", "g": "rainbow", "x": 0},
        "at": 0,
        "catch_at": None,
        "speed": 1,
    }
    steal_repo.POSITIONS.pop(user, None)
    steal_repo.WORLD_EGGS.clear()
    try:
        result = asyncio.run(repo.drop(user, 12.5, 812.0))
        eggs = repo.world_eggs()
        assert len(eggs) == 1
        egg = eggs[0]
        assert egg["x"] == 12.5 and egg["z"] == 812.0
        assert egg["zone"] == steal.zone_at_z(812.0)
        assert egg["size"] == "huge" and egg["glow"] == "rainbow"
        assert result["zone"] == egg["zone"]
        assert result["x"] == 12.5 and result["z"] == 812.0
        assert user not in steal_repo.CARRIERS
    finally:
        steal_repo.CARRIERS.pop(user, None)
        steal_repo.POSITIONS.pop(user, None)
        steal_repo.WORLD_EGGS.clear()


def test_server_does_not_cut_positions_at_400():
    from app import steal_repo

    x, z = steal_repo._clamp_pos(300, 1200)
    assert x <= steal.ZONE_W / 2
    assert z == 1200
    assert steal_repo._clamp_pos(0, 9000)[1] == steal.world_end()


def test_nest_egg_is_taken_by_direct_tap():
    page = STEAL_PAGE
    assert "eggAtPointer(cx, cy)" in page
    assert "takeEgg(hitEgg.userData.index)" in page
    assert 'addLabel(egg, \'<div class="money">\'' in page
    assert "function handleFarmTap" in page
    assert 'actMode === "egg"' not in page


def test_catch_timer_no_longer_steals_egg():
    import inspect

    from app import steal_repo

    source = inspect.getsource(steal_repo.StealRepo.take)
    assert '"catch_at": None' in source


def test_chicken_gets_a_head_start():
    assert "P.grace = 1.4" in STEAL_PAGE
    assert "(P.grace || 0) <= 0" in STEAL_PAGE


def test_each_zone_has_its_own_defender():
    assert "function makeDefender" in STEAL_PAGE
    for name in ("КУРИЦА", "ГУСЬ", "ПЕТУХ", "КОЗЁЛ", "ПУГАЛО", "ПЁС", "БЫК", "СНЕГОВИК"):
        assert name in STEAL_PAGE
    assert "makeDefender(z.i)" in STEAL_PAGE


def test_night_report_is_a_big_top_bar_not_a_santa_toast():
    """После ночи — крупная тёмная строка сверху: «сброс яиц» и по локации
    с редким яйцом. Про Санту и «разбросал» больше ничего нет."""
    assert "function showNightReport" in STEAL_PAGE
    assert "Сброс яиц" in STEAL_PAGE
    assert "Появилось редкое яйцо" in STEAL_PAGE
    assert 'id="nbar"' in STEAL_PAGE
    assert ".nbar{" in STEAL_PAGE
    # старое «Санта за ночь разбросал» убрано
    assert "Санта разбросал" not in STEAL_PAGE
    assert "разбросал супер-яйца" not in STEAL_PAGE
    # тип яйца не раскрываем — только локация
    assert "какое именно" in STEAL_PAGE or "не раскрываем" in STEAL_PAGE


def test_nest_eggs_have_size_and_glow():
    """В гнезде яйца не одинаковые: размер и свечение роллятся ночью."""
    sizes = {item.id for item in steal.EGG_SIZES}
    assert sizes == {"tiny", "medium", "huge"}
    glows = {item.id for item in steal.EGG_GLOWS}
    assert glows == {"none", "gold", "diamond", "rainbow"}

    # доход растёт вместе с размером
    assert steal.egg_size("tiny").income < steal.egg_size("medium").income
    assert steal.egg_size("medium").income < steal.egg_size("huge").income

    # мутации дают ровно те множители, что просил владелец
    assert steal.egg_glow("gold").income == 2.5
    assert steal.egg_glow("diamond").income == 5.0
    assert steal.egg_glow("rainbow").income == 10.0
    # и чем злее мутация, тем больше частиц
    assert (steal.egg_glow("none").particles < steal.egg_glow("gold").particles
            < steal.egg_glow("diamond").particles
            < steal.egg_glow("rainbow").particles)


def test_egg_income_multiplies_size_and_glow():
    base = steal.income_for(steal.zone(3).rarity)
    plain = steal.egg_income(3, "medium", None, "none")
    assert plain == base
    assert steal.egg_income(3, "huge", None, "none") == base * 3.2
    assert steal.egg_income(3, "medium", None, "rainbow") == base * 10.0
    # размер и свечение перемножаются
    assert steal.egg_income(3, "huge", None, "gold") == base * 3.2 * 2.5


def test_nest_eggs_are_rolled_per_egg():
    rng = __import__("random").Random(7)
    eggs = steal.nest_eggs_for(1, rng)
    assert len(eggs) == steal.NEST_EGGS
    for egg in eggs:
        assert set(egg) == {"s", "g", "x"}
        assert egg["s"] in {item.id for item in steal.EGG_SIZES}
        assert egg["g"] in {item.id for item in steal.EGG_GLOWS}
        assert egg["x"] == 0
    # за много ночей попадаются все размеры
    seen = set()
    for _ in range(400):
        seen.add(steal.roll_egg_size(rng))
    assert seen == {"tiny", "medium", "huge"}


def test_any_egg_in_the_nest_can_be_stolen():
    """Вор сам выбирает яйцо: номер передаётся в /api/steal/take."""
    import inspect

    from app import steal_api
    from app.steal_repo import StealRepo

    take = inspect.getsource(StealRepo.take)
    assert "index" in take
    assert "_take_from_nest(con, zone_index, index)" in take

    api = inspect.getsource(steal_api.api_take)
    assert 'data.get("index")' in api

    page = STEAL_PAGE
    assert "function eggAtPointer" in page
    assert "function nearestNestEgg" in page
    assert "takeEgg(eggIndex)" not in page
    assert "body.index = Number(index)" in page


def test_nest_eggs_are_drawn_with_their_own_model():
    page = STEAL_PAGE
    assert "function makeNestEgg" in page
    assert "function paintNestEgg" in page
    assert "MAX_GLOW" in page
    # размер и частицы берутся из конфига, а не из константы
    assert "CFG.egg_sizes" in page
    assert "CFG.egg_glows" in page
    # радужное яйцо переливается
    assert "setHSL" in page
    # старые одинаковые шарики больше не рисуются
    assert "new THREE.SphereGeometry(0.42, 12, 10)" not in page
    assert "last_supers" in STEAL_PAGE


# --------------------------------------------------------------------------- #
# Админ-абьюз
# --------------------------------------------------------------------------- #


def test_admin_track_multiplier_is_eight():
    assert steal.ADMIN_TRACK_MULT == 8.0
    cfg = steal.config()["admin"]
    assert cfg["track_mult"] == 8.0
    assert cfg["track_radius"] >= 5.0
    # По центру спавна, а не у обычной дорожки у загона.
    assert cfg["track_x"] == 0.0 and cfg["track_z"] == 0.0
    assert cfg["track_x"] != steal.TREAD_X


def test_admin_rare_boost_biases_the_night_roll():
    normal = [
        steal.roll_egg_size(random.Random(seed)) for seed in range(1500)
    ]
    boosted = [
        steal.roll_egg_size(random.Random(seed), boost=50.0)
        for seed in range(1500)
    ]
    assert boosted.count("huge") > normal.count("huge") * 3

    normal_glow = [
        steal.roll_egg_glow(random.Random(seed)) for seed in range(1500)
    ]
    boosted_glow = [
        steal.roll_egg_glow(random.Random(seed), boost=50.0)
        for seed in range(1500)
    ]
    assert boosted_glow.count("none") < normal_glow.count("none") / 2


def test_admin_state_sanitizes_values():
    from app.steal_repo import _clean_admin

    state = _clean_admin({
        "track": 1,
        "income": {"mult": 6, "until": 123},
        "rare": {"mult": -4, "until": "bad"},
    })
    assert state["track"] is True
    assert state["income"]["mult"] == 6.0
    assert state["rare"]["mult"] == 1.0
    assert state["rare"]["until"] == 0.0


def test_drop_endpoint_sends_exact_position():
    import inspect

    from app import steal_api

    assert "data.get(\"x\"), data.get(\"z\")" in inspect.getsource(
        steal_api.api_drop
    )
    assert "data.get(\"x\"), data.get(\"z\")" in inspect.getsource(
        steal_api.api_place
    )
    page = STEAL_PAGE
    assert 'api("/api/steal/drop", {x: P.x, z: P.z})' in page
    assert 'api("/api/steal/place", {x: P.x, z: P.z})' in page


def test_admin_endpoint_checks_bot_admin_ids():
    import inspect

    from app import steal_api

    source = inspect.getsource(steal_api.api_admin)
    assert "settings.is_admin" in inspect.getsource(steal_api._is_admin)
    assert 'status_code=403' in source
    assert 'admin_action' in source


def test_tyler_looks_like_the_reference():
    page = STEAL_PAGE
    assert "function makeTyler()" in page
    assert 'if (skinId === "tyler-durden") return makeTyler();' in page
    assert "function shirtPatternTexture()" in page
    assert "Тайлер Дерден" in page
    # куртка нараспашку, джинсы, очки и торчащие волосы
    assert "const leather =" in page
    assert "const jeans =" in page
    assert "const glass =" in page
    assert "торчащие волосы" in page


def test_phone_ui_and_jump_while_running():
    page = STEAL_PAGE
    assert "@media (max-width:520px)" in page
    assert ".sheet{max-height:56vh;padding:" in page
    assert "jump.addEventListener(\"touchstart\"" in page
    assert "doJump();" in page


def test_treadmill_has_button_and_snaps_only_after_press():
    page = STEAL_PAGE
    assert "function stepOnTread()" in page
    assert 'actBtn.textContent = "ВСТАТЬ НА ДОРОЖКУ";' in page
    assert 'if (actMode === "tread") stepOnTread();' in page
    assert "if (ON_TREAD){" in page
    assert "node.visible = !ON_TREAD;" in page
    assert "P.x = TREAD_AT.x; P.z = TREAD_AT.z; P.vx = 0; P.vz = 0;" in page
    # подход сам по себе больше не прилипает и не роняет кадры
    assert "ON_TREAD = treadPlain || treadAdmin;" not in page


def test_other_pens_and_pets_are_visible():
    import inspect

    from app import steal_repo

    page = STEAL_PAGE
    assert "function penFor(id)" in page
    assert "function syncOtherPen(other)" in page
    assert "pets: myPetsPayload()" in page
    assert '"pets": list(data.get("pets") or [])' in inspect.getsource(
        steal_repo.StealRepo.others
    )


def test_camera_sensitivity_is_configurable():
    page = STEAL_PAGE
    assert "const SENS_KEY = \"steal_look_sens\"" in page
    assert "function setLookSens(value)" in page
    assert 'id="sensDown"' in page and 'id="sensUp"' in page
    assert "* 0.006 * LOOK_SENS" in page
    assert "* 0.004 * LOOK_SENS" in page


def test_avatar_runs_on_treadmill():
    page = STEAL_PAGE
    assert "const moving = ON_TREAD || Math.hypot(P.vx, P.vz) > 0.6;" in page
    assert "player.position.set(P.x, P.y + (moving ?" in page


def test_other_pens_are_in_front_and_have_signs():
    page = STEAL_PAGE
    assert "z: 15 + ((n * 13) % 4) * 9" in page
    assert '"ЧУЖОЙ ЗАГОН"' in page
    assert "creature.scale.setScalar(0.68)" in page


def test_positions_carry_pets_to_other_players():
    import time

    from app import steal_repo

    uid, other = 771_001, 771_002
    repo = StealRepo(None)
    try:
        steal_repo.POSITIONS[other] = {
            "name": "Гриша", "x": 3, "z": 5, "yaw": 0,
            "at": time.time(), "egg": False,
            "skin": "classic", "outfit": "tee", "accessory": "cap",
            "pets": [{"id": 4, "pet_id": "chick", "slot": 1, "income": 5000}],
        }
        # сокет шлёт только позицию — питомцы должны сохраниться
        repo.set_pos(other, "Гриша", {"x": 4, "z": 6})
        seen = repo.others(uid)
        pet = next(item for item in seen if item["id"] == other)["pets"][0]
        assert pet["pet_id"] == "chick" and pet["slot"] == 1
    finally:
        steal_repo.POSITIONS.pop(other, None)


def test_admin_panel_and_super_track_are_in_page():
    page = STEAL_PAGE
    assert "/api/steal/admin" in page
    assert "function renderAdmin" in page
    assert "id=\"bAdmin\"" in page
    assert "АДМИН-ДОРОЖКА ×8" in page
    assert "function buildAdminTrack" in page
    assert "function syncAdminTrack" in page
    # яйца админа подсвечиваются в мире
    assert 'egg.admin ? "АДМИН-ЯЙЦО"' in page


def test_jsonb_strings_are_read_as_objects():
    """asyncpg отдаёт jsonb строкой: гнёзда не должны становиться пустыми.

    Именно из-за этого яйца перестали появляться: ключ ночи совпадал,
    а `_norm_nests` получал строку и возвращал пустые гнёзда.
    """
    import json

    from app.steal_repo import _clean_admin, _norm_nests

    nests = {
        "1": [{"s": "huge", "g": "rainbow", "x": 1}],
        "2": [{"s": "tiny", "g": "none", "x": 0}],
    }
    assert _norm_nests(json.dumps(nests))["1"] == nests["1"]
    assert _norm_nests(nests)["2"] == nests["2"]
    assert _norm_nests("not json")["3"] == []
    assert _norm_nests(None)["4"] == []

    admin = {"track": True, "rare": {"mult": 7, "until": 9999999999}}
    assert _clean_admin(json.dumps(admin))["track"] is True
    assert _clean_admin(json.dumps(admin))["rare"]["mult"] == 7.0
    assert _clean_admin("not json")["track"] is False


def test_world_reads_nests_from_asyncpg_json_strings():
    """Полный путь: `_world` должен видеть яйца в гнёздах без ночного сброса."""
    import asyncio
    import json

    from app import steal_repo

    repo = StealRepo(None)
    key = steal.night_state()["key"]
    nests = {
        str(i): [{"s": "medium", "g": "none", "x": 0} for _ in range(2)]
        for i in range(1, len(steal.ZONES) + 1)
    }

    class Con:
        async def fetchrow(self, *args, **kwargs):
            return {
                "nests": json.dumps(nests),
                "supers": "{}",
                "last_supers": "{}",
                "night_key": key,
                "supers_key": key,
            }

        async def execute(self, *args, **kwargs):
            raise AssertionError("ночной ключ актуален — перезаписи быть не должно")

    old = steal_repo.ADMIN_CACHE
    try:
        steal_repo.ADMIN_CACHE = steal_repo._clean_admin({})
        world = asyncio.run(repo._world(Con()))
    finally:
        steal_repo.ADMIN_CACHE = old

    assert world["nests"]["1"] == nests["1"]
    assert len(world["nests"]["10"]) == 2
