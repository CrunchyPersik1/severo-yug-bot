"""«Укради яйцо» — правила режима: зоны, дорожка, мутации, ночь, курица.

Здесь только числа и чистые функции: ни БД, ни FastAPI, ни Telegram.
Так их можно проверить тестами, а клиент и сервер будут считать одинаково.

Экономика режима отдельная: монеты фермы тратятся только внутри
(дорожка, загон, капканы), в основную игру не уходят. Исключение —
мутации: их прокачка может приносить очки основной игры.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime, timezone

# --------------------------------------------------------------------------- #
# Зоны
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Zone:
    index: int          # 1..8
    rarity: str         # ключ редкости из app/cards.py
    title: str          # как зовём в интерфейсе
    need_speed: int     # порог скорости для спокойной кражи
    income: int         # монет фермы в секунду с одной карты этой зоны
    chicken: float      # скорость курицы, единиц в секунду


# Доходы — из ответов владельца (C2). Ультимативная в списке была пропущена,
# поставил между секретной (150 млн) и ультра (2,5 млрд).
ZONES: tuple[Zone, ...] = (
    Zone(1, "rare", "Редкие", 0, 20, 9.0),
    Zone(2, "superrare", "Сверхредкие", 700, 250, 11.0),
    Zone(3, "epic", "Эпические", 2_500, 1_000, 13.0),
    Zone(4, "mythic", "Мифические", 15_000, 12_500, 15.0),
    Zone(5, "legendary", "Легендарные", 250_000, 1_500_000, 18.0),
    Zone(6, "secret", "Секретные", 2_500_000, 150_000_000, 21.0),
    Zone(7, "ultimate", "Ультимативные", 250_000_000, 600_000_000, 24.0),
    Zone(8, "ultra", "Ультралегендарные", 2_500_000_000, 2_500_000_000, 28.0),
    # Дальше кривая продолжается. Редкость та же ультра — своих карт
    # для этих зон в игре нет, но доход с яйца заметно выше.
    Zone(9, "ultra", "Аномальные", 25_000_000_000, 10_000_000_000, 32.0),
    Zone(10, "ultra", "Божественные", 1_500_000_000_000, 500_000_000_000, 36.0),
)

ZONE_BY_INDEX = {zone.index: zone for zone in ZONES}
MAX_ZONE = len(ZONES)

# Учителя сезонные и в режим не попадают.
TEACHER_RARITY = "teacher"


def zone(index: int) -> Zone:
    return ZONE_BY_INDEX[max(1, min(MAX_ZONE, int(index)))]


def income_for(rarity: str) -> int:
    for item in ZONES:
        if item.rarity == rarity:
            return item.income
    return 0


# --------------------------------------------------------------------------- #
# Беговая дорожка
# --------------------------------------------------------------------------- #

# 1 уровень — 1 скорость, каждый следующий ×2. Порог последней зоны
# (1,5 трлн) закрывается 42-м уровнем (2⁴¹ ≈ 2,2 трлн), поэтому ступеней
# ровно столько: 41-й даёт 1,1 трлн и до порога не дотягивает.
TREADMILL_LEVELS = 42
TREADMILL_FIRST = 1_000          # цена 1 уровня
TREADMILL_LAST = 10 ** 24        # цена последнего, 1 септиллион
_TREADMILL_RATIO = (TREADMILL_LAST / TREADMILL_FIRST) ** (1 / (TREADMILL_LEVELS - 1))


def treadmill_cost(level: int) -> int:
    """Цена перехода с уровня `level` на следующий."""
    level = max(1, min(TREADMILL_LEVELS, int(level)))
    if level >= TREADMILL_LEVELS:
        return TREADMILL_LAST
    return int(round(TREADMILL_FIRST * _TREADMILL_RATIO ** (level - 1)))


def speed_at(level: int) -> int:
    level = max(1, min(TREADMILL_LEVELS, int(level)))
    return 2 ** (level - 1)


def level_for_speed(speed: int) -> int:
    for level in range(1, TREADMILL_LEVELS + 1):
        if speed_at(level) >= speed:
            return level
    return TREADMILL_LEVELS


def level_for_zone(index: int) -> int:
    """С какого уровня дорожки зона открывается."""
    return level_for_speed(zone(index).need_speed)


# Скорость бега в мире: логарифм, иначе на верхнем уровне игрок улетал бы
# за кадр через всю карту.
MOVE_BASE = 4.0
MOVE_PER_DOUBLING = 2.0


def move_speed(speed: int) -> float:
    return MOVE_BASE + MOVE_PER_DOUBLING * math.log2(max(1, int(speed)))


# --------------------------------------------------------------------------- #
# Мир: где что стоит
# --------------------------------------------------------------------------- #

FARM_Z = 0.0             # ферма в начале коридора
ZONE_GAP = 150.0         # длина одной зоны (квадрат 150 × 150)
ZONE_W = 150.0           # ширина зоны: коридор шириной в саму зону
ZONE_START = 30.0        # первая зона начинается здесь
NEST_EGGS = 5            # яиц в гнезде
EGG_SLOTS = 3            # яиц на ферме одновременно
FARM_SLOTS_BASE = 10
FARM_SLOTS_MAX = 20
CARRY_LIMIT = 1          # несём одно яйцо
WITHDRAW_PER_DAY = 5     # карт в сутки можно вывести в коллекцию

# Беговая дорожка на ферме: стоишь — капает 1 скорость за 0.2 секунды.
TREAD_X = 8.0
TREAD_Z = 0.5
TRAIN_PER_SECOND = 5.0
TRAIN_RADIUS = 3.0

# Админ-абьюз: огромная дорожка прямо на спавне, посреди фермы.
# Даёт в восемь раз больше скорости, чем обычная, и видна всем игрокам.
ADMIN_TRACK_MULT = 8.0
ADMIN_TRACK_X = 0.0
ADMIN_TRACK_Z = 0.0
ADMIN_TRACK_RADIUS = 6.0
# Яйца, которые админ бросил в мир, живут дольше обычных выпавших.
ADMIN_EGG_TTL = 900.0

# Дубина и капканы
CLUB_RANGE = 10.0        # радиус удара
CLUB_COOLDOWN = 3.0      # перезарядка
TRAP_COUNT = 5           # капканов в наборе
TRAP_HOLD = 10.0         # сколько держит капкан
TRAP_RADIUS = 1.8        # насколько близко надо наступить
TRAP_TTL = 600.0         # капкан живёт 10 минут

# Вылупление зависит от зоны: с первой локе яйцо готово за полминуты,
# с последней — за три часа. Супер-яйца ждать дольше всех.
HATCH_BY_ZONE = (20, 45, 120, 300, 900, 1800, 3600, 10800, 21600, 43200)
SUPER_HATCH = (6 * 3600, 8 * 3600)


# --------------------------------------------------------------------------- #
# Яйца в гнезде: размер и свечение
# --------------------------------------------------------------------------- #
#
# Раньше в гнезде лежали пять одинаковых белых шариков, а «моделька» яйца
# появлялась только на ферме. Теперь у каждого яйца в гнезде своя судьба:
# размер (сколько дохода) и свечение (мутация). Оба роллятся при ночном
# сбросе, поэтому гнездо каждую ночь выглядит по-новому.


@dataclass(frozen=True)
class EggSize:
    id: str
    title: str
    income: float     # множитель к доходу карты
    scale: float      # размер модельки в гнезде
    hatch: float      # множитель ко времени вылупления
    weight: int


# Крошечное почти не приносит, среднее — база, огромное — втрое больше.
EGG_SIZES: tuple[EggSize, ...] = (
    EggSize("tiny", "Крошечное", 0.35, 0.62, 0.7, 52_000),
    EggSize("medium", "Среднее", 1.00, 1.00, 1.0, 34_000),
    EggSize("huge", "Огромное", 3.20, 1.55, 1.6, 14_000),
)

EGG_SIZE_BY_ID = {item.id: item for item in EGG_SIZES}
DEFAULT_EGG_SIZE = "medium"


def egg_size(size_id: str | None) -> EggSize:
    return EGG_SIZE_BY_ID.get(str(size_id or ""), EGG_SIZE_BY_ID[DEFAULT_EGG_SIZE])


@dataclass(frozen=True)
class EggGlow:
    id: str
    title: str
    color: int        # цвет частиц и подсветки
    income: float     # множитель к доходу карты
    particles: int    # сколько частиц летает вокруг яйца
    weight: int


# Свечение = мутация пета. Чем больше частиц, тем злее множитель.
EGG_GLOWS: tuple[EggGlow, ...] = (
    EggGlow("none", "Без мутации", 0x000000, 1.0, 0, 84_000),
    EggGlow("gold", "Золотая мутация", 0xFFC63D, 2.5, 10, 12_000),
    EggGlow("diamond", "Алмазная мутация", 0x5EC8FF, 5.0, 26, 3_400),
    EggGlow("rainbow", "Радужная мутация", 0xFF5EA8, 10.0, 54, 600),
)

EGG_GLOW_BY_ID = {item.id: item for item in EGG_GLOWS}
DEFAULT_EGG_GLOW = "none"
# Супер-яйцо светится почти всегда и с перекосом в дорогие мутации.
SUPER_GLOW_BOOST = 8


def egg_glow(glow_id: str | None) -> EggGlow:
    return EGG_GLOW_BY_ID.get(str(glow_id or ""), EGG_GLOW_BY_ID[DEFAULT_EGG_GLOW])


def roll_egg_size(rng: random.Random | None = None, boost: float = 1.0) -> str:
    """Размер яйца. `boost` — админский перекос в сторону огромных."""
    rng = rng or random
    boost = max(1.0, float(boost or 1.0))
    weights = [
        item.weight * (boost if item.id == "huge" else 1.0) for item in EGG_SIZES
    ]
    return rng.choices([item.id for item in EGG_SIZES], weights=weights, k=1)[0]


def roll_egg_glow(
    rng: random.Random | None = None,
    super_egg: bool = False,
    boost: float = 1.0,
) -> str:
    """Свечение яйца. `boost` поднимает вес всех мутаций сразу."""
    rng = rng or random
    boost = max(1.0, float(boost or 1.0))
    weights = []
    for item in EGG_GLOWS:
        weight = item.weight
        if item.id != DEFAULT_EGG_GLOW:
            weight *= boost
            if super_egg:
                weight *= SUPER_GLOW_BOOST
        weights.append(weight)
    return rng.choices([item.id for item in EGG_GLOWS], weights=weights, k=1)[0]


def norm_nest_egg(raw: object) -> dict:
    """Приводит запись яйца к короткому виду {"s": размер, "g": свечение}."""
    if isinstance(raw, dict):
        size = egg_size(raw.get("s")).id
        glow = egg_glow(raw.get("g")).id
        return {"s": size, "g": glow, "x": 1 if raw.get("x") else 0}
    # Старый формат: в гнезде просто число яиц без примет.
    return {"s": DEFAULT_EGG_SIZE, "g": DEFAULT_EGG_GLOW, "x": 0}


def make_nest_egg(
    rng: random.Random | None = None,
    super_egg: bool = False,
    boost: float = 1.0,
) -> dict:
    return {
        "s": roll_egg_size(rng, boost),
        "g": roll_egg_glow(rng, super_egg, boost),
        "x": 1 if super_egg else 0,
    }


def nest_eggs_for(
    zone_index: int,
    rng: random.Random | None = None,
    boost: float = 1.0,
) -> list[dict]:
    """Полное гнездо после ночного сброса."""
    return [make_nest_egg(rng, False, boost) for _ in range(NEST_EGGS)]


def hatch_seconds(
    zone_index: int, super_egg: bool = False, size: str | None = None
) -> int:
    if super_egg:
        base = random.randint(SUPER_HATCH[0], SUPER_HATCH[1])
    else:
        index = max(1, min(MAX_ZONE, int(zone_index))) - 1
        base = HATCH_BY_ZONE[index]
    # Крупное яйцо зреет дольше, крошечное — быстрее.
    return max(10, int(round(base * egg_size(size).hatch)))


NIGHT_EVERY = 300         # ночь каждые 5 минут
NIGHT_LENGTH = 15         # и длится 15 секунд
NIGHT_HATCH_BOOST = 25    # ×25 к вылуплению

# Сколько секунд курица бежит до игрока, если он медленнее порога.
CATCH_MIN = 2.0
CATCH_MAX = 7.0


def zone_center(index: int) -> float:
    """Середина зоны по длине коридора."""
    return ZONE_START + (max(1, min(MAX_ZONE, index)) - 0.5) * ZONE_GAP


def world_end() -> float:
    """Дальний край коридора: за последней зоной бежать уже некуда."""
    return ZONE_START + MAX_ZONE * ZONE_GAP


# Гнездо стоит не в центре зоны: к нему надо свернуть в сторону, иначе
# зона читается как одна точка с пустым полем вокруг.
NEST_OFFSETS: tuple[tuple[float, float], ...] = (
    (44.0, -26.0), (-44.0, -26.0), (46.0, 30.0), (-46.0, 30.0),
    (40.0, -34.0), (-40.0, -34.0), (48.0, 24.0), (-48.0, 24.0),
    (42.0, -20.0), (-42.0, 34.0),
)


def nest_offset(index: int) -> tuple[float, float]:
    """Смещение гнезда от центра зоны (x, z)."""
    i = max(1, min(MAX_ZONE, int(index)))
    return NEST_OFFSETS[(i - 1) % len(NEST_OFFSETS)]


def zone_at_z(z: float) -> int:
    """Какая зона на этой координате (0 — ферма).

    Ферма — всё, что ближе `ZONE_START`. Раньше граница отступала на ползоны
    назад, и при широких зонах точка z=0 попадала уже в первую зону.
    """
    if z < ZONE_START:
        return 0
    return max(1, min(MAX_ZONE, int((z - ZONE_START) // ZONE_GAP) + 1))


def farm_distance(index: int) -> float:
    """Сколько бежать от центра зоны до фермы."""
    return abs(zone_center(index) - FARM_Z) + 10.0


def travel_seconds(index: int, speed: int) -> float:
    return farm_distance(index) / move_speed(speed)


def catch_delay(speed: int, zone_index: int) -> float | None:
    """Через сколько курица догонит. None — не догонит никогда.

    Достиг порога зоны — бежишь спокойно. Ниже — догоняют тем позже, чем
    ближе ты к порогу: на нуле курица рядом, у самого порога почти не успевает.
    """
    need = zone(zone_index).need_speed
    if need <= 0 or speed >= need:
        return None
    share = max(0.0, min(1.0, speed / need))
    return CATCH_MIN + (CATCH_MAX - CATCH_MIN) * share


# --------------------------------------------------------------------------- #
# Мутации
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Mutation:
    id: str
    title: str
    income: float       # множитель к доходу карты
    speed: float        # бонус к скорости бега (доля)
    weight: int         # вес внутри выпавшей мутации
    note: str


# Шесть типов из ТЗ плюс два своих, чтобы пул не был пустым.
MUTATIONS: tuple[Mutation, ...] = (
    Mutation("tiny", "Крошечная", 0.90, 0.25, 45_000, "мелкая, зато шустрая"),
    Mutation("wavy", "Волнистая", 1.35, 0.0, 25_000, "ровный плюс к доходу"),
    Mutation("sharp", "Острая", 1.60, 0.05, 15_000, "доход и немного скорости"),
    Mutation("stretched", "Вытянутая", 1.90, 0.0, 8_000, "сильный доход"),
    Mutation("flattened", "Сплюснутая", 1.20, 0.10, 5_000, "скорость важнее дохода"),
    Mutation("pulsing", "Пульсирующая", 2.40, 0.0, 1_500, "редкая, очень доходная"),
    Mutation("crystal", "Кристальная", 3.20, 0.0, 490, "почти вершина"),
    Mutation("huge", "Огромная", 10.00, 0.0, 10, "джекпот, 1 на 10 000"),
)

MUTATION_BY_ID = {item.id: item for item in MUTATIONS}
MUTATION_TOTAL_WEIGHT = sum(item.weight for item in MUTATIONS)

# Шанс, что у вылупившейся карты вообще есть мутация.
MUTATION_CHANCE = 0.40
# Супер-яйцо: почти гарантия и с сильным перекосом в сторону крупных.
SUPER_MUTATION_CHANCE = 0.95
SUPER_RARE_BOOST = 60


def roll_mutation(rng: random.Random | None = None, super_egg: bool = False) -> str | None:
    rng = rng or random
    chance = SUPER_MUTATION_CHANCE if super_egg else MUTATION_CHANCE
    if rng.random() >= chance:
        return None
    weights = []
    for item in MUTATIONS:
        weight = item.weight
        # у супер-яйца редкие типы весят в разы больше
        if super_egg and item.weight <= 1_500:
            weight *= SUPER_RARE_BOOST
        weights.append(weight)
    return rng.choices([item.id for item in MUTATIONS], weights=weights, k=1)[0]


def mutation_multiplier(mutation: str | None) -> float:
    if not mutation:
        return 1.0
    item = MUTATION_BY_ID.get(mutation)
    return item.income if item else 1.0


def mutation_speed_bonus(mutation: str | None) -> float:
    if not mutation:
        return 0.0
    item = MUTATION_BY_ID.get(mutation)
    return item.speed if item else 0.0


def egg_income(
    zone_index: int,
    size: str | None = None,
    mutation: str | None = None,
    glow: str | None = None,
) -> float:
    """Сколько монет фермы в секунду даст яйцо из этой зоны.

    Доход складывается из трёх независимых множителей: размер яйца,
    форма (старые мутации) и свечение (золото/алмаз/радуга).
    """
    base = income_for(zone(zone_index).rarity)
    return (
        base
        * egg_size(size).income
        * mutation_multiplier(mutation)
        * egg_glow(glow).income
    )


# --------------------------------------------------------------------------- #
# Прокачка мутации
# --------------------------------------------------------------------------- #

MUTATION_UPGRADE_COST = 1_000_000_000   # 1 млрд очков основной игры
MUTATION_UPGRADE_MAX = 10               # пассив, но не бесконечно
MUTATION_UPGRADE_MIN_CHANCE = 0.000005  # 1 на 200 000 — 100к очков в сутки


@dataclass(frozen=True)
class UpgradeOutcome:
    id: str
    title: str
    weight: int
    income: float = 0.0     # прибавка к множителю дохода
    speed: float = 0.0      # прибавка к скорости
    points: int = 0         # очков основной игры в сутки
    cases: int = 0          # кейсов в сутки
    gems: int = 0           # кристаллов в сутки
    lose: bool = False      # мутация сгорает


UPGRADE_OUTCOMES: tuple[UpgradeOutcome, ...] = (
    UpgradeOutcome("lose", "Мутация сгорела", 35_000, lose=True),
    UpgradeOutcome("inc10", "+10% к доходу", 30_000, income=0.10),
    UpgradeOutcome("inc25", "+25% к доходу", 15_000, income=0.25),
    UpgradeOutcome("inc50", "+50% к доходу", 8_000, income=0.50),
    UpgradeOutcome("spd5", "+5% к скорости", 6_000, speed=0.05),
    UpgradeOutcome("cases2", "2 кейса в сутки", 3_000, cases=2),
    UpgradeOutcome("gems3", "3 кристалла в сутки", 2_000, gems=3),
    UpgradeOutcome("combo", "+10% доход и +5% скорость", 900, income=0.10, speed=0.05),
    UpgradeOutcome("inc100", "+100% к доходу", 99, income=1.0),
    UpgradeOutcome("points", "100 000 очков в сутки", 1, points=100_000),
)

UPGRADE_TOTAL_WEIGHT = sum(item.weight for item in UPGRADE_OUTCOMES)


def roll_upgrade(rng: random.Random | None = None) -> UpgradeOutcome:
    rng = rng or random
    return rng.choices(
        list(UPGRADE_OUTCOMES),
        weights=[item.weight for item in UPGRADE_OUTCOMES],
        k=1,
    )[0]


# --------------------------------------------------------------------------- #
# Ночь
# --------------------------------------------------------------------------- #

NIGHT_EPOCH = 0  # считаем от начала эпохи, чтобы расписание было общим


def night_state(moment: datetime | None = None) -> dict:
    """Ночь общая для всех: 15 секунд каждые 5 минут по UTC."""
    moment = moment or datetime.now(timezone.utc)
    stamp = int(moment.timestamp())
    key = stamp // NIGHT_EVERY
    offset = stamp % NIGHT_EVERY
    is_night = offset < NIGHT_LENGTH
    return {
        "night": is_night,
        "left": NIGHT_LENGTH - offset if is_night else 0,
        "next_in": NIGHT_EVERY - offset if not is_night else 0,
        "key": key,
    }


# --------------------------------------------------------------------------- #
# Яйца на ферме и петы
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class FarmPet:
    id: str
    title: str
    emoji: str
    income: int
    weight: int
    note: str


# «Крутое яйцо» за 99 💎: семь петов, доход фиксированный.
FARM_PETS: tuple[FarmPet, ...] = (
    FarmPet("chick", "Цыплёнок", "🐤", 5_000, 45_000, "обычный"),
    FarmPet("pig", "Поросёнок", "🐷", 25_000, 25_000, "почаще"),
    FarmPet("cow", "Корова", "🐮", 100_000, 15_000, "крепкий середняк"),
    FarmPet("sheep", "Овечка", "🐑", 500_000, 8_000, "хороший доход"),
    FarmPet("dragon", "Дракончик", "🐲", 5_000_000, 5_000, "сильный"),
    FarmPet("phoenix", "Феникс", "🔥", 50_000_000, 1_900, "почти топ"),
    FarmPet("cosmic", "Космический кот", "🌌", 500_000_000, 100, "джекпот"),
)

FARM_PET_BY_ID = {item.id: item for item in FARM_PETS}
EQUIPPED_PETS = 3

PREMIUM_EGG_GEMS = 99
PREMIUM_EGG_PACK = 50
PREMIUM_EGG_PACK_GEMS = 3_399
HATCH_ALL_GEMS = 199
HATCH_ONE_GEMS = 40


def roll_pet(rng: random.Random | None = None) -> FarmPet:
    rng = rng or random
    return rng.choices(
        list(FARM_PETS), weights=[item.weight for item in FARM_PETS], k=1
    )[0]


# --------------------------------------------------------------------------- #
# Загон
# --------------------------------------------------------------------------- #

SLOT_FIRST = 25_000
SLOT_RATIO = 3.5


def slot_cost(slots: int) -> int:
    """Цена следующего слота загона (10 → 11 ... 19 → 20)."""
    step = max(0, int(slots) - FARM_SLOTS_BASE)
    return int(round(SLOT_FIRST * SLOT_RATIO ** step))


# --------------------------------------------------------------------------- #
# Скупщик петов
# --------------------------------------------------------------------------- #

# Стоит сбоку от загона. Платит за пета его доходом за минуту, но забирает
# комиссию: так пета выгоднее держать, а сдавать — только лишних.
BUYER_COMMISSION = 0.15
BUYER_SECONDS = 60
# Прилавок стоит справа от загона, перед ним: внутри загонов всё занято
# клетками, а тут и подойти удобно, и не мешает дорожке.
BUYER_X = 19.0
BUYER_Z = 4.5


def sell_price(income: int) -> int:
    """Сколько монет фермы дадут за пета с таким доходом."""
    return max(1, int(round(float(income) * BUYER_SECONDS * (1 - BUYER_COMMISSION))))


# --------------------------------------------------------------------------- #
# Скины персонажа
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Skin:
    id: str
    title: str
    body: int       # цвет торса и рук
    legs: int       # цвет ног
    accent: int     # шляпа/накидка
    glow: bool = False
    model: str = ""  # готовая 3D-модель вместо собранного персонажа


# Плоские яркие цвета — как в Roblox: никаких текстур, только заливка.
SKINS: tuple[Skin, ...] = (
    Skin("classic", "Классик", 0x3fa7d6, 0x24506b, 0xffd166),
    Skin("neon", "Неон", 0x38f58a, 0x0f5132, 0xccff00, glow=True),
    Skin("gold", "Золото", 0xffc63d, 0x8a5b00, 0xfff3b0, glow=True),
    Skin("ice", "Лёд", 0x9fe8ff, 0x3f7f9c, 0xffffff),
    Skin("shadow", "Тень", 0x2b2547, 0x14101f, 0x8d7bff, glow=True),
    Skin("rainbow", "Радуга", 0xff5ea8, 0x7a2bff, 0x5ef2ff, glow=True),
    Skin("tyler-durden", "Тайлер Дерден", 0xb02020, 0x2a2f3a, 0xd62828,
         model="/static/skins/tyler.json"),
    Skin("macdonald", "Макдональд", 0xe8b06a, 0x8a5a2a, 0xffffff,
         model="/static/skins/macdonald.json"),
    Skin("lime", "Лайм", 0xa8e05f, 0x3d6b21, 0xf2ff9e, glow=True),
    Skin("pirate", "Пират", 0xc9a227, 0x2b2118, 0x8b1a1a),
    Skin("space", "Космос", 0x2a2f6b, 0x141733, 0x8d7bff, glow=True),
    Skin("rose", "Роза", 0xff9ec4, 0x8a2a52, 0xfff0f6),
    Skin("zombie", "Зомби", 0x7ba05b, 0x3f5230, 0xa4c380),
)

SKIN_BY_ID = {item.id: item for item in SKINS}
DEFAULT_SKIN = "classic"


def skin(skin_id: str | None) -> Skin:
    return SKIN_BY_ID.get(str(skin_id or ""), SKIN_BY_ID[DEFAULT_SKIN])


# --------------------------------------------------------------------------- #
# Одежда: футболка/штаны и аксессуар. Цвета плоские, полоски рисует клиент.
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Outfit:
    id: str
    title: str
    shirt: int
    pants: int
    stripes: bool = False


OUTFITS: tuple[Outfit, ...] = (
    Outfit("tee", "Футболка", 0x2f8fdb, 0x2a3d5c),
    Outfit("hoodie", "Худи", 0x6b7280, 0x2b3140),
    Outfit("jacket", "Куртка", 0xd94f4f, 0x22262e),
    Outfit("suit", "Костюм", 0x1f2937, 0x111827),
    Outfit("sport", "Спорт", 0x35c46a, 0x1f6f45, stripes=True),
    Outfit("lab", "Халат", 0xe8eef5, 0x9aa7b5),
    Outfit("armor", "Броня", 0x8b95a5, 0x5a6473),
    Outfit("neon", "Неон", 0x2ee6c8, 0x14343a, stripes=True),
)

OUTFIT_BY_ID = {item.id: item for item in OUTFITS}
DEFAULT_OUTFIT = "tee"


def outfit(outfit_id: str | None) -> Outfit:
    return OUTFIT_BY_ID.get(str(outfit_id or ""), OUTFIT_BY_ID[DEFAULT_OUTFIT])


@dataclass(frozen=True)
class Accessory:
    id: str
    title: str
    color: int


ACCESSORIES: tuple[Accessory, ...] = (
    Accessory("none", "Без всего", 0),
    Accessory("cap", "Кепка", 0xffd166),
    Accessory("glasses", "Очки", 0x1b2230),
    Accessory("phones", "Наушники", 0xff5ea8),
    Accessory("pack", "Рюкзак", 0x7a5230),
    Accessory("horns", "Рога", 0xe8e2d6),
    Accessory("crown", "Корона", 0xffd166),
)

ACCESSORY_BY_ID = {item.id: item for item in ACCESSORIES}
DEFAULT_ACCESSORY = "cap"


def accessory(accessory_id: str | None) -> Accessory:
    return ACCESSORY_BY_ID.get(
        str(accessory_id or ""), ACCESSORY_BY_ID[DEFAULT_ACCESSORY]
    )


# --------------------------------------------------------------------------- #
# Сводка для клиента
# --------------------------------------------------------------------------- #


def config() -> dict:
    """Всё, что нужно странице, чтобы построить мир и посчитать цифры."""
    return {
        "zones": [
            {
                "i": item.index,
                "rarity": item.rarity,
                "title": item.title,
                "need": item.need_speed,
                "income": item.income,
                "chicken": item.chicken,
                "z": zone_center(item.index),
                "nest_x": nest_offset(item.index)[0],
                "nest_z": nest_offset(item.index)[1],
                "level": level_for_zone(item.index),
            }
            for item in ZONES
        ],
        "treadmill": {
            "levels": TREADMILL_LEVELS,
            "first": TREADMILL_FIRST,
            "last": TREADMILL_LAST,
            "costs": [treadmill_cost(n) for n in range(1, TREADMILL_LEVELS + 1)],
            "speeds": [speed_at(n) for n in range(1, TREADMILL_LEVELS + 1)],
        },
        "world": {
            "farm_z": FARM_Z,
            "zone_start": ZONE_START,
            "zone_gap": ZONE_GAP,
            "zone_w": ZONE_W,
            "z_end": world_end(),
            "nest_eggs": NEST_EGGS,
            "egg_slots": EGG_SLOTS,
            "farm_slots": FARM_SLOTS_BASE,
            "farm_slots_max": FARM_SLOTS_MAX,
            "carry": CARRY_LIMIT,
            "withdraw": WITHDRAW_PER_DAY,
            "hatch": list(HATCH_BY_ZONE),
            "hatch_super": list(SUPER_HATCH),
            "night_every": NIGHT_EVERY,
            "night_len": NIGHT_LENGTH,
            "night_boost": NIGHT_HATCH_BOOST,
            "move_base": MOVE_BASE,
            "move_step": MOVE_PER_DOUBLING,
            "tread_x": TREAD_X,
            "tread_z": TREAD_Z,
            "train_rate": TRAIN_PER_SECOND,
            "train_radius": TRAIN_RADIUS,
            "club_range": CLUB_RANGE,
            "club_cd": CLUB_COOLDOWN,
            "trap_count": TRAP_COUNT,
            "trap_hold": TRAP_HOLD,
            "trap_radius": TRAP_RADIUS,
        },
        "admin": {
            "track_mult": ADMIN_TRACK_MULT,
            "track_x": ADMIN_TRACK_X,
            "track_z": ADMIN_TRACK_Z,
            "track_radius": ADMIN_TRACK_RADIUS,
        },
        "mutations": [
            {
                "id": item.id,
                "title": item.title,
                "income": item.income,
                "speed": item.speed,
                "note": item.note,
            }
            for item in MUTATIONS
        ],
        "egg_sizes": [
            {
                "id": item.id,
                "title": item.title,
                "income": item.income,
                "scale": item.scale,
                "hatch": item.hatch,
            }
            for item in EGG_SIZES
        ],
        "egg_glows": [
            {
                "id": item.id,
                "title": item.title,
                "color": "#%06x" % item.color,
                "income": item.income,
                "particles": item.particles,
            }
            for item in EGG_GLOWS
        ],
        "pets": [
            {"id": item.id, "title": item.title, "emoji": item.emoji, "income": item.income}
            for item in FARM_PETS
        ],
        "buyer": {
            "x": BUYER_X,
            "z": BUYER_Z,
            "commission": BUYER_COMMISSION,
            "seconds": BUYER_SECONDS,
        },
        "skins": [
            {
                "id": item.id,
                "title": item.title,
                "body": "#%06x" % item.body,
                "legs": "#%06x" % item.legs,
                "accent": "#%06x" % item.accent,
                "glow": item.glow,
                "model": item.model,
            }
            for item in SKINS
        ],
        "outfits": [
            {
                "id": item.id,
                "title": item.title,
                "shirt": "#%06x" % item.shirt,
                "pants": "#%06x" % item.pants,
                "stripes": item.stripes,
            }
            for item in OUTFITS
        ],
        "accessories": [
            {"id": item.id, "title": item.title, "color": "#%06x" % item.color}
            for item in ACCESSORIES
        ],
        "prices": {
            "premium_egg": PREMIUM_EGG_GEMS,
            "pack": PREMIUM_EGG_PACK,
            "pack_gems": PREMIUM_EGG_PACK_GEMS,
            "hatch_all": HATCH_ALL_GEMS,
            "hatch_one": HATCH_ONE_GEMS,
            "mutation_up": MUTATION_UPGRADE_COST,
        },
    }
