"""Бильярд «восьмёрка»: правила, физика и математика выплат.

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
from typing import Any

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

BALLS = 15                   # восьмёрка: 15 шаров и биток
SOLIDS = tuple(range(1, 8))             # сплошные
STRIPES = tuple(range(9, 16))           # полосатые
EIGHT = 8                               # чёрный, последний
BALL_SHARE = 1 / BALLS       # 6,7% ставки за каждый забитый
WIN_MULT = 2.0               # победа возвращает ставку вдвойне
LOSS_SHARE = 0.5             # проиграл — половина от того, что забил

MAX_SHOT_TIME = 14.0         # дольше партия не катается
SAMPLE_DT = 1 / 30           # шаг кадров для клиента
STEP_DT = 1 / 240            # шаг физики

# Партия не может длиться вечно: если восьмёрка никак не падает, считаем по
# забитым шарам. 60 ударов — с запасом на две группы по семь шаров.
MAX_SHOTS = 60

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
    "points": Currency("points", "Очки", 2.0, 1 / BALLS, 0.5, 100, 100_000),
    "gems": Currency("gems", "Гемы", 1.5, 1 / 20, 0.0, 5, 100),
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
    first_hit: int = -1          # какой шар биток тронул первым
    rails_after_hit: int = 0     # сколько раз шары дошли до борта после касания


# --------------------------------------------------------------------------- #
# Расстановка
# --------------------------------------------------------------------------- #

# Ромб: единица в вершине, восьмёрка в центре, задние углы — разные группы.
_RACK_ORDER = (
    1,
    9, 2,
    10, 8, 3,
    11, 4, 12, 5,
    6, 13, 7, 14, 15,
)


def new_rack() -> list[Ball]:
    """Полная пирамида восьмёрки и биток на передней точке."""
    balls = [Ball(0, HEAD_SPOT[0], HEAD_SPOT[1])]
    step = BALL_R * 2.04
    rows = (1, 2, 3, 4, 5)
    order = list(_RACK_ORDER)
    for row, count in enumerate(rows):
        for k in range(count):
            num = order.pop(0)
            x = FOOT_SPOT[0] + row * step * 0.87
            y = FOOT_SPOT[1] + (k - (count - 1) / 2) * step
            balls.append(Ball(num, x, y))
    return balls


def tutorial_rack() -> list[Ball]:
    """Обучалка: два сплошных, восьмёрка и биток, всё недалеко от луз.

    Единица стоит прямо перед средней лузой — её забьёт даже тот, кто впервые
    видит кий. Двойка учит продолжать ход, восьмёрка — завершать партию.
    """
    return [
        Ball(0, 0.0, 0.05),
        Ball(1, 0.0, 0.40),
        Ball(2, -0.55, -0.18),
        Ball(EIGHT, 0.52, -0.30),
    ]


def alive(balls: list[Ball]) -> list[Ball]:
    return [b for b in balls if not b.potted]


def on_table(balls: list[Ball]) -> int:
    return sum(1 for b in balls if not b.potted and b.num != 0)


def group_of(num: int) -> str:
    """«Эмблема» шара: сплошные 1–7, полосатые 9–15, чёрный — ничья."""
    if num in SOLIDS:
        return "solid"
    if num in STRIPES:
        return "stripe"
    return ""


def group_balls(group: str) -> tuple[int, ...]:
    if group == "solid":
        return SOLIDS
    if group == "stripe":
        return STRIPES
    return ()


def remaining_group(balls: list[Ball], group: str) -> list[int]:
    """Свои шары, которые ещё на столе."""
    if not group:
        return []
    on_table = {ball.num for ball in balls if not ball.potted}
    return [num for num in group_balls(group) if num in on_table]


# --------------------------------------------------------------------------- #
# Физика
# --------------------------------------------------------------------------- #


def _clamp_to_rails(ball: Ball) -> bool:
    """Возвращает True, если шар в этом шаге задел борт."""
    left, right = -TABLE_W / 2 + BALL_R, TABLE_W / 2 - BALL_R
    top, bottom = -TABLE_H / 2 + BALL_R, TABLE_H / 2 - BALL_R
    # на сильном ударе борт пружинит хуже: скорость гасится чуть сильнее
    def rest(speed: float) -> float:
        return CUSHION_REST * (1.0 - 0.10 * min(1.0, speed / MAX_POWER_SPEED))

    hit = False
    if ball.x < left:
        ball.x, ball.vx = left, abs(ball.vx) * rest(abs(ball.vx))
        hit = True
    elif ball.x > right:
        ball.x, ball.vx = right, -abs(ball.vx) * rest(abs(ball.vx))
        hit = True
    if ball.y < top:
        ball.y, ball.vy = top, abs(ball.vy) * rest(abs(ball.vy))
        hit = True
    elif ball.y > bottom:
        ball.y, ball.vy = bottom, -abs(ball.vy) * rest(abs(ball.vy))
        hit = True
    return hit


def _pocket_of(ball: Ball) -> int:
    for index, (px, py) in enumerate(POCKETS):
        if math.hypot(ball.x - px, ball.y - py) <= POCKET_R:
            return index
    return -1


def _move(balls: list[Ball], dt: float,
          rail_hits: list[int] | None = None) -> list[int]:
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
        if _clamp_to_rails(ball) and rail_hits is not None:
            rail_hits.append(ball.num)
        pocket = _pocket_of(ball)
        if pocket >= 0:
            ball.potted = True
            ball.pocket = pocket
            ball.vx = ball.vy = 0.0
            potted.append(ball.num)
    return potted


def _collide(balls: list[Ball]) -> list[tuple[int, int]]:
    """Упругие столкновения шаров. Возвращает пары реально столкнувшихся."""
    contacts: list[tuple[int, int]] = []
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
            contacts.append((a.num, b.num))
            transfer = (va - vb) * BALL_REST
            a.vx -= nx * transfer
            a.vy -= ny * transfer
            b.vx += nx * transfer
            b.vy += ny * transfer
    return contacts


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
        rails: list[int] = []
        potted = _move(balls, STEP_DT, rails)
        contacts = _collide(balls)
        if result.first_hit < 0:
            for a, other in contacts:
                if a == 0 and other != 0:
                    result.first_hit = other
                    break
                if other == 0 and a != 0:
                    result.first_hit = a
                    break
        elif rails:
            # борт после касания — обязательное условие законного удара
            result.rails_after_hit += len(rails)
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
# Правила восьмёрки
# --------------------------------------------------------------------------- #


def judge(balls_before: list[Ball], shot: Shot, group: str) -> dict[str, Any]:
    """Разбирает удар по правилам восьмёрки.

    `group` — эмблема бьющего до удара: '' пока стол открыт, 'solid' или
    'stripe'. Возвращает фол, назначенную группу, исход и продолжает ли
    игрок ход. Ранняя или фоловая восьмёрка не убивает партию: шар
    возвращается на стол, а соперник получает биток в руку.
    """
    potted = [num for num in shot.potted if num != 0]
    own = group_balls(group)
    left = remaining_group(balls_before, group)

    foul = ""
    if shot.cue_potted:
        foul = "Биток в лузе"
    elif shot.first_hit < 0:
        foul = "Мимо шаров"
    elif shot.first_hit == EIGHT:
        if not group or left:
            foul = "Восьмёрку рано"
    elif group and shot.first_hit not in own:
        foul = "Чужой шар первым"
    if not foul and not potted and shot.rails_after_hit == 0:
        foul = "Шар не дошёл до борта"

    eight_down = EIGHT in potted
    win = False
    respot_eight = False
    if eight_down:
        if not foul and group and not left and shot.first_hit == EIGHT:
            win = True
        else:
            # хозяин не хочет автолуза: чёрная возвращается, фол карается
            # шаром в руку сопернику, а не мгновенным концом партии
            foul = foul or "Восьмёрку рано"
            respot_eight = True

    assign = ""
    if not group and not foul and not eight_down and potted:
        assign = group_of(potted[0])

    effective = group or assign
    potted_own = [num for num in potted if group_of(num) == effective] if effective else []
    keep = bool(not foul and not eight_down and potted_own)

    return {
        "foul": foul,
        "assign": assign,
        "win": win,
        "respot_eight": respot_eight,
        "keep_turn": keep,
        "potted_own": len(potted_own),
    }


def free_cue_spot(balls: list[Ball]) -> tuple[float, float]:
    """Куда поставить биток после фола, если никто не положил его рукой."""
    candidates = [HEAD_SPOT, (0.0, 0.0), (-0.4, 0.2), (-0.4, -0.2), (0.4, 0.2)]
    for x, y in candidates:
        if all(ball.potted or ball.num == 0 or
               math.hypot(ball.x - x, ball.y - y) >= BALL_R * 2.2 for ball in balls):
            return (x, y)
    return HEAD_SPOT


def respot_eight(balls: list[Ball]) -> tuple[float, float]:
    """Вернуть незаконно забитую чёрную на заднюю точку (или рядом)."""
    eight = next((ball for ball in balls if ball.num == EIGHT), None)
    if eight is None:
        return FOOT_SPOT
    offsets = ((0.0, 0.0), (0.0, 0.07), (0.0, -0.07),
               (0.07, 0.0), (-0.07, 0.0), (0.0, 0.14), (0.0, -0.14))
    x, y = FOOT_SPOT
    for dx, dy in offsets:
        tx, ty = FOOT_SPOT[0] + dx, FOOT_SPOT[1] + dy
        if all(ball is eight or ball.potted or ball.num == 0 or
               math.hypot(ball.x - tx, ball.y - ty) >= BALL_R * 2.05
               for ball in balls):
            x, y = tx, ty
            break
    eight.potted = False
    eight.pocket = -1
    eight.x, eight.y = x, y
    eight.vx = eight.vy = 0.0
    return (x, y)


# --------------------------------------------------------------------------- #
# Выплаты
# --------------------------------------------------------------------------- #


def ball_bonus(bet: int, potted: int, currency_id: str = "points") -> int:
    """Доля ставки за каждый забитый шар: 6,7% очками, 5% гемами."""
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
             rng: random.Random | None = None,
             group: str = "") -> tuple[float, float]:
    """Возвращает (угол, сила) для удара бота по своим шарам.

    Пока стол открыт, бот бьёт по любому, кроме восьмёрки. Когда эмблема
    назначена — только по своим, а после их очистки — по восьмёрке.
    """
    rng = rng or random
    cfg = level(level_id)
    cue = next((b for b in balls if b.num == 0), None)
    live = [b for b in balls if not b.potted and b.num != 0]
    if cue is None or cue.potted or not live:
        return rng.uniform(0, math.tau), 0.4

    if group:
        left = set(remaining_group(balls, group))
        legal_nums = left if left else {EIGHT}
    else:
        legal_nums = {ball.num for ball in live if ball.num != EIGHT}
    targets = [ball for ball in live if ball.num in legal_nums]
    if not targets:
        # на столе осталась только восьмёрка, но группа ещё не назначена
        targets = [ball for ball in live if ball.num == EIGHT] or live

    best: tuple[float, float, float] | None = None   # (оценка, угол, сила)
    if rng.random() >= cfg.dumb:
        for ball in targets:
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
        # своей лузы нет — бьём по ближайшему законному шару, не фолим
        nearest = min(targets, key=lambda b: math.hypot(b.x - cue.x, b.y - cue.y))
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
        "solids": list(SOLIDS),
        "stripes": list(STRIPES),
        "eight": EIGHT,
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
