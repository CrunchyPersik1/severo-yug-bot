"""Бильярд «девятка»: правила, физика и математика выплат.

Здесь только чистые функции: ни БД, ни FastAPI, ни Telegram. Клиент рисует
то, что вернул сервер, поэтому физика живёт на сервере — иначе в игре на
деньги любой мог бы подкрутить шары у себя в браузере.

Стол считаем в метрах: 2,2 × 1,1 (барный семифутовик). Ось X — длинная.
Начало координат — центр стола.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

# --------------------------------------------------------------------------- #
# Стол
# --------------------------------------------------------------------------- #

TABLE_W = 2.2
TABLE_H = 1.1
BALL_R = 0.028
POCKET_R = 0.056
# Борт забирает заметно больше, чем шар о шар: на 0,86 биток после удара
# отскакивал от борта почти с той же скоростью, догонял шар и они «пинг-понгом»
# летали по столу — со стороны это выглядело как второй удар вдвое сильнее.
CUSHION_REST = 0.75          # сколько скорости остаётся после борта
BALL_REST = 0.95             # и после удара шар о шар
FRICTION = 0.90              # замедление качения, м/с²
STOP_SPEED = 0.02            # ниже этого шар считается стоящим
MAX_POWER_SPEED = 6.4        # скорость битка при силе 1.0
CUE_OFFSET = 0.012           # бьём чуть выше центра — шар не «прилипает»

# Лузы: четыре угла и две середины длинных бортов.
POCKETS: tuple[tuple[float, float], ...] = (
    (-TABLE_W / 2, -TABLE_H / 2),
    (-TABLE_W / 2, TABLE_H / 2),
    (TABLE_W / 2, -TABLE_H / 2),
    (TABLE_W / 2, TABLE_H / 2),
    (0.0, -TABLE_H / 2),
    (0.0, TABLE_H / 2),
)

# Точка постановки битка (четверть длины) и точка пирамиды (три четверти).
HEAD_SPOT = (-TABLE_W / 4, 0.0)
FOOT_SPOT = (TABLE_W / 4, 0.0)

BALLS = 9                    # девятка: шары 1..9
BALL_SHARE = 1 / BALLS       # 11,1% ставки за каждый забитый
WIN_MULT = 2.0               # победа возвращает ставку вдвойне
LOSS_SHARE = 0.5             # проиграл — половина от того, что забил

MAX_SHOT_TIME = 14.0         # дольше партия не катается
SAMPLE_DT = 1 / 30           # шаг кадров для клиента
STEP_DT = 1 / 240            # шаг физики

# Партия не может длиться вечно: если девятка никак не падает, считаем по
# забитым шарам. 40 ударов — это по двадцать на каждого в комнате на двоих.
MAX_SHOTS = 40

# Утешительный приз, если карту поставили, выиграли, но удвоение не выпало.
CARD_CONSOLATION = 0.25


# --------------------------------------------------------------------------- #
# Ставки
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Currency:
    """Чем можно ставить и по каким правилам считается выплата.

    Очки — валюта мягкая, поэтому по ТЗ победа возвращает ставку вдвойне.
    Гемы — премиум: множитель ниже, шары дешевле, а проигрыш не возвращает
    ничего. Иначе удвоение гемов за пару минут ломает всю экономику.
    """

    id: str
    title: str
    win_mult: float
    ball_share: float
    loss_share: float
    min_bet: int
    max_bet: int


CURRENCIES: dict[str, Currency] = {
    "points": Currency("points", "Очки", 2.0, 1 / 9, 0.5, 100, 100_000),
    "gems": Currency("gems", "Гемы", 1.5, 1 / 12, 0.0, 5, 100),
}
VIP_MAX_BET = 1_000_000        # как в казино: у VIP потолок в десять раз выше


def currency(currency_id: str | None) -> Currency:
    return CURRENCIES.get(str(currency_id or ""), CURRENCIES["points"])


@dataclass
class Ball:
    num: int                 # 0 — биток, 1..9 — свои
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    potted: bool = False
    pocket: int = -1         # в какую лузу упал

    def speed(self) -> float:
        return math.hypot(self.vx, self.vy)

    def copy(self) -> "Ball":
        return Ball(self.num, self.x, self.y, self.vx, self.vy, self.potted, self.pocket)


@dataclass
class Shot:
    """Результат удара: что рисовать клиенту и что засчитать."""

    frames: list[list[tuple[float, float]]] = field(default_factory=list)
    potted: list[int] = field(default_factory=list)
    cue_potted: bool = False
    seconds: float = 0.0
    final: list[tuple[float, float]] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Расстановка
# --------------------------------------------------------------------------- #

# Ромб: 1 в вершине, 9 в середине, 2..8 по краям.
_RACK_ORDER = (1, 2, 3, 4, 9, 5, 6, 7, 8)


def new_rack() -> list[Ball]:
    """Полная пирамида девятки и биток на передней точке."""
    balls = [Ball(0, HEAD_SPOT[0], HEAD_SPOT[1])]
    step = BALL_R * 2.04
    rows = (1, 2, 3, 2, 1)
    order = list(_RACK_ORDER)
    for row, count in enumerate(rows):
        for k in range(count):
            num = order.pop(0)
            x = FOOT_SPOT[0] + row * step * 0.87
            y = FOOT_SPOT[1] + (k - (count - 1) / 2) * step
            balls.append(Ball(num, x, y))
    return balls


def tutorial_rack() -> list[Ball]:
    """Обучалка: три шара и биток, всё в открытую и недалеко от луз.

    Первый шар стоит прямо перед средней лузой — его забьёт даже тот, кто
    впервые видит кий. Девятка стоит отдельно, её надо целиком довести.
    """
    return [
        Ball(0, 0.0, 0.05),
        Ball(1, 0.0, 0.40),
        Ball(2, -0.55, -0.18),
        Ball(9, 0.52, -0.30),
    ]


def alive(balls: list[Ball]) -> list[Ball]:
    return [b for b in balls if not b.potted]


def on_table(balls: list[Ball]) -> int:
    return sum(1 for b in balls if not b.potted and b.num != 0)


# --------------------------------------------------------------------------- #
# Физика
# --------------------------------------------------------------------------- #


def _clamp_to_rails(ball: Ball) -> None:
    left, right = -TABLE_W / 2 + BALL_R, TABLE_W / 2 - BALL_R
    top, bottom = -TABLE_H / 2 + BALL_R, TABLE_H / 2 - BALL_R
    # на сильном ударе борт пружинит хуже: скорость гасится чуть сильнее
    def rest(speed: float) -> float:
        return CUSHION_REST * (1.0 - 0.10 * min(1.0, speed / MAX_POWER_SPEED))

    if ball.x < left:
        ball.x, ball.vx = left, abs(ball.vx) * rest(abs(ball.vx))
    elif ball.x > right:
        ball.x, ball.vx = right, -abs(ball.vx) * rest(abs(ball.vx))
    if ball.y < top:
        ball.y, ball.vy = top, abs(ball.vy) * rest(abs(ball.vy))
    elif ball.y > bottom:
        ball.y, ball.vy = bottom, -abs(ball.vy) * rest(abs(ball.vy))


def _pocket_of(ball: Ball) -> int:
    for index, (px, py) in enumerate(POCKETS):
        if math.hypot(ball.x - px, ball.y - py) <= POCKET_R:
            return index
    return -1


def _move(balls: list[Ball], dt: float) -> list[int]:
    """Один шаг физики. Возвращает номера упавших на этом шаге шаров."""
    potted: list[int] = []
    for ball in balls:
        if ball.potted:
            continue
        speed = ball.speed()
        if speed <= STOP_SPEED:
            ball.vx = ball.vy = 0.0
            continue
        # трение: гасим скорость на постоянную величину, а не процентом
        scale = max(0.0, 1.0 - (FRICTION * dt) / speed)
        ball.vx *= scale
        ball.vy *= scale
        ball.x += ball.vx * dt
        ball.y += ball.vy * dt
        _clamp_to_rails(ball)
        pocket = _pocket_of(ball)
        if pocket >= 0:
            ball.potted = True
            ball.pocket = pocket
            ball.vx = ball.vy = 0.0
            potted.append(ball.num)
    return potted


def _collide(balls: list[Ball]) -> None:
    """Упругие столкновения шаров: равные массы, немного теряем на удар."""
    live = [b for b in balls if not b.potted]
    for i in range(len(live)):
        a = live[i]
        for j in range(i + 1, len(live)):
            b = live[j]
            dx, dy = b.x - a.x, b.y - a.y
            dist = math.hypot(dx, dy)
            if dist <= 0.0 or dist >= BALL_R * 2:
                continue
            nx, ny = dx / dist, dy / dist
            # разводим шары, чтобы не слиплись
            push = (BALL_R * 2 - dist) / 2 + 1e-6
            a.x -= nx * push
            a.y -= ny * push
            b.x += nx * push
            b.y += ny * push
            # скорости вдоль линии удара обмениваются
            va = a.vx * nx + a.vy * ny
            vb = b.vx * nx + b.vy * ny
            if va - vb <= 0:
                continue
            transfer = (va - vb) * BALL_REST
            a.vx -= nx * transfer
            a.vy -= ny * transfer
            b.vx += nx * transfer
            b.vy += ny * transfer


def _stopped(balls: list[Ball]) -> bool:
    return all(b.potted or b.speed() <= STOP_SPEED for b in balls)


def shoot(balls: list[Ball], angle: float, power: float) -> None:
    """Бьёт битком. angle — радианы, power — 0..1."""
    cue = next((b for b in balls if b.num == 0), None)
    if cue is None or cue.potted:
        return
    power = max(0.0, min(1.0, float(power)))
    speed = MAX_POWER_SPEED * (0.12 + 0.88 * power)
    cue.vx = math.cos(angle) * speed
    cue.vy = math.sin(angle) * speed


def simulate(balls: list[Ball], max_time: float = MAX_SHOT_TIME) -> Shot:
    """Катит шары до остановки и записывает кадры для клиента."""
    result = Shot()
    t = 0.0
    next_sample = 0.0
    while t < max_time:
        potted = _move(balls, STEP_DT)
        _collide(balls)
        for num in potted:
            if num == 0:
                result.cue_potted = True
            else:
                result.potted.append(num)
        t += STEP_DT
        if t >= next_sample:
            result.frames.append([(round(b.x, 4), round(b.y, 4)) for b in balls])
            next_sample += SAMPLE_DT
        if _stopped(balls):
            break
    result.seconds = round(t, 3)
    result.final = [(round(b.x, 4), round(b.y, 4)) for b in balls]
    if result.cue_potted:
        _respawn_cue(balls)
        result.final = [(round(b.x, 4), round(b.y, 4)) for b in balls]
    return result


def _respawn_cue(balls: list[Ball]) -> None:
    """Биток в лузе — ставим обратно на переднюю точку."""
    cue = next((b for b in balls if b.num == 0), None)
    if cue is None:
        return
    cue.potted = False
    cue.pocket = -1
    cue.x, cue.y = HEAD_SPOT
    cue.vx = cue.vy = 0.0
    for other in balls:
        if other is cue or other.potted:
            continue
        if math.hypot(other.x - cue.x, other.y - cue.y) < BALL_R * 2.2:
            # точка занята — сдвигаем биток вдоль борта
            for shift in (0.05, -0.05, 0.1, -0.1, 0.16, -0.16):
                if math.hypot(other.x - (cue.x + shift), other.y - cue.y) >= BALL_R * 2.2:
                    cue.x += shift
                    break


# --------------------------------------------------------------------------- #
# Выплаты
# --------------------------------------------------------------------------- #


def ball_bonus(bet: int, potted: int, currency_id: str = "points") -> int:
    """Доля ставки за каждый забитый шар: 11,1% очками, 8,3% гемами."""
    cur = currency(currency_id)
    return int(round(int(bet) * cur.ball_share * max(0, int(potted))))


def payout(
    bet: int,
    potted: int,
    won: bool,
    hard: bool = False,
    currency_id: str = "points",
) -> int:
    """Сколько вернуть игроку.

    hard=True — принудительно не возвращаем ничего за шары при проигрыше
    (так устроены гемы: их loss_share и так ноль).
    """
    cur = currency(currency_id)
    bet = max(0, int(bet))
    bonus = ball_bonus(bet, potted, cur.id)
    if won:
        return int(round(bet * cur.win_mult)) + bonus
    share = 0.0 if hard else cur.loss_share
    return int(round(bonus * share))


def card_consolation(value: int) -> int:
    """Четверть цены карты очками — если удвоение не выпало."""
    return int(round(max(0, int(value)) * CARD_CONSOLATION))


# --------------------------------------------------------------------------- #
# Сложность бота и карты
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Level:
    id: str
    title: str
    aim_error: float         # радианы: насколько бот мажет по углу
    power_error: float       # насколько ошибается с силой
    dumb: float              # шанс пальнуть в ближайший шар вместо лузы
    card_chance: float       # базовый шанс удвоить карту


LEVELS: tuple[Level, ...] = (
    Level("easy", "Лёгкий", 0.055, 0.24, 0.30, 0.05),
    Level("normal", "Обычный", 0.032, 0.15, 0.15, 0.25),
    Level("hard", "Сложный", 0.017, 0.09, 0.05, 0.50),
    Level("expert", "Эксперт", 0.007, 0.04, 0.00, 1.00),
)

LEVEL_BY_ID = {item.id: item for item in LEVELS}
DEFAULT_LEVEL = "normal"

# Чем реже карта, тем меньше шанс получить её второй раз.
RARITY_CARD_FACTOR: dict[str, float] = {
    "rare": 1.0,
    "superrare": 0.9,
    "epic": 0.8,
    "mythic": 0.65,
    "legendary": 0.5,
    "secret": 0.35,
    "ultimate": 0.2,
    "ultra": 0.1,
}


def level(level_id: str | None) -> Level:
    return LEVEL_BY_ID.get(str(level_id or ""), LEVEL_BY_ID[DEFAULT_LEVEL])


def card_chance(level_id: str, rarity: str) -> float:
    """Шанс, что карта вернётся двумя копиями."""
    base = level(level_id).card_chance * RARITY_CARD_FACTOR.get(str(rarity), 0.5)
    return max(0.0, min(1.0, base))


# --------------------------------------------------------------------------- #
# Бот
# --------------------------------------------------------------------------- #


def _clear_path(balls: list[Ball], x1: float, y1: float, x2: float, y2: float,
                ignore: set[int]) -> bool:
    """Свободен ли отрезок от шаров (кроме тех, что в ignore)."""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 1e-9:
        return True
    ux, uy = dx / length, dy / length
    for ball in balls:
        if ball.potted or ball.num in ignore:
            continue
        # расстояние от центра шара до отрезка
        t = (ball.x - x1) * ux + (ball.y - y1) * uy
        if t <= 0 or t >= length:
            continue
        off = abs((ball.x - x1) * uy - (ball.y - y1) * ux)
        if off < BALL_R * 1.9:
            return False
    return True


def _pocket_aim(ball: Ball, pocket: tuple[float, float]) -> tuple[float, float]:
    """Куда должен прийти центр битка, чтобы шар пошёл в лузу."""
    dx, dy = pocket[0] - ball.x, pocket[1] - ball.y
    dist = math.hypot(dx, dy) or 1.0
    return ball.x - dx / dist * BALL_R * 2, ball.y - dy / dist * BALL_R * 2


def bot_shot(balls: list[Ball], level_id: str,
             rng: random.Random | None = None) -> tuple[float, float]:
    """Возвращает (угол, сила) для удара бота."""
    rng = rng or random
    cfg = level(level_id)
    cue = next((b for b in balls if b.num == 0), None)
    live = [b for b in balls if not b.potted and b.num != 0]
    if cue is None or cue.potted or not live:
        return rng.uniform(0, math.tau), 0.4

    best: tuple[float, float, float] | None = None   # (оценка, угол, сила)
    if rng.random() >= cfg.dumb:
        for ball in live:
            for pocket in POCKETS:
                gx, gy = _pocket_aim(ball, pocket)
                to_pocket = math.hypot(pocket[0] - ball.x, pocket[1] - ball.y)
                to_ghost = math.hypot(gx - cue.x, gy - cue.y)
                if to_pocket < 1e-6 or to_ghost < 1e-6:
                    continue
                # угол между «биток → точка» и «шар → луза»: чем ровнее, тем лучше
                ax, ay = gx - cue.x, gy - cue.y
                bx, by = pocket[0] - ball.x, pocket[1] - ball.y
                cos = (ax * bx + ay * by) / (to_ghost * to_pocket)
                if cos < 0.15:
                    continue
                if not _clear_path(balls, cue.x, cue.y, gx, gy, {0, ball.num}):
                    continue
                if not _clear_path(balls, ball.x, ball.y, pocket[0], pocket[1], {ball.num}):
                    continue
                score = cos * 2.0 - to_pocket * 0.35 - to_ghost * 0.25
                if best is None or score > best[0]:
                    power = min(1.0, 0.35 + (to_ghost + to_pocket) * 0.55)
                    best = (score, math.atan2(gy - cue.y, gx - cue.x), power)

    if best is None:
        # своей лузы нет — бьём по ближайшему шару, чтобы не отдать фол
        nearest = min(live, key=lambda b: math.hypot(b.x - cue.x, b.y - cue.y))
        angle = math.atan2(nearest.y - cue.y, nearest.x - cue.x)
        power = 0.55
    else:
        _, angle, power = best

    angle += rng.gauss(0.0, cfg.aim_error)
    power = max(0.08, min(1.0, power * (1.0 + rng.gauss(0.0, cfg.power_error))))
    return angle, power


# --------------------------------------------------------------------------- #
# Сводка для клиента
# --------------------------------------------------------------------------- #


def config() -> dict:
    return {
        "table": {"w": TABLE_W, "h": TABLE_H, "ball_r": BALL_R, "pocket_r": POCKET_R,
                  "pockets": [list(p) for p in POCKETS],
                  "head": list(HEAD_SPOT), "foot": list(FOOT_SPOT)},
        "balls": BALLS,
        "share": BALL_SHARE,
        "win_mult": WIN_MULT,
        "loss_share": LOSS_SHARE,
        "max_speed": MAX_POWER_SPEED,
        "max_shots": MAX_SHOTS,
        "card_consolation": CARD_CONSOLATION,
        "currencies": [
            {
                "id": cur.id,
                "title": cur.title,
                "win_mult": cur.win_mult,
                "ball_share": cur.ball_share,
                "loss_share": cur.loss_share,
                "min_bet": cur.min_bet,
                "max_bet": cur.max_bet,
            }
            for cur in CURRENCIES.values()
        ],
        "levels": [
            {"id": item.id, "title": item.title, "card": item.card_chance}
            for item in LEVELS
        ],
        "rarity": dict(RARITY_CARD_FACTOR),
    }
