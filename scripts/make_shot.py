"""Собирает локальную копию страницы /steal с заглушкой API — для скриншотов.

Не для продакшена: нужен только чтобы глазами проверить, как выглядит мир.
    python scripts/make_shot.py [файл]
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import steal  # noqa: E402
from app.steal_page import STEAL_PAGE  # noqa: E402
from app.webtheme import inject_season  # noqa: E402


def build() -> str:
    cfg = steal.config()
    state = {
        "me": {
            "id": 1,
            "name": "КРАНЧИПЕРСИК",
            "coins": 12_345_678,
            "income": 40,
            "speed": 4096,
            "level": 13,
            "next_cost": 5000,
            "max_level": steal.TREADMILL_LEVELS,
            "slots": 10,
            "slot_cost": 25000,
            "stolen": 0,
            "caught": 0,
            "best_card": None,
            "tutorial": True,
            "withdraw_left": 5,
            "carrying": None,
            "skin": "classic",
            "outfit": "suit",
            "accessory": "cap",
            "trained": 0,
            "train_rate": 5,
        },
        "cards": [],
        "eggs": [],
        "pets": [{"id": 1, "pet_id": "pig", "income": 25000, "equipped": True, "slot": 0}],
        "world_eggs": [],
        "last_supers": [],
        "world": {
            "night": False,
            "left": 0,
            "next_in": 120,
            "key": 1,
            "nests": {str(z.index): 5 for z in steal.ZONES},
            # в первой зоне — по одному яйцу каждого размера и свечения,
            # чтобы на скриншоте было видно, что модели разные
            "nest_eggs": {
                "1": [
                    {"s": "tiny", "g": "none", "x": 0},
                    {"s": "medium", "g": "gold", "x": 0},
                    {"s": "huge", "g": "diamond", "x": 0},
                    {"s": "medium", "g": "rainbow", "x": 0},
                    {"s": "huge", "g": "gold", "x": 1},
                ],
                **{
                    str(z.index): [
                        {"s": "medium", "g": "none", "x": 0} for _ in range(5)
                    ]
                    for z in steal.ZONES
                    if z.index != 1
                },
            },
            "supers": [1],
        },
        "cfg": cfg,
        "others": [],
        "admin": True,
        "admin_state": {
            "track": True,
            "income": {"mult": 8.0, "until": 0.0},
            "rare": {"mult": 20.0, "until": 0.0},
        },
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
        "const STATE = " + json.dumps(state) + ";\n"
        "const THEME = {theme: 'classic', vars: {}, particles: 'snow', "
        "season: {style: 'candy', allowed: true}};\n"
        "window.fetch = function(url){\n"
        "  const body = String(url).indexOf('/api/theme') >= 0 ? THEME : STATE;\n"
        '  return Promise.resolve({ok: true, json: () => Promise.resolve(body), '
        'text: () => Promise.resolve("")});\n'
        "};\n"
        "window.WebSocket = function(){ return {readyState: 3, send(){}, close(){}, "
        "addEventListener(){}}; };\n"
        "</script>"
    )
    page = inject_season(STEAL_PAGE.replace("<body>", "<body>" + stub, 1))
    # локальный файл не умеет абсолютные пути — подсовываем three.js рядом
    page = page.replace(
        '<script src="/static/vendor/three.min.js"></script>',
        '<script src="app/static/vendor/three.min.js"></script>',
    )
    page = page.replace(
        '<script src="https://telegram.org/js/telegram-web-app.js"></script>', ""
    )
    # после загрузки можно переставить игрока: P — глобальная лексическая связка
    spot = sys.argv[2] if len(sys.argv) > 2 else "0"
    page = page.replace(
        "</body>",
        "<script>setTimeout(function(){ var p = %s; P.x = p[0]; P.z = p[1]; "
        "CAM.yaw = p[2]; CAM.pitch = p[3]; CAM.dist = p[4]; "
        "camera.position.set(p[0], 40, p[1] - 60); }, 900);\n"
        "setTimeout(function(){ var b = document.getElementById('need');\n"
        "  if (b){ b.className = 'need on'; b.textContent = 'cam z=' + camera.position.z.toFixed(1) +\n"
        "    ' p z=' + P.z.toFixed(1) + ' x=' + P.x.toFixed(1); } }, 3000);</script></body>" % spot,
    )
    return page


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "shot.html")
    out.write_text(build(), encoding="utf-8")
    print(out)
