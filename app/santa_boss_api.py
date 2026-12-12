"""Ручки секретного босса «Санта Егор».

Комнаты и хп — в памяти, в базу пишем только выданные награды.
Подпись Telegram та же, что у остальных мини-аппок.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from .santa_boss_page import BOSS_PAGE
from .webtheme import inject_season
from .santa_boss_repo import BossError, SantaBossRepo
from .webapp import ShopError, _player

router = APIRouter()

_USER_CACHE: dict[int, tuple[float, dict[str, Any]]] = {}
CACHE_TTL = 60.0


def _repo(request: Request) -> SantaBossRepo:
    return request.app.state.santa_boss


async def _body(request: Request) -> dict[str, Any]:
    try:
        data = await request.json()
    except Exception:  # noqa: BLE001
        return {}
    return data if isinstance(data, dict) else {}


async def _user(request: Request) -> dict[str, Any]:
    raw = request.headers.get("X-Telegram-Init-Data", "")
    key = hash(raw)
    now = time.time()
    hit = _USER_CACHE.get(key)
    if hit is not None and now - hit[0] < CACHE_TTL:
        return hit[1]
    user = await _player(request)
    if len(_USER_CACHE) > 512:
        _USER_CACHE.clear()
    _USER_CACHE[key] = (now, user)
    return user


def _name(user: dict[str, Any]) -> str:
    return str(user.get("first_name") or user.get("username") or "игрок")[:24]


@router.get("/boss", response_class=HTMLResponse)
async def boss_page() -> HTMLResponse:
    return HTMLResponse(inject_season(BOSS_PAGE))


@router.get("/api/boss")
async def api_state(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        return JSONResponse(_repo(request).state(int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)


@router.post("/api/boss/create")
async def api_create(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            _repo(request).create(
                int(user["id"]), _name(user), str(data.get("level") or "easy")
            )
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except BossError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/boss/join")
async def api_join(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            _repo(request).join(int(user["id"]), _name(user), int(data.get("id") or 0))
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except BossError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/boss/solo")
async def api_solo(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            _repo(request).solo(
                int(user["id"]), _name(user), str(data.get("level") or "easy")
            )
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except BossError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/boss/leave")
async def api_leave(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        return JSONResponse(_repo(request).leave(int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)


@router.post("/api/boss/pos")
async def api_pos(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            _repo(request).move(
                int(user["id"]), float(data.get("x") or 0), float(data.get("z") or 0)
            )
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except (TypeError, ValueError):
        return JSONResponse({"ok": False}, status_code=400)


@router.post("/api/boss/hit")
async def api_hit(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        damage = data.get("damage")
        return JSONResponse(
            await _repo(request).hit(
                int(user["id"]), int(damage) if damage is not None else None
            )
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except BossError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
