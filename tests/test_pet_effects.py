"""Пассивки петов: что подключено к системам игры."""

import inspect

from app import petfx, pets


def test_equipped_effect_reads_from_db():
    class DB:
        async def equipped_pet(self, uid):
            return {"pet_id": "rokki", "level": 3}

    got = __import__("asyncio").run(petfx.multi(DB(), 1))
    assert got == {"gems": pets.get("rokki").effect(3)}


def test_no_pet_no_effects():
    class DB:
        async def equipped_pet(self, uid):
            return None

    assert __import__("asyncio").run(petfx.multi(DB(), 1)) == {}


def test_scale_and_bonus_points():
    assert petfx.scale(100, 0.25) == 125
    bundle = {"points": 1000, "yugi": 500, "cases_g": 2}
    boosted = petfx.bonus_points(bundle, 0.25)
    assert boosted["points"] == 1250
    assert boosted["yugi"] == 625
    assert boosted["cases_g"] == 2


def test_kasper_saves_card_in_upgrader():
    from app import webapp

    source = inspect.getsource(webapp.api_upgrader_spin)
    assert "upgrade_save" in source
    assert "add_card" in source
    assert '"saved": saved' in source


def test_rocca_boosts_gems():
    from app import webapp

    assert "gem_bonus" in inspect.getsource(webapp.api_mob_kill)


def test_najda_gives_second_card():
    from app import webapp

    assert "double_drop" in inspect.getsource(webapp.api_drop)


def test_kotos_boosts_drop():
    from app import webapp

    source = inspect.getsource(webapp.api_drop)
    # удача считается общим множителем: Котость плюс Симон
    assert "petfx.luck(effects)" in source
    assert "roll_gacha_card(boost=boost)" in source


def test_simona_and_mishlen_in_cases():
    from app import webapp

    for fn in (webapp.api_case_open, webapp.api_case_open_many):
        source = inspect.getsource(fn)
        assert "petfx.luck(effects)" in source
        assert "case_points" in source


def test_chelsi_boosts_quest_rewards():
    from app import webapp

    assert "quest_reward" in inspect.getsource(webapp.api_mega_claim)


def test_lucy_and_yaichko_in_eggs():
    from app import webapp

    source = inspect.getsource(webapp.api_pets_put)
    assert "lucy" in source
    hatch = inspect.getsource(webapp.api_pets_hatch)
    assert "yaichko" in hatch


def test_kotos_luck_applies_everywhere():
    from app import petfx

    # Котость: chance_all = 10.0 → шансы умножаются на 11
    assert petfx.luck({"chance_all": 10.0}) == 11.0
    assert petfx.luck({"ultra_luck": 0.5}) == 1.5
    assert petfx.luck({"chance_all": 10.0, "ultra_luck": 1.0}) == 12.0
    assert petfx.luck({}) == 1.0


def test_case_boost_makes_rare_cards_more_common():
    import random

    from app.cards import CARDS_BY_RARITY
    from app.cases import roll_case_card

    def top_share(boost, seed):
        rng = random.Random(seed)
        hits = 0
        for _ in range(3000):
            card = roll_case_card(rng, boost=boost)
            if card.rarity in ("legendary", "secret", "ultimate", "ultra"):
                hits += 1
        return hits / 3000

    plain = top_share(1.0, 1)
    lucky = top_share(11.0, 1)
    assert lucky > plain * 2, (plain, lucky)
    assert CARDS_BY_RARITY["ultra"]
