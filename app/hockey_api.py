"""Ручки и живой сокет СЮ-Хоккея.

Правил здесь нет: только проверка подписи Telegram и вызов HockeyRepo.
Физику считает сервер, клиент шлёт целевую позицию ракетки.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse

from .hockey_page import HOCKEY_PAGE
from .hockey_repo import HockeyError, HockeyRepo
from .webapp import ShopError, _player, check_init_data
from .webtheme import inject_arena

router = APIRouter()

DEV_UID = int(os.getenv("HOCKEY_DEV_UID") or 0)
if DEV_UID:
    import logging

    logging.getLogger("severo-yug").warning(
        "HOCKEY_DEV_UID=%s — вход в хоккей без подписи Telegram", DEV_UID
    )

_USER_CACHE: dict[int, tuple[float, dict[str, Any]]] = {}
CACHE_TTL = 60.0


def _repo(request: Request) -> HockeyRepo:
    return request.app.state.hockey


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


async def _auth(request: Request) -> dict[str, Any] | JSONResponse:
    try:
        return await _user(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)


def _bad(error: Exception) -> JSONResponse:
    return JSONResponse({"error": str(error)}, status_code=400)


@router.get("/hockey", response_class=HTMLResponse)
async def hockey_page() -> HTMLResponse:
    # Сезонные темы на арену не действуют: у хоккея фиксированный зимний стиль.
    # Но экономный режим и восстановление initData после перехода из хаба нужны.
    return HTMLResponse(inject_arena(HOCKEY_PAGE))


@router.post("/api/hockey/state")
async def api_state(request: Request) -> JSONResponse:
    user = await _auth(request)
    if isinstance(user, JSONResponse):
        return user
    return JSONResponse(await _repo(request).state(int(user["id"])))


@router.post("/api/hockey/cards")
async def api_cards(request: Request) -> JSONResponse:
    user = await _auth(request)
    if isinstance(user, JSONResponse):
        return user
    return JSONResponse({"cards": await _repo(request).my_cards(int(user["id"]))})


@router.post("/api/hockey/card")
async def api_card(request: Request) -> JSONResponse:
    user = await _auth(request)
    if isinstance(user, JSONResponse):
        return user
    body = await _body(request)
    try:
        card_id = await _repo(request).select_card(
            int(user["id"]), str(body.get("card_id") or "")
        )
    except HockeyError as error:
        return _bad(error)
    return JSONResponse({"ok": True, "card": card_id})


@router.post("/api/hockey/start")
async def api_start(request: Request) -> JSONResponse:
    user = await _auth(request)
    if isinstance(user, JSONResponse):
        return user
    body = await _body(request)
    try:
        room = await _repo(request).start(
            int(user["id"]),
            str(user.get("first_name") or "игрок"),
            mode=str(body.get("mode") or "bot"),
            card_id=str(body.get("card_id") or ""),
        )
    except HockeyError as error:
        return _bad(error)
    return JSONResponse({"room": room})


@router.post("/api/hockey/match")
async def api_match(request: Request) -> JSONResponse:
    user = await _auth(request)
    if isinstance(user, JSONResponse):
        return user
    body = await _body(request)
    try:
        room = await _repo(request).match(
            int(user["id"]),
            str(user.get("first_name") or "игрок"),
            card_id=str(body.get("card_id") or ""),
        )
    except HockeyError as error:
        return _bad(error)
    return JSONResponse({"room": room})


@router.post("/api/hockey/join")
async def api_join(request: Request) -> JSONResponse:
    user = await _auth(request)
    if isinstance(user, JSONResponse):
        return user
    body = await _body(request)
    try:
        room_id = int(body.get("room_id") or 0)
        room = await _repo(request).join(
            int(user["id"]),
            str(user.get("first_name") or "игрок"),
            room_id,
            card_id=str(body.get("card_id") or ""),
        )
    except HockeyError as error:
        return _bad(error)
    except (TypeError, ValueError):
        return JSONResponse({"error": "Кривой номер комнаты"}, status_code=400)
    return JSONResponse({"room": room})


@router.post("/api/hockey/leave")
async def api_leave(request: Request) -> JSONResponse:
    user = await _auth(request)
    if isinstance(user, JSONResponse):
        return user
    return JSONResponse(await _repo(request).leave(int(user["id"])))


@router.post("/api/hockey/top")
async def api_top(request: Request) -> JSONResponse:
    user = await _auth(request)
    if isinstance(user, JSONResponse):
        return user
    return JSONResponse({"top": await _repo(request).leaderboard(20)})


@router.websocket("/ws/hockey")
async def ws_hockey(ws: WebSocket) -> None:
    await ws.accept()
    if DEV_UID:
        user = {"id": DEV_UID, "first_name": "Разработчик"}
    else:
        user = check_init_data(
            ws.query_params.get("init", ""), ws.app.state.settings.bot_token
        )
    if not user or not user.get("id"):
        await ws.close(code=4001)
        return

    uid = int(user["id"])
    repo: HockeyRepo = ws.app.state.hockey
    repo.attach(uid, ws)
    try:
        await ws.send_json({"t": "hello", "id": uid})
        while True:
            raw = await ws.receive_text()
            if len(raw) > 800:
                continue
            try:
                data = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            kind = data.get("t")
            if kind == "join":
                room = repo.room_for(uid)
                if room is not None:
                    repo.attach(uid, ws)
                    await repo.broadcast(room)
            elif kind == "paddle":
                await repo.set_target(uid, data.get("x"), data.get("y"))
            elif kind == "leave":
                await repo.leave(uid)
                await ws.send_json({"t": "left"})
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001 - сокет не должен ронять сервис
        pass
    finally:
        repo.detach(uid)
