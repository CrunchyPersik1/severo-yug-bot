"""Секретный босс «Санта Егор»: числа, комнаты и страница."""

from __future__ import annotations

from app import santa_boss as sb
from app.santa_boss_page import BOSS_PAGE
from app.santa_boss_repo import ROOMS, BossError, SantaBossRepo


class FakeDb:
    """Заглушка базы: комнатам пул не нужен, награды в тестах не выдаём."""

    pool = None


def test_six_levels_with_growing_hp():
    assert len(sb.LEVELS) == 6
    assert [level.hp for level in sb.LEVELS] == [2500, 3000, 3500, 4000, 4500, 5000]
    assert [level.id for level in sb.LEVELS] == [
        "easy", "hard", "veryhard", "expert", "master", "impossible",
    ]


def test_rewards_match_the_owner_list():
    easy, hard, veryhard, expert, master, impossible = sb.LEVELS
    assert easy.cases_d == 1
    assert hard.points == 50_000
    assert veryhard.crystals == 25
    assert expert.eggs == 5
    assert master.spins == 25
    assert impossible.spins == 30
    assert impossible.cases_g == 15
    assert impossible.cases_d == 3
    assert impossible.crystals == 50
    assert impossible.pets == ("mani",)


def test_reward_text_is_human():
    assert "1 кейс 7Д" in sb.reward_text(sb.LEVELS[0])
    assert "50 000 очков" in sb.reward_text(sb.LEVELS[1])
    assert "Мэни" in sb.reward_text(sb.LEVELS[5])


def test_team_makes_boss_thicker():
    assert sb.team_hp(2500, 1) == 2500
    assert sb.team_hp(2500, 3) == 5000
    assert sb.team_hp(2500, 9) == sb.team_hp(2500, sb.MAX_PLAYERS)


def test_bow_and_attack_damage():
    assert sb.BOW_DAMAGE == 75
    assert sb.GIFT_DAMAGE == 50
    assert sb.ELF_DAMAGE == 5
    assert sb.SLED_DAMAGE == 75
    assert sb.config()["bow"]["damage"] == 75


def test_rooms_create_join_leave():
    ROOMS.clear()
    repo = SantaBossRepo(FakeDb())
    room = repo.create(1, "Вася", "easy")
    assert room["max_hp"] == 2500
    joined = repo.join(2, "Иван", room["id"])
    assert len(joined["players"]) == 2
    # вдвоём босс толще
    assert joined["max_hp"] == 3750
    assert repo.state(1)["room"]["players"][0]["name"] == "Вася"
    repo.leave(2)
    assert len(repo.state(1)["room"]["players"]) == 1
    repo.leave(1)
    assert repo.state(1)["room"] is None


def test_room_is_full_error():
    ROOMS.clear()
    repo = SantaBossRepo(FakeDb())
    room = repo.create(1, "Вася", "easy")
    for uid in range(2, sb.MAX_PLAYERS + 1):
        repo.join(uid, f"p{uid}", room["id"])
    try:
        repo.join(99, "лишний", room["id"])
    except BossError:
        pass
    else:
        raise AssertionError("в комнату пустили шестого")


def test_hit_reduces_hp_and_has_cooldown():
    import asyncio

    ROOMS.clear()
    repo = SantaBossRepo(FakeDb())
    room = repo.create(1, "Вася", "easy")
    first = asyncio.run(repo.hit(1, 75))
    assert first["hp"] == room["max_hp"] - sb.BOW_DAMAGE
    try:
        asyncio.run(repo.hit(1, 75))
    except BossError:
        pass
    else:
        raise AssertionError("второй удар прошёл без перезарядки")


def test_page_has_lobby_and_arena():
    assert "САНТА ЕГОР" in BOSS_PAGE
    assert "function enterArena" in BOSS_PAGE
    assert "/api/boss/hit" in BOSS_PAGE
    assert 'id="joy"' in BOSS_PAGE
    assert "function draw(" in BOSS_PAGE


def test_boss_has_fire_and_back_buttons():
    assert 'id="fire"' in BOSS_PAGE
    assert "function shoot(" in BOSS_PAGE
    assert 'id="toDungeon"' in BOSS_PAGE
    assert "/proto_dungeon" in BOSS_PAGE


def test_visual_novel_goes_first():
    assert 'id="vn"' in BOSS_PAGE
    assert "/images/event/map.jpg" in BOSS_PAGE
    assert "santa_angry.jpg" in BOSS_PAGE
    assert "function vnNext(" in BOSS_PAGE
    # новелла показывается раньше лобби
    assert 'id="lobby" style="display:none"' in BOSS_PAGE


def test_elves_and_hero_have_sprites_and_elves_can_be_hit():
    assert "/images/event/elf_walk.png" in BOSS_PAGE
    assert "/images/arena/hero_knight_idle.png" in BOSS_PAGE
    assert "pointerdown" in BOSS_PAGE
    assert "Эльф получил по шапке" in BOSS_PAGE


def test_sprites_are_cut_into_frames():
    # листы 192x32 и 1280x144: без нарезки на экран лезет весь ряд
    assert "const HERO_FRAME = 32;" in BOSS_PAGE
    assert "const ELF_W = 160, ELF_H = 144;" in BOSS_PAGE
    assert "frame * ELF_W, 0, ELF_W, ELF_H" in BOSS_PAGE
    assert "0, 0, HERO_FRAME, HERO_FRAME" in BOSS_PAGE


def test_other_players_are_visible_on_arena():
    page = BOSS_PAGE
    assert "const MATES = {};" in page
    assert "function syncMates(" in page
    assert "(S.room && S.room.players)" in page
    assert "tickMates(dt)" in page
    assert "Object.keys(MATES).forEach(function(id)" in page
    assert "m.name" in page
    assert "ME_ID" in page


def test_camera_fits_everyone_and_scales_for_phone():
    page = BOSS_PAGE
    assert "function viewBounds(" in page
    assert "const b = viewBounds();" in page
    assert "VIEW.target" in page
    assert "(w - 16) / spanX" in page
    assert "(h - hud) / spanZ" in page
    assert 'window.addEventListener("orientationchange", resize);' in page
    assert "tg.lockExpanded()" in page


def test_taps_use_camera_and_scale():
    page = BOSS_PAGE
    assert "(e.clientX - window.innerWidth / 2) / VIEW.s + G.camX" in page
    assert "(e.clientY - window.innerHeight / 2) / VIEW.s + G.camZ" in page


def test_positions_are_shared_with_room():
    ROOMS.clear()
    repo = SantaBossRepo(FakeDb())
    room = repo.create(1, "Вася", "easy")
    repo.join(2, "Иван", room["id"])
    repo.move(2, 111.5, -222.5)
    players = repo.state(1)["room"]["players"]
    mate = next(item for item in players if item["id"] == 2)
    assert mate["x"] == 111.5 and mate["z"] == -222.5
    assert mate["name"] == "Иван"
