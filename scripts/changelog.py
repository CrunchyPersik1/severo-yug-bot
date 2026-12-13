"""Сборка CHANGELOG.txt и app/version.py из истории git.

Версия: КРУПНАЯ.ФИЧИ.ФИКСЫ[.СБОРКА]
  крупная — новая большая часть игры (метка в MAJOR_MARKS)
  фичи   — сколько новых функций добавлено внутри крупной
  фиксы  — сколько правок/багфиксов внутри текущей фичи
"""

from __future__ import annotations

import re
import subprocess
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG = ROOT / "CHANGELOG.txt"
VERSION_FILE = ROOT / "app" / "version.py"

# Начала крупных обновлений: подстрока из темы коммита → новая мажорная версия
MAJOR_MARKS = (
    ("927f659", "1.0.0 — карточки, гача и PvP"),
    ("e93909f", "2.0.0 — магазин и первое мини-приложение"),
    ("40af28d", "3.0.0 — биржа отдельным приложением"),
    ("f9c57a3", "4.0.0 — девять стилей мини-аппок"),
    ("24c0740", "5.0.0 — главный экран игры (/hub)"),
    ("721e5e0", "6.0.0 — Юга-кликер"),
    ("f049895", "7.0.0 — ивент «Санта Егор»"),
    ("2671060", "8.0.0 — подземелье Тимура"),
    ("2e3e347", "9.0.0 — арена боссов"),
    ("34eabfd", "10.0.0 — Северо-Пасс"),
    ("80574bb", "11.0.0 — Активности: бильярд, хоккей и Санта"),
    ("f98cb83", "12.0.0 — Укради яйцо"),
)

def major_index(sha: str, marks: list[tuple[str, str]]) -> int | None:
    """Какая эпоха начинается этим коммитом."""
    for index, (mark_sha, _) in enumerate(marks, start=1):
        if sha.startswith(mark_sha):
            return index
    return None


# balance/test/docs/chore — это правки, а не новые функции
TYPE_FEAT = ("feat", "добав", "нов", "прототип")

# Новые темы идут вперемешку: яйца начались раньше Санты, но продолжались
# до последнего коммита. Поэтому эпоха каждому коммиту назначается явно.
EGG_SHA = (
    "f98cb83", "6545013", "2475f18", "d9b81ff", "54c7891", "80fbaf4",
    "1417c7a", "2b1105e", "548cdc1", "8844da8", "5d6d2db", "e06933f",
    "d2acc74", "63f7fb3", "9b86da2", "a109944", "2169c4c", "c78dc52",
    "deda7ce", "34524fd", "9c21635", "814df33", "37395f5", "0221ee8",
    "226ea98", "1672595", "1f83c29",
)
ACTIVITY_SHA = (
    "80574bb", "0c61c3e", "64cf491", "d6c3976", "cf141f3", "1722293",
    "d43d8ad", "4240a53", "4a3744c", "1259de0", "dcbb252", "ee844f5",
    "3d4fb37",
)
ERA_BY_SHA = {**{sha: 12 for sha in EGG_SHA}, **{sha: 11 for sha in ACTIVITY_SHA}}


def git_log() -> list[tuple[str, str, str]]:
    # без pipe: в этом окружении дочерние процессы не могут писать в канал,
    # поэтому git пишет прямо в файл
    import tempfile

    with tempfile.NamedTemporaryFile("w+", suffix=".log", delete=False, encoding="utf-8") as fh:
        dump = fh.name
    with open(dump, "w", encoding="utf-8") as out:
        subprocess.run(
            ["git", "log", "--reverse", "--pretty=%H%x09%ad%x09%s", "--date=short"],
            cwd=ROOT,
            stdout=out,
            check=True,
        )
    with open(dump, encoding="utf-8") as fh:
        out = fh.read()
    Path(dump).unlink(missing_ok=True)
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            rows.append((parts[0], parts[1], parts[2]))
    return rows


def build() -> tuple[str, list[dict]]:
    commits = git_log()
    marks = list(MAJOR_MARKS)
    major = 0
    counters: dict[int, list[int]] = {}
    version = "0.0.0"
    entries: list[dict] = []
    prev_era = 0
    for number, (sha, day, subject) in enumerate(commits, start=1):
        kind = re.split(r"[:(]", subject, maxsplit=1)[0].strip().lower()
        is_feat = kind in TYPE_FEAT or any(word in subject.lower() for word in TYPE_FEAT)
        override = ERA_BY_SHA.get(sha[:7])
        # автопересборка версий сама тоже считается частью текущей эпохи
        if override is None and day >= "2026-12-03" and (
            "CHANGELOG" in subject.upper() or subject.lower().startswith("docs(версии")
        ):
            override = 12
        # после разделения эпох всё новое без явной темы — продолжение яиц,
        # иначе свежий фикс уезжал бы в эпоху 10 и откатывал версию
        if override is None and day >= "2026-12-13":
            override = 12

        if override is not None:
            # явная разметка темы: первый коммит эпохи даёт X.0.0
            era = override
            if era not in counters:
                counters[era] = [0, 0]
            else:
                c = counters[era]
                if is_feat:
                    c[0] += 1
                    c[1] = 0
                else:
                    c[1] += 1
        else:
            mark = major_index(sha, marks)
            # эпоха только растёт: иначе старый маркер в тексте коммита
            # откатывал счётчик назад и версии прыгали (5.86 после 6.x)
            new_era = mark is not None and mark > major
            if new_era:
                major = mark
                counters[major] = [0, 0]
            c = counters.setdefault(major, [0, 0])
            if not new_era:
                if is_feat:
                    c[0] += 1
                    c[1] = 0
                else:
                    c[1] += 1
            era = major

        minor, patch = counters[era]
        version = f"{era}.{minor}.{patch}"
        entries.append(
            {
                "n": number,
                "sha": sha[:7],
                "day": day,
                "subject": subject,
                "version": version,
                "major": era != prev_era,
            }
        )
        prev_era = era
    return version, entries


def render(entries: list[dict]) -> str:
    latest = entries[-1]["version"] if entries else "0.0.0"
    today = date.today().isoformat()
    lines = [
        "СЕВЕРО-ЮГ · ИСТОРИЯ ОБНОВЛЕНИЙ",
        "",
        "Формат версии: КРУПНАЯ.ФИЧИ.ФИКСЫ",
        "  КРУПНАЯ — эпоха: новая большая часть игры (новая цифра в начале)",
        "  ФИЧИ   — сколько новых функций добавлено внутри эпохи",
        "  ФИКСЫ  — сколько правок и багфиксов внутри текущей фичи",
        "",
        f"Сейчас в игре: {latest} · собрано {len(entries)} коммитов · {today}",
        "",
    ]

    # эпохи идут от новой к старой, внутри эпохи версии тоже сверху вниз
    era_titles = {index: title for index, (_, title) in enumerate(MAJOR_MARKS, start=1)}
    eras: dict[int, list[dict]] = {}
    for entry in entries:
        era = int(entry["version"].split(".")[0])
        eras.setdefault(era, []).append(entry)

    for era in sorted(eras, reverse=True):
        group = eras[era]
        first = group[0]
        title = era_titles.get(era, "")
        lines.append("")
        lines.append("=" * 62)
        lines.append(f"ЭПОХА {era} · {title.split(' — ')[-1].upper()}")
        lines.append(f"началась {first['day']} · коммитов в эпохе: {len(group)}")
        lines.append("=" * 62)

        current = None
        for entry in reversed(group):
            if entry["version"] != current:
                current = entry["version"]
                lines.append("")
                lines.append(f"[{current}]  {entry['day']}")
            lines.append(f"   · {entry['subject']}  ({entry['sha']})")
    lines.append("")
    return "\n".join(lines)


def write_all() -> str:
    version, entries = build()
    CHANGELOG.write_text(render(entries), encoding="utf-8", newline="\n")
    VERSION_FILE.write_text(
        '"""Версия игры. Генерируется scripts/changelog.py — не править руками."""\n\n'
        f'VERSION = "{version}"\n'
        f"BUILD = {len(entries)}\n"
        f'RELEASED = "{date.today().isoformat()}"\n',
        encoding="utf-8",
        newline="\n",
    )
    return version


if __name__ == "__main__":
    print("версия:", write_all(), "· файлы:", CHANGELOG.name, VERSION_FILE.name)
