"""Тема сезона «Карамель»: CSS-слой, доступ по пассу и раздача по страницам."""

import pathlib

from app import pass_config, pass_repo
from app.webtheme import BOOTSTRAP, POLISH, SEASON_BOOT, SEASON_CSS, inject_season

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_season_css_is_a_layer_like_gamer():
    assert "season-candy" in POLISH
    assert "season-candy" in SEASON_CSS
    # личная тема живёт на html, сезонная — на body, иначе не перебьёт
    assert "body.season-candy" in SEASON_CSS
    # купленный «Геймерский» остаётся главнее сезонного
    assert "body.season-candy:not(.theme-gamer)" in SEASON_CSS


def test_bootstrap_applies_season_from_api():
    assert "function seasonOn(" in BOOTSTRAP
    assert "seasonOn(d.season)" in BOOTSTRAP
    assert "d.season" in BOOTSTRAP


def test_games_get_only_the_season_layer():
    html = inject_season("<html><body>игра</body></html>")
    assert "season-candy" in html
    # общий слой с «Назад», шестернёй и карточками в игры не лезет
    assert "gm-marquee" not in html
    assert "__back" not in html
    assert SEASON_BOOT in html


def test_season_style_names():
    assert pass_config.style_name("candy") == "Карамель"
    assert pass_config.style_name("") == "Базовый"


def test_december_season_uses_candy():
    assert pass_config.SEASON_OVERRIDES["2026-12"]["style"] == "candy"


def test_theme_payload_has_season_block():
    from app.webapp import _theme_payload

    data = _theme_payload(1, "classic", [], False, "candy", True)
    assert data["season"] == {"style": "candy", "allowed": True}
    blocked = _theme_payload(1, "classic", [], False, "candy", False)
    assert blocked["season"]["allowed"] is False


def test_has_paid_is_a_read_only_check():
    """Доступ к теме считаем без создания строки в pass_progress."""
    src = pathlib.Path(pass_repo.__file__).read_text(encoding="utf-8")
    assert "async def has_paid" in src
    block = src[src.index("async def has_paid"):]
    block = block[: block.index("async def ", 10)]
    assert "insert" not in block
    assert "select plus, premium" in block


def test_personal_theme_hidden_from_picker():
    """«Геймерский» не предлагается тем, у кого его нет."""
    from app.webapp import HUB_PAGE

    assert "!th.personal || th.owned" in HUB_PAGE
