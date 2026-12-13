"""СЮ-Хоккей: физика, боты и ELO без базы и сервера."""

from __future__ import annotations

import math
import random

from app import hockey as h


def test_paddle_cannot_cross_center_line():
    assert h.clamp_target(0, 0.4, 0.9) == (-0.091, 0.509)
    assert h.clamp_target(1, -0.4, -0.9) == (0.091, -0.509)


def test_direct_shot_scores_and_freezes():
    world = h.new_world(1, random.Random(1))
    world.freeze = 0
    world.paddles[0].x = world.paddles[0].tx = -0.90
    world.paddles[0].y = world.paddles[0].ty = 0.50
    world.puck.x = -0.80
    world.puck.y = 0.0
    world.puck.vx = -2.0
    world.puck.vy = 0.0
    scorer = -1
    for _ in range(30):
        scorer = h.step(world, rng=random.Random(2))
        if scorer >= 0:
            break
    assert scorer == 1
    assert world.score == [0, 1]
    assert world.freeze > 0
    assert world.last_goal and world.last_goal["by"] == 1


def test_puck_outside_goal_mouth_bounces_off_board():
    world = h.new_world(1, random.Random(3))
    world.freeze = 0
    world.paddles[0].x = world.paddles[0].tx = -0.90
    world.paddles[0].y = world.paddles[0].ty = -0.50
    world.puck.x = -0.80
    world.puck.y = 0.45
    world.puck.vx = -2.0
    world.puck.vy = 0.0
    scorer = -1
    for _ in range(30):
        scorer = h.step(world, rng=random.Random(4))
        if scorer >= 0:
            break
    assert scorer == -1
    assert world.score == [0, 0]
    assert world.puck.vx > 0


def test_moving_paddle_hits_harder_than_standing():
    def hit(target_x: float) -> float:
        world = h.new_world(0, random.Random(5))
        world.freeze = 0
        world.puck.x = -0.28
        world.puck.y = 0.0
        world.puck.vx = -0.2
        world.puck.vy = 0.0
        pad = world.paddles[0]
        pad.x = pad.tx = -0.48
        pad.y = pad.ty = 0.0
        pad.tx = target_x
        best = 0.0
        for _ in range(12):
            h.step(world, rng=random.Random(6))
            best = max(best, math.hypot(world.puck.vx, world.puck.vy))
        return best

    assert hit(-0.30) > hit(-0.48) + 0.3


def test_sweep_collision_hits_when_endpoints_are_far_from_puck():
    world = h.new_world(0, random.Random(9))
    world.freeze = 0
    puck = world.puck
    puck.x, puck.y = 0.0, 0.0
    puck.vx, puck.vy = 0.0, 0.0
    hit = h._hit_paddle(puck, world.paddles[0], -0.30, 0.0, 0.30, 0.0, 5.0, 0.0)
    assert hit is True
    assert math.hypot(puck.vx, puck.vy) > 0.5


def test_server_tick_is_fast_enough():
    assert h.TICK <= 1 / 50


def test_bot_gets_harder_with_elo():
    low = h.bot_for_elo(0)
    high = h.bot_for_elo(12_000)
    assert high["elo"] > low["elo"]
    assert high["error"] < low["error"]
    assert high["react"] <= low["react"]
    assert high["speed"] >= low["speed"]


def test_bot_target_stays_on_its_half():
    world = h.new_world(0, random.Random(7))
    for elo in (0, 1500, 12_000):
        level = h.bot_for_elo(elo)
        for _ in range(20):
            x, y = h.bot_target(world, 1, level, random.Random(8))
            assert x >= h.PAD_R
            assert abs(y) <= h.HALF_H - h.PAD_R


def test_fast_clean_win_gives_more_elo_than_slow_win():
    fast = h.elo_delta(0, 0, True, 3, 0, 30)
    slow = h.elo_delta(0, 0, True, 3, 2, 240)
    assert fast > slow > 0


def test_close_loss_is_softer_than_blowout():
    close = h.elo_delta(500, 500, False, 2, 3, 90)
    blow = h.elo_delta(500, 500, False, 0, 3, 90)
    assert close < 0 and blow < 0
    assert abs(close) < abs(blow)


def test_quit_penalty_is_harder_than_normal_loss():
    normal = h.elo_delta(500, 500, False, 0, 1, 30)
    quit = h.elo_delta(500, 500, False, 0, 1, 30, quit=True)
    assert quit < normal < 0


def test_underdog_win_is_worth_more():
    underdog = h.elo_delta(0, 600, True, 3, 1, 70)
    favourite = h.elo_delta(600, 0, True, 3, 1, 70)
    assert underdog > favourite


def test_rewards_are_cumulative_by_peak():
    got = h.rewards_upto(320)
    assert {item["elo"] for item in got} == {100, 300}
    assert h.rewards_upto(99) == []
