"""СЮ-Хоккей: чистая физика, правила матча, боты и ELO.

Никакой базы и HTTP — только то, что можно проверить тестами. Комнаты и
соединения живут в `hockey_repo.py`, ручки в `hockey_api.py`, отрисовка в
`hockey_page.py`.

Поле условное: x от -1 до 1, y от -0.6 до 0.6. Ворота слева и справа по
центру. Своя ракетка не может переходить на чужую половину — это режет и
на сервере, и на клиенте, но сервер всё равно считает последним.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

# --------------------------------------------------------------------------- #
# Конфигурация арены
# --------------------------------------------------------------------------- #

HALF_W = 1.0
HALF_H = 0.6
W = HALF_W * 2
H = HALF_H * 2

PAD_R = 0.085
PUCK_R = 0.042
GOAL_HALF = 0.19          # половина ширины ворот по y
WALL_BOUNCE = 0.92
PAD_BOUNCE = 1.06
PUCK_DRAG = 0.997
MAX_PUCK_SPEED = 3.6
# Ракетка игрока почти «приклеена» к пальцу: сервер всё равно проверяет
# границы, но не заставляет её медленно догонять точку касания.
PADDLE_SPEED = 10.0
BOT_PADDLE_SPEED = 3.1     # боты не имеются lightning-fast, сложность — в предсказании
HIT_TOLERANCE = 0.012      # прощаем неточное попадание пальцем
TICK = 1 / 60
SUBSTEPS = 4
WIN_SCORE = 3
GOAL_FREEZE = 0.85         # секунды на «вбрасывание» после гола
MATCH_LIMIT = 8 * 60       # страховка от вечного матча

BOT_LEVELS: tuple[dict[str, Any], ...] = (
    {"id": "kitten", "name": "Котёнок", "elo": -250, "speed": 0.78,
     "error": 0.30, "react": 13, "aggro": 0.45},
    {"id": "rookie", "name": "Новичок", "elo": 0, "speed": 0.92,
     "error": 0.20, "react": 9, "aggro": 0.62},
    {"id": "pro", "name": "Профи", "elo": 250, "speed": 1.0,
     "error": 0.11, "react": 6, "aggro": 0.82},
    {"id": "master", "name": "Мастер", "elo": 650, "speed": 1.08,
     "error": 0.06, "react": 4, "aggro": 0.98},
    {"id": "legend", "name": "Легенда", "elo": 1500, "speed": 1.18,
     "error": 0.022, "react": 2, "aggro": 1.12},
)

# Пороги наград считаем по пику ELO, а не по текущему значению: проиграл
# несколько матчей — уже открытое не забираем обратно.
REWARDS: tuple[dict[str, Any], ...] = (
    {"elo": 100, "kind": "gems", "value": 5, "title": "5 гемов"},
    {"elo": 300, "kind": "theme", "value": "hockey_ice",
     "title": "Стиль «Хоккейный лёд»"},
    {"elo": 750, "kind": "gems", "value": 25, "title": "25 гемов"},
    {"elo": 1500, "kind": "frame", "value": "hockey_silver",
     "title": "Рамка профиля «Серебряная шайба»"},
    {"elo": 3000, "kind": "theme", "value": "hockey_aurora",
     "title": "Стиль «Северное сияние»"},
    {"elo": 6000, "kind": "gems", "value": 100, "title": "100 гемов"},
    {"elo": 12000, "kind": "frame", "value": "hockey_gold",
     "title": "Рамка профиля «Золотая шайба»"},
)

BOT_NAMES: tuple[str, ...] = (
    "Артём", "Марк", "Данил", "Илья", "Кирилл", "Никита", "Егор", "Матвей",
    "Тимур", "Руслан", "Алекс", "Саша", "Женя", "Лёша", "Петя", "Вадим",
    "Марина", "Алина", "Соня", "Настя", "Полина", "Вика", "Лиза", "Даша",
)


# --------------------------------------------------------------------------- #
# Модель
# --------------------------------------------------------------------------- #


@dataclass
class Paddle:
    x: float
    y: float
    tx: float
    ty: float
    vx: float = 0.0
    vy: float = 0.0
    speed: float = PADDLE_SPEED

    def view(self) -> list[float]:
        return [round(self.x, 4), round(self.y, 4), round(self.vx, 3), round(self.vy, 3)]


@dataclass
class Puck:
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0

    def view(self) -> list[float]:
        return [round(self.x, 4), round(self.y, 4), round(self.vx, 3), round(self.vy, 3)]


@dataclass
class World:
    puck: Puck = field(default_factory=Puck)
    paddles: list[Paddle] = field(default_factory=list)
    score: list[int] = field(default_factory=lambda: [0, 0])
    ticks: int = 0
    freeze: int = 0                 # пока идёт вбрасывание после гола
    goals: list[dict[str, Any]] = field(default_factory=list)
    last_goal: dict[str, Any] | None = None
    shake: float = 0.0

    def view(self) -> dict[str, Any]:
        return {
            "puck": self.puck.view(),
            "paddles": [p.view() for p in self.paddles],
            "score": list(self.score),
            "ticks": self.ticks,
            "freeze": round(self.freeze, 3),
            "shake": round(self.shake, 3),
            "goal": self.last_goal,
        }


def new_world(side: int = 0, rng: random.Random | None = None) -> World:
    """Стартовые позиции. `side` — кому направлен первый удар (0 слева, 1 справа)."""
    rng = rng or random.Random()
    world = World(
        paddles=[
            Paddle(-HALF_W + PAD_R + 0.05, 0.0, -HALF_W + PAD_R + 0.05, 0.0),
            Paddle(HALF_W - PAD_R - 0.05, 0.0, HALF_W - PAD_R - 0.05, 0.0),
        ]
    )
    serve(world, side, rng)
    return world


def serve(world: World, side: int, rng: random.Random | None = None) -> None:
    """Шайба в центре, лёгкий толчок в сторону игрока, который пропустил."""
    rng = rng or random.Random()
    world.puck.x = 0.0
    world.puck.y = 0.0
    angle = rng.uniform(-0.34, 0.34)
    speed = 0.85
    direction = -1 if side == 0 else 1
    world.puck.vx = direction * math.cos(angle) * speed
    world.puck.vy = math.sin(angle) * speed
    world.last_goal = None
    world.freeze = 0.0
    world.shake = 0.0


def clamp_target(side: int, x: float, y: float) -> tuple[float, float]:
    """Ракетка живёт только на своей половине, с отступом от бортов."""
    side = 0 if side == 0 else 1
    margin = PAD_R + 0.006
    if side == 0:
        x = min(-margin, max(-HALF_W + margin, x))
    else:
        x = max(margin, min(HALF_W - margin, x))
    y = min(HALF_H - margin, max(-HALF_H + margin, y))
    return (round(x, 5), round(y, 5))


def _clamp_speed(puck: Puck) -> None:
    speed = math.hypot(puck.vx, puck.vy)
    if speed > MAX_PUCK_SPEED:
        k = MAX_PUCK_SPEED / speed
        puck.vx *= k
        puck.vy *= k


def _hit_paddle(
    puck: Puck,
    pad: Paddle,
    ax: float,
    ay: float,
    bx: float,
    by: float,
    vx: float,
    vy: float,
) -> bool:
    """Проверка попадания по пути ракетки за тик, а не только в конечной точке.

    Раньше быстрый «смаз» рядом с шайбой не считался: ракетка успевала
    проехать мимо между двумя проверками. Теперь берём ближайшую точку на
    отрезке движения и чуть увеличиваем радиус попадания.
    """
    sx, sy = bx - ax, by - ay
    length_sq = sx * sx + sy * sy
    if length_sq > 1e-12:
        t = ((puck.x - ax) * sx + (puck.y - ay) * sy) / length_sq
        t = max(0.0, min(1.0, t))
        cx, cy = ax + sx * t, ay + sy * t
    else:
        cx, cy = bx, by

    dx, dy = puck.x - cx, puck.y - cy
    dist = math.hypot(dx, dy)
    radius = PAD_R + PUCK_R + HIT_TOLERANCE
    if dist >= radius:
        return False
    if dist < 1e-6:
        dx, dy = (vx, vy) if math.hypot(vx, vy) > 1e-6 else (1.0, 0.0)
        dist = math.hypot(dx, dy) or 1.0
    nx, ny = dx / dist, dy / dist
    puck.x = cx + nx * radius
    puck.y = cy + ny * radius
    rvx, rvy = puck.vx - vx, puck.vy - vy
    vn = rvx * nx + rvy * ny
    if vn < 0:
        puck.vx -= (1.0 + PAD_BOUNCE) * vn * nx
        puck.vy -= (1.0 + PAD_BOUNCE) * vn * ny
    # Импульс от движения ракетки; ограничиваем его, чтобы «смаз» не
    # превращался в бесконечно сильный удар.
    puck.vx += max(-4.0, min(4.0, vx)) * 0.26
    puck.vy += max(-4.0, min(4.0, vy)) * 0.26
    _clamp_speed(puck)
    return True


def _goal_scorer(x: float, y: float) -> int:
    """Кто забил: шайба у левой стенки — гол правых (индекс 1)."""
    if abs(y) > GOAL_HALF:
        return -1
    # Линия ворот чуть внутри борта: при обычной скорости шайба не должна
    # «проклинивать» стену и отскакивать, иначе забить было бы почти нельзя.
    line = HALF_W - PUCK_R
    if x <= -line:
        return 1
    if x >= line:
        return 0
    return -1


def step(world: World, dt: float = TICK, *, speeds: tuple[float, float] | None = None,
         rng: random.Random | None = None) -> int:
    """Один тик. Возвращает индекс забившего или -1.

    Физика шайбы идёт мелкими шагами, чтобы на высокой скорости она не
    пролетала сквозь ракетку или борт.
    """
    world.ticks += 1
    if world.shake > 0:
        world.shake = max(0.0, world.shake - dt * 3.5)
    if world.freeze > 0:
        world.freeze = max(0.0, world.freeze - dt)
        return -1

    prev: list[tuple[float, float]] = []
    vel: list[tuple[float, float]] = []
    next_pos: list[tuple[float, float]] = []
    for index, pad in enumerate(world.paddles):
        pad.speed = speeds[index] if speeds else PADDLE_SPEED
        prev.append((pad.x, pad.y))
        dx, dy = pad.tx - pad.x, pad.ty - pad.y
        dist = math.hypot(dx, dy)
        move = pad.speed * dt
        if dist <= move:
            new_x, new_y = pad.tx, pad.ty
        else:
            new_x = pad.x + dx / dist * move
            new_y = pad.y + dy / dist * move
        pad.vx = (new_x - pad.x) / dt
        pad.vy = (new_y - pad.y) / dt
        pad.x, pad.y = new_x, new_y
        vel.append((pad.vx, pad.vy))
        next_pos.append((new_x, new_y))

    sub = dt / SUBSTEPS
    for step_no in range(1, SUBSTEPS + 1):
        puck = world.puck
        puck.x += puck.vx * sub
        puck.y += puck.vy * sub
        puck.vx *= PUCK_DRAG ** (sub / TICK)
        puck.vy *= PUCK_DRAG ** (sub / TICK)

        frac = step_no / SUBSTEPS
        for index, pad in enumerate(world.paddles):
            ax, ay = prev[index]
            bx, by = next_pos[index]
            cx = ax + (bx - ax) * frac
            cy = ay + (by - ay) * frac
            pax = ax + (bx - ax) * ((step_no - 1) / SUBSTEPS)
            pay = ay + (by - ay) * ((step_no - 1) / SUBSTEPS)
            if _hit_paddle(puck, pad, pax, pay, cx, cy, *vel[index]):
                world.shake = max(world.shake, min(0.7, abs(puck.vx) * 0.12))

        scorer = _goal_scorer(puck.x, puck.y)
        if scorer >= 0:
            world.score[scorer] += 1
            serve(world, 1 - scorer, rng)
            world.last_goal = {
                "by": scorer,
                "score": list(world.score),
                "tick": world.ticks,
            }
            world.goals.append(world.last_goal)
            world.freeze = GOAL_FREEZE
            world.shake = 0.8
            return scorer

        limit = HALF_H - PUCK_R
        if puck.y > limit:
            puck.y = limit
            puck.vy = -abs(puck.vy) * WALL_BOUNCE
        elif puck.y < -limit:
            puck.y = -limit
            puck.vy = abs(puck.vy) * WALL_BOUNCE

        xlimit = HALF_W - PUCK_R
        if puck.x > xlimit:
            puck.x = xlimit
            puck.vx = -abs(puck.vx) * WALL_BOUNCE
        elif puck.x < -xlimit:
            puck.x = -xlimit
            puck.vx = abs(puck.vx) * WALL_BOUNCE

    return -1


# --------------------------------------------------------------------------- #
# Боты
# --------------------------------------------------------------------------- #


def bot_for_elo(elo: int) -> dict[str, Any]:
    """Подобрать бота под рейтинг игрока.

    Чем выше ELO, тем меньше ошибок и быстрее реакция. На 12k бот играет
    почти без промаха — как очень сильный человек, но не суперчеловек.
    """
    elo = int(elo or 0)
    if elo < 150:
        level = dict(BOT_LEVELS[0])
    elif elo < 500:
        level = dict(BOT_LEVELS[1])
    elif elo < 1500:
        level = dict(BOT_LEVELS[2])
    elif elo < 4000:
        level = dict(BOT_LEVELS[3])
    else:
        level = dict(BOT_LEVELS[4])

    # Рейтинг бота растёт вместе с игроком: матчи остаются «полноценными»
    # и на высоком ELO, но выиграть становится всё труднее.
    if elo < 150:
        offset = -200
    elif elo < 500:
        offset = 0
    elif elo < 1500:
        offset = 180
    elif elo < 4000:
        offset = 420
    elif elo < 9000:
        offset = 800
    else:
        offset = 1200
    level["elo"] = elo + offset
    tight = max(0.12, 1.0 - max(0, elo) / 13000.0)
    level["error"] = round(float(level["error"]) * tight, 4)
    level["react"] = max(1, int(round(float(level["react"]) * (0.55 + 0.45 * tight))))
    level["speed"] = round(float(level["speed"]) * (0.95 + 0.13 * (1 - tight)), 3)
    return level


def bot_target(world: World, side: int, level: dict[str, Any],
               rng: random.Random | None = None) -> tuple[float, float]:
    """Куда вести ракетку. Бот придерживается своей половины."""
    rng = rng or random.Random()
    puck = world.puck
    error = float(level.get("error", 0.1))
    aggro = float(level.get("aggro", 0.8))

    # Глубина обороны: ближе к своим воротам, когда шайба летит в них.
    if side == 0:
        home_x = -HALF_W + PAD_R + 0.10
        guard_x = -HALF_W + PAD_R + 0.24
        toward_me = puck.vx < 0
    else:
        home_x = HALF_W - PAD_R - 0.10
        guard_x = HALF_W - PAD_R - 0.24
        toward_me = puck.vx > 0

    target_y = puck.y
    if abs(puck.vx) > 0.08:
        # Линейный прогноз — аркадный хоккей без сложных вращений.
        eta = abs((guard_x - puck.x) / puck.vx)
        eta = min(eta, 1.1)
        target_y = puck.y + puck.vy * eta * (1.0 - error * 0.35)
        if target_y > HALF_H - PAD_R or target_y < -HALF_H + PAD_R:
            target_y = max(-HALF_H + PAD_R, min(HALF_H - PAD_R, target_y))

    if toward_me:
        x = guard_x
    elif puck.x * (1 if side == 0 else -1) < 0:
        # Шайба на своей половине, но уходит — всё равно её догоняем.
        x = guard_x + (home_x - guard_x) * (1.0 - aggro)
    else:
        x = home_x + (0.18 if side == 0 else -0.18) * aggro

    x += rng.uniform(-error, error) * 0.30
    y = target_y + rng.uniform(-error, error) * 0.42
    return clamp_target(side, x, y)


# --------------------------------------------------------------------------- #
# ELO и награды
# --------------------------------------------------------------------------- #


def expected(elo: float, other: float) -> float:
    return 1.0 / (1.0 + 10 ** ((float(other) - float(elo)) / 400.0))


def elo_delta(elo: int, other: int, won: bool, goals_for: int, goals_against: int,
              duration: float, *, quit: bool = False) -> int:
    """Изменение рейтинга за матч.

    Быстрая победа даёт больше, долгая и «рваная» — меньше. Поражение в один
    гол штрафует мягче; выход из матча — жёстче обычного.
    """
    win_part = 1.0 if won else 0.0
    base = 32.0 * (win_part - expected(elo, other))
    duration = max(0.0, float(duration or 0.0))
    if won:
        if duration <= 45:
            speed = 1.25
        elif duration >= 180:
            speed = 0.75
        else:
            speed = 1.25 - (duration - 45) * (0.5 / 135.0)
        margin = 1.12 if goals_against == 0 else (0.92 if goals_for - goals_against <= 1 else 1.0)
        value = base * speed * margin
        return max(1, int(round(value)))

    margin = 0.82 if goals_against - goals_for <= 1 else 1.05
    if quit:
        margin *= 1.30
    value = base * margin
    return min(-1, int(round(value)))


def rewards_upto(peak: int) -> list[dict[str, Any]]:
    return [dict(item) for item in REWARDS if int(peak) >= int(item["elo"])]


def config() -> dict[str, Any]:
    return {
        "w": W, "h": H, "pad_r": PAD_R, "puck_r": PUCK_R,
        "goal_half": GOAL_HALF, "win_score": WIN_SCORE,
        "freeze": GOAL_FREEZE, "tick": TICK,
        "levels": [dict(item) for item in BOT_LEVELS],
        "rewards": [dict(item) for item in REWARDS],
        "names": list(BOT_NAMES),
    }
