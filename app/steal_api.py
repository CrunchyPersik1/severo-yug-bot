"""Ручки режима «Укради яйцо».

Отдельный роутер, чтобы не пухнувший webapp.py: правил здесь нет, только
разбор запроса и вызов StealRepo. Подпись Telegram проверяется тем же
кодом, что и в остальных мини-аппках.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse

from .config import settings
from .steal_repo import POSITIONS, StealError, StealRepo
from .steal_page import STEAL_PAGE
from .webtheme import inject_season
from .webapp import ShopError, _player, check_init_data

router = APIRouter()

# Локальный вход без Telegram: в браузере нет initData, подпись проверить
# нечем. Если задан STEAL_DEV_UID — играем за этого игрока. На проде
# переменной нет, поэтому дыры нет; в лог пишем предупреждение.
DEV_UID = int(os.getenv("STEAL_DEV_UID") or 0)
if DEV_UID:
    import logging

    logging.getLogger("severo-yug").warning(
        "STEAL_DEV_UID=%s — вход в «Укради яйцо» без подписи Telegram", DEV_UID
    )

# Подпись initData уже проверена, а ensure_player каждый раз ходит в базу
# (а пулер отвечает 1.5-2.5 с). Позиция шлётся дважды в секунду — без кеша
# это убило бы и Render, и Supabase. 60 секунд достаточно: бан всё равно
# применяется в боте, а тут максимум минута.
_USER_CACHE: dict[int, tuple[float, dict[str, Any]]] = {}
CACHE_TTL = 60.0


def _repo(request: Request) -> StealRepo:
    return request.app.state.steal


def _is_admin(user: dict[str, Any]) -> bool:
    """Админка в мини-аппке доступна тем же id, что и /admin в боте.

    Локальный вход через STEAL_DEV_UID считается админским — иначе фишки
    нельзя проверить в браузере без Telegram.
    """
    uid = int(user["id"])
    return settings.is_admin(uid) or bool(DEV_UID and uid == DEV_UID)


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


@router.get("/steal", response_class=HTMLResponse)
async def steal_page() -> HTMLResponse:
    return HTMLResponse(inject_season(STEAL_PAGE))


# Живые сокеты: user_id -> соединение. Позиции летят 15 раз в секунду,
# база в этом не участвует — как в подземелье.
SOCKETS: dict[int, WebSocket] = {}


@router.websocket("/ws/steal")
async def ws_steal(ws: WebSocket) -> None:
    await ws.accept()
    user = check_init_data(ws.query_params.get("init", ""), ws.app.state.settings.bot_token)
    if not user or not user.get("id"):
        await ws.close(code=4001)
        return
    uid = int(user["id"])
    name = str(user.get("first_name") or user.get("username") or "игрок")[:24]
    repo: StealRepo = ws.app.state.steal
    SOCKETS[uid] = ws
    try:
        while True:
            raw = await ws.receive_text()
            if len(raw) > 600:
                continue
            try:
                data = json.loads(raw)
            except ValueError:
                continue
            repo.set_pos(uid, name, data if isinstance(data, dict) else {})
            # others() намеренно исключает самого игрока. Раньше здесь искали
            # себя в этом списке, не находили и рассылали нули — поэтому все
            # «стояли на спавне», пока не придёт HTTP-обновление.
            me = POSITIONS.get(uid)
            frame = json.dumps(
                {
                    "t": "p",
                    "id": uid,
                    "x": (me or {}).get("x", 0),
                    "z": (me or {}).get("z", 0),
                    "yaw": (me or {}).get("yaw", 0),
                    "egg": (me or {}).get("egg", False),
                    "skin": (me or {}).get("skin", "classic"),
                    "outfit": (me or {}).get("outfit", "tee"),
                    "accessory": (me or {}).get("accessory", "cap"),
                },
                separators=(",", ":"),
            )
            for other, sock in list(SOCKETS.items()):
                if other == uid:
                    continue
                try:
                    await sock.send_text(frame)
                except Exception:  # noqa: BLE001
                    SOCKETS.pop(other, None)
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        pass
    finally:
        SOCKETS.pop(uid, None)
        bye = json.dumps({"t": "bye", "id": uid})
        for other, sock in list(SOCKETS.items()):
            try:
                await sock.send_text(bye)
            except Exception:  # noqa: BLE001
                SOCKETS.pop(other, None)


@router.get("/api/steal")
async def api_state(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        repo = _repo(request)
        born = await repo.hatch(int(user["id"]))
        state = await repo.state(int(user["id"]))
        state["born"] = born
        state["admin"] = _is_admin(user)
        state["admin_state"] = await repo.admin_status()
        return JSONResponse(state)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/admin")
async def api_admin(request: Request) -> JSONResponse:
    """Админ-абьюз: дорожка, спавн яйца, бусты дохода и редкости."""
    try:
        user = await _user(request)
        if not _is_admin(user):
            return JSONResponse({"error": "Недостаточно прав"}, status_code=403)
        data = await _body(request)
        result = await _repo(request).admin_action(int(user["id"]), data)
        return JSONResponse({"ok": True, "admin_state": result})
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/take")
async def api_take(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        # index — номер яйца в гнезде: вор сам выбирает, какое унести
        index = data.get("index")
        result = await _repo(request).take(
            int(user["id"]),
            int(data.get("zone") or 1),
            None if index is None else int(index),
        )
        return JSONResponse(result)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/place")
async def api_place(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        result = await _repo(request).place(
            int(user["id"]), data.get("x"), data.get("z")
        )
        return JSONResponse(result)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/drop")
async def api_drop(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).drop(
                int(user["id"]), data.get("x"), data.get("z")
            )
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/move")
async def api_move(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        name = str(user.get("first_name") or user.get("username") or "игрок")[:24]
        result = await _repo(request).move(
            int(user["id"]),
            name,
            float(data.get("x") or 0),
            float(data.get("z") or 0),
            float(data.get("yaw") or 0),
            str(data.get("skin") or ""),
            str(data.get("outfit") or ""),
            str(data.get("accessory") or ""),
            data.get("pets") or [],
        )
        return JSONResponse(result)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except (TypeError, ValueError):
        return JSONResponse({"ok": False}, status_code=400)


@router.post("/api/steal/hit")
async def api_hit(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        result = await _repo(request).hit(int(user["id"]), int(data.get("id") or 0))
        return JSONResponse(result)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/trap")
async def api_trap(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        return JSONResponse(await _repo(request).place_trap(int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/outfit")
async def api_outfit(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).set_outfit(int(user["id"]), str(data.get("id") or ""))
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/accessory")
async def api_accessory(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).set_accessory(
                int(user["id"]), str(data.get("id") or "")
            )
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/skin")
async def api_skin(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).set_skin(int(user["id"]), str(data.get("id") or ""))
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/treadmill")
async def api_treadmill(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        return JSONResponse(await _repo(request).treadmill(int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/slot")
async def api_slot(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        return JSONResponse(await _repo(request).slot(int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/withdraw")
async def api_withdraw(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        ids = data.get("ids") or []
        if not isinstance(ids, list):
            ids = []
        return JSONResponse(await _repo(request).withdraw(int(user["id"]), ids))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/mutate")
async def api_mutate(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        result = await _repo(request).mutate(int(user["id"]), int(data.get("id") or 0))
        return JSONResponse(result)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/card/sell")
async def api_sell_card(request: Request) -> JSONResponse:
    """Сдать карту с фермы скупщику за монеты фермы."""
    try:
        user = await _user(request)
        data = await _body(request)
        result = await _repo(request).sell_card(int(user["id"]), int(data.get("id") or 0))
        return JSONResponse(result)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/egg/buy")
async def api_buy_egg(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        count = int(data.get("count") or 1)
        return JSONResponse(await _repo(request).buy_eggs(int(user["id"]), count))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/egg/hatch_all")
async def api_hatch_all(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        return JSONResponse(await _repo(request).hatch_all(int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/egg/hatch_one")
async def api_hatch_one(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).hatch_one(int(user["id"]), int(data.get("id") or 0))
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/pet/equip")
async def api_equip_pet(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).equip_pet(
                int(user["id"]), int(data.get("id") or 0), bool(data.get("on", True))
            )
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/tutorial")
async def api_tutorial(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        return JSONResponse(await _repo(request).tutorial(int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)


@router.post("/api/steal/train")
async def api_train(request: Request) -> JSONResponse:
    """Стоишь на дорожке — скорость растёт сама, по чуть-чуть за такт."""
    try:
        user = await _user(request)
        return JSONResponse(await _repo(request).train(int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/pet/place")
async def api_pet_place(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).place_pet(
                int(user["id"]), int(data.get("id") or 0), int(data.get("slot") or 0)
            )
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/pet/pick")
async def api_pet_pick(request: Request) -> JSONResponse:
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).pick_pet(int(user["id"]), int(data.get("id") or 0))
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/pet/sell")
async def api_pet_sell(request: Request) -> JSONResponse:
    """Сдать пета скупщику за монеты фермы (с комиссией)."""
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).sell_pet(int(user["id"]), int(data.get("id") or 0))
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/steal/eggs/pick")
async def api_pick_world_egg(request: Request) -> JSONResponse:
    """Подобрать яйцо, которое выпало из чужих рук."""
    try:
        user = await _user(request)
        data = await _body(request)
        return JSONResponse(
            await _repo(request).pick_world_egg(int(user["id"]), int(data.get("id") or 0))
        )
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    except StealError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
