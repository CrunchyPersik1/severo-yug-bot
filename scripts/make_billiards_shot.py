"""Локальная копия страницы /billiards с заглушкой API — для скриншотов.

    python scripts/make_billiards_shot.py shot.html [screen]

screen: game (по умолчанию), menu, bet, rooms, res, tut.
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import billiards  # noqa: E402
from app.billiards_page import BILLIARDS_PAGE  # noqa: E402


def room_payload() -> dict:
    """Стол после разбития: так на скриншоте видно настоящую партию."""
    balls = billiards.new_rack()
    billiards.shoot(balls, 0.02, 0.92)
    billiards.simulate(balls)
    # добиваем пару шаров, чтобы счёт был живой
    for _ in range(3):
        billiards.shoot(balls, 0.4, 0.6)
        billiards.simulate(balls)
    seats = [
        {"id": 1, "name": "КРАНЧИПЕРСИК", "bot": False, "me": True, "bet_kind": "points",
         "bet": 5000, "card_id": None, "card_value": 0, "potted": 3, "shots": 4,
         "payout": 0, "outcome": "", "cards_back": 0, "group": "solid"},
        {"id": -1, "name": "Бот · Обычный", "bot": True, "me": False, "bet_kind": "none",
         "bet": 0, "card_id": None, "card_value": 0, "potted": 2, "shots": 3,
         "payout": 0, "outcome": "", "cards_back": 0, "group": "stripe"},
    ]
    return {
        "id": 701,
        "kind": "bot",
        "level": "normal",
        "status": "play",
        "turn": 0,
        "shots": 7,
        "shot_id": 7,
        "max_shots": billiards.MAX_SHOTS,
        "winner": -1,
        "ball_in_hand": -1,
        "my_seat": 0,
        "my_turn": True,
        "seats": seats,
        "balls": [[b.num, round(b.x, 4), round(b.y, 4), b.potted] for b in balls],
        "last": None,
    }


def state_payload(with_room: bool) -> dict:
    return {
        "room": room_payload() if with_room else None,
        "rooms": [
            {"id": 702, "host": "СЕВЕРНЫЙ", "bet_kind": "points", "bet": 1000,
             "card_id": None, "card_value": 0},
            {"id": 703, "host": "ЛЕДЯНОЙ", "bet_kind": "gems", "bet": 25,
             "card_id": None, "card_value": 0},
            {"id": 704, "host": "ТАМЕРЛАН", "bet_kind": "card", "bet": 0,
             "card_id": "k1", "card_value": 45000},
        ],
        "points": 1_284_500,
        "gems": 340,
        "config": billiards.config(),
    }


CARDS = [
    {"card_id": "k1", "name": "Тамерлан", "rarity": "legendary", "value": 45000, "count": 2},
    {"card_id": "k2", "name": "Северный ветер", "rarity": "epic", "value": 12000, "count": 1},
    {"card_id": "k3", "name": "Ледяной страж", "rarity": "rare", "value": 3200, "count": 4},
]


def build(screen: str = "game") -> str:
    with_room = screen in ("game", "tut", "res")
    stub = (
        "<script>\n"
        'try { localStorage.setItem("bl_land", "0"); } catch(e){}\n'
        'window.Telegram = {WebApp: {initData: "stub", '
        'initDataUnsafe: {user: {id: 1, first_name: "Тест"}},\n'
        "  ready(){}, expand(){}, close(){}, setHeaderColor(){}, onEvent(){},\n"
        "  isVersionAtLeast(){ return false; }, HapticFeedback: {impactOccurred(){}} }};\n"
        "const STATE = " + json.dumps(state_payload(with_room)) + ";\n"
        "const CARDS = " + json.dumps(CARDS) + ";\n"
        "window.fetch = function(url){\n"
        '  if (String(url).indexOf("cards") >= 0)\n'
        '    return Promise.resolve({ok: true, json: () => Promise.resolve({cards: CARDS})});\n'
        '  return Promise.resolve({ok: true, json: () => Promise.resolve(STATE)});\n'
        "};\n"
        "</script>"
    )
    page = BILLIARDS_PAGE.replace("<body>", "<body>" + stub, 1)
    page = page.replace(
        '<script src="https://telegram.org/js/telegram-web-app.js"></script>', ""
    )
    # экран и прицел выставляем после старта страницы
    extra = ""
    if screen == "menu":
        extra = "show('menu');"
    elif screen == "bet":
        extra = "S.points = 1284500; S.gems = 340; S.cards = CARDS; openBet('bot');"
    elif screen == "rooms":
        extra = "S.points = 1284500; show('roomscr');"
    elif screen == "res":
        extra = ("setTimeout(function(){ var r = S.room; r.status = 'done'; r.winner = 0;"
                 " r.seats[0].payout = 15500; r.seats[0].outcome = 'win';"
                 " showResult(r); }, 700);")
    elif screen == "tut":
        extra = "S.tutStep = 0; renderTut();"
    if extra:
        page = page.replace(
            "</body>",
            "<script>setTimeout(function(){ try{" + extra + "}catch(e){console.log(e);} }, 500);"
            "</script></body>",
        )
    return page


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "shot_billiards.html")
    screen = sys.argv[2] if len(sys.argv) > 2 else "game"
    out.write_text(build(screen), encoding="utf-8")
    print(out)
