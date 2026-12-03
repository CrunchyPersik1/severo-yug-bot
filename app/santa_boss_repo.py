"""Комнаты секретного босса: кто в бою, сколько у него хп и кому что дали.

Босс живёт в памяти процесса — как арены подземелья. В базу пишем только
выданные награды, чтобы нельзя было получить кейс дважды за день.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from . import santa_boss
from .gacha import day_key


class BossError(Exception):
    """Понятная игроку ошибка режима."""


@dataclass
class Room:
    id: int
    level_id: str
    hp: int
    max_hp: int
    status: str = "fight"          # fight | win
    created: float = field(default_factory=time.time)
    players: dict[int, dict[str, Any]] = field(default_factory=dict)

    def view(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "level": self.level_id,
            "title": santa_boss.level(self.level_id).title,
            "hp": max(0, self.hp),
            "max_hp": self.max_hp,
            "status": self.status,
            "players": [
                {
                    "id": pid,
                    "name": item["name"],
                    "x": item["x"],
                    "z": item["z"],
                }
                for pid, item in self.players.items()
            ],
        }


ROOMS: dict[int, Room] = {}
NEXT_ID = [1000]
LAST_HIT: dict[int, float] = {}
ROOM_OF: dict[int, int] = {}


class SantaBossRepo:
    def __init__(self, db: Any) -> None:
        self.db = db

    @property
    def pool(self) -> Any:
        return self.db.pool

    # ------------------------------------------------------------------ #
    # Комнаты
    # ------------------------------------------------------------------ #

    def rooms(self) -> list[dict[str, Any]]:
        out = []
        for room in sorted(ROOMS.values(), key=lambda r: r.created):
            if room.status != "fight":
                continue
            out.append(
                {
                    "id": room.id,
                    "level": room.level_id,
                    "title": santa_boss.level(room.level_id).title,
                    "hp": max(0, room.hp),
                    "max_hp": room.max_hp,
                    "players": len(room.players),
                    "max": santa_boss.MAX_PLAYERS,
                }
            )
        return out

    def _attach(self, user_id: int, name: str, room: Room) -> dict[str, Any]:
        if len(room.players) >= santa_boss.MAX_PLAYERS:
            raise BossError("В комнате уже полно народу")
        room.players[int(user_id)] = {
            "name": name,
            "x": 0.0,
            "z": 6.0,
            "at": time.time(),
        }
        ROOM_OF[int(user_id)] = room.id
        # хп пересчитываем под размер команды
        base = santa_boss.level(room.level_id).hp
        room.max_hp = santa_boss.team_hp(base, len(room.players))
        room.hp = min(room.hp, room.max_hp)
        return room.view()

    def create(self, user_id: int, name: str, level_id: str) -> dict[str, Any]:
        item = santa_boss.level(level_id)
        NEXT_ID[0] += 1
        room = Room(id=NEXT_ID[0], level_id=item.id, hp=item.hp, max_hp=item.hp)
        ROOMS[room.id] = room
        return self._attach(user_id, name, room)

    def join(self, user_id: int, name: str, room_id: int) -> dict[str, Any]:
        room = ROOMS.get(int(room_id))
        if room is None or room.status != "fight":
            raise BossError("Комната уже закрылась")
        return self._attach(user_id, name, room)

    def solo(self, user_id: int, name: str, level_id: str) -> dict[str, Any]:
        return self.create(user_id, name, level_id)

    def leave(self, user_id: int) -> dict[str, Any]:
        rid = ROOM_OF.pop(int(user_id), None)
        if rid is None:
            return {"ok": True}
        room = ROOMS.get(rid)
        if room is not None:
            room.players.pop(int(user_id), None)
            if not room.players:
                ROOMS.pop(rid, None)
        return {"ok": True}

    def move(self, user_id: int, x: float, z: float) -> dict[str, Any]:
        rid = ROOM_OF.get(int(user_id))
        room = ROOMS.get(rid) if rid else None
        if room is None or int(user_id) not in room.players:
            return {"ok": False}
        try:
            room.players[int(user_id)]["x"] = float(x)
            room.players[int(user_id)]["z"] = float(z)
        except (TypeError, ValueError):
            return {"ok": False}
        return {"ok": True}

    def state(self, user_id: int) -> dict[str, Any]:
        rid = ROOM_OF.get(int(user_id))
        room = ROOMS.get(rid) if rid else None
        if room is None:
            return {"room": None, "rooms": self.rooms(), "cfg": santa_boss.config()}
        return {"room": room.view(), "rooms": self.rooms(), "cfg": santa_boss.config()}

    # ------------------------------------------------------------------ #
    # Урон и награда
    # ------------------------------------------------------------------ #

    async def hit(self, user_id: int, damage: int | None = None) -> dict[str, Any]:
        rid = ROOM_OF.get(int(user_id))
        room = ROOMS.get(rid) if rid else None
        if room is None or room.status != "fight":
            raise BossError("Ты не в бою")
        now = time.time()
        if now - LAST_HIT.get(int(user_id), 0.0) < santa_boss.HIT_COOLDOWN:
            raise BossError("Слишком часто")
        LAST_HIT[int(user_id)] = now
        # больше урона, чем даёт лук, принять нельзя
        dmg = santa_boss.BOW_DAMAGE
        if damage is not None:
            dmg = max(1, min(santa_boss.BOW_DAMAGE, int(damage)))
        room.hp -= dmg
        if room.hp <= 0:
            room.hp = 0
            room.status = "win"
            rewards = await self._finish(room)
            return {"ok": True, "hp": 0, "status": "win", "rewards": rewards}
        return {"ok": True, "hp": room.hp, "status": "fight"}

    async def _finish(self, room: Room) -> dict[int, str]:
        """Раздаёт награды всем, кто был в комнате, один раз в сутки."""
        item = santa_boss.level(room.level_id)
        today = day_key()
        out: dict[int, str] = {}
        for pid in list(room.players):
            if not await self._claim(pid, item.id, today):
                out[pid] = "уже получал сегодня"
                continue
            out[pid] = await self._grant(pid, item)
        return out

    async def _claim(self, user_id: int, level_id: str, today: Any) -> bool:
        async with self.pool.acquire() as con:
            row = await con.fetchrow(
                "insert into boss_rewards (user_id, level_id, day) "
                "values ($1, $2, $3) on conflict do nothing returning 1",
                int(user_id),
                str(level_id),
                today,
            )
        return row is not None

    async def _grant(self, user_id: int, item: santa_boss.Level) -> str:
        if item.points:
            await self.db.add_points(user_id, item.points, "boss", item.title)
        if item.crystals:
            await self.db.add_crystals(user_id, item.crystals)
        if item.cases_g:
            for _ in range(item.cases_g):
                await self.db.add_case(user_id, "boss")
        if item.cases_d:
            for _ in range(item.cases_d):
                await self.db.add_case(user_id, "boss_d")
        if item.eggs:
            await self.db.add_eggs(user_id, "kotos", item.eggs)
        if item.spins:
            await self.db.grant_spin_limit(user_id, day_key(), item.spins)
        for pet_id in item.pets:
            await self.db.add_pet(user_id, pet_id, source="boss")
        return santa_boss.reward_text(item)
