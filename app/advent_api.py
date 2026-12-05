"""Ручки адвент-календаря: страница, состояние и получение наград."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from . import advent
from .advent_page import ADVENT_PAGE
from .webapp import ShopError, _player

router = APIRouter()


@router.get("/advent", response_class=HTMLResponse)
async def advent_page() -> HTMLResponse:
    return HTMLResponse(ADVENT_PAGE)


@router.get("/api/advent")
async def api_advent(request: Request) -> JSONResponse:
    try:
        user = await _player(request)
        claimed = await request.app.state.db.advent_claimed(int(user["id"]))
        return JSONResponse(advent.state(claimed))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)


@router.post("/api/advent/claim")
async def api_claim(request: Request) -> JSONResponse:
    try:
        user = await _player(request)
        return JSONResponse(await advent.claim(request.app.state.db, int(user["id"])))
    except ShopError as error:
        return JSONResponse({"error": str(error)}, status_code=401)
