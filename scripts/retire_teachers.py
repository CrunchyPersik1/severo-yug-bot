"""Учителя уходят из игры: меняем их карты на очки.

Исключение — игрок с ником troxa25: у него учителя остаются.

Запуск:
    .venv/Scripts/python.exe scripts/retire_teachers.py --dry-run
    .venv/Scripts/python.exe scripts/retire_teachers.py

Строка подключения берётся из admin.local.bat, как у остальных админ-скриптов.
"""

from __future__ import annotations

import argparse
import asyncio
import pathlib
import re
import sys

import asyncpg

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.cards import CARDS_BY_ID  # noqa: E402

KEEP_USERNAME = "troxa25"
TEACHERS = [card for card in CARDS_BY_ID.values() if card.rarity == "teacher"]


def dsn() -> str:
    raw = pathlib.Path("admin.local.bat").read_text(encoding="utf-8", errors="ignore")
    match = re.search(r"(postgresql://[^\s\"]+)", raw)
    if not match:
        raise SystemExit("Не нашёл строку подключения в admin.local.bat")
    return match.group(1)


async def main(dry: bool) -> None:
    ids = [card.card_id for card in TEACHERS]
    prices = {card.card_id: int(card.points) for card in TEACHERS}
    con = await asyncpg.connect(dsn(), ssl="require", statement_cache_size=0)
    try:
        rows = await con.fetch(
            """
            select c.user_id, p.username, c.card_id, c.count
              from collection c
              join players p on p.user_id = c.user_id
             where c.card_id = any($1::text[])
            """,
            ids,
        )
        keep = [r for r in rows if (r["username"] or "").lower() == KEEP_USERNAME]
        work = [r for r in rows if (r["username"] or "").lower() != KEEP_USERNAME]
        total = sum(int(r["count"]) * prices.get(r["card_id"], 0) for r in work)
        print(f"строк с учителями: {len(rows)}, оставляем у {KEEP_USERNAME}: {len(keep)}")
        print(f"к обмену: {len(work)} строк, очков начислим: {total:,}".replace(",", " "))
        if dry:
            return
        async with con.transaction():
            per_user: dict[int, int] = {}
            for r in work:
                per_user[int(r["user_id"])] = per_user.get(int(r["user_id"]), 0) + (
                    int(r["count"]) * prices.get(r["card_id"], 0)
                )
            for user_id, points in per_user.items():
                if points:
                    await con.execute(
                        "update players set bonus_points = bonus_points + $2, "
                        "updated_at = now() where user_id = $1",
                        user_id,
                        points,
                    )
            await con.execute(
                "delete from collection where card_id = any($1::text[]) and user_id <> all($2::bigint[])",
                ids,
                [int(r["user_id"]) for r in keep] or [0],
            )
        print("готово: карты обменяны на очки")
    finally:
        await con.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.dry_run))
