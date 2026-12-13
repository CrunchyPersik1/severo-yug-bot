"""Версия игры и файл истории обновлений."""

import pathlib
import re

from app import version

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_version_format():
    assert re.fullmatch(r"\d+\.\d+\.\d+", version.VERSION), version.VERSION
    assert version.BUILD > 300


def test_changelog_exists_and_has_current_version():
    text = (ROOT / "CHANGELOG.txt").read_text(encoding="utf-8")
    assert "ИСТОРИЯ ОБНОВЛЕНИЙ" in text
    assert f"Сейчас в игре: {version.VERSION}" in text


def test_changelog_lists_every_commit():
    text = (ROOT / "CHANGELOG.txt").read_text(encoding="utf-8")
    entries = re.findall(r"\(([0-9a-f]{7})\)", text)
    assert len(entries) == version.BUILD


def test_changelog_is_grouped_by_eras():
    text = (ROOT / "CHANGELOG.txt").read_text(encoding="utf-8")
    assert text.count("ЭПОХА") >= 9
    # внутри эпохи версии идут по убыванию, начало эпохи — X.0.0
    assert "ЭПОХА 9" in text and "[9.0.0]" in text
    first_block = text.split("ЭПОХА 9", 1)[1]
    top = first_block.index("[9.")
    assert top < first_block.index("[8.")



def test_new_eras_are_split_by_topic():
    text = (ROOT / "CHANGELOG.txt").read_text(encoding="utf-8")
    assert "ЭПОХА 12 · УКРАДИ ЯЙЦО" in text
    assert "ЭПОХА 11 · АКТИВНОСТИ" in text
    assert "[12.0.0]" in text and "[11.0.0]" in text
    activity = text.split("ЭПОХА 11", 1)[1].split("ЭПОХА 10", 1)[0]
    for sha in ("80574bb", "d43d8ad", "ee844f5"):
        assert f"({sha})" in activity
    eggs = text.split("ЭПОХА 12", 1)[1].split("ЭПОХА 11", 1)[0]
    assert "(f98cb83)" in eggs and "(1f83c29)" in eggs


def test_settings_show_version():
    from app import webtheme

    source = pathlib.Path(webtheme.__file__).read_text(encoding="utf-8")
    assert "window.__APP_VERSION" in source
    assert "Версия " in source
