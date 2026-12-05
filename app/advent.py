"""Адвент-календарь: с 4 по 31 декабря каждый день по награде.

Награды получают все, догонять пропущенные дни можно — календарь не
наказывает за то, что человек не заходил. Отметки о выдаче лежат в
advent_claims, поэтому дважды один день не начислится.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

EKB = timezone(timedelta(hours=5))
START = date(2026, 12, 4)
END = date(2026, 12, 31)
TOTAL = (END - START).days + 1


def today_ekb() -> date:
    return datetime.now(timezone.utc).astimezone(EKB).date()


def day_number(moment: date | None = None) -> int:
    """Номер дня календаря: 1 — четвёртое декабря, 0 — вне окна."""
    moment = moment or today_ekb()
    if moment < START or moment > END:
        return 0
    return (moment - START).days + 1


# Награды: щедро, но с нарастанием. Индексы — номера дней 1..28.
REWARDS: dict[int, dict[str, Any]] = {
    1: {"points": 5_000},
    2: {"crystals": 10},
    3: {"cases_g": 1},
    4: {"points": 15_000},
    5: {"spins": 3},
    6: {"cases_d": 1},
    7: {"crystals": 25},
    8: {"points": 50_000},
    9: {"eggs": 1},
    10: {"spins": 5},
    11: {"cases_d": 1, "crystals": 20},
    12: {"points": 100_000},
    13: {"eggs": 2},
    14: {"spins": 10},
    15: {"crystals": 30},
    16: {"cases_d": 1},
    17: {"points": 150_000},
    18: {"cases_g": 3},
    19: {"spins": 15},
    20: {"crystals": 50},
    21: {"cases_d": 2},
    22: {"points": 250_000},
    23: {"eggs": 2, "crystals": 30},
    24: {"crystals": 100},
    25: {"points": 300_000},
    26: {"cases_d": 3, "spins": 10},
    27: {"points": 500_000, "crystals": 150},
    28: {
        "points": 1_000_000,
        "crystals": 200,
        "cases_d": 5,
        "spins": 25,
        "pets": ("mani",),
    },
}

EGG_ID = "kotos"


def reward(day: int) -> dict[str, Any]:
    return REWARDS.get(int(day), {})


def reward_text(day: int) -> str:
    """Короткая строка награды для бота и страницы."""
    item = reward(day)
    parts: list[str] = []
    if item.get("points"):
        parts.append(f"{item['points']:,} очков".replace(",", " "))
    if item.get("crystals"):
        parts.append(f"{item['crystals']} кристаллов")
    if item.get("cases_d"):
        parts.append(f"{item['cases_d']} кейс 7Д")
    if item.get("cases_g"):
        parts.append(f"{item['cases_g']} кейс 7Г")
    if item.get("spins"):
        parts.append(f"{item['spins']} круток")
    if item.get("eggs"):
        parts.append(f"{item['eggs']} яиц в инкубатор")
    for pet in item.get("pets") or ():
        parts.append("пет " + ("Мэни" if pet == "mani" else pet))
    return " · ".join(parts) if parts else "ничего"


async def grant(db: Any, user_id: int, day: int) -> None:
    item = reward(day)
    if item.get("points"):
        await db.add_points(user_id, int(item["points"]), "advent", f"Адвент, день {day}")
    if item.get("crystals"):
        await db.add_crystals(user_id, int(item["crystals"]))
    for _ in range(int(item.get("cases_g") or 0)):
        await db.add_case(user_id, "advent")
    for _ in range(int(item.get("cases_d") or 0)):
        await db.add_case(user_id, "advent_d")
    if item.get("eggs"):
        await db.add_eggs(user_id, EGG_ID, int(item["eggs"]))
    if item.get("spins"):
        await db.grant_spin_limit(user_id, today_ekb(), int(item["spins"]))
    for pet in item.get("pets") or ():
        await db.add_pet(user_id, pet, source="advent")


async def claim(db: Any, user_id: int) -> dict[str, Any]:
    """Забирает все незакрытые дни до сегодняшнего включительно."""
    today = day_number()
    if today <= 0:
        return {"ok": False, "days": [], "reason": "Календарь ещё не начался или уже кончился"}
    claimed = await db.advent_claimed(user_id)
    got: list[dict[str, Any]] = []
    for day in range(1, today + 1):
        if day in claimed:
            continue
        if not await db.advent_mark(user_id, day):
            continue
        await grant(db, user_id, day)
        got.append({"day": day, "text": reward_text(day)})
    return {
        "ok": True,
        "days": got,
        "claimed": len(claimed) + len(got),
        "total": TOTAL,
        "today": today,
    }


def state(claimed: set[int]) -> dict[str, Any]:
    today = day_number()
    days = []
    for day in range(1, TOTAL + 1):
        if day in claimed:
            status = "done"
        elif day <= today:
            status = "open"
        else:
            status = "locked"
        days.append(
            {
                "day": day,
                "date": (START + timedelta(days=day - 1)).strftime("%d.%m"),
                "status": status,
                "text": reward_text(day),
            }
        )
    return {
        "today": today,
        "total": TOTAL,
        "claimed": len([d for d in claimed if 1 <= d <= TOTAL]),
        "days": days,
        "open": len([d for d in days if d["status"] == "open"]),
    }
