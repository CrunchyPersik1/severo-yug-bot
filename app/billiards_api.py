"""Ручки бильярда.

Роутер отдельный, как у «Укради яйцо»: правил тут нет, только разбор
запроса и вызов BilliardsRepo. Физика и деньги — на сервере, клиент лишь
рисует то, что вернулось.
"""

from __future__ import annotations

import os
import time
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from .billiards_page import BILLIARDS_PAGE
from .webtheme import inject_season
from .billiards_repo import BilliardsError, BilliardsRepo
from .webapp import ShopError, _player

router = APIRouter()

DEV_UID = int(os.getenv("BILLIARDS_DEV_UID") or 0)
if DEV_UID:
    import logging

    logging.getLogger("severo-yug").warning(
        "BILLIARDS_DEV_UID=%s — вход в бильярд без подписи Telegram", DEV_UID
    )

_USER_CACHE: dict[int, tuple[float, dict[str, Any]]] = {}
CACHE_TTL = 60.0


def _repo(request: Request) -> BilliardsRepo:
    return request.app.state.billiards


async def _body(request: Request) -> dict[str, Any]:
    try:
        data = await request.json()
    except Exception:  # noqa: BLE001
        return {}
    return data if isinstance(data, dict) else {}


async def _user(request: Request) -> dict[str, Any]:
    if DEV_UID:
        await request.app.state.db.ensure_player(DEV_UID, "dev", "Разработчик")
        return {"id": DEV_UID, "first_name": "Разработчик"}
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


def _bad(error: Exception) -> JSONResponse:
    return JSONResponse({"error": str(error)}, status_code=400)


@router.get("/billiards", response_class=HTMLResponse)
async def billiards_page() -> HTMLResponse:
    return HTMLResponse(inject_season(BILLIARDS_PAGE))


@router.post("/api/billiards/state")
async def api_state(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    body = await _body(request)
    try:
        since = int(body.get("since") or -1)
    except (TypeError, ValueError):
        since = -1
    repo = _repo(request)
    try:
        return JSONResponse(await repo.state(int(user["id"]), since))
    except BilliardsError as error:
        return _bad(error)


@router.post("/api/billiards/cards")
async def api_cards(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    return JSONResponse({"cards": await _repo(request).my_cards(int(user["id"]))})


@router.post("/api/billiards/start")
async def api_start(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    body = await _body(request)
    repo = _repo(request)
    try:
        room = await repo.start(
            int(user["id"]),
            str(user.get("first_name") or "игрок"),
            mode=str(body.get("mode") or "bot"),
            level=str(body.get("level") or "normal"),
            currency_id=str(body.get("currency") or "points"),
            bet=int(body.get("bet") or 0),
            card_id=str(body.get("card_id") or ""),
        )
    except BilliardsError as error:
        return _bad(error)
    except (TypeError, ValueError):
        return JSONResponse({"error": "Кривая ставка"}, status_code=400)
    return JSONResponse({"room": room})


@router.post("/api/billiards/tutorial")
async def api_tutorial(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    repo = _repo(request)
    try:
        room = await repo.tutorial(
            int(user["id"]), str(user.get("first_name") or "игрок")
        )
    except BilliardsError as error:
        return _bad(error)
    return JSONResponse({"room": room})


@router.post("/api/billiards/join")
async def api_join(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    body = await _body(request)
    repo = _repo(request)
    try:
        room = await repo.join(
            int(user["id"]),
            str(user.get("first_name") or "игрок"),
            int(body.get("room_id") or 0),
            currency_id=str(body.get("currency") or "points"),
            bet=int(body.get("bet") or 0),
            card_id=str(body.get("card_id") or ""),
        )
    except BilliardsError as error:
        return _bad(error)
    except (TypeError, ValueError):
        return JSONResponse({"error": "Кривой номер стола"}, status_code=400)
    return JSONResponse({"room": room})


@router.post("/api/billiards/shot")
async def api_shot(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    body = await _body(request)
    try:
        angle = float(body.get("angle") or 0.0)
        power = float(body.get("power") or 0.0)
    except (TypeError, ValueError):
        return JSONResponse({"error": "Кривой удар"}, status_code=400)
    repo = _repo(request)
    try:
        return JSONResponse(await repo.shot(int(user["id"]), angle, power))
    except BilliardsError as error:
        return _bad(error)


@router.post("/api/billiards/place")
async def api_place(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    body = await _body(request)
    repo = _repo(request)
    try:
        room = await repo.place(
            int(user["id"]), body.get("x"), body.get("y")
        )
    except BilliardsError as error:
        return _bad(error)
    except (TypeError, ValueError):
        return JSONResponse({"error": "Кривые координаты"}, status_code=400)
    return JSONResponse({"room": room})


@router.post("/api/billiards/leave")
async def api_leave(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    return JSONResponse(await _repo(request).leave(int(user["id"])))
