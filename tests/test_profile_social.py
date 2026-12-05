"""Подписки, значки и онлайн в профиле."""

from __future__ import annotations

from app import webapp


def test_achievements_are_computed_from_stats():
    got = webapp._achievements(
        {"wins": 10, "unique_cards": 12, "bonus_points": 0}, level=5
    )
    names = {item["title"]: item["got"] for item in got}
    assert names["Первая победа"] is True
    assert names["10 побед"] is True
    assert names["10 карт"] is True
    assert names["100 побед"] is False
    assert names["Миллион очков"] is False


def test_achievements_for_veteran():
    got = webapp._achievements(
        {"wins": 500, "unique_cards": 60, "bonus_points": 2_000_000}, level=60
    )
    assert all(item["got"] for item in got)


def test_profile_has_social_ui():
    page = webapp.HUB_PAGE
    assert "/api/follow" in page
    assert 'id="profFollow"' in page
    assert "Подписаться" in page
    assert "подписчиков" in page
    # кнопку подарка убрали до лучших времён
    assert 'id="profGift"' not in page
