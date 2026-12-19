"""Дерево улучшений «СевероНомеров».

Узлы — шестиугольники на гексагональной сетке: центр и шесть ветвей.
Координаты (q, r) аксиальные; страница сама превращает их в точки SVG.
Эффекты складываются в единый словарь и применяются в numbers.py / numbers_repo.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Upgrade:
    id: str
    title: str
    short: str
    desc: str
    cost: int
    q: int
    r: int
    branch: str
    requires: tuple[str, ...]
    effect: str
    value: float
    max_level: int = 1


CORE = Upgrade(
    "core", "Ядро", "Гараж открыт\n16 слотов", "База Norris: отсюда растут все ветви улучшений.",
    0, 0, 0, "core", (), "none", 0,
)

UPGRADES: dict[str, Upgrade] = {
    node.id: node for node in (
        CORE,
        # ── вправо: гараж ──────────────────────────────────────────────
        Upgrade("garage1", "Ангар", "+2 слота\nв гараже", "Два лишних места под номера.",
                8000, 1, 0, "garage", ("core",), "garage_slots", 2),
        Upgrade("garage2", "Стоянка", "+2 слота\nв гараже", "Ещё два места — коллекция растёт.",
                18000, 2, 0, "garage", ("garage1",), "garage_slots", 2),
        Upgrade("garage3", "Паркинг", "+3 слота\nв гараже", "Большой паркинг для редких находок.",
                42000, 3, 0, "garage", ("garage2",), "garage_slots", 3),
        # ── вверх: скорость крутки ────────────────────────────────────
        Upgrade("speed1", "Разгон", "крутка\n−20% времени", "Барабан крутится заметно быстрее.",
                6000, 0, -1, "speed", ("core",), "spin_speed", 0.80),
        Upgrade("speed2", "Турбо", "крутка\n−25% времени", "Ещё быстрее — азарт не ждёт.",
                15000, 0, -2, "speed", ("speed1",), "spin_speed", 0.75),
        Upgrade("speed3", "Ракета", "крутка\n−25% времени", "Почти мгновенный результат.",
                36000, 0, -3, "speed", ("speed2",), "spin_speed", 0.75),
        # ── влево: несколько круток за раз ────────────────────────────
        Upgrade("multi1", "Двойной", "2 крутки\nза раз", "Одна кнопка — два номера и две проверки удачи.",
                15000, -1, 0, "multi", ("core",), "spins_per_click", 2),
        Upgrade("multi2", "Тройной", "3 крутки\nза раз", "Три номера за один заход. Дорого, но быстро.",
                48000, -2, 0, "multi", ("multi1",), "spins_per_click", 3),
        # ── вниз-влево: удача ─────────────────────────────────────────
        Upgrade("luck1", "Удача", "+2 балла\nк красоте", "Немного подкручивает баллы каждого номера.",
                10000, -1, 1, "luck", ("core",), "score_bonus", 2),
        Upgrade("luck2", "Фортуна", "+3 балла\nк красоте", "Ещё больше шансов на редкость.",
                26000, -2, 2, "luck", ("luck1",), "score_bonus", 3),
        # ── вверх-вправо: состояние ───────────────────────────────────
        Upgrade("cond1", "Хром", "чаще новые\nномера", "Пластина реже бывает убитой.",
                12000, 1, -1, "cond", ("core",), "condition_bias", 1),
        Upgrade("cond2", "Полировка", "ещё чаще\nновые", "Блестящие номера выпадают почти всегда.",
                30000, 2, -2, "cond", ("cond1",), "condition_bias", 2),
        # ── вниз: регионы ─────────────────────────────────────────────
        Upgrade("region1", "Столица", "чаще элитные\nрегионы", "Сдвиг вероятностей в сторону 77/99/777.",
                14000, 0, 1, "region", ("core",), "region_bias", 1),
        Upgrade("region2", "Элита", "ещё элитнее\nрегионы", "777 и 799 выпадают заметно чаще.",
                34000, 0, 2, "region", ("region1",), "region_bias", 2),
        # ── вниз-вправо: перепродажа ──────────────────────────────────
        Upgrade("sell1", "Перекуп", "+12%\nк продаже", "Продаёшь дороже — окупаемость круток растёт.",
                9000, 1, 1, "sell", ("core",), "sell_bonus", 0.12),
        Upgrade("sell2", "Автосалон", "+18%\nк продаже", "Солидная наценка на каждый проданный номер.",
                24000, 2, 2, "sell", ("sell1",), "sell_bonus", 0.18),
        # ── вверх-влево: гарантия ─────────────────────────────────────
        Upgrade("pity1", "Страховка", "гарантия\nчерез 8", "Редкий+ придёт раньше: порог −2 крутки.",
                16000, -1, -1, "pity", ("core",), "pity_reduction", 2),
        Upgrade("pity2", "Полис", "гарантия\nчерез 6", "Ещё два сухих spins — и guaranteed rare.",
                38000, -2, -2, "pity", ("pity1",), "pity_reduction", 2),
        # ── нижняя ветвь: авто ────────────────────────────────────────
        Upgrade("auto1", "Автопрокрут", "крутит\nсам", "Открывает режим авто: крутки идут по таймеру.",
                25000, -1, 2, "auto", ("core",), "auto_unlock", 1),
        Upgrade("auto2", "Автопродажа", "сливает\nредкости", "Выбираешь редкости для авто-слива — остальное в гараж.",
                55000, -2, 3, "auto", ("auto1",), "autosell_unlock", 1),
        Upgrade("auto3", "Конвейер", "авто\n−30% паузы", "Автокрутки идут чуть чаще.",
                45000, 0, 3, "auto", ("auto1",), "auto_speed", 0.70),
    )
}

BRANCH_COLORS = {
    "core": "#8fd0ff",
    "garage": "#4da3ff",
    "speed": "#7be3ff",
    "multi": "#a970ff",
    "luck": "#ffd166",
    "cond": "#5ff2e0",
    "region": "#ff9f68",
    "sell": "#3ddc97",
    "pity": "#ff7ba8",
    "auto": "#c0a2ff",
}


class UpgradeError(Exception):
    """Ошибка покупки, которую можно показать игроку."""


def _level(owned: dict[str, int], node_id: str) -> int:
    if node_id == "core":
        return 1  # центр всегда куплен — от него растут все ветви
    return max(0, int(owned.get(node_id, 0) or 0))


def effects(owned: dict[str, int]) -> dict[str, float]:
    """Сводный эффект всех купленных узлов."""
    out = {
        "garage_slots": 0,
        "spin_speed": 1.0,
        "spins_per_click": 1,
        "score_bonus": 0,
        "condition_bias": 0,
        "region_bias": 0,
        "sell_bonus": 0.0,
        "pity_reduction": 0,
        "auto_unlock": 0,
        "autosell_unlock": 0,
        "auto_speed": 1.0,
    }
    for node_id, level in owned.items():
        node = UPGRADES.get(node_id)
        if node is None or node.effect == "none":
            continue
        count = min(max(0, int(level or 0)), node.max_level)
        if not count:
            continue
        value = node.value * count
        if node.effect in ("spin_speed", "auto_speed"):
            out[node.effect] *= value
        elif node.effect == "spins_per_click":
            out[node.effect] = max(int(out[node.effect]), int(value))
        else:
            out[node.effect] += value
    return out


def tree_state(owned: dict[str, int], points: int) -> list[dict[str, Any]]:
    """Узлы для страницы: уровень, цена, доступность, связь с родителями."""
    result = []
    for node in UPGRADES.values():
        level = _level(owned, node.id)
        ready = all(_level(owned, req) > 0 for req in node.requires)
        full = level >= node.max_level
        cost = int(node.cost * (1 + level * 0.6))
        result.append({
            "id": node.id,
            "title": node.title,
            "short": node.short,
            "desc": node.desc,
            "q": node.q,
            "r": node.r,
            "branch": node.branch,
            "color": BRANCH_COLORS[node.branch],
            "requires": list(node.requires),
            "level": level,
            "max_level": node.max_level,
            "cost": cost,
            "state": "owned" if full else ("ready" if ready and points >= cost else ("locked" if not ready else "poor")),
        })
    return result


def purchase(owned: dict[str, int], node_id: str, points: int) -> tuple[dict[str, int], int]:
    """Проверить и купить узел. Возвращает новый словарь уровней и цену."""
    node = UPGRADES.get(node_id)
    if node is None or node.effect == "none":
        raise UpgradeError("Такого улучшения нет.")
    levels = dict(owned)
    level = _level(levels, node_id)
    if level >= node.max_level:
        raise UpgradeError("Улучшение уже куплено.")
    for req in node.requires:
        if _level(levels, req) <= 0:
            raise UpgradeError("Сначала купи предыдущее улучшение в ветви.")
    cost = int(node.cost * (1 + level * 0.6))
    if points < cost:
        raise UpgradeError("Не хватает очков на улучшение.")
    levels[node_id] = level + 1
    return levels, cost


def config() -> dict[str, Any]:
    return {
        "colors": BRANCH_COLORS,
        "count": len(UPGRADES),
    }
