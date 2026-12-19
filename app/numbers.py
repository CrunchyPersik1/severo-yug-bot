"""СевероНомера: крутилка российских автомобильных номеров.

Правила без базы: за 1 000 очков игрок крутит случайный номер формата
«А777АА 77» — три буквы из разрешённых ГИБДД, три цифры и код региона.
Номер получает редкость (чисто номерную, к редкостям карточек отношения
не имеет), состояние (новая / старая / потрёпанная / убитая) и цену:
чем красивее комбинация и чем живее железо — тем дороже продашь.

Красота считается суммой баллов:
  * цифры — тройные (777, 888...), круглые (100, 200...), нулевые (001...),
    лесенки (123, 321...), зеркальные (101...), с повторами (771, 117...);
  * буквы — блатные серии (АМР, ЕКХ, ООО, СМИ, МВД, ФСО), одинаковые
    (ААА...), зеркальные (АВА) и с повтором (ААВ, АВВ);
  * регион — элитные (777, 799, 797), московские/питерские/крымские (77, 99,
    97, 177, 197, 199, 78, 98, 178, 198, 82, 182) и просто хорошие (66, 196,
    16, 116, 716, 23, 123, 86, 89...).
Сумма баллов переводит номер в редкость, а цена внутри редкости растёт
с баллами и умножается на состояние пластины.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

SPIN_COST = 1000
GARAGE_SLOTS = 16
PITY_AFTER = 10            # прокруток подряд без редкого+ — и следующая гарантированно редкая+

# Буквы, которые ГИБДД разрешает на российских номерах (без Й, Ц, Щ, Ъ, Ы, Ь).
LETTERS = "АВЕКМНОРСТУХ"

# Блатные серии: три буквы, которые на дороге стоят дороже иного дома.
SERIES = {
    "АМР": 100,
    "ЕКХ": 100,
    "ООО": 88,
    "СМИ": 80,
    "МВД": 80,
    "ФСО": 75,
}

# Регионы: элитные, блатные (Москва, Питер, Крым) и просто приятные.
REGION_ELITE = ("777", "799", "797")
REGION_NICE = ("77", "97", "99", "177", "197", "199",
               "78", "98", "178", "198", "82", "182")
REGION_GOOD = ("66", "196", "96", "116", "716", "16", "161",
               "23", "93", "123", "193",
               "86", "186", "89", "189", "102", "702", "02")
REGION_COMMON = (
    "01", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13",
    "14", "15", "17", "18", "19", "20", "21", "22", "24", "25", "26", "27",
    "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39",
    "40", "41", "42", "43", "44", "45", "46", "47", "48", "49", "50", "51",
    "52", "53", "54", "55", "56", "57", "58", "59", "60", "61", "62", "63",
    "64", "65", "67", "68", "69", "70", "71", "72", "73", "74", "75", "76",
)

# Вероятности категорий региона (сумма — 1000).
REGION_WEIGHTS = {"common": 700, "good": 220, "nice": 78, "elite": 2}

# Лесенки и красивые последовательности цифр.
LADDERS = ("012", "123", "234", "345", "456", "567", "678", "789",
           "210", "321", "432", "543", "654", "765", "876", "987")
STEP_LADDERS = ("024", "135", "246", "357", "468", "579",
                "420", "531", "642", "753", "864", "975")

# Состояние пластины: множитель цены и вес при выпадении.
CONDITIONS: dict[str, dict[str, Any]] = {
    "new":    {"title": "Новая",       "note": "блестит, ни царапины", "mult": 1.0,  "weight": 25},
    "old":    {"title": "Старая",      "note": "пожила, но ещё держится", "mult": 0.75, "weight": 35},
    "shabby": {"title": "Потрёпанная", "note": "вмятины и ржавчина", "mult": 0.5,  "weight": 25},
    "killed": {"title": "Убитая",      "note": "живёт последний день", "mult": 0.25, "weight": 15},
}

# Редкости номеров. К редкостям карточек отношения не имеют.
RARITIES: dict[str, dict[str, Any]] = {
    "common": {
        "title": "Обычный", "color": "#9fb0c7", "lo": 0, "hi": 44,
        "pmin": 150, "pmax": 380,
    },
    "rare": {
        "title": "Редкий", "color": "#4da3ff", "lo": 45, "hi": 69,
        "pmin": 850, "pmax": 2600,
    },
    "epic": {
        "title": "Эпический", "color": "#a970ff", "lo": 70, "hi": 99,
        "pmin": 3300, "pmax": 8500,
    },
    "mythic": {
        "title": "Мифический", "color": "#ff5d6c", "lo": 100, "hi": 124,
        "pmin": 11500, "pmax": 30000,
    },
    "legendary": {
        "title": "Легендарный", "color": "#ffb84d", "lo": 125, "hi": 149,
        "pmin": 52000, "pmax": 140000,
    },
    "secret": {
        "title": "Секретный", "color": "#5ff2e0", "lo": 150, "hi": 300,
        "pmin": 330000, "pmax": 1100000,
    },
}
RARITY_ORDER = ("common", "rare", "epic", "mythic", "legendary", "secret")


@dataclass(frozen=True)
class Plate:
    digits: str
    letters: str
    region: str
    rarity: str
    condition: str
    score: int
    price: int

    @property
    def text(self) -> str:
        return plate_text(self.digits, self.letters, self.region)


def plate_text(digits: str, letters: str, region: str) -> str:
    """«А 777 АА 77» → «А777АА 77»."""
    return f"{letters[0]}{digits}{letters[1:]} {region}"


# --------------------------------------------------------------------------- #
# Красота номера
# --------------------------------------------------------------------------- #


def digits_score(digits: str) -> int:
    a, b, c = digits[0], digits[1], digits[2]
    if digits == "777":
        return 100
    if digits == "888":
        return 95
    if digits in ("666", "999"):
        return 90
    if digits == "000":
        return 90
    if a == b == c:
        return 72                       # 111, 222, 333, 444, 555
    if digits in ("100", "200", "300", "400", "500", "600", "700", "800"):
        return 58                       # круглые сотни (900 — уже тройка)
    if digits == "007":
        return 60
    if digits in ("001", "002", "003", "004", "005", "006", "008", "009"):
        return 46                       # нулевые
    if digits in LADDERS:
        return 52
    if digits in STEP_LADDERS:
        return 40
    if a == c and a != "0":
        return 36                       # зеркальные 101, 202 ... 909
    if a == c:
        return 28                       # 010, 020 ... 090
    if a == b or b == c:
        return 20                       # две одинаковые цифры
    return 0


def letters_score(letters: str) -> int:
    if letters in SERIES:
        return SERIES[letters]
    if letters[0] == letters[1] == letters[2]:
        return 56                       # ААА, ВВВ ... ХХХ
    if letters[0] == letters[2]:
        return 28                       # АВА
    if letters[0] == letters[1] or letters[1] == letters[2]:
        return 14                       # ААВ, АВВ
    return 0


def region_tier(region: str) -> str:
    if region in REGION_ELITE:
        return "elite"
    if region in REGION_NICE:
        return "nice"
    if region in REGION_GOOD:
        return "good"
    return "common"


REGION_SCORE = {"elite": 100, "nice": 56, "good": 26, "common": 0}


def beauty(digits: str, letters: str, region: str) -> int:
    return digits_score(digits) + letters_score(letters) + REGION_SCORE[region_tier(region)]


def rarity_for(score: int) -> str:
    for key in RARITY_ORDER:
        spec = RARITIES[key]
        if spec["lo"] <= score <= spec["hi"]:
            return key
    return "secret"


def _round_price(value: float) -> int:
    if value < 1000:
        return int(round(value / 10.0) * 10)
    if value < 10000:
        return int(round(value / 50.0) * 50)
    if value < 100000:
        return int(round(value / 500.0) * 500)
    return int(round(value / 1000.0) * 1000)


def price_for(score: int, condition: str) -> tuple[str, int]:
    """Редкость и цена номера по баллам и состоянию."""
    rarity = rarity_for(score)
    spec = RARITIES[rarity]
    span = max(1, spec["hi"] - spec["lo"])
    frac = max(0.0, min(1.0, (score - spec["lo"]) / span))
    base = spec["pmin"] + (spec["pmax"] - spec["pmin"]) * frac
    mult = CONDITIONS.get(condition, CONDITIONS["old"])["mult"]
    return rarity, max(10, _round_price(base * mult))


def evaluate(digits: str, letters: str, region: str, condition: str,
             bonus: int = 0) -> Plate:
    score = beauty(digits, letters, region) + int(bonus or 0)
    rarity, price = price_for(score, condition)
    return Plate(digits, letters, region, rarity, condition, score, price)


# --------------------------------------------------------------------------- #
# Генерация
# --------------------------------------------------------------------------- #


def _pick_weighted(rng: random.Random, table: dict[str, int]) -> str:
    roll = rng.randrange(sum(table.values()))
    acc = 0
    for key, weight in table.items():
        acc += weight
        if roll < acc:
            return key
    return next(iter(table))


def _pick_region(rng: random.Random, bias: int = 0) -> str:
    weights = dict(REGION_WEIGHTS)
    if bias > 0:
        # забираем вес у обычных регионов и отдаём элитным
        shift = min(220, 80 * int(bias))
        weights["common"] = max(200, weights["common"] - shift)
        weights["good"] += int(shift * 0.5)
        weights["nice"] += int(shift * 0.4)
        weights["elite"] += int(shift * 0.1)
    tier = _pick_weighted(rng, weights)
    pool = {
        "elite": REGION_ELITE,
        "nice": REGION_NICE,
        "good": REGION_GOOD,
        "common": REGION_COMMON,
    }[tier]
    return rng.choice(pool)


def _pick_digits(rng: random.Random) -> str:
    return f"{rng.randrange(1000):03d}"


def _pick_letters(rng: random.Random) -> str:
    return "".join(rng.choice(LETTERS) for _ in range(3))


def _pick_condition(rng: random.Random, bias: int = 0) -> str:
    weights = {key: int(spec["weight"]) for key, spec in CONDITIONS.items()}
    if bias > 0:
        shift = min(24, 7 * int(bias))
        weights["new"] += shift
        weights["killed"] = max(2, weights["killed"] - shift)
    return _pick_weighted(rng, weights)


def _raw_roll(rng: random.Random, mods: dict[str, Any] | None = None) -> Plate:
    mods = mods or {}
    digits = _pick_digits(rng)
    letters = _pick_letters(rng)
    region = _pick_region(rng, int(mods.get("region_bias", 0)))
    condition = _pick_condition(rng, int(mods.get("condition_bias", 0)))
    return evaluate(digits, letters, region, condition,
                    int(mods.get("score_bonus", 0)))


def roll(rng: random.Random | None = None, min_rarity: str | None = None,
         mods: dict[str, Any] | None = None) -> Plate:
    """Одна крутка. min_rarity — гарантия («редкий» и выше) после серии неудач.

    mods — сводка купленных улучшений: бонус баллов, смещение регионов и
    состояния. Без улучшений результат совпадает с обычной круткой.
    """
    rng = rng or random.Random()
    mods = mods or {}
    need = RARITY_ORDER.index(min_rarity) if min_rarity in RARITY_ORDER else -1
    if need <= 0:
        return _raw_roll(rng, mods)
    for _ in range(400):
        plate = _raw_roll(rng, mods)
        if RARITY_ORDER.index(plate.rarity) >= need:
            return plate
    # страховка от зацикливания: собираем редкий номер руками
    digits = rng.choice(("777", "888", "123", "001", "100", "777"))
    letters = rng.choice(("АМР", "ЕКХ", "ААА", "ООО"))
    region = rng.choice(REGION_NICE + REGION_ELITE)
    return evaluate(digits, letters, region, _pick_condition(rng),
                    int(mods.get("score_bonus", 0)))


def config() -> dict[str, Any]:
    """Всё, что нужно странице: цены, редкости, состояния, правила."""
    return {
        "cost": SPIN_COST,
        "slots": GARAGE_SLOTS,
        "pity_after": PITY_AFTER,
        "letters": LETTERS,
        "rarities": [
            {
                "id": key,
                "title": RARITIES[key]["title"],
                "color": RARITIES[key]["color"],
                "pmin": RARITIES[key]["pmin"],
                "pmax": RARITIES[key]["pmax"],
            }
            for key in RARITY_ORDER
        ],
        "conditions": [
            {"id": key, "title": spec["title"], "note": spec["note"], "mult": spec["mult"]}
            for key, spec in CONDITIONS.items()
        ],
        "series": list(SERIES),
    }
