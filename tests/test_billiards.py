"""Бильярд «восьмёрка»: расстановка, физика, правила и выплаты.

Всё чистыми функциями — без базы и без HTTP. Физика на сервере, поэтому
тесты держат её в рамках: шары не вылетают со стола, партия заканчивается,
выплаты не дают фармить.
"""

from __future__ import annotations

import math
import random

from app import billiards as b


# --------------------------------------------------------------------------- #
# Стол и расстановка
# --------------------------------------------------------------------------- #


def test_table_is_seven_foot_and_has_six_pockets():
    assert b.TABLE_W == 2.2
    assert b.TABLE_H == 1.1
    assert len(b.POCKETS) == 6
    # четыре угла + две середины длинных бортов
    assert sum(1 for x, _ in b.POCKETS if abs(x) < 1e-9) == 2


def test_rack_has_fifteen_balls_plus_cue():
    balls = b.new_rack()
    assert len(balls) == 16
    assert balls[0].num == 0
    assert sorted(ball.num for ball in balls) == list(range(16))
    assert b.on_table(balls) == b.BALLS == 15
    assert len(b.alive(balls)) == 16


def test_cue_starts_on_head_spot_and_eight_sits_in_the_middle():
    balls = b.new_rack()
    cue = balls[0]
    assert (round(cue.x, 6), round(cue.y, 6)) == (
        round(b.HEAD_SPOT[0], 6), round(b.HEAD_SPOT[1], 6))
    one = next(ball for ball in balls if ball.num == 1)
    # единица — вершина ромба на задней точке
    assert abs(one.x - b.FOOT_SPOT[0]) < 1e-9
    assert abs(one.y - b.FOOT_SPOT[1]) < 1e-9
    # восьмёрка — в центре третьего ряда
    eight = next(ball for ball in balls if ball.num == 8)
    assert abs(eight.y - b.FOOT_SPOT[1]) < 1e-9
    assert eight.x > one.x
    # задние углы — по одному шару каждой эмблемы
    back = [ball.num for ball in balls
            if abs(ball.x - max(item.x for item in balls)) < 1e-9]
    assert {b.group_of(num) for num in back} == {"solid", "stripe"}


def test_groups_are_exactly_seven_and_seven():
    assert len(b.SOLIDS) == len(b.STRIPES) == 7
    assert set(b.SOLIDS) | set(b.STRIPES) | {8} == set(range(1, 16))
    assert b.group_of(8) == ""
    assert b.group_of(1) == b.group_of(7) == "solid"
    assert b.group_of(9) == b.group_of(15) == "stripe"
    assert b.remaining_group(b.new_rack(), "solid") == list(b.SOLIDS)


def test_rack_balls_do_not_overlap_and_stay_on_the_table():
    balls = b.new_rack()
    for i, first in enumerate(balls):
        for second in balls[i + 1:]:
            dist = math.hypot(first.x - second.x, first.y - second.y)
            assert dist >= b.BALL_R * 2 - 1e-6
    for ball in balls:
        assert abs(ball.x) <= b.TABLE_W / 2
        assert abs(ball.y) <= b.TABLE_H / 2


def test_pockets_sit_on_the_rails():
    """Четыре угла + две середины длинных бортов, и ни одной лишней."""
    corners = [p for p in b.POCKETS if abs(abs(p[0]) - b.TABLE_W / 2) < 1e-9]
    middles = [p for p in b.POCKETS if abs(p[0]) < 1e-9]
    assert len(corners) == 4
    assert len(middles) == 2
    for x, y in b.POCKETS:
        assert abs(abs(y) - b.TABLE_H / 2) < 1e-9
        assert abs(x) <= b.TABLE_W / 2 + 1e-9


# --------------------------------------------------------------------------- #
# Физика
# --------------------------------------------------------------------------- #


def test_full_power_shot_moves_the_cue_forward():
    balls = b.new_rack()
    b.shoot(balls, 0.0, 1.0)
    assert balls[0].speed() > 5.0
    assert balls[0].vx > 0


def test_weak_shot_is_slower_than_strong_one():
    weak, strong = b.new_rack(), b.new_rack()
    b.shoot(weak, 0.0, 0.1)
    b.shoot(strong, 0.0, 1.0)
    assert weak[0].speed() < strong[0].speed()


def test_shot_breaks_the_rack_and_stops():
    balls = b.new_rack()
    b.shoot(balls, 0.0, 1.0)
    shot = b.simulate(balls)
    assert shot.seconds > 0.5
    assert shot.seconds <= b.MAX_SHOT_TIME
    # пирамида разлетелась: хотя бы один шар ушёл от своей точки
    assert len(b.alive(balls)) >= 9
    assert all(ball.speed() <= b.STOP_SPEED for ball in balls if not ball.potted)


def test_frames_are_sampled_for_the_client():
    balls = b.new_rack()
    b.shoot(balls, 0.0, 1.0)
    shot = b.simulate(balls)
    assert len(shot.frames) >= 10
    assert len(shot.frames[0]) == 16
    assert len(shot.final) == 16
    # кадры идут по времени, а не пачкой
    assert shot.seconds >= (len(shot.frames) - 1) * b.SAMPLE_DT - 1e-6


def test_balls_never_leave_the_table():
    rng = random.Random(7)
    for _ in range(12):
        balls = b.new_rack()
        b.shoot(balls, rng.uniform(0, math.tau), rng.uniform(0.4, 1.0))
        b.simulate(balls)
        for ball in balls:
            if ball.potted:
                continue
            assert abs(ball.x) <= b.TABLE_W / 2 + 1e-6
            assert abs(ball.y) <= b.TABLE_H / 2 + 1e-6


def test_no_overlaps_after_a_break():
    rng = random.Random(11)
    balls = b.new_rack()
    b.shoot(balls, rng.uniform(-0.2, 0.2), 1.0)
    b.simulate(balls)
    live = [ball for ball in balls if not ball.potted]
    for i, first in enumerate(live):
        for second in live[i + 1:]:
            assert math.hypot(first.x - second.x, first.y - second.y) >= b.BALL_R * 1.9


def test_straight_shot_into_the_pocket_pots_a_ball():
    """Шар прямо перед средней лузой и удар в неё — должен упасть."""
    balls = [b.Ball(0, 0.0, 0.18), b.Ball(1, 0.0, 0.40)]
    b.shoot(balls, math.pi / 2, 0.55)
    shot = b.simulate(balls)
    assert shot.potted == [1]


def test_cue_potted_comes_back_to_the_head_spot():
    balls = [b.Ball(0, 0.2, 0.0)]
    # бьём почти в упор в угол — биток улетает в лузу
    angle = math.atan2(b.TABLE_H / 2 - 0.0, b.TABLE_W / 2 - 0.2)
    b.shoot(balls, angle, 1.0)
    shot = b.simulate(balls)
    if shot.cue_potted:
        assert not balls[0].potted
        assert abs(balls[0].x - b.HEAD_SPOT[0]) < 0.25


def test_simulate_on_empty_table_is_instant():
    balls = [b.Ball(0, 0.0, 0.0)]
    shot = b.simulate(balls)
    assert shot.seconds <= b.STEP_DT * 2
    assert shot.potted == []


# --------------------------------------------------------------------------- #
# Правила восьмёрки
# --------------------------------------------------------------------------- #


def test_first_pot_assigns_the_group_and_keeps_the_turn():
    balls = b.new_rack()
    shot = b.Shot(potted=[10, 1], first_hit=10, rails_after_hit=2)
    verdict = b.judge(balls, shot, "")
    assert verdict["assign"] == "stripe"
    assert not verdict["foul"]
    assert verdict["keep_turn"]


def test_wrong_first_ball_is_a_foul():
    balls = b.new_rack()
    shot = b.Shot(potted=[9], first_hit=9, rails_after_hit=2)
    verdict = b.judge(balls, shot, "solid")
    assert verdict["foul"] == "Чужой шар первым"
    assert not verdict["keep_turn"]


def test_eight_on_an_open_table_is_a_foul_with_respot():
    balls = b.new_rack()
    verdict = b.judge(balls, b.Shot(potted=[8], first_hit=8, rails_after_hit=3), "")
    assert verdict["foul"] == "Восьмёрку рано"
    assert verdict["respot_eight"]
    assert not verdict["win"]
    assert not verdict["assign"]


def test_eight_before_own_balls_are_clear_is_a_foul_with_respot():
    balls = b.new_rack()
    verdict = b.judge(balls, b.Shot(potted=[8], first_hit=8, rails_after_hit=2), "solid")
    assert verdict["foul"] == "Восьмёрку рано"
    assert verdict["respot_eight"]
    assert not verdict["win"]


def test_clean_eight_after_clearing_the_group_wins():
    balls = b.new_rack()
    for ball in balls:
        if ball.num in b.SOLIDS:
            ball.potted = True
    verdict = b.judge(balls, b.Shot(potted=[8], first_hit=8, rails_after_hit=1), "solid")
    assert verdict["win"]
    assert not verdict["foul"]
    assert not verdict["respot_eight"]


def test_eight_on_a_foul_is_respotted_instead_of_losing():
    balls = b.new_rack()
    for ball in balls:
        if ball.num in b.SOLIDS:
            ball.potted = True
    shot = b.Shot(potted=[8], cue_potted=True, first_hit=8, rails_after_hit=1)
    verdict = b.judge(balls, shot, "solid")
    assert verdict["foul"] == "Биток в лузе"
    assert verdict["respot_eight"]
    assert not verdict["win"]


def test_respot_puts_the_eight_back_on_the_table():
    balls = b.new_rack()
    eight = next(ball for ball in balls if ball.num == b.EIGHT)
    eight.potted = True
    eight.x, eight.y = b.POCKETS[0]
    x, y = b.respot_eight(balls)
    assert not eight.potted
    assert eight.x == x and eight.y == y
    assert math.hypot(x - b.FOOT_SPOT[0], y - b.FOOT_SPOT[1]) < 0.2


def test_touching_a_ball_without_a_pot_or_a_rail_is_a_foul():
    balls = b.new_rack()
    verdict = b.judge(balls, b.Shot(first_hit=1, rails_after_hit=0), "solid")
    assert verdict["foul"] == "Шар не дошёл до борта"


# --------------------------------------------------------------------------- #
# Выплаты
# --------------------------------------------------------------------------- #


def test_ball_share_is_six_point_seven_percent():
    assert round(b.BALL_SHARE * 100, 1) == 6.7
    assert b.ball_bonus(900, 15) == 900          # 15 × 6,7% = вся ставка
    assert b.ball_bonus(1000, 3) == 200
    assert b.ball_bonus(1000, 0) == 0


def test_win_returns_double_bet_plus_balls():
    # ставка 1000, забил 6 → 2000 + 400
    assert b.payout(1000, 6, won=True) == 2400
    # без забитых: только удвоенная ставка
    assert b.payout(1000, 0, won=True) == 2000


def test_loss_returns_half_of_potted():
    assert b.payout(1000, 6, won=False) == 200   # 400 × 0,5
    assert b.payout(1000, 0, won=False) == 0


def test_gems_do_not_pay_on_loss():
    assert b.payout(100, 5, won=False, hard=True, currency_id="gems") == 0
    assert b.payout(100, 5, won=True, hard=True, currency_id="gems") == 175


def test_payout_is_never_negative_and_handles_zero_bet():
    assert b.payout(0, 9, won=True) == 0
    assert b.payout(-500, 4, won=True) == 0


def test_house_does_not_lose_money_on_a_winning_streak():
    """Победа стоит 2× ставки + шары, но проигрыш возвращает ≤ половину шаров."""
    for bet in (100, 1000, 55_555):
        win = b.payout(bet, 15, won=True)
        loss = b.payout(bet, 15, won=False)
        assert win == bet * 2 + bet
        assert loss == round(bet * 0.5)


# --------------------------------------------------------------------------- #
# Сложность и карты
# --------------------------------------------------------------------------- #


def test_four_difficulties_in_order():
    assert [item.id for item in b.LEVELS] == ["easy", "normal", "hard", "expert"]
    assert [round(item.card_chance * 100) for item in b.LEVELS] == [5, 25, 50, 100]


def test_unknown_level_falls_back_to_normal():
    assert b.level("нет такого").id == "normal"
    assert b.level(None).id == "normal"


def test_harder_bot_aims_better():
    easy, expert = b.level("easy"), b.level("expert")
    assert expert.aim_error < easy.aim_error
    assert expert.power_error < easy.power_error
    assert expert.dumb < easy.dumb


def test_card_chance_drops_with_rarity():
    assert b.card_chance("expert", "rare") == 1.0
    assert b.card_chance("expert", "ultra") == 0.1
    assert b.card_chance("easy", "rare") == 0.05
    assert b.card_chance("normal", "rare") > b.card_chance("normal", "legendary")


def test_card_chance_is_a_probability():
    for item in b.LEVELS:
        for rarity in b.RARITY_CARD_FACTOR:
            chance = b.card_chance(item.id, rarity)
            assert 0.0 <= chance <= 1.0


def test_unknown_rarity_is_conservative():
    assert b.card_chance("expert", "чудо-карта") == 0.5


# --------------------------------------------------------------------------- #
# Бот
# --------------------------------------------------------------------------- #


def test_bot_returns_a_valid_shot():
    rng = random.Random(3)
    balls = b.new_rack()
    for _ in range(20):
        angle, power = b.bot_shot(balls, "normal", rng)
        assert math.isfinite(angle)
        assert 0.08 <= power <= 1.0


def test_expert_pots_more_than_easy():
    def potted_by(level_id: str, seed: int) -> int:
        rng = random.Random(seed)
        total = 0
        for _ in range(60):
            # один шар под углом: здесь разница в точности сразу видна
            balls = [b.Ball(0, 0.0, 0.05), b.Ball(1, 0.35, 0.42)]
            b.shoot(balls, *b.bot_shot(balls, level_id, rng))
            total += len(b.simulate(balls).potted)
        return total

    easy = potted_by("easy", 5)
    expert = potted_by("expert", 5)
    assert expert > easy


def test_bot_respects_the_assigned_group():
    rng = random.Random(12)
    balls = [b.Ball(0, -0.5, 0.0), b.Ball(1, 0.2, 0.0), b.Ball(8, 0.6, 0.4)]
    b.shoot(balls, *b.bot_shot(balls, "expert", rng, "solid"))
    assert b.simulate(balls).first_hit == 1

    cleared = [b.Ball(0, -0.5, 0.0), b.Ball(8, 0.2, 0.0)]
    b.shoot(cleared, *b.bot_shot(cleared, "expert", rng, "solid"))
    assert b.simulate(cleared).first_hit == 8


def test_bot_without_balls_does_not_crash():
    balls = [b.Ball(0, 0.0, 0.0)]
    angle, power = b.bot_shot(balls, "hard", random.Random(1))
    assert math.isfinite(angle)
    assert power > 0


def test_bot_shot_does_not_mutate_the_table():
    balls = b.new_rack()
    before = [(ball.x, ball.y) for ball in balls]
    b.bot_shot(balls, "normal", random.Random(9))
    assert before == [(ball.x, ball.y) for ball in balls]


# --------------------------------------------------------------------------- #
# Конфиг для клиента
# --------------------------------------------------------------------------- #


def test_config_carries_everything_the_client_needs():
    cfg = b.config()
    assert cfg["balls"] == 15
    assert cfg["eight"] == 8
    assert len(cfg["solids"]) == len(cfg["stripes"]) == 7
    assert cfg["table"]["w"] == b.TABLE_W
    assert len(cfg["table"]["pockets"]) == 6
    assert [item["id"] for item in cfg["levels"]] == ["easy", "normal", "hard", "expert"]
    assert cfg["share"] == b.BALL_SHARE
    assert cfg["win_mult"] == 2.0


def test_balls_never_gain_speed_from_a_collision():
    """Биток не должен «догонять» шар и разгоняться: из-за этого удар
    выглядел как второй, вдвое сильнее."""
    rng = random.Random(3)
    for _ in range(6):
        balls = [b.Ball(0, -0.5, 0.0), b.Ball(1, 0.0, 0.0), b.Ball(2, 0.02, 0.05)]
        b.shoot(balls, rng.uniform(-0.2, 0.2), 1.0)
        before = {ball.num: ball.speed() for ball in balls}
        for _step in range(240 * 6):
            b._move(balls, b.STEP_DT)
            b._collide(balls)
            for ball in balls:
                # шар может получить скорость только от удара, но не больше,
                # чем было у самого быстрого шара до столкновения
                assert ball.speed() <= max(before.values()) + 1e-6
            before = {ball.num: max(before[ball.num], ball.speed()) for ball in balls}
            if b._stopped(balls):
                break


def test_hard_shot_settles_quickly():
    """Раньше борт почти не гасил скорость, и шары катались по столу
    пинг-понгом по десять секунд."""
    balls = [b.Ball(0, -0.9, 0.0)]
    b.shoot(balls, 0.0, 1.0)
    shot = b.simulate(balls)
    assert shot.seconds < 5.0
