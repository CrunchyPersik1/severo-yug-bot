"""Собирает локальную копию /boss с заглушкой API — для скриншотов.

    python scripts/make_boss_shot.py tmp_shot/boss.html [dash]

`dash` — через сколько секунд после старта принудительно начать замах босса,
чтобы на скриншоте попал телеграф-коридор.
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import santa_boss  # noqa: E402
from app.santa_boss_page import BOSS_PAGE  # noqa: E402


def build(dash_at: float | None = None) -> str:
    room = {
        "id": 1,
        "level": "easy",
        "title": "Обычный",
        "hp": santa_boss.BOSS_HP_BASE,
        "max_hp": santa_boss.BOSS_HP_BASE,
        # в бою сервер отдаёт список игроков с позициями, а не число
        "players": [
            {"id": 1, "name": "Тест", "x": 0.0, "z": 220.0},
            {"id": 2, "name": "Маша", "x": 140.0, "z": 120.0},
            {"id": 3, "name": "Гриша", "x": -160.0, "z": 40.0},
        ],
        "max": santa_boss.MAX_PLAYERS,
        "status": "fight",
    }
    state = {"cfg": santa_boss.config(), "rooms": [], "room": dict(room)}
    solo = dict(room)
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
        "const SOLO = " + json.dumps(solo) + ";\n"
        "window.fetch = function(path){\n"
        "  const body = String(path).indexOf('solo') >= 0 ? SOLO : STATE;\n"
        '  return Promise.resolve({ok: true, json: () => Promise.resolve(body), '
        'text: () => Promise.resolve("")});\n'
        "};\n"
        "window.WebSocket = function(){ return {readyState: 3, send(){}, close(){}, "
        "addEventListener(){}}; };\n"
        "</script>"
    )
    page = BOSS_PAGE.replace("<body>", "<body>" + stub, 1)
    page = page.replace(
        '<script src="https://telegram.org/js/telegram-web-app.js"></script>', ""
    )
    tail = [
        "<script>setTimeout(function(){ var v = document.getElementById('vn');"
        " if (v) v.style.display = 'none'; start('solo', 'easy'); }, 120);"
    ]
    if dash_at is not None:
        tail.append(
            "setTimeout(function(){ try { startWindup(); } catch(e){} }, %d);"
            % int(dash_at * 1000)
        )
    tail.append("</script>")
    page = page.replace("</body>", "".join(tail) + "</body>")
    return page


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "tmp_shot/boss.html")
    dash = float(sys.argv[2]) if len(sys.argv) > 2 else None
    out.write_text(build(dash), encoding="utf-8")
    print(out)
