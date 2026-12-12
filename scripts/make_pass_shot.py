"""Локальная копия /pass с заглушкой API — для скриншотов.

    python scripts/make_pass_shot.py tmp_shot/pass.html [theme]
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.pass_page import PASS_PAGE  # noqa: E402
from app.webtheme import inject  # noqa: E402


def build(theme: str = "classic") -> str:
    payload = {
        "season": {
            "name": "Северодэйс · 12.2026",
            "key": "2026-12",
            "theme": {"name": "Северодэйс", "title": "Каникулы", "style": "candy"},
        },
        "progress": {
            "level": 17, "xp": 1240, "into": 240, "need": 500,
            "plus": False, "premium": False,
            "claimed_free": [1, 2, 3], "claimed_plus": [], "claimed_prem": [],
        },
        "prices": {"plus": 250, "premium": 600, "upgrade": 400},
        "bonus": {"steps": 0, "claimed": 0, "left": 0, "to_next": 0, "options": []},
        "reports": [],
        "title": {"title": ""},
        "style": {"id": "candy", "name": "Карамель", "allowed": True,
                  "plus": True, "premium": False},
        "quests": [
            {"slot": 1, "title": "Сыграй 3 партии", "progress": 3, "need": 3,
             "xp": 120, "ready": True, "claimed": False, "plus": False},
            {"slot": 2, "title": "Открой 5 кейсов", "progress": 2, "need": 5,
             "xp": 150, "ready": False, "claimed": False, "plus": False},
            {"slot": 3, "title": "Победи в подземелье", "progress": 0, "need": 1,
             "xp": 200, "ready": False, "claimed": False, "plus": True},
        ],
        "rewards": [
            {"level": i, "free": {"text": "2 000 очков"}, "plus": {"text": "Кейс 7Д"},
             "premium": {"text": "Карта редкая"}} for i in range(1, 12)
        ],
    }
    stub = (
        "<script>\n"
        'window.Telegram = {WebApp: {initData: "stub", '
        'initDataUnsafe: {user: {id: 1, first_name: "Тест"}},\n'
        "  ready(){}, expand(){}, close(){}, disableVerticalSwipes(){}, setHeaderColor(){},\n"
        "  onEvent(){}, offEvent(){}, HapticFeedback: {impactOccurred(){}, "
        "notificationOccurred(){}},\n"
        '  themeParams: {}, colorScheme: "dark", viewportStableHeight: 800, '
        "isExpanded: true}};\n"
        "const PASS_STATE = " + json.dumps(payload) + ";\n"
        "const THEME = " + json.dumps({"theme": theme, "vars": {},
                                        "particles": "snow",
                                        "season": {"style": "candy",
                                                   "allowed": True}}) + ";\n"
        "window.fetch = function(url){\n"
        "  const body = String(url).indexOf('/api/theme') >= 0 ? THEME : PASS_STATE;\n"
        '  return Promise.resolve({ok: true, json: () => Promise.resolve(body), '
        'text: () => Promise.resolve("")});\n'
        "};\n"
        "</script>"
    )
    page = PASS_PAGE.replace("<body>", "<body>" + stub, 1)
    page = page.replace(
        '<script src="https://telegram.org/js/telegram-web-app.js"></script>', ""
    )
    page = inject(page)
    return page


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "tmp_shot/pass.html")
    theme = sys.argv[2] if len(sys.argv) > 2 else "classic"
    out.write_text(build(theme), encoding="utf-8")
    print(out)
