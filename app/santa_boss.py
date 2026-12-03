"""Секретный босс «Санта Егор»: сложности, награды и числа боя.

Отдельный режим: одна арена, один босс, фиксированная награда. Ходить
по локациям не надо — зашёл, подрался, вышел. Правила держим здесь,
чтобы сервер и клиент считали одинаково.
"""

from __future__ import annotations

from dataclasses import dataclass

# Оружие в боссе одно и не меняется.
BOW_DAMAGE = 75
BOW_COOLDOWN = 0.35          # выстрел раз в треть секунды
PLAYER_HP = 100

# Урон атак босса
GIFT_DAMAGE = 50             # подарок-спиннер
ELF_DAMAGE = 5               # эльф Амир с одного удара
SLED_DAMAGE = 75             # наезд на санях

BOSS_HP_BASE = 2500
BOSS_HP_STEP = 500
MAX_PLAYERS = 5
TEAM_HP_BONUS = 0.5          # +50% хп за каждого игрока сверх первого

# Сколько ждать между ударами, чтобы нельзя было накрутить урон
HIT_COOLDOWN = 0.3


@dataclass(frozen=True)
class Level:
    index: int
    id: str
    title: str
    hp: int
    # награда
    points: int = 0
    crystals: int = 0
    cases_g: int = 0
    cases_d: int = 0
    spins: int = 0
    eggs: int = 0
    pets: tuple[str, ...] = ()


# Награды — из ответов владельца, по одной на сложность.
LEVELS: tuple[Level, ...] = (
    Level(1, "easy", "Обычный", BOSS_HP_BASE, cases_d=1),
    Level(2, "hard", "Сложный", BOSS_HP_BASE + BOSS_HP_STEP, points=50_000),
    Level(3, "veryhard", "Очень сложный", BOSS_HP_BASE + 2 * BOSS_HP_STEP,
          crystals=25),
    Level(4, "expert", "Экспертный", BOSS_HP_BASE + 3 * BOSS_HP_STEP, eggs=5),
    Level(5, "master", "Мастерский", BOSS_HP_BASE + 4 * BOSS_HP_STEP, spins=25),
    Level(6, "impossible", "Невозможный", BOSS_HP_BASE + 5 * BOSS_HP_STEP,
          spins=30, cases_g=15, cases_d=3, crystals=50, pets=("mani",)),
)

LEVEL_BY_ID = {level.id: level for level in LEVELS}


def level(level_id: str | None) -> Level:
    return LEVEL_BY_ID.get(str(level_id or ""), LEVELS[0])


def team_hp(base_hp: int, players: int) -> int:
    """В команде босс толще: иначе толпой его сносят за десять секунд."""
    extra = max(0, min(MAX_PLAYERS, int(players)) - 1)
    return int(round(base_hp * (1 + TEAM_HP_BONUS * extra)))


def reward_text(level_item: Level) -> str:
    """Человеческая строка награды для интерфейса."""
    parts: list[str] = []
    if level_item.cases_d:
        parts.append(f"{level_item.cases_d} кейс 7Д")
    if level_item.cases_g:
        parts.append(f"{level_item.cases_g} кейсов 7Г")
    if level_item.points:
        parts.append(f"{level_item.points:,} очков".replace(",", " "))
    if level_item.crystals:
        parts.append(f"{level_item.crystals} кристаллов")
    if level_item.eggs:
        parts.append(f"{level_item.eggs} яиц в инкубатор")
    if level_item.spins:
        parts.append(f"{level_item.spins} круток")
    if level_item.pets:
        parts.append("пет Мэни")
    return " · ".join(parts) if parts else "ничего"


def config() -> dict:
    return {
        "levels": [
            {
                "id": item.id,
                "title": item.title,
                "hp": item.hp,
                "reward": reward_text(item),
            }
            for item in LEVELS
        ],
        "bow": {"damage": BOW_DAMAGE, "cooldown": BOW_COOLDOWN},
        "player_hp": PLAYER_HP,
        "damage": {
            "gift": GIFT_DAMAGE,
            "elf": ELF_DAMAGE,
            "sled": SLED_DAMAGE,
        },
        "team": {"max": MAX_PLAYERS, "hp_bonus": TEAM_HP_BONUS},
    }
