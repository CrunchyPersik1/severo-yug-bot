"""Ручки «СевероНомеров»: страница, состояние, крутка и продажа.

Правил тут нет: только проверка подписи Telegram и вызов NumbersRepo.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from .numbers_page import NUMBERS_PAGE
from .numbers_repo import NumbersError, NumbersRepo, UpgradeError
from .webapp import ShopError, _player
from .webtheme import inject

router = APIRouter()


def _repo(request: Request) -> NumbersRepo:
    return request.app.state.numbers


async def _body(request: Request) -> dict[str, Any]:
    try:
        data = await request.json()
    except Exception:  # noqa: BLE001
        return {}
    return data if isinstance(data, dict) else {}


@router.get("/numbers", response_class=HTMLResponse)
async def numbers_page() -> HTMLResponse:
    return HTMLResponse(inject(NUMBERS_PAGE))


@router.get("/api/numbers/state")
async def api_state(request: Request) -> JSONResponse:
    try:
        user = await _player(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    return JSONResponse(await _repo(request).state(int(user["id"])))


@router.post("/api/numbers/spin")
async def api_spin(request: Request) -> JSONResponse:
    try:
        user = await _player(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    try:
        return JSONResponse(await _repo(request).spin(int(user["id"])))
    except NumbersError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/numbers/sell")
async def api_sell(request: Request) -> JSONResponse:
    try:
        user = await _player(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    body = await _body(request)
    try:
        plate_id = int(body.get("id") or 0)
    except (TypeError, ValueError):
        return JSONResponse({"error": "Кривой номер"}, status_code=400)
    try:
        return JSONResponse(await _repo(request).sell(int(user["id"]), plate_id))
    except NumbersError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/numbers/sell_junk")
async def api_sell_junk(request: Request) -> JSONResponse:
    try:
        user = await _player(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    try:
        return JSONResponse(await _repo(request).sell_junk(int(user["id"])))
    except NumbersError as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/numbers/upgrade")
async def api_upgrade(request: Request) -> JSONResponse:
    try:
        user = await _player(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    body = await _body(request)
    try:
        data = await _repo(request).buy_upgrade(int(user["id"]), str(body.get("id") or ""))
        return JSONResponse(data)
    except (NumbersError, UpgradeError) as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@router.post("/api/numbers/auto")
async def api_auto(request: Request) -> JSONResponse:
    try:
        user = await _player(request)
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
    body = await _body(request)
    sell = body.get("sell") or []
    if not isinstance(sell, list):
        sell = []
    try:
        data = await _repo(request).set_auto(
            int(user["id"]), bool(body.get("enabled")), [str(item) for item in sell]
        )
        return JSONResponse(data)
    except (NumbersError, UpgradeError) as error:
        return JSONResponse({"error": str(error)}, status_code=400)
