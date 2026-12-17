"""initData переживает переходы внутри мини-аппки на всех страницах.

Telegram отдаёт initData только на старте, а SDK хранит его в getter-only
свойстве WebApp.initData — присвоить туда копию нельзя. Поэтому до загрузки
SDK копия из sessionStorage кладётся в sessionStorage.initParams (оттуда SDK
сам собирает initData и initDataUnsafe). Раньше восстановление жило только в
inject(), а полноэкранные игры (inject_season) и хоккей его не получали.
"""

from app.webtheme import (
    INIT_KEEP,
    INIT_PRE,
    TG_SCRIPT,
    inject,
    inject_arena,
    inject_season,
)


def _page() -> str:
    return (
        "<!doctype html><html><head>"
        + TG_SCRIPT
        + "</head><body><h1>игра</h1></body></html>"
    )


def test_init_pre_runs_before_sdk_and_keep_after():
    html = inject(_page())
    assert html.count(INIT_PRE) == 1
    assert html.count(INIT_KEEP) == 1
    assert html.index(INIT_PRE) < html.index(TG_SCRIPT) < html.index(INIT_KEEP)
    assert html.index(INIT_KEEP) < html.index("<h1>")


def test_init_keep_does_not_assign_readonly_init_data():
    # WebApp.initData — getter без setter: присваивание молча не работает
    assert "tg.initData = " not in INIT_KEEP
    assert "initParams" in INIT_PRE
    assert "tgWebAppData" in INIT_PRE


def test_inject_season_restores_init_data():
    html = inject_season(_page())
    assert html.count(INIT_PRE) == 1
    assert html.count(INIT_KEEP) == 1
    assert html.index(INIT_PRE) < html.index(TG_SCRIPT) < html.index(INIT_KEEP)


def test_inject_arena_restores_init_data_without_season_theme():
    html = inject_arena(_page())
    assert INIT_PRE in html and INIT_KEEP in html
    assert "season-candy" not in html


def test_games_get_init_keep():
    from app.billiards_page import BILLIARDS_PAGE
    from app.hockey_page import HOCKEY_PAGE
    from app.santa_boss_page import BOSS_PAGE
    from app.steal_page import STEAL_PAGE

    for page in (BILLIARDS_PAGE, HOCKEY_PAGE, BOSS_PAGE, STEAL_PAGE):
        html = inject_arena(page) if page is HOCKEY_PAGE else inject_season(page)
        assert html.count(INIT_PRE) == 1
        assert html.count(INIT_KEEP) == 1
        assert html.index(INIT_PRE) < html.index(TG_SCRIPT) < html.index(INIT_KEEP)


def test_inject_is_idempotent():
    once = inject(_page())
    twice = inject(once)
    assert twice.count(INIT_PRE) == 1
    assert twice.count(INIT_KEEP) == 1
