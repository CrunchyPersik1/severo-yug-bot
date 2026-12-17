"""Отрисовка игр не должна жечь кадры впустую.

Бильярд на Samsung S20 шёл в 5 fps: каждый кадр заново рисовались комната,
стол с тенью-размытием, 24 прожилки, 15 шаров с градиентами и текстом —
даже когда шары стоят. Теперь статика собирается в буфер, шары — в спрайты,
кадр рисуется только по запросу. Хоккей и арена Санты — так же.
"""

from app.billiards_page import BILLIARDS_PAGE
from app.hockey_page import HOCKEY_PAGE
from app.santa_boss_page import BOSS_PAGE
from app.steal_page import STEAL_PAGE
from app.webtheme import PERF_BOOT, POLISH


def test_billiards_builds_scene_once_and_draws_on_demand():
    p = BILLIARDS_PAGE
    assert "function buildScene()" in p
    assert "function buildSprites()" in p
    assert "function requestDraw()" in p
    assert "ctx.drawImage(sceneBG, 0, 0, W, H)" in p
    # вечный цикл перерисовки каждый кадр остался в прошлом
    assert "function loop(){ draw(); requestAnimationFrame(loop); }" not in p
    assert "requestAnimationFrame(loop);\n</script>" not in p
    # в кадре нет размытия теней: shadowBlur живёт только при сборке сцены
    assert "ctx.shadowBlur = Math.max(18" in p  # внутри drawTable (сборка сцены)
    draw_part = p[p.index("function draw(){"):p.index("/* ------------------------------- ввод")]
    assert "shadowBlur" not in draw_part
    # шар рисуется спрайтом, а не градиентом с текстом каждый кадр
    assert "ctx.drawImage(sp," in p
    assert "function paintBall(" in p


def test_billiards_animation_skips_duplicate_frames():
    p = BILLIARDS_PAGE
    assert "if (idx !== lastIdx){ lastIdx = idx; applyFrame(frames[idx]); }" in p


def test_hockey_caches_rink_and_sleeps_in_menu():
    p = HOCKEY_PAGE
    assert "function buildBg()" in p
    assert "ctx.drawImage(bgCanvas,0,0,W,H)" in p
    assert 'if(S.screenId!=="match") return;' in p
    assert "function startLoop()" in p
    # shadowBlur остался только при сборке фона (drawRink), не в кадре
    assert p.count("ctx.shadowBlur") == 1
    frame_part = p[p.index("function drawPaddle("):p.index("function burst(")]
    assert "shadowBlur" not in frame_part


def test_santa_arena_skips_frames_in_lobby():
    assert "if (!G.on) return;\n    tick(dt);" in BOSS_PAGE


def test_steal_starts_low_gfx_on_weak_devices():
    p = STEAL_PAGE
    assert 'if (!GFX_SAVED && window.__PERF && window.__PERF.lite) GFX_LEVEL = "low";' in p


def test_eco_mode_boot_and_css_present():
    assert "window.__PERF" in PERF_BOOT
    assert "perf-lite" in PERF_BOOT
    assert "html.perf-lite" in POLISH
