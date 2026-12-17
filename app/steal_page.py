"""Страница режима «Укради яйцо» — 3D на three.js.

Логика и числа — на сервере (app/steal.py), здесь только мир, управление
и интерфейс. Тяжёлые ассеты не нужны: всё собирается из примитивов.
"""

from __future__ import annotations

STEAL_PAGE = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>Укради яйцо</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{
  --ink:#eaf2ff; --muted:#9fb0c8; --bg:#070d14; --panel:#101a26;
  --acc:#5ad2ff; --money:#ffd166; --danger:#ff6b6b; --ok:#7ef0a8;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;user-select:none}
html,body{margin:0;height:100%;overflow:hidden;background:var(--bg);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--ink)}
#gl{position:fixed;inset:0;display:block;touch-action:none;
  filter:saturate(1.1) contrast(1.04)}
body.gfx-low #gl{filter:none}
/* виньетка: дешёвая «сочность» — просто слой поверх сцены */
#vig{position:fixed;inset:0;pointer-events:none;z-index:4;
  background:radial-gradient(115% 85% at 50% 42%,transparent 48%,rgba(6,16,26,.42) 100%)}
body.gfx-low #vig{opacity:.55}
.hud{position:fixed;inset:0;pointer-events:none;z-index:5}
.hud > *{pointer-events:auto}

/* верх: скорость и деньги */
.stats{position:absolute;top:calc(8px + env(safe-area-inset-top));left:10px;
  display:flex;flex-direction:column;gap:6px;align-items:flex-start}
.stat{display:flex;align-items:center;gap:7px;padding:6px 12px;border-radius:12px;
  background:rgba(12,24,16,.62);border:1px solid rgba(255,255,255,.22);
  backdrop-filter:blur(10px);font-weight:900;font-variant-numeric:tabular-nums;
  box-shadow:0 4px 12px rgba(0,0,0,.25)}
.stat .ic{font-size:15px;line-height:1}
.stat.speed{color:#bdefff;font-size:15px}
.stat.money{color:#8dff9b;font-size:17px}
.stat small{font-weight:700;color:rgba(255,255,255,.55);font-size:9px;letter-spacing:.5px;
  text-transform:uppercase;margin-left:2px}
.stat b.up{margin-left:4px;width:20px;height:20px;border-radius:7px;display:inline-flex;
  align-items:center;justify-content:center;background:linear-gradient(180deg,#8dff9b,#2fbf5a);
  color:#06240f;font-size:15px;font-weight:900}
.stat:active b.up{transform:scale(.92)}

/* прыжок */
.jump{position:absolute;right:14px;bottom:calc(150px + env(safe-area-inset-bottom));
  width:64px;height:64px;border-radius:50%;border:2px solid rgba(255,255,255,.35);
  background:radial-gradient(circle at 35% 30%,rgba(140,220,255,.95),rgba(40,120,170,.9));
  color:#04121c;font-size:24px;font-weight:900;display:flex;align-items:center;
  justify-content:center;box-shadow:0 6px 18px rgba(0,0,0,.35)}
.jump:active{transform:scale(.94)}

/* капкан в кадре */
.need{position:absolute;left:10px;top:calc(84px + env(safe-area-inset-top));
  padding:6px 11px;border-radius:10px;font-size:11.5px;font-weight:800;display:none;
  background:rgba(12,24,16,.62);border:1px solid rgba(255,255,255,.18);
  backdrop-filter:blur(8px)}
.need.on{display:block}
.need.ok{color:#8dff9b}
.need.bad{color:#ff9d9d}
.stuck{position:absolute;left:50%;top:calc(112px + env(safe-area-inset-top));
  transform:translateX(-50%);padding:9px 18px;border-radius:14px;display:none;
  background:rgba(140,20,20,.85);border:1px solid rgba(255,120,120,.7);
  color:#fff;font-weight:900;font-size:13px;letter-spacing:.5px}
.stuck.on{display:block}

/* подписи над петами и игроком */
.labels{position:absolute;inset:0;overflow:hidden;pointer-events:none}
.lbl{position:absolute;left:0;top:0;transform:translate(-50%,-100%);
  font-weight:900;font-size:11px;color:#fff;white-space:nowrap;
  text-shadow:0 2px 5px rgba(0,0,0,.75),0 0 2px rgba(0,0,0,.9)}
.lbl.money{color:#8dff9b;font-size:12px}
.lbl.plate{font-size:15px;letter-spacing:1px;color:#fff;
  text-shadow:0 3px 8px rgba(0,0,0,.85)}

/* таймер ночи */
.timer{position:absolute;right:10px;bottom:calc(86px + env(safe-area-inset-bottom));
  min-width:104px;padding:7px 12px;border-radius:12px;text-align:center;
  background:rgba(12,24,16,.66);border:1px solid rgba(255,255,255,.2);
  backdrop-filter:blur(10px);font-size:11px;font-weight:800;color:#ffd9d9}
.timer b{display:block;font-size:15px;color:#fff;margin-bottom:3px}
.timer i{display:block;height:4px;border-radius:3px;background:#ff5a5a;margin-top:5px;
  transition:width .4s linear}
.timer.night{border-color:rgba(120,160,255,.6);color:#bcd4ff}
.timer.night i{background:#6f9dff}

/* верх справа: магазин, яйца, петы */
.tools{position:absolute;top:calc(8px + env(safe-area-inset-top));right:10px;
  display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end;max-width:210px}
.tool{width:46px;height:46px;border-radius:15px;border:1px solid rgba(120,180,255,.24);
  background:rgba(10,18,28,.72);backdrop-filter:blur(10px);color:var(--ink);
  font-size:20px;display:flex;align-items:center;justify-content:center;cursor:pointer}
.tool:active{transform:scale(.94)}
.tool .dot{position:absolute;width:9px;height:9px;border-radius:50%;background:var(--acc);
  transform:translate(16px,-16px)}

/* джойстик: поднят над полосой капканов, иначе на узком экране они наезжают */
.joy{position:absolute;left:16px;bottom:calc(118px + env(safe-area-inset-bottom));
  width:118px;height:118px;border-radius:50%;background:rgba(12,22,34,.55);
  border:1.5px solid rgba(120,180,255,.26);backdrop-filter:blur(8px)}
.joy i{position:absolute;left:50%;top:50%;width:52px;height:52px;margin:-26px 0 0 -26px;
  border-radius:50%;background:radial-gradient(circle at 35% 30%,#8fe6ff,#2b7fa8);
  box-shadow:0 4px 14px rgba(0,0,0,.45);transition:transform .04s linear}

/* низ по центру: капканы и дубина */
.gear{position:absolute;left:50%;transform:translateX(-50%);
  bottom:calc(20px + env(safe-area-inset-bottom));display:flex;gap:6px;align-items:flex-end}
.slot{width:40px;height:40px;border-radius:12px;background:rgba(12,22,34,.66);
  border:1px solid rgba(120,180,255,.2);display:flex;align-items:center;justify-content:center;
  font-size:17px;position:relative;backdrop-filter:blur(8px)}
.slot.locked{opacity:.42}
.slot b{position:absolute;right:-3px;top:-4px;font-size:9px;background:#20303f;
  border-radius:8px;padding:1px 4px;color:var(--muted)}
.slot.club{width:52px;height:52px;font-size:24px;border-color:rgba(255,209,102,.45)}

/* плашка «несёшь яйцо» */
.carry{position:absolute;left:50%;top:calc(74px + env(safe-area-inset-top));
  transform:translateX(-50%);padding:8px 16px;border-radius:999px;
  background:rgba(90,210,255,.16);border:1px solid rgba(90,210,255,.5);
  color:#bdeaff;font-weight:800;font-size:13px;display:none;white-space:nowrap}
.carry.on{display:block;animation:pulse 1.1s infinite}
@keyframes pulse{50%{background:rgba(90,210,255,.32)}}

/* кнопка действия у гнезда */
.act{position:absolute;left:50%;bottom:calc(88px + env(safe-area-inset-bottom));
  transform:translateX(-50%);padding:13px 26px;border-radius:999px;border:0;
  background:linear-gradient(180deg,#7fe3ff,#2f9ecb);color:#04121c;font-weight:900;
  font-size:15px;letter-spacing:.4px;display:none;box-shadow:0 8px 24px rgba(47,158,203,.4)}
.act.on{display:block}

/* панели */
.sheet{position:absolute;left:0;right:0;bottom:0;max-height:76vh;overflow:auto;
  background:linear-gradient(180deg,rgba(16,26,38,.96),rgba(8,14,22,.99));
  border-top:1px solid rgba(120,180,255,.22);border-radius:22px 22px 0 0;
  padding:14px 14px calc(20px + env(safe-area-inset-bottom));
  transform:translateY(102%);transition:transform .24s ease;z-index:9}
.sheet.on{transform:translateY(0)}
.sheet h3{margin:2px 0 12px;font-size:15px;letter-spacing:.6px;text-transform:uppercase;color:var(--muted)}
.sheet .close{position:absolute;right:12px;top:10px;width:34px;height:34px;border-radius:12px;
  border:1px solid rgba(120,180,255,.24);background:rgba(20,32,46,.9);color:var(--ink);font-size:16px}
.row{display:flex;align-items:center;gap:10px;padding:11px 12px;border-radius:14px;
  background:rgba(20,32,46,.72);border:1px solid rgba(120,180,255,.14);margin-bottom:8px}
.row .nm{flex:1;min-width:0}
.row .nm b{display:block;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .nm span{font-size:11px;color:var(--muted)}
.row button{border:0;border-radius:11px;padding:9px 13px;font-weight:800;font-size:12px;
  background:linear-gradient(180deg,#7fe3ff,#2f9ecb);color:#04121c;white-space:nowrap}
.row button.ghost{background:rgba(120,180,255,.14);color:var(--ink);border:1px solid rgba(120,180,255,.3)}
.row button:disabled{opacity:.4}
.empty{padding:16px;text-align:center;color:var(--muted);font-size:12.5px}
.note{padding:10px 12px;margin:0 0 10px;border-radius:12px;font-size:11.5px;
  line-height:1.45;color:#cfe4d8;background:rgba(255,255,255,.06);
  border:1px solid rgba(255,255,255,.1)}
.admin-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:8px 0}
.admin-grid label{display:block;font-size:10.5px;color:var(--muted);margin:0 0 4px}
.admin-grid input,.admin-grid select{width:100%;padding:9px 10px;border-radius:11px;
  border:1px solid rgba(120,180,255,.26);background:rgba(12,22,34,.9);
  color:var(--ink);font-size:12px;font-family:inherit}
.admin-check{display:flex;align-items:center;gap:8px;font-size:11.5px;
  color:var(--muted);margin:2px 2px 10px}
.sensrow{display:flex;align-items:center;gap:10px;margin-top:8px}
.sensrow button{width:38px;height:34px;padding:0;font-size:18px}
.sensrow span{min-width:56px;text-align:center;font-weight:900;font-variant-numeric:tabular-nums}
/* На телефоне панели и HUD не должны съедать половину экрана. */
.sheet{max-height:58vh}
@media (max-width:520px){
  .stat{padding:4px 9px;border-radius:10px}
  .stat.speed{font-size:13px}
  .stat.money{font-size:15px}
  .tools{max-width:152px;gap:6px}
  .tool{width:38px;height:38px;border-radius:12px;font-size:17px}
  .joy{width:96px;height:96px;left:12px;bottom:calc(98px + env(safe-area-inset-bottom))}
  .joy i{width:42px;height:42px;margin:-21px 0 0 -21px}
  .jump{width:54px;height:54px;right:12px;bottom:calc(126px + env(safe-area-inset-bottom));font-size:20px}
  .gear{bottom:calc(14px + env(safe-area-inset-bottom));gap:5px}
  .slot{width:34px;height:34px;border-radius:10px;font-size:15px}
  .slot.club{width:44px;height:44px;font-size:21px}
  .timer{bottom:calc(70px + env(safe-area-inset-bottom));min-width:86px;padding:5px 9px}
  .act{padding:10px 18px;font-size:13px;bottom:calc(70px + env(safe-area-inset-bottom))}
  .sheet{max-height:56vh;padding:11px 12px calc(16px + env(safe-area-inset-bottom))}
  .row{padding:8px 10px;margin-bottom:6px}
}
@media (max-height:480px){
  .sheet{max-height:86vh}
  .need{top:calc(62px + env(safe-area-inset-top))}
}

/* ночь */
.night{position:fixed;inset:0;pointer-events:none;z-index:6;opacity:0;
  background:radial-gradient(120% 90% at 50% 0%,rgba(10,20,60,.55),rgba(2,6,16,.88));
  transition:opacity .5s}
.night.on{opacity:1}
.night b{position:absolute;left:50%;top:42%;transform:translate(-50%,-50%);
  font-size:30px;letter-spacing:8px;color:#9fc4ff;text-shadow:0 0 30px rgba(90,160,255,.8)}

/* туториал */
.tut{position:fixed;inset:0;z-index:20;display:none;align-items:center;justify-content:center;
  background:rgba(4,8,14,.82);padding:24px}
.tut.on{display:flex}
.tut .card{max-width:340px;background:var(--panel);border:1px solid rgba(120,180,255,.24);
  border-radius:20px;padding:20px}
.tut h2{margin:0 0 10px;font-size:18px}
.tut p{margin:0 0 8px;font-size:13.5px;color:var(--muted);line-height:1.5}
.tut button{width:100%;margin-top:12px;padding:13px;border:0;border-radius:14px;
  background:linear-gradient(180deg,#7fe3ff,#2f9ecb);color:#04121c;font-weight:900;font-size:14px}

.toast{position:fixed;left:50%;bottom:calc(250px + env(safe-area-inset-bottom));
  transform:translateX(-50%) translateY(14px);background:rgba(10,18,28,.94);
  border:1px solid rgba(120,180,255,.28);color:var(--ink);padding:11px 18px;border-radius:14px;
  font-size:13px;font-weight:700;opacity:0;transition:.2s;z-index:30;pointer-events:none;max-width:86vw;text-align:center}
.toast.on{opacity:1;transform:translateX(-50%) translateY(0)}

/* Тёмная строка по центру сверху: сброс яиц и что ночью появилось.
   Крупные буквы, как в оригинале, а не мелкий тост внизу. */
.nbar{position:fixed;left:50%;top:calc(10px + env(safe-area-inset-top));z-index:36;
  transform:translate(-50%,-180%);opacity:0;pointer-events:none;
  background:rgba(4,8,14,.94);border:1px solid rgba(120,180,255,.34);
  border-radius:14px;padding:11px 20px;max-width:92vw;text-align:center;
  box-shadow:0 14px 34px rgba(0,0,0,.55);
  transition:transform .26s cubic-bezier(.2,.9,.3,1),opacity .26s}
.nbar.on{transform:translate(-50%,0);opacity:1}
.nbar b{display:block;font-size:19px;line-height:1.12;letter-spacing:.07em;
  font-weight:900;color:#fff;text-transform:uppercase}
.nbar span{display:block;margin-top:5px;font-size:12.5px;letter-spacing:.04em;
  font-weight:800;color:#9fc4e6;text-transform:uppercase}
.nbar.rare{border-color:rgba(255,214,120,.6)}
.nbar.rare b{color:#ffd76a}
.nbar.rare span{color:#ffcf8a}

.fallback{position:fixed;inset:0;display:none;align-items:center;justify-content:center;
  text-align:center;padding:30px;font-size:14px;color:var(--muted);z-index:40;background:var(--bg)}
</style>
</head>
<body>
<canvas id="gl"></canvas>
<div id="vig"></div>

<div class="hud">
  <div class="stats">
    <div class="stat speed" id="spdChip"><span class="ic">⚡</span><span id="spd">1</span><small>скорость</small><b class="up" id="spdUp">+</b></div>
    <div class="stat money"><span class="ic">$</span><span id="coins">0</span><small id="rate">0/с</small></div>
  </div>

  <button class="jump" id="jump">⤒</button>
  <div class="need" id="need"></div>
  <div class="stuck" id="stuck">В КАПКАНЕ</div>

  <div class="labels" id="labels"></div>
  <div class="lbl plate" id="plate" style="display:none"></div>

  <div class="timer" id="timer"><b id="timerText">—</b><span id="timerSub">до ночи</span><i id="timerBar" style="width:100%"></i></div>

  <div class="tools">
    <button class="tool" id="bBack" aria-label="назад">←</button>
    <button class="tool" id="bShop" aria-label="магазин">🛒</button>
    <button class="tool" id="bEggs" aria-label="яйца">🥚<i class="dot" id="eggDot" style="display:none"></i></button>
    <button class="tool" id="bPets" aria-label="петы">🐾</button>
    <button class="tool" id="bSkin" aria-label="гардероб">👕</button>
    <button class="tool" id="bGfx" aria-label="графика">⚙️</button>
    <button class="tool" id="bAdmin" aria-label="админка" style="display:none">🛠</button>
  </div>

  <div class="carry" id="carry">НЕСЁШЬ ЯЙЦО — БЕГИ НА ФЕРМУ</div>

  <div class="joy" id="joy"><i id="knob"></i></div>

  <div class="gear">
    <div class="slot locked" id="trap1">🪤<b>1</b></div>
    <div class="slot locked" id="trap2">🪤<b>2</b></div>
    <div class="slot locked" id="trap3">🪤<b>3</b></div>
    <div class="slot locked" id="trap4">🪤<b>4</b></div>
    <div class="slot locked" id="trap5">🪤<b>5</b></div>
    <div class="slot club locked" id="club">🏏</div>
  </div>

  <button class="act" id="act">ВЗЯТЬ ЯЙЦО</button>

  <div class="sheet" id="sheetShop">
    <button class="close" data-close>✕</button>
    <h3>Магазин</h3>
    <div id="shopBody"></div>
  </div>

  <div class="sheet" id="sheetEggs">
    <button class="close" data-close>✕</button>
    <h3>Яйца на ферме</h3>
    <div id="eggsBody"></div>
  </div>

  <div class="sheet" id="sheetPets">
    <button class="close" data-close>✕</button>
    <h3>Скупщик</h3>
    <div class="note">Платит доход за минуту минус 15%. Сдавать можно всё, что
      лежит на ферме: карты и петов (петы режима — те, что вылупляются из яиц,
      а не из Питомника основной игры). Карту можно и в коллекцию — но это
      лимит 5 в сутки, а скупщик берёт сколько угодно.</div>
    <div id="petsBody"></div>
  </div>

  <div class="sheet" id="sheetSpeed">
    <button class="close" data-close>✕</button>
    <h3>Беговая дорожка</h3>
    <div id="speedBody"></div>
  </div>

  <div class="sheet" id="sheetSkin">
    <button class="close" data-close>✕</button>
    <h3>Гардероб</h3>
    <div id="skinBody"></div>
    <h3 style="margin-top:16px">Одежда</h3>
    <div id="outfitBody"></div>
    <h3 style="margin-top:16px">Аксессуар</h3>
    <div id="accBody"></div>
  </div>

  <div class="sheet" id="sheetGfx">
    <button class="close" data-close>✕</button>
    <h3>Графика</h3>
    <div class="note">Слабое железо? Включи «Оптимизацию» — пропадут травинки,
      пылинки и тени облаков, а картинка будет считаться в меньшем разрешении.
      Смотрится проще, зато fps вырастает в разы.</div>
    <div id="gfxBody"></div>
    <div class="row" style="display:block">
      <b>Чувствительность камеры</b>
      <div class="sensrow">
        <button id="sensDown" class="ghost">−</button>
        <span id="sensVal">1.0×</span>
        <button id="sensUp" class="ghost">+</button>
      </div>
      <div style="font-size:11px;color:#9fb0c8;margin-top:6px">
        Поворот пальцем/мышью. Больше — экран крутится быстрее.
      </div>
    </div>
  </div>

  <div class="sheet" id="sheetAdmin">
    <button class="close" data-close>✕</button>
    <h3>Админ-абьюз 🛠</h3>
    <div class="note">Всё общее для сервера: дорожку видят все, яйца можно
      бросить в любое гнездо или в любую точку коридора.</div>
    <div id="adminBody"></div>
  </div>
</div>

<div class="night" id="night"><b>НОЧЬ</b></div>

<div class="tut" id="tut">
  <div class="card">
    <h2>Как играть</h2>
    <p><b>1.</b> Джойстик слева — идти. Свайп по экрану — повернуть камеру.</p>
    <p><b>2.</b> Подойди к гнезду и нажми прямо на яйцо — унесёшь именно его. Над каждым яйцом написано, какое оно.</p>
    <p><b>3.</b> Донеси яйцо на ферму — оно вылупится в карту и начнёт приносить монеты.</p>
    <p><b>4.</b> Монеты трать на беговую дорожку: скорость открывает новые зоны.</p>
    <button id="tutOk">Понятно</button>
  </div>
</div>

<div class="toast" id="toast"></div>
<div class="nbar" id="nbar"><b id="nbarTitle"></b><span id="nbarSub"></span></div>
<div class="fallback" id="fallback">3D не загрузился.<br>Обнови страницу или открой в Telegram заново.</div>

<script src="/static/vendor/three.min.js"></script>
<script>
"use strict";
const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg){
  try { tg.ready(); tg.expand(); } catch(e){}
  // Свайп вниз не должен утягивать мини-аппку: камеру крутим пальцем,
  // и каждое движение вниз иначе сворачивало игру. Как в подземелье.
  try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch(e){}
}
// Палец по сцене не тянет страницу; внутри панелей прокрутка остаётся.
document.addEventListener("touchmove", function(e){
  const el = e.target;
  if (el && el.closest && el.closest(".sheet,textarea,input,.scroll")) return;
  if (e.cancelable) e.preventDefault();
}, {passive: false});
document.addEventListener("dblclick", function(e){ e.preventDefault(); }, {passive: false});
const HEADERS = {"X-Telegram-Init-Data": tg ? tg.initData : "", "Content-Type": "application/json"};

const RARITY_COLOR = {
  rare:0xb9c3cf, superrare:0x6fb3ff, epic:0xb07bff, mythic:0xff6b6b,
  legendary:0xffd166, secret:0x8b6bff, ultimate:0x7ef0d0, ultra:0xff8ef0
};
/* Зоны 9–10 тоже ультра, но красить их в один цвет нельзя: с коридора
   непонятно, где кончается одна и начинается другая. */
const ZONE_TINT = {9:0xffa94d, 10:0xa06bff};
function zoneColor(z){
  return ZONE_TINT[z.i] || RARITY_COLOR[z.rarity] || 0xffffff;
}
const MUT_SCALE = {tiny:0.45, huge:1.9, stretched:1.0, flattened:1.0, wavy:1.0, sharp:1.0, pulsing:1.05, crystal:1.15};

let S = {me:null, cards:[], eggs:[], pets:[], world:null, others:[], cfg:null};
let CFG = null;
let busy = false;
let lastTake = 0;
let carrying = 0;
let nightToast = false;
let currentSkin = "classic";
let currentOutfit = "tee";
let currentAccessory = "cap";
let stuckLeft = 0;
let actMode = "";
let lastTrain = 0;
let ADMIN_ON = false;
let ADMIN_STATE = {track:false, income:{mult:1,until:0}, rare:{mult:1,until:0}};
let adminSig = "";
let worldEggSig = "";

function fmt(n){
  n = Number(n) || 0;
  if (n >= 1e12) return (n/1e12).toFixed(2).replace(".", ",") + " трлн";
  if (n >= 1e9) return (n/1e9).toFixed(2).replace(".", ",") + " млрд";
  if (n >= 1e6) return (n/1e6).toFixed(2).replace(".", ",") + " млн";
  if (n >= 1e3) return (n/1e3).toFixed(1).replace(".", ",") + "к";
  return String(Math.floor(n));
}
/* Деньги как в референсе: $15M, $84K, $9.9T — коротко и без «млрд». */
function cash(n){
  n = Number(n) || 0;
  if (n >= 1e12) return (n/1e12).toFixed(2).replace(".", ",") + "T";
  if (n >= 1e9) return (n/1e9).toFixed(2).replace(".", ",") + "B";
  if (n >= 1e6) return (n/1e6).toFixed(2).replace(".", ",") + "M";
  if (n >= 1e3) return (n/1e3).toFixed(1).replace(".", ",") + "K";
  return String(Math.floor(n));
}
function toast(text, ms){
  const el = document.getElementById("toast");
  el.textContent = text;
  el.className = "toast on";
  clearTimeout(el._t);
  el._t = setTimeout(function(){ el.className = "toast"; }, ms || 2200);
}
async function api(path, body){
  const opts = {method: body === undefined ? "GET" : "POST", headers: HEADERS};
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch(path, opts);
  let data = {};
  try { data = await res.json(); } catch(e){}
  if (!res.ok) throw new Error(data.error || "Ошибка сети");
  return data;
}

/* ------------------------------------------------------------------ */
/* 3D                                                                  */
/* ------------------------------------------------------------------ */
let renderer, scene, camera, clock, ground, world = null;
let player = null, chickens = [], nests = {}, farmGroup = null, eggMeshes = [], cardMeshes = [];
let petPads = [], petMeshes = [], placingPet = null, worldEggMeshes = [];
const PAD_COLS = 3, PAD_ROWS = 4, PAD_STEP = 2.6;
const P = {x:0, z:4, y:0, vy:0, yaw:0, vx:0, vz:0, moving:false, face:0, hurt:0, swing:0};
const CAM = {yaw:0, pitch:0.42, dist:12};
const keys = {};
let joyVec = {x:0, y:0};
let lastMoveSent = 0;

/* Дальний край коридора. Считается из конфига: зон стало десять и они
   втрое шире, поэтому жёсткое «356» больше не годится. */
let Z_END = 356;
function worldEnd(){
  const w = (CFG && CFG.world) || {};
  if (w.z_end) return w.z_end;
  const gap = w.zone_gap || 300, start = w.zone_start || 30;
  const n = (CFG && CFG.zones && CFG.zones.length) || 1;
  return start + (n - 1) * gap + gap / 2;
}

function makeSky(){
  const geo = new THREE.SphereGeometry(420, 24, 16);
  // Три цвета вместо двух: у горизонта тёплая дымка, выше — синева.
  // Плюс мягкое пятно в стороне солнца: небо перестаёт быть «заливкой».
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      top: {value: new THREE.Color(0x2f8ee8)},
      mid: {value: new THREE.Color(0xa6d8ff)},
      bottom: {value: new THREE.Color(0xe6f3ff)},
      sunDir: {value: new THREE.Vector3(0.42, 0.8, 0.35).normalize()}
    },
    vertexShader: "varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }",
    fragmentShader: [
      "uniform vec3 top; uniform vec3 mid; uniform vec3 bottom; uniform vec3 sunDir;",
      "varying vec3 vP;",
      "void main(){",
      "  float h = clamp(vP.y * 0.5 + 0.5, 0.0, 1.0);",
      "  vec3 c = h < 0.5 ? mix(bottom, mid, h * 2.0) : mix(mid, top, (h - 0.5) * 2.0);",
      "  float s = max(dot(vP, sunDir), 0.0);",
      "  c += vec3(1.0, 0.86, 0.58) * pow(s, 14.0) * 0.6;",
      "  gl_FragColor = vec4(c, 1.0);",
      "}"
    ].join("\n")
  });
  return new THREE.Mesh(geo, mat);
}

function box(w, h, d, color, emissive){
  const mat = new THREE.MeshLambertMaterial({color: color});
  if (emissive){ mat.emissive = new THREE.Color(emissive); mat.emissiveIntensity = 0.6; }
  return new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
}

// Защитники гнёзд: поведение одно, отличаются внешностью и размером.
const DEFENDER_NAMES = [
  "КУРИЦА", "ГУСЬ", "ПЕТУХ", "КОЗЁЛ", "ПУГАЛО", "ПЁС", "БЫК", "СНЕГОВИК"
];

function makeDefender(zoneIndex){
  const g = new THREE.Group();
  const kind = ((zoneIndex - 1) % DEFENDER_NAMES.length) + 1;

  function part(w, h, d, color, x, y, z){
    const mesh = box(w, h, d, color);
    mesh.position.set(x || 0, y || 0, z || 0);
    g.add(mesh);
    return mesh;
  }

  if (kind === 1){
    part(1.1, 0.9, 1.5, 0xffffff, 0, 0.85, 0);
    part(0.62, 0.62, 0.62, 0xfff4e0, 0, 1.45, 0.62);
    const beak = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.42, 6),
      new THREE.MeshLambertMaterial({color: 0xffa726}));
    beak.rotation.x = Math.PI / 2;
    beak.position.set(0, 1.42, 1.02);
    g.add(beak);
    part(0.14, 0.34, 0.5, 0xe53935, 0, 1.82, 0.6);
    const tail = part(0.5, 0.7, 0.2, 0xeceff1, 0, 1.05, -0.85);
    tail.rotation.x = -0.5;
  } else if (kind === 2){
    // гусь: белый, длинная шея
    part(1.0, 0.8, 1.4, 0xf7f7f7, 0, 0.8, 0);
    part(0.34, 1.1, 0.34, 0xf7f7f7, 0, 1.6, 0.55);
    part(0.5, 0.44, 0.7, 0xf7f7f7, 0, 2.15, 0.72);
    const beak = new THREE.Mesh(new THREE.ConeGeometry(0.15, 0.5, 6),
      new THREE.MeshLambertMaterial({color: 0xff9800}));
    beak.rotation.x = Math.PI / 2;
    beak.position.set(0, 2.12, 1.18);
    g.add(beak);
    part(0.16, 0.12, 0.16, 0x222222, -0.14, 2.24, 1.0);
    part(0.16, 0.12, 0.16, 0x222222, 0.14, 2.24, 1.0);
  } else if (kind === 3){
    // петух: крупный, красный гребень, пышный хвост
    part(1.3, 1.0, 1.6, 0xd97706, 0, 0.95, 0);
    part(0.72, 0.7, 0.72, 0xf59e0b, 0, 1.65, 0.62);
    const beak = new THREE.Mesh(new THREE.ConeGeometry(0.18, 0.46, 6),
      new THREE.MeshLambertMaterial({color: 0xffc107}));
    beak.rotation.x = Math.PI / 2;
    beak.position.set(0, 1.62, 1.06);
    g.add(beak);
    part(0.18, 0.4, 0.56, 0xdc2626, 0, 2.05, 0.6);
    part(0.4, 1.0, 0.2, 0x16a34a, 0, 1.35, -1.0);
    part(0.4, 0.8, 0.2, 0x2563eb, 0.3, 1.15, -1.0);
    part(0.4, 0.8, 0.2, 0x9333ea, -0.3, 1.15, -1.0);
  } else if (kind === 4){
    // козёл: рога и бородка
    part(1.2, 0.9, 1.7, 0x9ca3af, 0, 0.9, 0);
    part(0.7, 0.66, 0.8, 0xb6bcc6, 0, 1.6, 0.72);
    [-1, 1].forEach(function(side){
      const horn = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.6, 6),
        new THREE.MeshLambertMaterial({color: 0x4b5563}));
      horn.position.set(side * 0.22, 2.02, 0.72);
      horn.rotation.z = side * 0.5;
      g.add(horn);
    });
    part(0.18, 0.3, 0.12, 0x6b7280, 0, 1.28, 1.0);
  } else if (kind === 5){
    // пугало: крестовина, шляпа и соломенные руки
    part(0.22, 2.2, 0.22, 0x6b4a2a, 0, 1.1, 0);
    part(2.0, 0.18, 0.18, 0x6b4a2a, 0, 1.75, 0);
    part(0.9, 0.9, 0.5, 0xb45309, 0, 1.55, 0.05);
    part(0.7, 0.7, 0.5, 0xf5deb3, 0, 2.25, 0.05);
    part(0.9, 0.14, 0.9, 0x1f2937, 0, 2.66, 0.05);
    part(0.14, 0.5, 0.14, 0x1f2937, 0, 2.92, 0.05);
  } else if (kind === 6){
    // пёс: уши-конусы и хвост
    part(1.1, 0.9, 1.6, 0x8b5a2b, 0, 0.9, 0);
    part(0.7, 0.66, 0.8, 0xa0703a, 0, 1.55, 0.75);
    [-1, 1].forEach(function(side){
      const ear = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.42, 5),
        new THREE.MeshLambertMaterial({color: 0x6b4423}));
      ear.position.set(side * 0.26, 1.98, 0.7);
      g.add(ear);
    });
    part(0.3, 0.2, 0.3, 0x1f2937, 0, 1.42, 1.18);
    const tail = part(0.18, 0.7, 0.18, 0x8b5a2b, 0, 1.15, -0.9);
    tail.rotation.x = -0.7;
  } else if (kind === 7){
    // бык: тёмный, большие рога
    part(1.6, 1.2, 2.0, 0x3f3f46, 0, 1.0, 0);
    part(0.9, 0.8, 0.9, 0x52525b, 0, 1.75, 0.85);
    [-1, 1].forEach(function(side){
      const horn = new THREE.Mesh(new THREE.ConeGeometry(0.14, 0.7, 6),
        new THREE.MeshLambertMaterial({color: 0xe5e7eb}));
      horn.position.set(side * 0.45, 2.05, 0.85);
      horn.rotation.z = side * 1.1;
      g.add(horn);
    });
    part(0.3, 0.16, 0.1, 0xffd166, 0, 1.5, 1.32);
  } else {
    // снеговик: три шара, морковка и ведро
    [[0.9, 0.75], [0.7, 1.55], [0.5, 2.2]].forEach(function(pair){
      const ball = new THREE.Mesh(new THREE.SphereGeometry(pair[0], 12, 10),
        new THREE.MeshLambertMaterial({color: 0xf8fafc}));
      ball.position.y = pair[1];
      g.add(ball);
    });
    const nose = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.45, 6),
      new THREE.MeshLambertMaterial({color: 0xf97316}));
    nose.rotation.x = Math.PI / 2;
    nose.position.set(0, 2.22, 0.5);
    g.add(nose);
    part(0.62, 0.3, 0.62, 0x1f2937, 0, 2.62, 0);
  }
  return g;
}

/* Зона — большой квадрат 150 × 150 со своим цветом и своим биомом.
   Гнездо стоит не в центре, а сбоку: к нему надо свернуть, и вся площадь
   зоны заставлена добром, а не пустует. */
/* Смешивает два цвета: земля зоны — зелёная с оттенком её редкости. */
function mixHex(a, b, t){
  const ar = (a >> 16) & 255, ag = (a >> 8) & 255, ab = a & 255;
  const br = (b >> 16) & 255, bg = (b >> 8) & 255, bb = b & 255;
  const r = Math.round(ar + (br - ar) * t);
  const gg = Math.round(ag + (bg - ag) * t);
  const bl = Math.round(ab + (bb - ab) * t);
  return (r << 16) | (gg << 8) | bl;
}

function zoneSize(){
  const w = (CFG && CFG.world) || {};
  return {w: w.zone_w || 150, d: w.zone_gap || 150};
}

/* ------------------------------------------------------------------ */
/* Яйца в гнезде: размер, свечение и частицы                           */
/* ------------------------------------------------------------------ */

const MAX_GLOW = 54;          // больше частиц не бывает ни у какой мутации
const NEST_EGG_LIST = [];     // все яйца в гнёздах — для анимации и тапов
let EGG_SIZE_TABLE = null, EGG_GLOW_TABLE = null;

function eggSizeCfg(id){
  if (!EGG_SIZE_TABLE){
    EGG_SIZE_TABLE = {};
    ((CFG && CFG.egg_sizes) || []).forEach(function(it){ EGG_SIZE_TABLE[it.id] = it; });
  }
  return EGG_SIZE_TABLE[id] || EGG_SIZE_TABLE.medium ||
    {id: "medium", title: "Среднее", scale: 1, income: 1};
}

function eggGlowCfg(id){
  if (!EGG_GLOW_TABLE){
    EGG_GLOW_TABLE = {};
    ((CFG && CFG.egg_glows) || []).forEach(function(it){ EGG_GLOW_TABLE[it.id] = it; });
  }
  return EGG_GLOW_TABLE[id] || EGG_GLOW_TABLE.none ||
    {id: "none", title: "Без мутации", particles: 0, color: "#000000", income: 1};
}

/* Облако частиц: точки по спирали вокруг яйца. Рисуем сразу MAX_GLOW
   штук, а сколько видно — решает drawRange. Так на пересборку при смене
   мутации не тратится ни одного нового буфера. */
function makeGlowGeometry(n){
  const pos = new Float32Array(n * 3);
  for (let i = 0; i < n; i++){
    const a = i * 2.399963;                       // золотое сечение
    const r = 0.66 + ((i * 37) % 100) / 100 * 0.52;
    const y = (((i * 53) % 100) / 100 - 0.5) * 1.55;
    pos[i * 3] = Math.cos(a) * r;
    pos[i * 3 + 1] = y;
    pos[i * 3 + 2] = Math.sin(a) * r;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  return geo;
}

function makeNestEgg(i){
  const g = new THREE.Group();

  const shell = new THREE.Mesh(
    new THREE.SphereGeometry(0.56, 14, 12),
    new THREE.MeshLambertMaterial({color: 0xfdf6e3})
  );
  shell.scale.y = 1.3;
  shell.userData.eggIndex = i;
  shell.userData.nestEgg = g;
  g.add(shell);

  const band = new THREE.Mesh(
    new THREE.TorusGeometry(0.56, 0.07, 8, 20),
    new THREE.MeshLambertMaterial({color: 0xd9c9a3})
  );
  band.rotation.x = Math.PI / 2;
  band.userData.eggIndex = i;
  g.add(band);

  // ореол вместо PointLight: десятки источников света убили бы fps
  const halo = new THREE.Mesh(
    new THREE.SphereGeometry(0.88, 12, 10),
    new THREE.MeshBasicMaterial({
      color: 0xffffff, transparent: true, opacity: 0,
      blending: THREE.AdditiveBlending, depthWrite: false
    })
  );
  g.add(halo);

  const cloud = new THREE.Points(
    makeGlowGeometry(MAX_GLOW),
    new THREE.PointsMaterial({
      size: 0.16, transparent: true, opacity: 0.92,
      depthWrite: false, color: 0xffffff
    })
  );
  cloud.visible = false;
  g.add(cloud);

  g.userData = {
    index: i, shell: shell, band: band, halo: halo, cloud: cloud,
    sig: "", glowId: "none", phase: i * 1.7, home: null
  };
  NEST_EGG_LIST.push(g);
  return g;
}

/* Красит яйцо под его размер и мутацию. Вызывается из syncNests на каждом
   обновлении, но перекрашивает только при реальной смене примет. */
function paintNestEgg(egg, data, skin){
  const size = eggSizeCfg(data.s);
  const glow = eggGlowCfg(data.g);
  const u = egg.userData;
  const sig = data.s + "|" + data.g + "|" + (data.x ? 1 : 0);
  if (u.sig === sig) return;
  u.sig = sig;
  u.glowId = data.g;

  egg.scale.setScalar(size.scale || 1);
  u.shell.material.color.setHex(data.x ? 0xffd76a : skin.body);
  u.shell.material.emissive.setHex(data.x ? 0x6a4a00 : skin.glow);
  u.band.material.color.setHex(data.x ? 0xfff3c4 : skin.stripe);

  const count = glow.particles || 0;
  u.cloud.visible = count > 0;
  if (count > 0){
    u.cloud.geometry.setDrawRange(0, count);
    u.cloud.material.size = 0.09 + count * 0.0026;
    u.cloud.material.color.set(glow.color);
  }
  if (data.x){
    u.halo.material.color.setHex(0xffd166);
    u.halo.material.opacity = 0.22;
  } else if (count > 0){
    u.halo.material.color.set(glow.color);
    u.halo.material.opacity = 0.05 + count * 0.0034;
  } else {
    u.halo.material.opacity = 0;
  }
}

function animateNestEggs(t){
  for (let i = 0; i < NEST_EGG_LIST.length; i++){
    const egg = NEST_EGG_LIST[i];
    if (!egg.visible) continue;
    const u = egg.userData;
    if (u.home){
      egg.position.y = u.home.y + Math.sin(t * 1.6 + u.phase) * 0.07;
    }
    if (!u.cloud.visible) continue;
    u.cloud.rotation.y += 0.012;
    u.cloud.rotation.x = Math.sin(t * 0.7 + u.phase) * 0.22;
    if (u.glowId === "rainbow"){
      // радужное яйцо переливается: цвет крутится по кругу
      const hue = (t * 0.2 + u.phase * 0.09) % 1;
      u.cloud.material.color.setHSL(hue, 0.9, 0.62);
      u.halo.material.color.setHSL(hue, 0.9, 0.62);
      u.band.material.color.setHSL(hue, 0.9, 0.64);
    }
  }
}

/* Какое яйцо ближе к игроку в этом гнезде. */
function nearestNestEgg(zi){
  const node = nests[zi];
  if (!node) return null;
  const list = (S.world && S.world.nest_eggs && S.world.nest_eggs[String(zi)]) || [];
  const count = Number((S.world && S.world.nests && S.world.nests[String(zi)]) || 0);
  let best = null, bestD = 1e9;
  node.eggs.forEach(function(egg, i){
    if (i >= count && !list[i]) return;
    const dx = P.x - (node.nest.x + egg.position.x);
    const dz = P.z - (node.nest.z + egg.position.z);
    const d = Math.hypot(dx, dz);
    if (d < bestD){ bestD = d; best = i; }
  });
  return best;
}

/* Тап по конкретному яйцу: вор сам выбирает, какое унести. */
function eggAtPointer(cx, cy){
  if (!camera || !NEST_EGG_LIST.length) return null;
  const ndc = new THREE.Vector2(
    (cx / window.innerWidth) * 2 - 1,
    -(cy / window.innerHeight) * 2 + 1
  );
  const ray = new THREE.Raycaster();
  ray.setFromCamera(ndc, camera);
  const targets = [];
  NEST_EGG_LIST.forEach(function(egg){
    if (!egg.visible) return;
    // попадать можно по любой части яйца: маленькие было трудно нажать
    egg.traverse(function(part){
      if (!part.isMesh && !part.isPoints) return;
      part.userData.nestEgg = egg;
      targets.push(part);
    });
  });
  if (!targets.length) return null;
  const hits = ray.intersectObjects(targets, false);
  if (!hits.length) return null;
  return hits[0].object.userData.nestEgg || null;
}

function buildZone(z){
  const g = new THREE.Group();
  const col = zoneColor(z);
  const size = zoneSize();

  // Площадка зоны — две половины по бокам от дорожки: свой оттенок земли
  // у каждой зоны, но центральная тропа остаётся видна.
  const padColor = mixHex(0x5aa83e, col, 0.32);
  const halfPad = (size.w - 30) / 2;
  for (let k = -1; k <= 1; k += 2){
    const pad = new THREE.Mesh(
      new THREE.PlaneGeometry(halfPad, size.d),
      new THREE.MeshLambertMaterial({color: padColor})
    );
    pad.rotation.x = -Math.PI / 2;
    pad.position.set(k * (15 + halfPad / 2), 0.06, 0);
    g.add(pad);
  }

  // светящаяся рамка по краю: видно, где кончается зона
  const edgeMat = new THREE.MeshBasicMaterial({color: col, transparent: true, opacity: 0.5});
  [[0, -(size.d / 2 - 0.5)], [0, size.d / 2 - 0.5]].forEach(function(pz){
    const line = new THREE.Mesh(new THREE.PlaneGeometry(size.w, 0.8), edgeMat);
    line.rotation.x = -Math.PI / 2;
    line.position.set(pz[0], 0.2, pz[1]);
    g.add(line);
  });

  // гнездо смещено от центра
  const nx = z.nest_x || 0, nz = z.nest_z || 0;
  const nestGroup = new THREE.Group();
  nestGroup.position.set(nx, 0, nz);

  // подиум, столбики и луч: гнездо должно читаться издалека
  const podium = new THREE.Mesh(
    new THREE.CylinderGeometry(4.2, 4.6, 0.5, 22),
    new THREE.MeshLambertMaterial({color: 0x6f6455})
  );
  podium.position.y = 0.25;
  nestGroup.add(podium);

  const ring = new THREE.Mesh(
    new THREE.RingGeometry(3.6, 4.2, 36),
    new THREE.MeshBasicMaterial({color: col, transparent: true, opacity: 0.7, side: THREE.DoubleSide})
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.52;
  nestGroup.add(ring);

  for (let k = 0; k < 4; k++){
    const a = k / 4 * Math.PI * 2 + Math.PI / 4;
    const post = new THREE.Mesh(
      new THREE.CylinderGeometry(0.12, 0.14, 2.4, 6),
      new THREE.MeshLambertMaterial({color: 0x8a7a62})
    );
    post.position.set(Math.cos(a) * 4.1, 1.2, Math.sin(a) * 4.1);
    nestGroup.add(post);
    const ball = new THREE.Mesh(
      new THREE.SphereGeometry(0.24, 10, 8),
      new THREE.MeshBasicMaterial({color: col})
    );
    ball.position.set(Math.cos(a) * 4.1, 2.5, Math.sin(a) * 4.1);
    nestGroup.add(ball);
  }

  // столб света: видно, к какому краю зоны бежать
  const beam = new THREE.Mesh(
    new THREE.CylinderGeometry(2.6, 3.4, 26, 14, 1, true),
    new THREE.MeshBasicMaterial({
      color: col, transparent: true, opacity: 0.13,
      side: THREE.DoubleSide, depthWrite: false
    })
  );
  beam.position.y = 13;
  nestGroup.add(beam);

  const nest = new THREE.Mesh(
    new THREE.CylinderGeometry(2.1, 2.4, 0.7, 18),
    new THREE.MeshLambertMaterial({color: 0x7a5a34})
  );
  nest.position.y = 0.85;
  nestGroup.add(nest);

  const eggs = [];
  for (let i = 0; i < 5; i++){
    const egg = makeNestEgg(i);
    const a = i / 5 * Math.PI * 2;
    egg.position.set(Math.cos(a) * 1.62, 1.62, Math.sin(a) * 1.62);
    egg.userData.home = egg.position.clone();
    egg.userData.zone = z.i;
    nestGroup.add(egg);
    eggs.push(egg);
  }
  g.add(nestGroup);

  // защитник зоны: в первой курица, дальше у каждого своя тварь
  const ch = makeDefender(z.i);
  const side = z.i % 2 ? -1 : 1;
  const homeX = nx + side * (4.8 + (z.i % 3) * 0.9);
  const homeZ = nz + (z.i % 4) * 1.7 - 2;
  ch.position.set(homeX, 0, homeZ);
  g.add(ch);

  // щит у входа: название зоны и порог скорости
  g.add(buildSign(z));

  g.position.z = z.z;
  scene.add(g);
  return {
    group: g, eggs: eggs, chicken: ch, zone: z,
    home: new THREE.Vector3(homeX, 0, homeZ),
    nest: new THREE.Vector3(nx, 0, z.z + nz)
  };
}

function decorate(){
  // Свой генератор: мир должен выглядеть одинаково при каждом заходе.
  let seed = 20261203;
  function rnd(){
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  }
  const dummy = new THREE.Object3D();
  const trunkMat = new THREE.MeshLambertMaterial({map: TEX.bark});
  const leafMat = new THREE.MeshLambertMaterial({map: TEX.leaves});
  const rockMat = new THREE.MeshLambertMaterial({color: 0x3b4a55});
  MATS.trunk = trunkMat;
  MATS.leaf = leafMat;

  // Лес по обочинам. Всё через InstancedMesh: на телефоне это 3 вызова
  // отрисовки вместо девяноста — иначе просадка на каждом дереве.
  // лес стоит ЗА забором: внутри карты место занято зонами и биомами
  const halfW = zoneSize().w / 2;
  const trees = [];
  for (let z = -26; z < Z_END + 30; z += 16){
    for (let side = -1; side <= 1; side += 2){
      if (rnd() < 0.18) continue;
      trees.push({
        x: side * (halfW + 5 + rnd() * 26),
        z: z + rnd() * 9,
        h: 6 + rnd() * 4
      });
    }
  }
  if (trees.length){
    const trunks = new THREE.InstancedMesh(
      new THREE.CylinderGeometry(0.5, 0.72, 1, 7), trunkMat, trees.length);
    const low = new THREE.InstancedMesh(
      new THREE.ConeGeometry(1, 1, 7), leafMat, trees.length);
    const top = new THREE.InstancedMesh(
      new THREE.ConeGeometry(1, 1, 7), leafMat, trees.length);
    trees.forEach(function(t, i){
      dummy.rotation.set(0, 0, 0);
      dummy.position.set(t.x, t.h / 2, t.z);
      dummy.scale.set(1, t.h, 1);
      dummy.updateMatrix();
      trunks.setMatrixAt(i, dummy.matrix);
      dummy.position.set(t.x, t.h + 2.0, t.z);
      dummy.scale.set(3.4, 5.4, 3.4);
      dummy.updateMatrix();
      low.setMatrixAt(i, dummy.matrix);
      dummy.position.set(t.x, t.h + 4.8, t.z);
      dummy.scale.set(2.4, 3.8, 2.4);
      dummy.updateMatrix();
      top.setMatrixAt(i, dummy.matrix);
    });
    scene.add(trunks, low, top);

    // Мягкая тень под каждым деревом: без неё лес «висит» над газоном.
    // Один InstancedMesh, то есть один вызов отрисовки на весь лес.
    const shadowGeo = new THREE.CircleGeometry(1, 10);
    shadowGeo.rotateX(-Math.PI / 2);
    const shadowMat = new THREE.MeshBasicMaterial({
      color: 0x1b3a20, transparent: true, opacity: 0.22, depthWrite: false
    });
    const shadows = new THREE.InstancedMesh(shadowGeo, shadowMat, trees.length);
    trees.forEach(function(t, i){
      dummy.position.set(t.x, 0.02, t.z);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(2.4, 1, 2.4);
      dummy.updateMatrix();
      shadows.setMatrixAt(i, dummy.matrix);
    });
    shadows.frustumCulled = false;
    scene.add(shadows);
  }

  // камни у стены — по одному на каждые ~34 шага коридора
  const rockCount = Math.max(10, Math.round(Z_END / 34));
  const rocks = new THREE.InstancedMesh(
    new THREE.IcosahedronGeometry(1, 0), rockMat, rockCount);
  for (let i = 0; i < rockCount; i++){
    const r = 1.2 + rnd() * 2.0;
    dummy.position.set(
      (rnd() < 0.5 ? -1 : 1) * (halfW + 2 + rnd() * 8), r * 0.55,
      -20 + rnd() * (Z_END + 20));
    dummy.rotation.set(rnd() * 3, rnd() * 3, rnd() * 3);
    dummy.scale.set(r, r, r);
    dummy.updateMatrix();
    rocks.setMatrixAt(i, dummy.matrix);
  }
  scene.add(rocks);

  // фонари у ворот каждой зоны ставит decorateZone — здесь второй комплект не нужен

  // вокруг фермы тоже не пусто: деревья, стога и камни по краям карты
  for (let i = 0; i < 26; i++){
    const side = rnd() < 0.5 ? -1 : 1;
    const x = side * (30 + rnd() * 38);
    const z = -22 + rnd() * 50;
    if (rnd() < 0.45){
      const tree = new THREE.Mesh(
        new THREE.ConeGeometry(1.4 + rnd() * 0.8, 4.4 + rnd() * 2.4, 7), leafMat);
      tree.position.set(x, 3.0, z);
      scene.add(tree);
      const trunk = new THREE.Mesh(
        new THREE.CylinderGeometry(0.32, 0.42, 2.2, 6), trunkMat);
      trunk.position.set(x, 1.1, z);
      scene.add(trunk);
    } else if (rnd() < 0.5){
      const hay = new THREE.Mesh(
        new THREE.CylinderGeometry(0.85, 1.05, 1.2, 8), zmat(0xc9a45c));
      hay.position.set(x, 0.6, z);
      scene.add(hay);
    } else {
      const r = 1.0 + rnd() * 1.4;
      const stone = new THREE.Mesh(new THREE.IcosahedronGeometry(r, 0), rockMat);
      stone.position.set(x, r * 0.6, z);
      stone.rotation.set(rnd() * 3, rnd() * 3, rnd() * 3);
      scene.add(stone);
    }
  }

  // ферма: стога и бочки, чтобы загон не был пустой коробкой
  const hayMat = new THREE.MeshLambertMaterial({color: 0xc9a45c});
  const barrelMat = new THREE.MeshLambertMaterial({color: 0x6b4a2a});
  for (let i = -2; i <= 2; i++){
    const hay = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.3, 1.4, 9), hayMat);
    hay.position.set(i * 10 - 3.2, 0.7, -13.5);
    scene.add(hay);
    const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.55, 1.2, 10), barrelMat);
    barrel.position.set(i * 10 + 3.1, 0.6, -12.6);
    scene.add(barrel);
  }
}

const ZMAT = {};
function zmat(color, emissive){
  const key = color + ":" + (emissive || 0);
  if (!ZMAT[key]){
    ZMAT[key] = new THREE.MeshLambertMaterial({
      color: color,
      emissive: emissive || 0x000000,
      emissiveIntensity: emissive ? 0.55 : 0
    });
  }
  return ZMAT[key];
}

/* Декор мира — инстансами. Предметов сотни, но каждый тип рисуется
   одним вызовом: на телефоне это разница между 30 fps и слайд-шоу.
   Цвет у каждого экземпляра свой (instanceColor), поэтому одна и та же
   геометрия красит зоны по-разному. */
const PROPS = [];
let PROP_ZONE = 0;      // в какую зону сейчас складываем декор
let PROP_ORIGIN_Z = 0;  // центр этой зоны по коридору
const PROP_DEFS = {
  rock:    {geo: function(){ return new THREE.IcosahedronGeometry(1, 0); }, lit: true, dy: 0.62},
  crystal: {geo: function(){ return new THREE.OctahedronGeometry(1, 0); }, lit: true, dy: 1.0},
  spike:   {geo: function(){ return new THREE.ConeGeometry(0.45, 2, 5); }, lit: true, dy: 1.0},
  orb:     {geo: function(){ return new THREE.SphereGeometry(0.5, 12, 10); }, lit: false, dy: 0},
  hay:     {geo: function(){ return new THREE.CylinderGeometry(0.85, 1.05, 1.2, 8); }, lit: true, dy: 0.6},
  barrel:  {geo: function(){ return new THREE.CylinderGeometry(0.55, 0.55, 1.2, 10); }, lit: true, dy: 0.6},
  trunk:   {geo: function(){ return new THREE.CylinderGeometry(0.34, 0.46, 1, 6); }, lit: true, dy: 0.5},
  cone:    {geo: function(){ return new THREE.ConeGeometry(1, 1, 7); }, lit: true, dy: 0.5},
  pillar:  {geo: function(){ return new THREE.CylinderGeometry(0.42, 0.48, 1, 8); }, lit: true, dy: 0.5},
  post:    {geo: function(){ return new THREE.BoxGeometry(0.16, 1.1, 0.16); }, lit: true, dy: 0.55},
  flower:  {geo: function(){ return new THREE.ConeGeometry(0.26, 0.7, 5); }, lit: true, dy: 0.35},
  patch:   {
    geo: function(){
      const g = new THREE.CircleGeometry(0.5, 12);
      g.rotateX(-Math.PI / 2);
      return g;
    },
    lit: true, dy: 0, flat: true
  },
  lampPost: {geo: function(){ return new THREE.CylinderGeometry(0.16, 0.22, 1, 6); }, lit: true, dy: 0.5},
  lampGlow: {geo: function(){ return new THREE.SphereGeometry(0.42, 10, 10); }, lit: false, dy: 0}
};

function addProp(kind, x, z, opt){
  const o = opt || {};
  PROPS.push({
    kind: kind, zone: PROP_ZONE, x: x, z: z + PROP_ORIGIN_Z,
    y: o.y || 0,
    s: o.s || 1,
    sx: o.sx || 0,      // 0 — значит «как s»
    sy: o.sy || 1,
    ry: o.ry || 0,
    color: o.color === undefined ? 0xffffff : o.color
  });
}

function buildProps(){
  const groups = {};
  PROPS.forEach(function(p){ (groups[p.kind] = groups[p.kind] || []).push(p); });
  const dummy = new THREE.Object3D();
  const color = new THREE.Color();
  Object.keys(groups).forEach(function(kind){
    const def = PROP_DEFS[kind];
    if (!def) return;
    const list = groups[kind];
    const mat = def.lit
      ? new THREE.MeshLambertMaterial({
          color: 0xffffff,
          transparent: !!def.flat,
          opacity: def.flat ? 0.55 : 1,
          depthWrite: !def.flat
        })
      : new THREE.MeshBasicMaterial({color: 0xffffff});
    const mesh = new THREE.InstancedMesh(def.geo(), mat, list.length);
    list.forEach(function(p, i){
      const sx = p.sx || p.s;
      dummy.position.set(p.x, p.y + def.dy * p.s * p.sy, p.z);
      dummy.rotation.set(0, p.ry, 0);
      dummy.scale.set(sx, p.s * p.sy, sx);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
      mesh.setColorAt(i, color.setHex(p.color));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    scene.add(mesh);
  });
}

/* Биом зоны: добро разбросано по всей площади 150 × 150, а не только
   вокруг гнезда. Всё складывается в PROPS и рисуется инстансами. */
function decorateZone(z){
  PROP_ZONE = z.i;
  PROP_ORIGIN_Z = z.z;
  const col = zoneColor(z);
  const size = zoneSize();
  const halfW = size.w / 2 - 6, halfD = size.d / 2 - 6;
  const nx = z.nest_x || 0, nz = z.nest_z || 0;
  const gateZ = -size.d / 2 + 12;

  // свой генератор на зону: мир выглядит одинаково при каждом заходе
  let seed = 7919 + z.i * 104729;
  function rnd(){
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  }

  function free(x, zz){
    if (Math.abs(x) < 15) return false;                  // дорожка по центру
    if (Math.hypot(x - nx, zz - nz) < 11) return false;   // гнездо и защитник
    if (Math.hypot(x + 14.5, zz - gateZ) < 8) return false; // щит у входа
    return true;
  }
  function spot(){
    for (let k = 0; k < 40; k++){
      const x = (rnd() * 2 - 1) * halfW;
      const zz = (rnd() * 2 - 1) * halfD;
      if (free(x, zz)) return {x: x, z: zz};
    }
    return null;
  }

  // пятна другой травы: земля перестаёт быть ровным листом
  const patchTone = [0x4f9b3a, 0x7fd06a, 0x3f7f30, 0xb9a06a];
  for (let k = 0; k < 16; k++){
    const p = spot();
    if (!p) continue;
    addProp("patch", p.x, p.z, {
      s: 6 + rnd() * 14,
      y: 0.14,
      ry: rnd() * 3,
      color: patchTone[Math.floor(rnd() * patchTone.length)]
    });
  }

  // цветы/трава: мелкая сыпь по всей зоне
  const flowerTone = [col, 0xffffff, 0xffe066, 0xff8fb0, 0x9fe8ff];
  for (let k = 0; k < 38; k++){
    const p = spot();
    if (!p) continue;
    addProp("flower", p.x, p.z, {
      s: 0.7 + rnd() * 0.9,
      ry: rnd() * 3,
      color: flowerTone[Math.floor(rnd() * flowerTone.length)]
    });
  }

  // фонари у ворот
  for (let side = -1; side <= 1; side += 2){
    addProp("lampPost", side * 18.5, gateZ, {s: 5.2, sx: 0.9, color: 0x3d4f5c});
    addProp("lampGlow", side * 18.5, gateZ, {y: 5.3, color: 0xffe066});
  }

  // плиты дорожки от ворот к гнезду
  const steps = 9;
  for (let k = 0; k < steps; k++){
    const t = k / (steps - 1);
    const px = nx * t, pz = gateZ + (nz - gateZ) * t;
    const slab = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.08, 2.4), zmat(0xd8c9a3));
    slab.position.set(px, 0.2, z.z + pz);
    slab.rotation.y = 0.25 * k;
    scene.add(slab);
  }

  function tree(x, zz, h, tone){
    addProp("trunk", x, zz, {s: h * 0.42, sx: h * 0.07, color: 0x4a3826, ry: rnd() * 3});
    addProp("cone", x, zz, {s: h * 0.62, sx: h * 0.19, y: h * 0.42, color: tone, ry: rnd() * 3});
    addProp("cone", x, zz, {s: h * 0.46, sx: h * 0.13, y: h * 0.7, color: tone, ry: rnd() * 3});
  }
  function scatter(count, fn){
    for (let k = 0; k < count; k++){
      const p = spot();
      if (!p) continue;
      fn(p.x, p.z);
    }
  }

  const style = ((z.i - 1) % 5) + 1;
  if (style === 1){
    // деревня: стога, бочки, изгороди, деревья
    scatter(10, function(x, zz){ addProp("hay", x, zz, {s: 0.9 + rnd() * 0.6, ry: rnd() * 3, color: 0xc9a45c}); });
    scatter(7, function(x, zz){ addProp("barrel", x, zz, {s: 0.9 + rnd() * 0.3, color: 0x6b4a2a}); });
    scatter(6, function(x, zz){
      for (let k = 0; k < 3; k++){
        addProp("post", x - 1.3 + k * 1.3, zz, {color: 0x8a6a42, ry: 0});
      }
    });
    scatter(14, function(x, zz){ tree(x, zz, 6 + rnd() * 4, 0x3f8a4f); });
    scatter(9, function(x, zz){ addProp("rock", x, zz, {s: 1.1 + rnd() * 1.5, ry: rnd() * 3, color: 0x6d7480}); });
  } else if (style === 2){
    // лес: ёлки, грибы, камни
    scatter(18, function(x, zz){ tree(x, zz, 7 + rnd() * 4.5, 0x2f6b4f); });
    scatter(14, function(x, zz){
      addProp("flower", x, zz, {s: 1.4, y: 0.1, color: 0xe8dcc0});
      addProp("flower", x, zz, {s: 1.8, y: 0.5, color: 0xd94f4f});
    });
    scatter(11, function(x, zz){ addProp("rock", x, zz, {s: 1.2 + rnd() * 1.6, ry: rnd() * 3, color: 0x5a6b5a}); });
  } else if (style === 3){
    // кристаллы: друзы, камни, парящие искры
    scatter(20, function(x, zz){
      const cs = 1.6 + rnd() * 2.8; addProp("crystal", x, zz, {s: cs, sx: cs * 0.5, sy: 1.9, ry: rnd() * 3, color: col});
    });
    scatter(11, function(x, zz){ addProp("rock", x, zz, {s: 1.3 + rnd() * 1.6, ry: rnd() * 3, color: 0x5a6570}); });
    scatter(6, function(x, zz){ addProp("orb", x, zz, {y: 1.8 + rnd() * 1.6, s: 0.8, color: col}); });
  } else if (style === 4){
    // аномалия: шипы, глыбы, парящие сферы
    scatter(20, function(x, zz){
      const ss = 1.2 + rnd() * 1.4; addProp("spike", x, zz, {s: ss, sx: ss * 0.55, sy: 1.2 + rnd() * 0.8, ry: rnd() * 3, color: 0x4a3a38});
    });
    scatter(12, function(x, zz){ addProp("rock", x, zz, {s: 1.4 + rnd() * 1.8, ry: rnd() * 3, color: 0x5b4a45}); });
    scatter(7, function(x, zz){ addProp("orb", x, zz, {y: 2 + rnd() * 2.4, s: 1, color: col}); });
  } else {
    // храм: колонны, кристаллы, золото
    scatter(14, function(x, zz){
      const ps = 4 + rnd() * 2.5; addProp("pillar", x, zz, {s: ps, sx: ps * 0.16, color: 0x2a5a55, ry: rnd() * 3});
    });
    scatter(12, function(x, zz){ const cs = 1.4 + rnd() * 1.6; addProp("crystal", x, zz, {s: cs, sx: cs * 0.45, sy: 1.7, color: 0xffd166}); });
    scatter(8, function(x, zz){ addProp("orb", x, zz, {y: 2 + rnd() * 2, s: 1.1, color: col}); });
  }
}

/* Белый штакетник: внешний забор по краю карты, разделители зон с воротами
   и загоны на ферме. Столбы — одним InstancedMesh, перекладины — боксами. */
function buildFences(){
  const postGeo = new THREE.BoxGeometry(0.16, 1.25, 0.16);
  const postMat = zmat(0xf7f8f4);
  const railMat = zmat(0xf7f8f4);
  const posts = [];
  const size = zoneSize();
  const half = size.w / 2;

  function seg(ax, az, bx, bz){
    const dx = bx - ax, dz = bz - az;
    const len = Math.hypot(dx, dz);
    if (len < 0.3) return;
    const ang = Math.atan2(dx, dz);
    [0.5, 0.98].forEach(function(y){
      const rail = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, len), railMat);
      rail.position.set((ax + bx) / 2, y, (az + bz) / 2);
      rail.rotation.y = ang;
      scene.add(rail);
    });
    const n = Math.max(1, Math.round(len / 2.4));
    for (let k = 0; k <= n; k++){
      posts.push([ax + dx * k / n, az + dz * k / n]);
    }
  }

  // внешний забор по краю всей карты
  seg(-half, -24, -half, Z_END + 6);
  seg(half, -24, half, Z_END + 6);
  seg(-half, -24, half, -24);

  // разделители зон: от края до края, с воротами по центру
  const gate = 17;
  for (let i = 0; i <= CFG.zones.length; i++){
    const zz = CFG.world.zone_start + i * size.d;
    if (zz > Z_END) break;
    seg(-half, zz, -gate, zz);
    seg(gate, zz, half, zz);
  }

  // загоны: передняя линия и разделители
  seg(-25, -1.2, 25, -1.2);
  for (let i = -2; i <= 2; i++){
    seg(i * 10 - 5, -1.2, i * 10 - 5, -17);
  }
  seg(25, -1.2, 25, -17);

  const mesh = new THREE.InstancedMesh(postGeo, postMat, posts.length);
  const dummy = new THREE.Object3D();
  posts.forEach(function(p, i){
    dummy.position.set(p[0], 0.62, p[1]);
    dummy.updateMatrix();
    mesh.setMatrixAt(i, dummy.matrix);
  });
  scene.add(mesh);
}

const TREAD = {x: 8, z: 0.5};
let treadObj = null;
let treadLabel = null;
let buyerObj = null;

/* Беговая дорожка стоит у загона: подходишь, жмёшь — качаешь скорость.
   Раньше это была только кнопка в меню, и было непонятно, что качать. */
function buildTreadmill(){
  const g = new THREE.Group();
  const frame = box(3.2, 0.34, 5.2, 0x39404a);
  frame.position.y = 0.17;
  g.add(frame);

  const belt = box(2.6, 0.12, 4.6, 0x1b1f26);
  belt.position.y = 0.41;
  g.add(belt);
  for (let i = -2; i <= 2; i++){
    const stripe = box(2.6, 0.03, 0.12, 0x4a525e);
    stripe.position.set(0, 0.48, i * 0.9);
    g.add(stripe);
  }

  for (let side = -1; side <= 1; side += 2){
    const rail = box(0.16, 0.16, 4.4, 0x8a949f);
    rail.position.set(side * 1.36, 1.35, 0);
    g.add(rail);
    const post = box(0.16, 1.1, 0.16, 0x8a949f);
    post.position.set(side * 1.36, 0.85, 2.1);
    g.add(post);
  }

  const panel = box(2.8, 0.5, 0.3, 0x2a3038);
  panel.position.set(0, 1.5, 2.2);
  g.add(panel);
  const screen = box(1.5, 0.34, 0.06, 0x5ef2ff, 0x1a6a7a);
  screen.position.set(0, 1.52, 2.37);
  g.add(screen);

  g.position.set(TREAD.x, 0, TREAD.z);
  g.rotation.y = -Math.PI / 2;
  scene.add(g);
  treadObj = g;

  const el = document.createElement("div");
  el.className = "lbl";
  el.innerHTML = "<div>БЕГОВАЯ ДОРОЖКА</div>";
  document.getElementById("labels").appendChild(el);
  LABELS.push({el: el, obj: g, dy: 2.4});
  treadLabel = el;
}

/* Админ-дорожка: огромная светящаяся полоса прямо на спавне.
   Стоишь в её центре — скорость капает в восемь раз быстрее. */
let adminTrackObj = null;
let adminTrackLabel = null;

function buildAdminTrack(){
  const a = (CFG && CFG.admin) || {};
  const g = new THREE.Group();
  const base = box(13, 0.26, 21, 0x152a36, 0x0a3d52);
  base.position.y = 0.13;
  g.add(base);
  const belt = box(11.4, 0.12, 19.4, 0x0d1b26, 0x11394d);
  belt.position.y = 0.34;
  g.add(belt);

  for (let i = -4; i <= 4; i++){
    const stripe = box(11.4, 0.04, 0.16, 0x6ee7ff, 0x2aa8d0);
    stripe.position.set(0, 0.42, i * 2.1);
    g.add(stripe);
  }
  for (let side = -1; side <= 1; side += 2){
    const edge = box(0.34, 0.26, 20.4, 0xffd166, 0xa46a00);
    edge.position.set(side * 5.9, 0.5, 0);
    g.add(edge);
  }
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(4.6, 0.16, 8, 40),
    new THREE.MeshBasicMaterial({color: 0x7fe3ff, transparent: true,
      opacity: 0.85, depthWrite: false})
  );
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.5;
  g.add(ring);
  g.userData.ring = ring;

  g.position.set(a.track_x || 0, 0, a.track_z || 0);
  g.visible = false;
  scene.add(g);
  adminTrackObj = g;
  addLabel(g, "<div>АДМИН-ДОРОЖКА ×8</div><div class=\"money\">скорость ×8</div>", 3.1);
  adminTrackLabel = LABELS[LABELS.length - 1].el;
}

function syncAdminTrack(){
  const on = !!(ADMIN_STATE && ADMIN_STATE.track);
  if (adminTrackObj){
    adminTrackObj.visible = on;
    if (adminTrackObj.userData.ring) adminTrackObj.userData.ring.rotation.z += 0.01;
  }
  if (adminTrackLabel) adminTrackLabel.style.display = on ? "block" : "none";
}

/* Скупщик петов: прилавок сбоку от загона. Сдаёшь лишних петов —
   получаешь монеты фермы, но минус комиссия. */
const BUYER = {x: 19, z: 4.5};
function buildBuyer(){
  const b = (CFG && CFG.buyer) || {};
  BUYER.x = b.x !== undefined ? b.x : BUYER.x;
  BUYER.z = b.z !== undefined ? b.z : BUYER.z;

  const g = new THREE.Group();
  const counter = box(4.6, 1.1, 1.6, 0x8a5a34);
  counter.position.set(0, 0.55, 0);
  g.add(counter);
  const top = box(4.9, 0.18, 1.9, 0xb07a45);
  top.position.set(0, 1.19, 0);
  g.add(top);

  // навес в полоску
  for (let i = 0; i < 6; i++){
    const stripe = box(0.82, 0.12, 2.6, i % 2 ? 0xf2f2f2 : 0xd93b3b);
    stripe.position.set(-2.05 + i * 0.82, 3.5, -0.2);
    g.add(stripe);
  }
  for (let side = -1; side <= 1; side += 2){
    const pole = box(0.14, 3.5, 0.14, 0x6b7280);
    pole.position.set(side * 2.2, 1.75, -1.3);
    g.add(pole);
  }

  // вывеска
  const tex = signTexture("СКУПЩИК", "СДАЙ ЛИШНИХ ПЕТОВ", "#8dff9b");
  const board = new THREE.Mesh(
    new THREE.PlaneGeometry(4.4, 1.9),
    tex ? new THREE.MeshBasicMaterial({map: tex}) : new THREE.MeshBasicMaterial({color: 0x8dff9b})
  );
  board.position.set(0, 2.5, 0.35);
  g.add(board);

  // ящики рядом
  for (let i = 0; i < 3; i++){
    const crate = box(1.1, 0.9, 1.1, 0xa9793f);
    crate.position.set(-3.4 + i * 0.1, 0.45 + i * 0.92, 1.6 + i * 0.15);
    g.add(crate);
  }

  g.position.set(BUYER.x, 0, BUYER.z);
  g.rotation.y = Math.PI;        // вывеской к центру загона
  scene.add(g);
  buyerObj = g;

  const el = document.createElement("div");
  el.className = "lbl";
  el.innerHTML = "<div>СКУПЩИК ПЕТОВ</div>";
  document.getElementById("labels").appendChild(el);
  LABELS.push({el: el, obj: g, dy: 4.4});
}

/* ------------------------------------------------------------------ */
/* Графика: процедурные текстуры, шейдеры и пресеты качества           */
/* ------------------------------------------------------------------ */
/* Текстуры не качаем: рисуем их в canvas на старте. Ноль запросов,
   работает офлайн и без CORS внутри Telegram — а выглядит как файлы. */

const GFX_KEY = "steal_gfx";
const SENS_KEY = "steal_look_sens";
let LOOK_SENS = 1;
try {
  const savedSens = Number(localStorage.getItem(SENS_KEY));
  LOOK_SENS = savedSens > 0
    ? savedSens
    : (/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent || "") ? 1.6 : 1);
} catch(e){}
LOOK_SENS = Math.max(0.4, Math.min(4, LOOK_SENS));
function setLookSens(value){
  LOOK_SENS = Math.max(0.4, Math.min(4, Number(value) || 1));
  try { localStorage.setItem(SENS_KEY, String(LOOK_SENS)); } catch(e){}
  const label = document.getElementById("sensVal");
  if (label) label.textContent = LOOK_SENS.toFixed(1) + "×";
  return LOOK_SENS;
}
const GFX_PRESETS = {
  // low — «жёсткая оптимизация»: половина эффектов выключена
  low:    {pr:0.7,  tex:96,  grass:0,    motes:0,   clouds:false, sun:false},
  normal: {pr:1.25, tex:192, grass:900,  motes:90,  clouds:true,  sun:true},
  high:   {pr:2.0,  tex:320, grass:2000, motes:220, clouds:true,  sun:true}
};
let GFX_LEVEL = "normal";
let GFX_SAVED = null;
try {
  GFX_SAVED = localStorage.getItem(GFX_KEY);
  if (GFX_SAVED && GFX_PRESETS[GFX_SAVED]) GFX_LEVEL = GFX_SAVED;
} catch(e){}
/* Слабый телефон (экономный режим включён автоматически) и игрок ещё не
   выбирал графику сам — стартуем на низкой, иначе ферма превращается в
   слайд-шоу ещё до первого тапа. */
if (!GFX_SAVED && window.__PERF && window.__PERF.lite) GFX_LEVEL = "low";
function gfxPreset(){ return GFX_PRESETS[GFX_LEVEL] || GFX_PRESETS.normal; }

// Свой генератор: текстуры должны выглядеть одинаково при каждом заходе.
function texRandom(seed){
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return function(){ s = (s * 16807) % 2147483647; return s / 2147483647; };
}

const TEX = {};
const MATS = {ground:null, path:null, trunk:null, leaf:null};

function canvasTexture(size, paint){
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const g = c.getContext("2d");
  paint(g, size);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  if ("colorSpace" in t) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function paintGrass(g, n){
  const r = texRandom(11);
  g.fillStyle = "#5fb443";
  g.fillRect(0, 0, n, n);
  for (let i = 0; i < 150; i++){
    const x = r() * n, y = r() * n, rad = n * (0.02 + r() * 0.07);
    g.fillStyle = r() < 0.5
      ? "rgba(112,198,80," + (0.10 + r() * 0.16).toFixed(2) + ")"
      : "rgba(52,128,58," + (0.10 + r() * 0.16).toFixed(2) + ")";
    g.beginPath(); g.arc(x, y, rad, 0, 7); g.fill();
  }
  g.lineWidth = Math.max(1, n / 128);
  for (let i = 0; i < n * 1.6; i++){
    const x = r() * n, y = r() * n, h = n * (0.02 + r() * 0.055);
    g.strokeStyle = r() < 0.45 ? "rgba(136,214,96,.5)" : "rgba(44,116,52,.4)";
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + (r() - 0.5) * n * 0.02, y - h);
    g.stroke();
  }
}

function paintDirt(g, n){
  const r = texRandom(23);
  g.fillStyle = "#c2a877";
  g.fillRect(0, 0, n, n);
  for (let i = 0; i < 170; i++){
    const x = r() * n, y = r() * n, rad = n * (0.015 + r() * 0.05);
    g.fillStyle = r() < 0.5 ? "rgba(168,138,92,.42)" : "rgba(216,196,156,.42)";
    g.beginPath(); g.arc(x, y, rad, 0, 7); g.fill();
  }
  for (let i = 0; i < 70; i++){
    const x = r() * n, y = r() * n, rad = n * (0.004 + r() * 0.012);
    g.fillStyle = "rgba(118,98,70,.5)";
    g.beginPath(); g.arc(x, y, rad, 0, 7); g.fill();
  }
}

function paintBark(g, n){
  const r = texRandom(31);
  g.fillStyle = "#4a3826";
  g.fillRect(0, 0, n, n);
  for (let i = 0; i < n * 0.8; i++){
    const x = r() * n;
    g.strokeStyle = r() < 0.5 ? "rgba(96,74,50,.55)" : "rgba(40,28,18,.5)";
    g.lineWidth = Math.max(1, n * (0.004 + r() * 0.01));
    g.beginPath();
    g.moveTo(x, 0);
    g.bezierCurveTo(x + (r() - 0.5) * n * 0.08, n * 0.33,
                    x + (r() - 0.5) * n * 0.08, n * 0.66, x, n);
    g.stroke();
  }
}

function paintLeaves(g, n){
  const r = texRandom(47);
  g.fillStyle = "#2f6b4f";
  g.fillRect(0, 0, n, n);
  for (let i = 0; i < 240; i++){
    const x = r() * n, y = r() * n, rad = n * (0.02 + r() * 0.05);
    const k = r();
    g.fillStyle = k < 0.4 ? "rgba(74,140,96,.55)"
      : (k < 0.75 ? "rgba(30,84,62,.55)" : "rgba(112,180,120,.32)");
    g.beginPath(); g.arc(x, y, rad, 0, 7); g.fill();
  }
}

function paintWood(g, n){
  const r = texRandom(59);
  g.fillStyle = "#f2efe6";
  g.fillRect(0, 0, n, n);
  for (let i = 0; i < 60; i++){
    const y = r() * n;
    g.strokeStyle = "rgba(178,170,152,.35)";
    g.lineWidth = Math.max(1, n * 0.006);
    g.beginPath();
    g.moveTo(0, y);
    g.lineTo(n, y + (r() - 0.5) * n * 0.03);
    g.stroke();
  }
}

// травинки: прозрачный фон, семь стеблей
function paintBlade(g, n){
  const r = texRandom(71);
  g.clearRect(0, 0, n, n);
  for (let i = 0; i < 7; i++){
    const x = n * (0.16 + i * 0.11);
    const h = n * (0.55 + r() * 0.42);
    const w = n * 0.05;
    const grd = g.createLinearGradient(0, n, 0, n - h);
    grd.addColorStop(0, "rgba(46,110,52,.98)");
    grd.addColorStop(1, "rgba(126,206,92,.9)");
    g.fillStyle = grd;
    g.beginPath();
    g.moveTo(x - w, n);
    g.quadraticCurveTo(x - w * 0.4, n - h * 0.6, x + (r() - 0.5) * n * 0.06, n - h);
    g.quadraticCurveTo(x + w * 0.6, n - h * 0.6, x + w, n);
    g.closePath();
    g.fill();
  }
}

function paintGlow(g, n){
  const grd = g.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
  grd.addColorStop(0, "rgba(255,250,222,1)");
  grd.addColorStop(0.22, "rgba(255,228,142,.55)");
  grd.addColorStop(0.55, "rgba(255,192,92,.14)");
  grd.addColorStop(1, "rgba(255,180,80,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, n, n);
}

function paintMote(g, n){
  const grd = g.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
  grd.addColorStop(0, "rgba(255,255,238,1)");
  grd.addColorStop(0.4, "rgba(255,244,190,.5)");
  grd.addColorStop(1, "rgba(255,240,180,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, n, n);
}

// тени облаков: чёрный фон, серые пятна — карта прозрачности
function paintClouds(g, n){
  const r = texRandom(83);
  g.fillStyle = "#000000";
  g.fillRect(0, 0, n, n);
  for (let i = 0; i < 24; i++){
    const x = r() * n, y = r() * n, rad = n * (0.05 + r() * 0.12);
    const grd = g.createRadialGradient(x, y, 0, x, y, rad);
    grd.addColorStop(0, "rgba(255,255,255,.55)");
    grd.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = grd;
    g.beginPath(); g.arc(x, y, rad, 0, 7); g.fill();
  }
}

function makeTextures(){
  const n = gfxPreset().tex;
  // старые текстуры освобождаем: переключение пресета не должно течь
  Object.keys(TEX).forEach(function(k){
    if (TEX[k] && TEX[k].dispose) TEX[k].dispose();
  });
  TEX.grassGround = canvasTexture(n, paintGrass);
  // повтор считаем от размеров плоскости: иначе текстура растягивается
  // в полосы вдоль коридора
  TEX.grassGround.repeat.set(900 / 9, (Z_END + 500) / 9);
  TEX.dirtPath = canvasTexture(n, paintDirt);
  TEX.dirtPath.repeat.set(30 / 6, (Z_END + 20) / 6);
  TEX.bark = canvasTexture(n, paintBark);
  TEX.leaves = canvasTexture(n, paintLeaves);
  TEX.wood = canvasTexture(n, paintWood);
  TEX.blade = canvasTexture(Math.max(64, n), paintBlade);
  TEX.glow = canvasTexture(128, paintGlow);
  TEX.mote = canvasTexture(64, paintMote);
  TEX.clouds = canvasTexture(128, paintClouds);
  TEX.clouds.repeat.set(4, 6);
  // размер текстур сменился — материалы надо перевязать
  if (MATS.ground){ MATS.ground.map = TEX.grassGround; MATS.ground.needsUpdate = true; }
  if (MATS.path){ MATS.path.map = TEX.dirtPath; MATS.path.needsUpdate = true; }
  if (MATS.trunk){ MATS.trunk.map = TEX.bark; MATS.trunk.needsUpdate = true; }
  if (MATS.leaf){ MATS.leaf.map = TEX.leaves; MATS.leaf.needsUpdate = true; }
}

/* --- живые эффекты: трава с ветром, пылинки, тени облаков, солнце --- */
const VFX = {grass:null, motes:null, clouds:null, sun:null, t:{value:0}};

function addGrass(){
  const count = gfxPreset().grass;
  if (!count || !TEX.blade) return null;
  const geo = new THREE.PlaneGeometry(1.7, 1.2);
  geo.translate(0, 0.6, 0);
  const mat = new THREE.MeshLambertMaterial({
    map: TEX.blade, transparent: true, alphaTest: 0.3,
    side: THREE.DoubleSide, depthWrite: false
  });
  // Качание считаем в вершинном шейдере: одна формула на все травинки,
  // на процессор не давит вообще.
  mat.onBeforeCompile = function(sh){
    sh.uniforms.uTime = VFX.t;
    sh.vertexShader = "uniform float uTime;\n" + sh.vertexShader.replace(
      "#include <begin_vertex>",
      [
        "#include <begin_vertex>",
        "float ph = instanceMatrix[3][0] * 0.7 + instanceMatrix[3][2] * 0.7;",
        "float sway = sin(uTime * 1.6 + ph) * 0.15 + sin(uTime * 3.3 + ph * 1.7) * 0.06;",
        "transformed.x += sway * uv.y;",
        "transformed.z += sway * 0.6 * uv.y;"
      ].join("\n")
    );
  };
  const mesh = new THREE.InstancedMesh(geo, mat, count);
  const dummy = new THREE.Object3D();
  const halfW = zoneSize().w / 2;
  let seed = 4711;
  function rnd(){ seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
  for (let i = 0; i < count; i++){
    const side = rnd() < 0.5 ? -1 : 1;
    const x = side * (16 + rnd() * Math.max(6, halfW - 14));
    dummy.position.set(x, 0, -30 + rnd() * (Z_END + 60));
    dummy.rotation.set(0, rnd() * Math.PI, 0);
    const s = 0.7 + rnd() * 0.9;
    dummy.scale.set(s, s * (0.8 + rnd() * 0.5), s);
    dummy.updateMatrix();
    mesh.setMatrixAt(i, dummy.matrix);
  }
  mesh.frustumCulled = false;
  scene.add(mesh);
  return mesh;
}

function addMotes(){
  const count = gfxPreset().motes;
  if (!count || !TEX.mote) return null;
  const pos = new Float32Array(count * 3);
  for (let i = 0; i < count; i++){
    pos[i * 3] = (Math.random() - 0.5) * 110;
    pos[i * 3 + 1] = 0.6 + Math.random() * 6.5;
    pos[i * 3 + 2] = (Math.random() - 0.5) * 110;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const mat = new THREE.PointsMaterial({
    map: TEX.mote, size: 0.5, transparent: true, opacity: 0.45,
    blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  scene.add(pts);
  return pts;
}

function addClouds(){
  if (!gfxPreset().clouds || !TEX.clouds) return null;
  const mat = new THREE.MeshBasicMaterial({
    color: 0x12304a, alphaMap: TEX.clouds, transparent: true,
    opacity: 0.34, depthWrite: false
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(1500, Z_END + 700), mat);
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.set(0, 26, (Z_END - 40) / 2);
  mesh.renderOrder = 2;
  scene.add(mesh);
  return mesh;
}

function addSun(){
  if (!gfxPreset().sun || !TEX.glow) return null;
  const mat = new THREE.SpriteMaterial({
    map: TEX.glow, transparent: true, blending: THREE.AdditiveBlending,
    depthWrite: false, opacity: 0.85
  });
  const sp = new THREE.Sprite(mat);
  sp.position.set(150, 250, 120);
  sp.scale.set(300, 300, 1);
  scene.add(sp);
  return sp;
}

function buildFx(){
  [VFX.grass, VFX.motes, VFX.clouds, VFX.sun].forEach(function(o){
    if (!o) return;
    scene.remove(o);
    if (o.geometry) o.geometry.dispose();
    if (o.material) o.material.dispose();
  });
  VFX.grass = addGrass();
  VFX.motes = addMotes();
  VFX.clouds = addClouds();
  VFX.sun = addSun();
}

function updateFx(dt){
  VFX.t.value += dt;
  if (VFX.clouds && VFX.clouds.material.alphaMap){
    const m = VFX.clouds.material.alphaMap;
    m.offset.x = (m.offset.x + dt * 0.006) % 1;
    m.offset.y = (m.offset.y + dt * 0.003) % 1;
  }
  if (VFX.motes){
    VFX.motes.position.set(P.x, 0, P.z);
    VFX.motes.rotation.y += dt * 0.07;
  }
  // ночью солнце гаснет, а пылинки становятся светлячками
  const night = !!(S.world && S.world.night);
  if (VFX.sun) VFX.sun.material.opacity = night ? 0.18 : 0.85;
  if (VFX.motes) VFX.motes.material.opacity = night ? 0.95 : 0.55;
}

/* Пресет можно переключить на ходу: разрешение, трава и эффекты
   подхватываются сразу, без перезагрузки страницы. */
function applyGfx(level, persist){
  if (!GFX_PRESETS[level]) level = "normal";
  GFX_LEVEL = level;
  if (persist !== false){
    try { localStorage.setItem(GFX_KEY, level); } catch(e){}
  }
  const p = gfxPreset();
  if (renderer){
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, p.pr));
    renderer.setSize(window.innerWidth, window.innerHeight);
  }
  document.body.className = document.body.className
    .replace(/\bgfx-\w+\b/g, "").replace(/\s+/g, " ").trim();
  if (level === "low") document.body.className += " gfx-low";
  if (level === "high") document.body.className += " gfx-high";
  makeTextures();
  if (scene) buildFx();
}

function renderGfx(){
  const body = document.getElementById("gfxBody");
  if (!body) return;
  setLookSens(LOOK_SENS);
  const items = [
    ["low", "Оптимизация", "Максимальный fps: без травы, пыли и облаков, низкое разрешение"],
    ["normal", "Обычно", "Текстуры, тень облаков и немного травы — так играет по умолчанию"],
    ["high", "Красиво", "Густая трава, больше пылинок, полное разрешение экрана"]
  ];
  body.innerHTML = items.map(function(it){
    const on = GFX_LEVEL === it[0];
    return '<div class="row" style="display:block;padding:12px;margin-bottom:8px;' +
      'border-radius:14px;background:rgba(20,32,46,' + (on ? ".92" : ".55") + ');' +
      'border:1px solid ' + (on ? "rgba(90,210,255,.6)" : "rgba(120,180,255,.14)") + '">' +
      '<div style="display:flex;align-items:center;gap:8px">' +
      '<b style="font-size:14px">' + it[1] + '</b>' +
      (on ? '<span style="font-size:11px;color:#7fe3ff;font-weight:800">ВКЛ</span>' : '') +
      '</div>' +
      '<div style="font-size:11.5px;color:#9fb0c8;margin-top:4px;line-height:1.4">' +
      it[2] + '</div></div>';
  }).join("");
  body.querySelectorAll(".row").forEach(function(row, i){
    row.onclick = function(){
      applyGfx(items[i][0]);
      renderGfx();
      toast("Графика: " + items[i][1]);
    };
  });
}

function buildWorld(){
  const cfg = CFG;
  Z_END = worldEnd();
  NEST_EGG_LIST.length = 0;     // мир пересобирается — старые яйца забываем
  makeTextures();
  scene.add(makeSky());
  // Туман прячет дальний конец коридора: он теперь в 2.7 км, и рисовать
  // его целиком незачем — заодно не мерцают накладки на земле.
  scene.fog = new THREE.Fog(0xcdeaff, 170, 900);

  const hemi = new THREE.HemisphereLight(0xeaf7ff, 0x6bbf4a, 1.15);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xffffff, 0.95);
  sun.position.set(40, 80, 30);
  scene.add(sun);
  const fill = new THREE.DirectionalLight(0xbfe4ff, 0.35);
  fill.position.set(-30, 40, -20);
  scene.add(fill);

  MATS.ground = new THREE.MeshLambertMaterial({map: TEX.grassGround});
  ground = new THREE.Mesh(
    new THREE.PlaneGeometry(900, Z_END + 500),
    MATS.ground
  );
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(0, -0.06, (Z_END - 40) / 2);
  scene.add(ground);

  // дорожка по коридору: утоптанная земля, чтобы не сливалось с газоном
  MATS.path = new THREE.MeshLambertMaterial({map: TEX.dirtPath});
  const path = new THREE.Mesh(
    new THREE.PlaneGeometry(30, Z_END + 20),
    MATS.path
  );
  path.rotation.x = -Math.PI / 2;
  path.position.set(0, 0.04, (Z_END - 20) / 2);
  scene.add(path);

  // вместо глухих стен — белый штакетник по обочинам, как на референсе
  buildFences();

  // ферма: 5 загонов, свой — центральный
  farmGroup = new THREE.Group();
  for (let i = -2; i <= 2; i++){
    const plot = new THREE.Mesh(
      new THREE.BoxGeometry(9.4, 0.3, 16),
      new THREE.MeshLambertMaterial({color: i === 0 ? 0x8ee06a : 0x7ed957})
    );
    plot.position.set(i * 10, 0.15, -9);
    farmGroup.add(plot);
  }
  const barn = box(10, 4.2, 6, 0xb5503c);
  barn.position.set(0, 2.1, -20);
  farmGroup.add(barn);
  const roof = new THREE.Mesh(
    new THREE.ConeGeometry(7.4, 3, 4),
    new THREE.MeshLambertMaterial({color: 0xe8e2d6})
  );
  roof.rotation.y = Math.PI / 4;
  roof.position.set(0, 5.6, -20);
  farmGroup.add(roof);
  const door = box(2.4, 2.8, 0.2, 0x6d3a2a);
  door.position.set(0, 1.4, -17.05);
  farmGroup.add(door);
  scene.add(farmGroup);

  // три насеста под яйца
  for (let i = -1; i <= 1; i++){
    const stand = new THREE.Mesh(
      new THREE.CylinderGeometry(1.1, 1.3, 0.5, 14),
      new THREE.MeshLambertMaterial({color: 0xd8c9a3})
    );
    stand.position.set(i * 3.2, 0.25, -5.5);
    scene.add(stand);
  }

  CFG.zones.forEach(function(z){ nests[z.i] = buildZone(z); });
  CFG.zones.forEach(decorateZone);
  buildProps();
  decorate();
  buildTreadmill();
  buildAdminTrack();
  buildBuyer();
  buildPetPads();
  buildFx();
}

const SKIN_FALLBACK = {
  classic: {body: 0x3fa7d6, legs: 0x24506b, accent: 0xffd166, glow: false},
  neon: {body: 0x38f58a, legs: 0x0f5132, accent: 0xccff00, glow: true},
  gold: {body: 0xffc63d, legs: 0x8a5b00, accent: 0xfff3b0, glow: true},
  ice: {body: 0x9fe8ff, legs: 0x3f7f9c, accent: 0xffffff, glow: false},
  shadow: {body: 0x2b2547, legs: 0x14101f, accent: 0x8d7bff, glow: true},
  rainbow: {body: 0xff5ea8, legs: 0x7a2bff, accent: 0x5ef2ff, glow: true}
};

function skinColors(id){
  const list = (S.cfg && S.cfg.skins) || [];
  const found = list.filter(function(s){ return s.id === id; })[0];
  if (!found) return SKIN_FALLBACK[id] || SKIN_FALLBACK.classic;
  return {
    body: parseInt(String(found.body).replace("#", ""), 16),
    legs: parseInt(String(found.legs).replace("#", ""), 16),
    accent: parseInt(String(found.accent).replace("#", ""), 16),
    glow: !!found.glow
  };
}

/* Блочный человечек как в Roblox: голова-куб, торс, руки и ноги на шарнирах,
   лицо нарисовано прямо на голове. Всё из примитивов, ни одной текстуры. */
function outfitColors(id){
  const list = (S.cfg && S.cfg.outfits) || [];
  const found = list.filter(function(o){ return o.id === id; })[0];
  const src = found || {shirt: "#2f8fdb", pants: "#2a3d5c", stripes: false};
  return {
    shirt: parseInt(String(src.shirt).replace("#", ""), 16),
    pants: parseInt(String(src.pants).replace("#", ""), 16),
    stripes: !!src.stripes
  };
}

function accessoryInfo(id){
  const list = (S.cfg && S.cfg.accessories) || [];
  const found = list.filter(function(a){ return a.id === id; })[0];
  return {
    id: id || "cap",
    color: parseInt(String((found && found.color) || "#ffd166").replace("#", ""), 16)
  };
}

/* Полоски рисуем на канвасе 64x64 и вешаем текстурой — без внешних файлов. */
function stripeTexture(base, accent){
  try {
    const c = document.createElement("canvas");
    c.width = 64; c.height = 64;
    const g = c.getContext("2d");
    if (!g) return null;
    g.fillStyle = "#" + ("000000" + base.toString(16)).slice(-6);
    g.fillRect(0, 0, 64, 64);
    g.fillStyle = "#" + ("000000" + accent.toString(16)).slice(-6);
    for (let i = 0; i < 64; i += 16) g.fillRect(i, 0, 7, 64);
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(2, 2);
    return tex;
  } catch(e){ return null; }
}

/* Рубашка Тайлера: светлый фон с мелкими пятнами, как на референсе. */
function shirtPatternTexture(){
  try {
    const c = document.createElement("canvas");
    c.width = 96; c.height = 96;
    const g = c.getContext("2d");
    if (!g) return null;
    g.fillStyle = "#ded5c4";
    g.fillRect(0, 0, 96, 96);
    const spots = ["#8d6a57", "#6e7c7a", "#a94332", "#b9aa92", "#4d5a63"];
    for (let i = 0; i < 74; i++){
      const x = (i * 37) % 96, y = (i * 53) % 96;
      g.fillStyle = spots[i % spots.length];
      g.globalAlpha = 0.42 + (i % 3) * 0.12;
      g.fillRect(x, y, 4 + (i % 5), 5 + (i % 4) * 2);
    }
    g.globalAlpha = 1;
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  } catch(e){ return null; }
}

function skinDef(id){
  const list = (S.cfg && S.cfg.skins) || [];
  return list.filter(function(item){ return item.id === id; })[0] || null;
}

const MODEL_CACHE = {};

/* Табличка у входа в зону: название и сколько скорости нужно, чтобы
   забрать яйцо спокойно. Раньше порог был виден только в HUD, а по
   коридору бежишь и не понимаешь, почему впереди ловят. */
function signTexture(title, needText, accent){
  try {
    const c = document.createElement("canvas");
    c.width = 512; c.height = 224;
    const g = c.getContext("2d");
    if (!g) return null;
    g.fillStyle = "#1d2f25";
    g.fillRect(0, 0, 512, 224);
    g.strokeStyle = accent;
    g.lineWidth = 9;
    g.strokeRect(6, 6, 500, 212);
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillStyle = "#ffffff";
    g.font = "900 46px system-ui, Arial, sans-serif";
    g.fillText(title, 256, 76, 470);
    g.fillStyle = accent;
    g.font = "900 38px system-ui, Arial, sans-serif";
    g.fillText(needText, 256, 152, 470);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  } catch(e){ return null; }
}

function hexCss(num){
  return "#" + ("000000" + (num >>> 0).toString(16)).slice(-6);
}

/* Столб с щитом. Вешаем на группу зоны, поэтому координаты локальные. */
function buildSign(z){
  const col = zoneColor(z);
  const g = new THREE.Group();
  const post = new THREE.Mesh(
    new THREE.CylinderGeometry(0.11, 0.13, 3.4, 8),
    zmat(0x6b7280)
  );
  post.position.y = 1.7;
  g.add(post);

  const back = new THREE.Mesh(
    new THREE.BoxGeometry(6.6, 2.9, 0.16),
    zmat(0x24313a)
  );
  back.position.y = 3.7;
  g.add(back);

  const needText = z.need > 0
    ? "НУЖНО " + fmt(z.need) + " СКОРОСТИ"
    : "ПРОХОД СВОБОДНЫЙ";
  const tex = signTexture(String(z.title).toUpperCase(), needText, hexCss(col));
  const board = new THREE.Mesh(
    new THREE.PlaneGeometry(6.4, 2.7),
    tex
      ? new THREE.MeshBasicMaterial({map: tex})
      : new THREE.MeshBasicMaterial({color: col})
  );
  board.position.set(0, 3.7, 0.09);
  g.add(board);

  // светящаяся кромка, чтобы щит читался в сумерках
  const rim = new THREE.Mesh(
    new THREE.PlaneGeometry(6.6, 2.9),
    new THREE.MeshBasicMaterial({color: col, transparent: true, opacity: 0.35})
  );
  rim.position.set(0, 3.7, 0.075);
  g.add(rim);

  g.position.set(-14.5, 0, -(CFG.world.zone_gap || 150) / 2 + 12);
  g.rotation.y = Math.PI;          // лицом к бегущему с фермы
  return g;
}

function b64bytes(b64, Type){
  let bin;
  try { bin = atob(b64); }
  catch(e){
    if (typeof Buffer === "undefined") return new Type(0);
    const buf = Buffer.from(b64, "base64");
    return new Type(buf.buffer, buf.byteOffset, buf.length / Type.BYTES_PER_ELEMENT);
  }
  const arr = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
  return new Type(arr.buffer);
}

function meshFromSkinData(d, tint){
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(b64bytes(d.pos, Float32Array), 3));
  geo.setAttribute("normal", new THREE.BufferAttribute(b64bytes(d.nor, Float32Array), 3));
  geo.setAttribute("uv", new THREE.BufferAttribute(b64bytes(d.uv, Float32Array), 2));
  geo.setIndex(new THREE.BufferAttribute(b64bytes(d.idx, Uint16Array), 1));
  let mat;
  if (d.tex){
    const tex = new THREE.TextureLoader().load(d.tex);
    tex.colorSpace = THREE.SRGBColorSpace;
    mat = new THREE.MeshLambertMaterial({map: tex});
  } else {
    mat = new THREE.MeshLambertMaterial({color: tint || 0xb02020});
  }
  const mesh = new THREE.Mesh(geo, mat);
  mesh.rotation.y = Math.PI;
  return mesh;
}

function loadModelSkin(url, holder, tint){
  if (MODEL_CACHE[url]){
    if (MODEL_CACHE[url].ready) holder.add(MODEL_CACHE[url].mesh.clone());
    else MODEL_CACHE[url].waiting.push(holder);
    return;
  }
  const entry = {ready: false, mesh: null, waiting: [holder]};
  MODEL_CACHE[url] = entry;
  fetch(url).then(function(res){ return res.json(); }).then(function(data){
    if (!data || !data.pos) return;
    entry.mesh = meshFromSkinData(data, tint);
    entry.ready = true;
    entry.waiting.forEach(function(node){
      if (node.parent) node.add(entry.mesh.clone());
    });
    entry.waiting = [];
  }).catch(function(){});
}

/* Тайлер Дерден — не красный болван: кожаная куртка нараспашку,
   узорчатая рубашка, тёмные джинсы, очки и торчащие волосы. */
function makeTyler(){
  const g = new THREE.Group();
  const skinMat = new THREE.MeshLambertMaterial({color: 0xd6a98c});
  const shirtTex = shirtPatternTexture();
  const shirtMat = shirtTex
    ? new THREE.MeshLambertMaterial({map: shirtTex})
    : new THREE.MeshLambertMaterial({color: 0xd8cdb8});
  const leather = new THREE.MeshLambertMaterial({color: 0x933321});
  const leatherDark = new THREE.MeshLambertMaterial({color: 0x6d2418});
  const jeans = new THREE.MeshLambertMaterial({color: 0x27364b});
  const denimLite = new THREE.MeshLambertMaterial({color: 0x354660});
  const shoes = new THREE.MeshLambertMaterial({color: 0x2a211c});
  const hair = new THREE.MeshLambertMaterial({color: 0x231b19});
  const glass = new THREE.MeshLambertMaterial({color: 0x4b2d1e,
    emissive: 0x2a160d, emissiveIntensity: 0.25});

  const torso = new THREE.Mesh(
    new THREE.CapsuleGeometry(0.46, 0.5, 6, 14), shirtMat);
  torso.scale.set(1.16, 1, 0.78);
  torso.position.y = 1.78;
  g.add(torso);

  // полы куртки: между ними видна рубашка
  [-1, 1].forEach(function(side){
    const panel = new THREE.Mesh(
      new THREE.BoxGeometry(0.34, 1.12, 0.62), leather);
    panel.position.set(side * 0.42, 1.82, 0.02);
    panel.rotation.y = side * 0.16;
    g.add(panel);
    const lapel = new THREE.Mesh(
      new THREE.BoxGeometry(0.3, 0.52, 0.1), leatherDark);
    lapel.position.set(side * 0.24, 2.13, 0.42);
    lapel.rotation.z = side * 0.42;
    g.add(lapel);
    const collar = new THREE.Mesh(
      new THREE.BoxGeometry(0.36, 0.12, 0.44), leatherDark);
    collar.position.set(side * 0.27, 2.42, 0.08);
    collar.rotation.z = side * 0.2;
    g.add(collar);
  });
  const belt = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.1, 0.52), leatherDark);
  belt.position.y = 1.24;
  g.add(belt);

  const hips = new THREE.Mesh(new THREE.CapsuleGeometry(0.4, 0.14, 4, 12), jeans);
  hips.scale.set(1.1, 1, 0.8);
  hips.position.y = 1.08;
  g.add(hips);

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.6, 20, 16), skinMat);
  head.scale.set(1, 1.04, 0.94);
  head.position.y = 2.88;
  g.add(head);

  // очки в красной оправе и два тёмных стекла
  [-1, 1].forEach(function(side){
    const lens = new THREE.Mesh(new THREE.BoxGeometry(0.27, 0.16, 0.08), glass);
    lens.position.set(side * 0.2, 2.92, 0.55);
    lens.rotation.y = side * 0.12;
    g.add(lens);
    const arm = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.06, 0.4), leatherDark);
    arm.position.set(side * 0.52, 2.94, 0.34);
    g.add(arm);
  });
  const bridge = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.05, 0.06), leatherDark);
  bridge.position.set(0, 2.94, 0.58);
  g.add(bridge);

  // короткие торчащие пряди — главный силуэт из фото
  for (let i = 0; i < 9; i++){
    const a = (i / 9) * Math.PI * 2;
    const spike = new THREE.Mesh(new THREE.ConeGeometry(0.13, 0.36 + (i % 3) * 0.1, 5), hair);
    spike.position.set(Math.cos(a) * 0.3, 3.38 + (i % 2) * 0.04, Math.sin(a) * 0.24);
    spike.rotation.z = Math.cos(a) * 0.5;
    spike.rotation.x = -Math.sin(a) * 0.4;
    g.add(spike);
  }
  const fringe = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.16, 0.2), hair);
  fringe.position.set(0, 3.17, 0.42);
  fringe.rotation.z = 0.08;
  g.add(fringe);

  function limb(x, y, radius, length, mat, cuff){
    const pivot = new THREE.Group();
    pivot.position.set(x, y, 0);
    const m = new THREE.Mesh(new THREE.CapsuleGeometry(radius, length, 5, 10), mat);
    m.position.y = -(length / 2 + radius);
    pivot.add(m);
    if (cuff){
      const c = new THREE.Mesh(
        new THREE.CapsuleGeometry(radius * 1.12, 0.1, 4, 10), cuff);
      c.position.y = -(length + radius * 0.7);
      pivot.add(c);
    }
    g.add(pivot);
    return pivot;
  }
  const armL = limb(-0.63, 2.2, 0.17, 0.54, leather, leatherDark);
  const armR = limb(0.63, 2.2, 0.17, 0.54, leather, leatherDark);
  const legL = limb(-0.24, 1.04, 0.2, 0.54, jeans, denimLite);
  const legR = limb(0.24, 1.04, 0.2, 0.54, jeans, denimLite);
  [armL, armR].forEach(function(pivot){
    const hand = new THREE.Mesh(new THREE.SphereGeometry(0.16, 10, 8), skinMat);
    hand.position.y = -0.9;
    pivot.add(hand);
  });
  [legL, legR].forEach(function(pivot){
    const boot = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.2, 0.5), shoes);
    boot.position.set(0, -1.06, 0.08);
    pivot.add(boot);
  });

  const cig = new THREE.Mesh(
    new THREE.CylinderGeometry(0.028, 0.028, 0.26, 6),
    new THREE.MeshLambertMaterial({color: 0xf2ead6}));
  cig.position.set(0.12, 1.46, 0.42);
  cig.rotation.z = Math.PI / 2.6;
  g.add(cig);

  const eggM = new THREE.Mesh(
    new THREE.SphereGeometry(0.5, 14, 12),
    new THREE.MeshLambertMaterial({color: 0xfff8e6, emissive: 0x3a3418}));
  eggM.scale.y = 1.3;
  eggM.position.y = 4.2;
  eggM.visible = false;
  g.add(eggM);

  g.userData = {
    body: null, head: null, armL: armL, armR: armR, legL: legL, legR: legR,
    egg: eggM, mat: null, rainbow: false, skin: "tyler-durden",
    outfit: "jacket", accessory: "none", model: false
  };
  return g;
}

/* Персонаж из капсул и сфер: не кубики, но и не тяжёлая модель.
   Одежда — отдельные меши поверх тела, аксессуар выбирается по id. */
function makeAvatar(skinId, outfitId, accessoryId){
  if (skinId === "tyler-durden") return makeTyler();
  const s = skinColors(skinId || "classic");
  const o = outfitColors(outfitId || "tee");
  const a = accessoryInfo(accessoryId || "cap");
  const g = new THREE.Group();

  const modelDef = skinDef(skinId || "classic");
  if (modelDef && modelDef.model){
    const holder = new THREE.Group();
    loadModelSkin(modelDef.model, holder, s.body);
    g.add(holder);
    const eggM = new THREE.Mesh(
      new THREE.SphereGeometry(0.5, 14, 12),
      new THREE.MeshLambertMaterial({color: 0xfff8e6, emissive: 0x3a3418})
    );
    eggM.scale.y = 1.3;
    eggM.position.y = 4.2;
    eggM.visible = false;
    g.add(eggM);
    g.userData = {
      body: null, head: null, armL: null, armR: null, legL: null, legR: null,
      egg: eggM, mat: null, rainbow: false, skin: skinId,
      outfit: outfitId || "tee", accessory: accessoryId || "cap", model: true
    };
    return g;
  }

  const skinMat = new THREE.MeshLambertMaterial({color: s.body});
  let shirtMat;
  if (o.stripes){
    const tex = stripeTexture(o.shirt, o.pants);
    shirtMat = tex ? new THREE.MeshLambertMaterial({map: tex})
                   : new THREE.MeshLambertMaterial({color: o.shirt});
  } else {
    shirtMat = new THREE.MeshLambertMaterial({color: o.shirt});
  }
  const pantsMat = new THREE.MeshLambertMaterial({color: o.pants});
  const shoeMat = new THREE.MeshLambertMaterial({color: 0x2a2f3a});
  const accMat = new THREE.MeshLambertMaterial({
    color: a.color, emissive: a.color, emissiveIntensity: 0.18
  });
  const inkMat = new THREE.MeshBasicMaterial({color: 0x11151c});

  const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.46, 0.46, 6, 14), shirtMat);
  torso.scale.set(1.18, 1, 0.78);
  torso.position.y = 1.78;
  g.add(torso);

  const hips = new THREE.Mesh(new THREE.CapsuleGeometry(0.4, 0.12, 4, 12), pantsMat);
  hips.scale.set(1.12, 1, 0.8);
  hips.position.y = 1.06;
  g.add(hips);

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.62, 20, 16), skinMat);
  head.scale.set(1, 1.03, 0.95);
  head.position.y = 2.86;
  g.add(head);

  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.19, 0.16, 10), skinMat);
  neck.position.y = 2.46;
  g.add(neck);

  const eyeGeo = new THREE.SphereGeometry(0.085, 10, 8);
  const eyeL = new THREE.Mesh(eyeGeo, inkMat);
  eyeL.position.set(-0.19, 2.9, 0.55);
  eyeL.scale.set(1, 1.25, 0.6);
  g.add(eyeL);
  const eyeR = new THREE.Mesh(eyeGeo, inkMat);
  eyeR.position.set(0.19, 2.9, 0.55);
  eyeR.scale.set(1, 1.25, 0.6);
  g.add(eyeR);
  const smile = new THREE.Mesh(
    new THREE.TorusGeometry(0.14, 0.028, 6, 12, Math.PI), inkMat);
  smile.position.set(0, 2.7, 0.56);
  smile.rotation.z = Math.PI;
  g.add(smile);

  function limb(x, y, radius, length, mat, cuffMat){
    const pivot = new THREE.Group();
    pivot.position.set(x, y, 0);
    const mesh = new THREE.Mesh(new THREE.CapsuleGeometry(radius, length, 5, 10), mat);
    mesh.position.y = -(length / 2 + radius);
    pivot.add(mesh);
    if (cuffMat){
      const cuff = new THREE.Mesh(
        new THREE.CapsuleGeometry(radius * 1.14, 0.1, 4, 10), cuffMat);
      cuff.position.y = -0.12;
      pivot.add(cuff);
    }
    g.add(pivot);
    return pivot;
  }
  const armL = limb(-0.62, 2.18, 0.155, 0.52, skinMat, shirtMat);
  const armR = limb(0.62, 2.18, 0.155, 0.52, skinMat, shirtMat);
  const legL = limb(-0.24, 1.02, 0.19, 0.52, pantsMat, null);
  const legR = limb(0.24, 1.02, 0.19, 0.52, pantsMat, null);

  const handGeo = new THREE.SphereGeometry(0.16, 10, 8);
  [armL, armR].forEach(function(pivot){
    const hand = new THREE.Mesh(handGeo, skinMat);
    hand.position.y = -0.86;
    pivot.add(hand);
  });

  // бита в правой руке: раньше удар был только тостом в углу
  const bat = new THREE.Group();
  const shaft = new THREE.Mesh(
    new THREE.CylinderGeometry(0.075, 0.115, 1.25, 8),
    new THREE.MeshLambertMaterial({color: 0x9a6b3f})
  );
  shaft.position.y = -0.55;
  bat.add(shaft);
  const knob = new THREE.Mesh(
    new THREE.SphereGeometry(0.13, 8, 6),
    new THREE.MeshLambertMaterial({color: 0x9a6b3f})
  );
  knob.position.y = -1.18;
  bat.add(knob);
  const grip = new THREE.Mesh(
    new THREE.CylinderGeometry(0.1, 0.1, 0.26, 8),
    new THREE.MeshLambertMaterial({color: 0x2a2f3a})
  );
  grip.position.y = -0.12;
  bat.add(grip);
  bat.position.set(0, -0.82, 0.06);
  bat.rotation.x = 0.35;
  armR.add(bat);
  const footGeo = new THREE.BoxGeometry(0.28, 0.16, 0.44);
  [legL, legR].forEach(function(pivot){
    const foot = new THREE.Mesh(footGeo, shoeMat);
    foot.position.set(0, -0.98, 0.07);
    pivot.add(foot);
  });

  if (a.id === "cap"){
    const dome = new THREE.Mesh(
      new THREE.SphereGeometry(0.66, 16, 10, 0, Math.PI * 2, 0, Math.PI / 2), accMat);
    dome.position.y = 3.02;
    g.add(dome);
    const brim = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.07, 0.42), accMat);
    brim.position.set(0, 3.02, 0.56);
    g.add(brim);
  } else if (a.id === "glasses"){
    const lensGeo = new THREE.BoxGeometry(0.26, 0.18, 0.05);
    const l1 = new THREE.Mesh(lensGeo, accMat);
    l1.position.set(-0.2, 2.9, 0.58);
    g.add(l1);
    const l2 = new THREE.Mesh(lensGeo, accMat);
    l2.position.set(0.2, 2.9, 0.58);
    g.add(l2);
    const bridge = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.04, 0.04), accMat);
    bridge.position.set(0, 2.9, 0.58);
    g.add(bridge);
  } else if (a.id === "phones"){
    const band = new THREE.Mesh(
      new THREE.TorusGeometry(0.62, 0.05, 6, 18, Math.PI), accMat);
    band.position.y = 2.86;
    band.rotation.z = Math.PI;
    g.add(band);
    const cupGeo = new THREE.CylinderGeometry(0.17, 0.17, 0.1, 12);
    const c1 = new THREE.Mesh(cupGeo, accMat);
    c1.rotation.z = Math.PI / 2;
    c1.position.set(-0.62, 2.78, 0);
    g.add(c1);
    const c2 = new THREE.Mesh(cupGeo, accMat);
    c2.rotation.z = Math.PI / 2;
    c2.position.set(0.62, 2.78, 0);
    g.add(c2);
  } else if (a.id === "pack"){
    const bag = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.8, 0.34), accMat);
    bag.position.set(0, 1.8, -0.46);
    g.add(bag);
    const strapGeo = new THREE.BoxGeometry(0.1, 0.9, 0.06);
    const s1 = new THREE.Mesh(strapGeo, accMat);
    s1.position.set(-0.26, 1.95, 0.33);
    g.add(s1);
    const s2 = new THREE.Mesh(strapGeo, accMat);
    s2.position.set(0.26, 1.95, 0.33);
    g.add(s2);
  } else if (a.id === "horns"){
    const hornGeo = new THREE.ConeGeometry(0.12, 0.5, 8);
    const h1 = new THREE.Mesh(hornGeo, accMat);
    h1.position.set(-0.3, 3.35, 0);
    h1.rotation.z = 0.35;
    g.add(h1);
    const h2 = new THREE.Mesh(hornGeo, accMat);
    h2.position.set(0.3, 3.35, 0);
    h2.rotation.z = -0.35;
    g.add(h2);
  } else if (a.id === "crown"){
    const ring = new THREE.Mesh(
      new THREE.CylinderGeometry(0.42, 0.42, 0.16, 12, 1, true), accMat);
    ring.position.y = 3.38;
    g.add(ring);
    for (let k = 0; k < 4; k++){
      const spike = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.3, 4), accMat);
      const ang = k / 4 * Math.PI * 2;
      spike.position.set(Math.cos(ang) * 0.34, 3.55, Math.sin(ang) * 0.34);
      g.add(spike);
    }
  }

  const egg = new THREE.Mesh(
    new THREE.SphereGeometry(0.5, 14, 12),
    new THREE.MeshLambertMaterial({color: 0xfff8e6, emissive: 0x3a3418})
  );
  egg.scale.y = 1.3;
  egg.position.y = 4.35;
  egg.visible = false;
  g.add(egg);

  g.userData = {
    body: torso, head: head, armL: armL, armR: armR, legL: legL, legR: legR,
    egg: egg, mat: shirtMat, rainbow: (skinId || "classic") === "rainbow",
    skin: skinId || "classic", outfit: outfitId || "tee",
    accessory: accessoryId || "cap"
  };
  return g;
}

function buildPlayer(){
  player = makeAvatar(
    (S.me && S.me.skin) || "classic",
    (S.me && S.me.outfit) || "tee",
    (S.me && S.me.accessory) || "cap"
  );
  player.position.set(P.x, 0, P.z);
  scene.add(player);
}

function rebuildAvatar(){
  if (!player) return;
  const pos = player.position.clone();
  const rot = player.rotation.y;
  scene.remove(player);
  player = makeAvatar(currentSkin, currentOutfit, currentAccessory);
  player.position.copy(pos);
  player.rotation.y = rot;
  scene.add(player);
}

function setSkin(skinId){
  currentSkin = skinId || "classic";
  rebuildAvatar();
}

function syncNests(){
  const world = S.world || {};
  const byZone = world.nest_eggs || {};
  const counts = world.nests || {};
  clearLabels("nest");
  CFG.zones.forEach(function(z){
    const node = nests[z.i];
    if (!node) return;
    const skin = EGG_SKINS[(z.i - 1) % EGG_SKINS.length] || EGG_SKINS[0];
    const list = byZone[String(z.i)] || [];
    const count = Number(counts[String(z.i)] || list.length || 0);
    node.eggs.forEach(function(egg, i){
      const show = i < count;
      egg.visible = show;
      if (!show) return;
      // если сервер не прислал приметы — рисуем обычное среднее яйцо
      const data = list[i] || {s: "medium", g: "none", x: 0};
      paintNestEgg(egg, data, skin);
      // подпись прямо над яйцом: видно, что именно унесёшь по тапу
      const size = eggSizeCfg(data.s);
      const glow = eggGlowCfg(data.g);
      const title = (data.x ? "⭐ " : "") + size.title.toUpperCase() +
        (glow.id !== "none" ? " · " + glow.title : "");
      addLabel(egg, '<div class="money">' + title + '</div>', 1.9, "nest");
    });
  });
}

/* Пет на ферме — крупная блочная зверушка, как в референсе: тело, голова,
   уши, хвост и глаза. Цвет — по редкости карты, размер — по мутации. */
function makeCreature(card){
  const col = RARITY_COLOR[card.rarity] || 0xffffff;
  const bodyMat = zmat(col);
  const darkMat = zmat(0x1b2230);
  const g = new THREE.Group();

  const body = new THREE.Mesh(new THREE.BoxGeometry(1.7, 1.35, 2.0), bodyMat);
  body.position.y = 1.05;
  g.add(body);

  const head = new THREE.Mesh(new THREE.BoxGeometry(1.35, 1.2, 1.2), bodyMat);
  head.position.set(0, 2.0, 0.85);
  g.add(head);

  const eyeGeo = new THREE.BoxGeometry(0.17, 0.22, 0.06);
  const eyeL = new THREE.Mesh(eyeGeo, darkMat);
  eyeL.position.set(-0.28, 2.08, 1.47);
  g.add(eyeL);
  const eyeR = new THREE.Mesh(eyeGeo, darkMat);
  eyeR.position.set(0.28, 2.08, 1.47);
  g.add(eyeR);

  const earGeo = new THREE.ConeGeometry(0.32, 0.72, 4);
  const earL = new THREE.Mesh(earGeo, bodyMat);
  earL.position.set(-0.44, 2.78, 0.78);
  g.add(earL);
  const earR = new THREE.Mesh(earGeo, bodyMat);
  earR.position.set(0.44, 2.78, 0.78);
  g.add(earR);

  const tail = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.34, 1.1), bodyMat);
  tail.position.set(0, 1.3, -1.5);
  g.add(tail);

  return g;
}

const LABELS = [];

function clearLabels(kind){
  for (let i = LABELS.length - 1; i >= 0; i--){
    if (kind && LABELS[i].kind !== kind) continue;
    LABELS[i].el.remove();
    LABELS.splice(i, 1);
  }
}

function addLabel(obj, html, dy, kind){
  const el = document.createElement("div");
  el.className = "lbl";
  el.innerHTML = html;
  document.getElementById("labels").appendChild(el);
  LABELS.push({el: el, obj: obj, dy: dy || 3, kind: kind || ""});
}

function handleFarmTap(cx, cy){
  if (!camera) return;
  // Сначала яйца в гнезде: вор тапает по конкретному и уносит именно его.
  const hitEgg = eggAtPointer(cx, cy);
  if (hitEgg){
    const zone = hitEgg.userData.zone;
    const node = nests[zone];
    if (node && zone){
      const d = Math.hypot(P.x - node.nest.x, P.z - node.nest.z);
      if (d <= 5.5){ takeEgg(hitEgg.userData.index); return; }
      toast("Подойди к гнезду");
      return;
    }
  }
  if (!petPads.length) return;
  const ndc = new THREE.Vector2(
    (cx / window.innerWidth) * 2 - 1,
    -(cy / window.innerHeight) * 2 + 1
  );
  const ray = new THREE.Raycaster();
  ray.setFromCamera(ndc, camera);
  const hits = ray.intersectObjects(petPads, false);
  if (!hits.length) return;
  const slot = hits[0].object.userData.slot;
  const placed = (S.pets || []).filter(function(p){ return p.slot === slot; })[0];
  if (placed){
    api("/api/steal/pet/pick", {id: placed.id}).then(refresh).catch(function(e){ toast(e.message); });
    return;
  }
  if (!placingPet){ toast("Сначала выбери пета в инвентаре"); return; }
  api("/api/steal/pet/place", {id: placingPet, slot: slot}).then(function(){
    placingPet = null;
    toast("Пет на ферме");
    refresh();
  }).catch(function(e){ toast(e.message); });
}

// скорлупа по зонам: белая, розовая, голубая, зелёная, фиолетовая,
// оранжевая, красная, чёрная с золотом
const EGG_SKINS = [
  {body: 0xfff8e6, stripe: 0xd9c9a3, glow: 0x2a2a1a},
  {body: 0xffd7e8, stripe: 0xff7fb0, glow: 0x3a1a24},
  {body: 0xcfe6ff, stripe: 0x5aa8ff, glow: 0x142a44},
  {body: 0xcff5d8, stripe: 0x3fbf6a, glow: 0x10301c},
  {body: 0xe4d4ff, stripe: 0x8d5cff, glow: 0x241040},
  {body: 0xffe0b8, stripe: 0xff9a3c, glow: 0x3a2208},
  {body: 0xffc9c9, stripe: 0xe63946, glow: 0x3a0c10},
  {body: 0x2a2f3a, stripe: 0xffd166, glow: 0x1a1400},
  // зоны 9–10: аномальная (янтарная) и божественная (фиолет с золотом)
  {body: 0xffe2c4, stripe: 0xff8c2b, glow: 0x3a1e00},
  {body: 0x2b1d4a, stripe: 0xffe066, glow: 0x2a1a4a}
];

function padPos(slot){
  const col = slot % PAD_COLS, row = Math.floor(slot / PAD_COLS);
  return {x: -PAD_STEP + col * PAD_STEP, z: -13.4 - row * 1.15};
}

function buildPetPads(){
  if (!farmGroup) return;
  petPads.forEach(function(pad){ farmGroup.remove(pad); });
  petPads = [];
  for (let i = 0; i < PAD_COLS * PAD_ROWS; i++){
    const pos = padPos(i);
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.72, 0.9, 24),
      new THREE.MeshBasicMaterial({color: 0x7fd4ff, transparent: true, opacity: 0.35,
        side: THREE.DoubleSide})
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(pos.x, 0.06, pos.z);
    ring.userData.slot = i;
    farmGroup.add(ring);
    petPads.push(ring);
  }
}

/* Тёмная строка по центру сверху: «СБРОС ЯИЦ», потом по одной локации с
   редким яйцом. Какое именно яйцо — не раскрываем, только где искать. */
const NB = {queue: [], busy: false, timer: 0};

function bigNote(title, sub, rare){
  NB.queue.push({title: title, sub: sub || "", rare: !!rare});
  if (!NB.busy) nextBigNote();
}

function nextBigNote(){
  const el = document.getElementById("nbar");
  if (!el) return;
  const item = NB.queue.shift();
  if (!item){
    NB.busy = false;
    el.className = "nbar";
    return;
  }
  NB.busy = true;
  document.getElementById("nbarTitle").textContent = item.title;
  document.getElementById("nbarSub").textContent = item.sub;
  el.className = "nbar on" + (item.rare ? " rare" : "");
  clearTimeout(NB.timer);
  NB.timer = setTimeout(function(){
    el.className = "nbar" + (item.rare ? " rare" : "");
    NB.timer = setTimeout(nextBigNote, 220);
  }, 2300);
}

function showNightReport(){
  const world = S.world || {};
  const list = S.last_supers || [];
  if (!list.length) return;
  const key = "steal_night_" + (world.key !== undefined ? world.key : "0");
  let seen = null;
  try { seen = localStorage.getItem(key); } catch(e){}
  if (seen) return;
  try { localStorage.setItem(key, "1"); } catch(e){}
  // 1. сам сброс — гнёзда снова полные
  bigNote("Сброс яиц", "гнёзда полные", false);
  // 2. по одному редкому яйцу на локацию, без подробностей
  list.forEach(function(item){
    bigNote("Появилось редкое яйцо", "локация «" + item.name + "»", true);
  });
}

function syncWorldEggs(){
  worldEggMeshes.forEach(function(m){ scene.remove(m); });
  worldEggMeshes = [];
  clearLabels("world");
  (S.world_eggs || []).forEach(function(egg){
    const size = eggSizeCfg(egg.size || "medium");
    const glow = eggGlowCfg(egg.glow || "none");
    const shellColor = glow.id !== "none"
      ? new THREE.Color(glow.color).getHex()
      : (egg.super ? 0xffd76a : 0xf2f6ff);
    const mesh = new THREE.Mesh(
      new THREE.SphereGeometry(0.62 * (size.scale || 1), 14, 12),
      new THREE.MeshLambertMaterial({
        color: shellColor,
        emissive: egg.super ? 0x6a4a00 : (glow.id !== "none" ? 0x203040 : 0x2a3a4a)
      })
    );
    mesh.scale.y = 1.35;
    mesh.position.set(egg.x, 1.1, egg.z);
    mesh.userData.egg = egg.id;
    scene.add(mesh);
    worldEggMeshes.push(mesh);
    const tag = egg.admin ? "АДМИН-ЯЙЦО" : "ЧУЖОЕ ЯЙЦО";
    const tags = size.title + (glow.id !== "none" ? " · " + glow.title : "");
    addLabel(mesh, "<div>" + tag + "</div><div class=\"money\">" + tags + "</div>", 2.2, "world");
  });
}

function syncPets3D(){
  if (!farmGroup) return;
  petMeshes.forEach(function(m){ farmGroup.remove(m); });
  petMeshes = [];
  const cfgPets = {};
  ((S.cfg && S.cfg.pets) || []).forEach(function(p){ cfgPets[p.id] = p; });
  (S.pets || []).forEach(function(pet){
    if (pet.slot === null || pet.slot === undefined) return;
    const pos = padPos(pet.slot);
    const creature = makeCreature({rarity: "epic", mutation: null});
    creature.scale.setScalar(0.62);
    creature.position.set(pos.x, 0, pos.z);
    creature.rotation.y = Math.PI;
    creature.userData.pet = pet.id;
    farmGroup.add(creature);
    petMeshes.push(creature);
    const info = cfgPets[pet.pet_id] || {title: pet.pet_id};
    addLabel(creature, "<div>" + (info.title || "") + "</div><div class=\"money\">+" +
      fmt(pet.income) + "/с</div>", 2.2, "farm");
  });
}

function syncFarm(){
  if (!farmGroup) return;
  cardMeshes.forEach(function(m){ farmGroup.remove(m); });
  cardMeshes = [];
  clearLabels("farm");

  const slots = (S.me && S.me.slots) || 10;
  // новые карты должны быть видны сразу, даже если их больше, чем слотов:
  // раньше slice(0, slots) прятал свежевылупившееся яйцо за пределами фермы.
  const cards = (S.cards || []).slice().reverse().slice(0, Math.max(30, slots));
  cards.forEach(function(card, i){
    const scale = Math.min(1.5, MUT_SCALE[card.mutation] || 1);
    const mesh = makeCreature(card);
    const row = Math.floor(i / 3), colIdx = i % 3;
    mesh.position.set(-3.2 + colIdx * 3.2, 0, -4 - row * 3.6);
    mesh.scale.setScalar(scale);
    mesh.rotation.y = Math.PI + (colIdx - 1) * 0.25;
    mesh.userData = {mut: card.mutation, base: scale, t: Math.random() * 6};
    farmGroup.add(mesh);
    cardMeshes.push(mesh);

    addLabel(
      mesh,
      '<div>' + card.name + '</div><div class="money">+$' + cash(card.income) + '</div>',
      3.4 * scale,
      "farm"
    );
  });

  eggMeshes.forEach(function(m){ scene.remove(m); });
  eggMeshes = [];
  (S.eggs || []).slice(0, 3).forEach(function(egg, i){
    // у каждой зоны свой цвет скорлупы и узор, размер — от яйца,
    // а свечение показывает мутацию, которую оно принесло с собой
    const skin = EGG_SKINS[(egg.zone || 1) - 1] || EGG_SKINS[0];
    const size = eggSizeCfg(egg.size || "medium");
    const glow = eggGlowCfg(egg.glow || "none");
    const group = new THREE.Group();
    const shell = new THREE.Mesh(
      new THREE.SphereGeometry(0.55, 16, 14),
      new THREE.MeshLambertMaterial({
        color: egg.super ? 0xffd76a : skin.body,
        emissive: egg.super ? 0x6a4a00 : skin.glow
      })
    );
    shell.scale.y = egg.super ? 1.5 : 1.35;
    group.add(shell);

    // полоска-узор по скорлупе
    const band = new THREE.Mesh(
      new THREE.TorusGeometry(0.56, 0.07, 8, 24),
      new THREE.MeshLambertMaterial({color: egg.super ? 0xfff3c4 : skin.stripe})
    );
    band.rotation.x = Math.PI / 2;
    band.position.y = 0.05;
    group.add(band);

    if (glow.id !== "none"){
      // частицы мутации на ферме: столько же, сколько было в гнезде
      const cloud = new THREE.Points(
        makeGlowGeometry(MAX_GLOW),
        new THREE.PointsMaterial({
          size: 0.09 + (glow.particles || 0) * 0.0026,
          transparent: true, opacity: 0.9, depthWrite: false,
          color: new THREE.Color(glow.color)
        })
      );
      cloud.geometry.setDrawRange(0, glow.particles || 0);
      group.add(cloud);
      group.userData.cloud = cloud;
      group.userData.glowId = glow.id;
      group.userData.phase = i * 1.7;
    }

    if (egg.super){
      const aura = new THREE.Mesh(
        new THREE.TorusGeometry(0.95, 0.05, 8, 32),
        new THREE.MeshBasicMaterial({color: 0xffe08a, transparent: true, opacity: 0.75})
      );
      aura.rotation.x = Math.PI / 2;
      aura.position.y = -0.45;
      group.add(aura);
      group.userData.aura = aura;
      const glowLight = new THREE.PointLight(0xffd166, 1.1, 6);
      group.add(glowLight);
    }

    group.position.set((i - 1) * 3.2, 1.2, -5.5);
    group.scale.setScalar(size.scale || 1);
    group.userData.super = !!egg.super;
    group.userData.base = group.position.y;
    scene.add(group);
    eggMeshes.push(group);
  });
}

const REMOTE = {};
const REMOTE_PENS = {};
let ON_TREAD = false;
let TREAD_AT = null;
const NET = {};
let ws = null;
let lastWs = 0;

function connectWs(){
  if (!tg || !tg.initData) return;
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  try {
    ws = new WebSocket(proto + "//" + location.host + "/ws/steal?init=" +
      encodeURIComponent(tg.initData));
  } catch(e){ return; }
  ws.onmessage = function(ev){
    let m = null;
    try { m = JSON.parse(ev.data); } catch(e){ return; }
    if (m.t === "p"){
      const prev = NET[m.id];
      NET[m.id] = {
        x: prev ? prev.x : m.x,
        z: prev ? prev.z : m.z,
        tx: m.x, tz: m.z,
        yaw: m.yaw || 0,
        egg: !!m.egg,
        skin: m.skin || "classic",
        outfit: m.outfit || "tee",
        accessory: m.accessory || "cap",
        at: Date.now()
      };
    } else if (m.t === "bye"){
      delete NET[m.id];
    }
  };
  ws.onclose = function(){
    ws = null;
    setTimeout(connectWs, 3000);
  };
}

function myPetsPayload(){
  return (S.pets || []).filter(function(p){
    return p.slot !== null && p.slot !== undefined;
  }).slice(0, 12).map(function(p){
    return {id: p.id, pet_id: p.pet_id, slot: p.slot, income: p.income};
  });
}
/* У каждого игрока свой загон впереди фермы — раньше все стояли позади
   камеры, поэтому их просто не было видно. */
function penFor(id){
  const my = (S.me && S.me.id) || 0;
  if (Number(id) === Number(my)) return {x: 0, z: 0};
  const n = Math.abs(Number(id) || 1);
  return {x: ((n * 37) % 7 - 3) * 9, z: 15 + ((n * 13) % 4) * 9};
}

function netSource(){
  const map = {};
  (S.others || []).forEach(function(o){ map[o.id] = o; });
  const now = Date.now();
  Object.keys(NET).forEach(function(key){
    const n = NET[key];
    if (now - n.at > 6000){ delete NET[key]; return; }
    map[key] = Object.assign({}, map[key] || {}, {
      id: Number(key), x: n.x, z: n.z, yaw: n.yaw, egg: n.egg,
      skin: n.skin, outfit: n.outfit, accessory: n.accessory
    });
  });
  return map;
}

function syncOtherPen(other){
  const id = Number(other.id);
  const pets = other.pets || [];
  const sig = JSON.stringify(pets);
  let node = REMOTE_PENS[id];
  if (node && node.userData.sig === sig){
    node.visible = !ON_TREAD;
    return;
  }
  if (node) scene.remove(node);
  const pen = penFor(id);
  node = new THREE.Group();
  node.position.set(pen.x, 0, pen.z);
  node.userData.sig = sig;
  const fence = new THREE.Mesh(
    new THREE.RingGeometry(4.2, 4.8, 28),
    new THREE.MeshBasicMaterial({color: 0x6fa8ff, transparent: true,
      opacity: 0.55, side: THREE.DoubleSide})
  );
  fence.rotation.x = -Math.PI / 2;
  fence.position.y = 0.05;
  node.add(fence);
  for (let k = 0; k < 6; k++){
    const a = k / 6 * Math.PI * 2;
    const post = new THREE.Mesh(
      new THREE.CylinderGeometry(0.12, 0.14, 1.4, 6),
      new THREE.MeshLambertMaterial({color: 0x7d8fa8})
    );
    post.position.set(Math.cos(a) * 4.5, 0.7, Math.sin(a) * 4.5);
    node.add(post);
  }
  const signTex = signTexture(
    String(other.name || "игрок").toUpperCase(), "ЧУЖОЙ ЗАГОН", 0x6fa8ff);
  if (signTex){
    const board = new THREE.Mesh(
      new THREE.PlaneGeometry(5.4, 2.3),
      new THREE.MeshBasicMaterial({map: signTex, transparent: true})
    );
    board.position.set(0, 3.2, 0);
    board.rotation.y = Math.PI;
    node.add(board);
  }
  const rars = ["rare", "superrare", "epic", "mythic", "legendary", "secret"];
  pets.forEach(function(pet, i){
    let h = 0;
    const key = String(pet.pet_id || pet.id || "pet");
    for (let k = 0; k < key.length; k++) h = (h * 31 + key.charCodeAt(k)) | 0;
    const creature = makeCreature({
      rarity: rars[Math.abs(h) % rars.length],
      mutation: null
    });
    creature.scale.setScalar(0.68);
    const angle = i / Math.max(1, pets.length) * Math.PI * 2;
    creature.position.set(Math.cos(angle) * 2.5, 0, Math.sin(angle) * 2.5);
    creature.rotation.y = Math.PI;
    node.add(creature);
  });
  scene.add(node);
  REMOTE_PENS[id] = node;
  node.visible = !ON_TREAD;
}

function syncOthers(){
  const seen = {};
  const source = netSource();
  Object.keys(source).forEach(function(key){
    const other = source[key];
    seen[other.id] = true;
    let node = REMOTE[other.id];
    const look = (other.skin || "classic") + "|" + (other.outfit || "tee") +
      "|" + (other.accessory || "cap");
    if (!node || node.userData.look !== look){
      if (node) scene.remove(node);
      node = makeAvatar(
        other.skin || "classic",
        other.outfit || "tee",
        other.accessory || "cap"
      );
      node.userData.look = look;
      scene.add(node);
      REMOTE[other.id] = node;
    }
    node.position.set(other.x, 0, other.z);
    node.rotation.y = other.yaw || 0;
    node.visible = !ON_TREAD;
    if (node.userData.egg) node.userData.egg.visible = !!other.egg;
    syncOtherPen(other);
  });
  Object.keys(REMOTE).forEach(function(key){
    if (!seen[key]){
      scene.remove(REMOTE[key]);
      delete REMOTE[key];
    }
  });
  Object.keys(REMOTE_PENS).forEach(function(key){
    if (!seen[key]){
      scene.remove(REMOTE_PENS[key]);
      delete REMOTE_PENS[key];
    }
  });
}

/* ------------------------------------------------------------------ */
/* Управление                                                          */
/* ------------------------------------------------------------------ */
function bindInput(){
  const joy = document.getElementById("joy");
  const knob = document.getElementById("knob");
  let joyId = null, jx = 0, jy = 0, jcx = 0, jcy = 0;

  function joyStart(e){
    const t = e.changedTouches ? e.changedTouches[0] : e;
    joyId = e.changedTouches ? t.identifier : "mouse";
    const r = joy.getBoundingClientRect();
    jcx = r.left + r.width / 2;
    jcy = r.top + r.height / 2;
    joyMove(e);
  }
  function joyMove(e){
    if (joyId === null) return;
    let t = e;
    if (e.changedTouches){
      t = null;
      for (let i = 0; i < e.changedTouches.length; i++){
        if (e.changedTouches[i].identifier === joyId) t = e.changedTouches[i];
      }
      if (!t) return;
    }
    const dx = t.clientX - jcx, dy = t.clientY - jcy;
    const len = Math.hypot(dx, dy) || 1;
    const max = 44;
    const k = Math.min(1, max / len);
    jx = dx * k / max;
    jy = dy * k / max;
    knob.style.transform = "translate(" + (jx * max) + "px," + (jy * max) + "px)";
    joyVec = {x: jx, y: jy};
    e.preventDefault();
  }
  function joyEnd(){
    joyId = null;
    joyVec = {x: 0, y: 0};
    knob.style.transform = "translate(0,0)";
  }
  joy.addEventListener("touchstart", joyStart, {passive: false});
  joy.addEventListener("touchmove", joyMove, {passive: false});
  joy.addEventListener("touchend", joyEnd);
  joy.addEventListener("touchcancel", joyEnd);
  joy.addEventListener("mousedown", joyStart);

  let camId = null, lastX = 0, lastY = 0, pinch = 0, tapAt = null;
  const canvasIds = {};
  const canvas = document.getElementById("gl");

  function track(e, add){
    if (e.changedTouches){
      for (let i = 0; i < e.changedTouches.length; i++){
        const id = e.changedTouches[i].identifier;
        if (add) canvasIds[id] = true;
        else delete canvasIds[id];
      }
    } else if (add){
      canvasIds.m = true;
    } else {
      delete canvasIds.m;
    }
  }

  function touchStart(e){
    track(e, true);
    // зум только если ОБА пальца легли на сцену: палец на джойстике
    // не должен превращать поворот камеры в пинч
    if (Object.keys(canvasIds).length >= 2){
      pinch = 0;
      camId = null;
      return;
    }
    const t = e.changedTouches ? e.changedTouches[0] : e;
    camId = e.changedTouches ? t.identifier : "m";
    lastX = t.clientX;
    lastY = t.clientY;
    tapAt = {x: t.clientX, y: t.clientY, t: Date.now()};
  }

  function touchMove(e){
    if (e.touches){
      const mine = [];
      for (let i = 0; i < e.touches.length; i++){
        if (canvasIds[e.touches[i].identifier]) mine.push(e.touches[i]);
      }
      if (mine.length >= 2){
        const d = Math.hypot(
          mine[0].clientX - mine[1].clientX,
          mine[0].clientY - mine[1].clientY);
        if (pinch > 0 && d > 0){
          CAM.dist = Math.max(5, Math.min(26, CAM.dist * (pinch / d)));
        }
        pinch = d;
        return;
      }
      if (!mine.length) return;
    }
    if (camId === null) return;
    let t = e;
    if (e.changedTouches){
      t = null;
      for (let i = 0; i < e.changedTouches.length; i++){
        if (e.changedTouches[i].identifier === camId) t = e.changedTouches[i];
      }
      if (!t) return;
    }
    if (tapAt && Math.hypot(t.clientX - tapAt.x, t.clientY - tapAt.y) > 12){
      tapAt = null;   // это поворот камеры, а не тап по клетке
    }
    CAM.yaw -= (t.clientX - lastX) * 0.006 * LOOK_SENS;
    CAM.pitch = Math.max(-0.3, Math.min(1.3,
      CAM.pitch + (t.clientY - lastY) * 0.004 * LOOK_SENS));
    lastX = t.clientX;
    lastY = t.clientY;
  }

  function touchEnd(e){
    const t = e.changedTouches ? e.changedTouches[0] : e;
    if (tapAt && t && Date.now() - tapAt.t < 400){
      handleFarmTap(t.clientX, t.clientY);
    }
    tapAt = null;
    track(e, false);
    pinch = 0;
    camId = null;
  }

  canvas.addEventListener("touchstart", touchStart, {passive: true});
  canvas.addEventListener("touchmove", touchMove, {passive: true});
  canvas.addEventListener("touchend", touchEnd);
  canvas.addEventListener("touchcancel", touchEnd);
  canvas.addEventListener("mousedown", touchStart);
  window.addEventListener("mousemove", touchMove);
  window.addEventListener("mouseup", touchEnd);

  window.addEventListener("keydown", function(e){ keys[e.key.toLowerCase()] = true; });
  window.addEventListener("keyup", function(e){ keys[e.key.toLowerCase()] = false; });
}

function inputVector(){
  let x = joyVec.x, y = joyVec.y;
  if (keys["w"] || keys["ц"]) y = -1;
  if (keys["s"] || keys["ы"]) y = 1;
  if (keys["a"] || keys["ф"]) x = -1;
  if (keys["d"] || keys["в"]) x = 1;
  const len = Math.hypot(x, y);
  if (len > 1){ x /= len; y /= len; }
  return {x: x, y: y, len: Math.min(1, len)};
}

function clampPos(){
  // Карта теперь шириной в зону: ходить можно по всей площади, а не по
  // узкой дорожке. Забор стоит на половине ширины зоны.
  const half = zoneSize().w / 2 - 5;
  P.x = Math.max(-half, Math.min(half, P.x));
  P.z = Math.max(-13, Math.min(Z_END, P.z));
}

/* ------------------------------------------------------------------ */
/* Цикл                                                                */
/* ------------------------------------------------------------------ */
function tick(dt){
  const speedStat = (S.me && S.me.speed) || 1;
  const run = CFG.world.move_base + CFG.world.move_step * Math.log2(Math.max(1, speedStat));
  if (stuckLeft > 0) stuckLeft = Math.max(0, stuckLeft - dt);
  const inp = stuckLeft > 0 ? {x: 0, y: 0, len: 0} : inputVector();

  const fx = Math.sin(CAM.yaw), fz = Math.cos(CAM.yaw);
  // Право на экране — это cross(вперёд, вверх) = (-cos, 0, sin).
  // Было (+cos, -sin), поэтому вправо игрок уезжал влево.
  const rx = -Math.cos(CAM.yaw), rz = Math.sin(CAM.yaw);
  const dx = (fx * -inp.y + rx * inp.x) * run;
  const dz = (fz * -inp.y + rz * inp.x) * run;

  P.vx += (dx - P.vx) * Math.min(1, dt * 12);
  P.vz += (dz - P.vz) * Math.min(1, dt * 12);
  P.x += P.vx * dt;
  P.z += P.vz * dt;
  clampPos();

  // дорожка включается только кнопкой: просто подошедшего игрока не тянет
  if (ON_TREAD){
    if (!TREAD_AT || inp.len > 0.08){
      ON_TREAD = false;
      TREAD_AT = null;
    } else {
      P.x = TREAD_AT.x; P.z = TREAD_AT.z; P.vx = 0; P.vz = 0;
    }
  }

  // прыжок: обычная гравитация, земля на нуле
  P.vy -= 26 * dt;
  P.y += P.vy * dt;
  if (P.y <= 0){
    P.y = 0;
    P.vy = 0;
  }

  // ночью зоны закрыты: кто остался внутри — оказывается на ферме без яйца
  if (S.world && S.world.night && P.z > 7.5){
    P.x = 0; P.z = 4; P.vx = 0; P.vz = 0;
    carrying = 0;
    if (!nightToast){ nightToast = true; toast("Ночь — зоны закрыты"); }
  }
  if (!(S.world && S.world.night)) nightToast = false;

  // на дорожке игрок стоит на месте, но ноги должны бежать
  const moving = ON_TREAD || Math.hypot(P.vx, P.vz) > 0.6;
  P.moving = moving;
  if (moving){
    const target = Math.atan2(P.vx, P.vz);
    let diff = target - P.face;
    while (diff > Math.PI) diff -= Math.PI * 2;
    while (diff < -Math.PI) diff += Math.PI * 2;
    P.face += diff * Math.min(1, dt * 12);
  }

  const phase = performance.now() * 0.012;
  const swing = moving ? Math.sin(phase) * 0.7 : 0;
  player.position.set(P.x, P.y + (moving ? Math.abs(Math.sin(phase)) * 0.07 : 0), P.z);
  player.rotation.y = P.face;
  if (player.userData.legL){
    player.userData.legL.rotation.x = swing;
    player.userData.legR.rotation.x = -swing;
    player.userData.armL.rotation.x = -swing * 0.75;
    player.userData.armR.rotation.x = swing * 0.75;
  }
  player.userData.egg.visible = carrying > 0;

  // замах битой: рука уходит вперёд и возвращается за треть секунды
  if (P.swing > 0 && player.userData.armR){
    P.swing = Math.max(0, P.swing - dt);
    const k = 1 - P.swing / 0.34;
    player.userData.armR.rotation.x = -Math.sin(k * Math.PI) * 2.5;
    player.userData.armR.rotation.z = -Math.sin(k * Math.PI) * 0.35;
  } else if (player.userData.armR){
    player.userData.armR.rotation.z = 0;
  }
  if (player.userData.rainbow){
    player.userData.mat.color.setHSL((performance.now() * 0.00008) % 1, 0.85, 0.6);
  }

  // камера: орбита вокруг игрока, наклон и зум — пальцем
  const camDist = CAM.dist;
  const cosP = Math.cos(CAM.pitch), sinP = Math.sin(CAM.pitch);
  const cx = P.x - Math.sin(CAM.yaw) * camDist * cosP;
  const cz = P.z - Math.cos(CAM.yaw) * camDist * cosP;
  const cy = Math.max(0.9, P.y + 1.7 + camDist * sinP);
  camera.position.lerp(new THREE.Vector3(cx, cy, cz), Math.min(1, dt * 8));
  camera.lookAt(P.x, P.y + 1.7, P.z);

  // курицы
  const zoneNow = zoneAt(P.z);
  chickens.forEach(function(node){
    const z = node.zone;
    // фора после кражи: курица не бьёт прямо у гнезда
    const chasing = carrying === z.i && (P.grace || 0) <= 0;
    let tx, tz, sp;
    if (chasing){
      tx = P.x - node.group.position.x;
      tz = P.z - node.group.position.z;
      const need = z.need;
      const safe = speedStat >= need || need === 0;
      // курица бежит ровно с той скоростью, которая нужна, чтобы от неё
      // уйти: не дотянул до порога — она догоняет, дотянул — отстаёт
      const zoneSpeed = CFG.world.move_base +
        CFG.world.move_step * Math.log2(Math.max(1, need));
      sp = safe ? zoneSpeed * 0.78 : zoneSpeed;
    } else {
      node.phase = (node.phase || 0) + dt;
      const home = node.home || {x: 2.2, z: 2.2};
      tx = home.x + Math.cos(node.phase * 0.7) * 1.6;
      tz = home.z + Math.sin(node.phase * 0.9) * 1.6;
      sp = 1.6;
    }
    const cdx = tx - node.chicken.position.x;
    const cdz = tz - node.chicken.position.z;
    const dist = Math.hypot(cdx, cdz) || 1;
    if (dist > 0.6){
      node.chicken.position.x += cdx / dist * sp * dt;
      node.chicken.position.z += cdz / dist * sp * dt;
      node.chicken.rotation.y = Math.atan2(cdx, cdz);
      node.chicken.position.y = Math.abs(Math.sin(performance.now() * 0.014)) * 0.14;
    }
    if (chasing && dist < 1.9 && P.hurt <= 0){
      P.hurt = 1.2;
      P.x -= cdx / dist * 6;
      P.z -= cdz / dist * 6;
      clampPos();
      toast("Курица догнала — яйцо потеряно");
      dropEgg();
    }
  });
  if (P.hurt > 0) P.hurt -= dt;
  if (P.grace > 0) P.grace -= dt;

  // анимация карт-мутаций
  cardMeshes.forEach(function(m){
    const mut = m.userData.mut;
    m.userData.t += dt;
    if (mut === "pulsing") m.scale.setScalar(m.userData.base * (1 + Math.sin(m.userData.t * 3) * 0.12));
    if (mut === "wavy") m.rotation.z = Math.sin(m.userData.t * 2.4) * 0.12;
    if (mut === "sharp") m.rotation.y = Math.sin(m.userData.t * 1.4) * 0.3;
  });
  eggMeshes.forEach(function(m, i){
    m.position.y = 1.2 + Math.sin(performance.now() * 0.002 + i) * 0.08;
    // супер-яйцо: крутится аура и дышит свет
    if (m.userData && m.userData.super){
      m.position.y += Math.sin(performance.now() * 0.0035 + i) * 0.1;
      if (m.userData.aura) m.userData.aura.rotation.z += 0.02;
    }
    // частицы мутации на ферме крутятся так же, как в гнезде
    const cloud = m.userData && m.userData.cloud;
    if (cloud){
      cloud.rotation.y += 0.012;
      if (m.userData.glowId === "rainbow"){
        const hue = (performance.now() * 0.0002 + (m.userData.phase || 0) * 0.09) % 1;
        cloud.material.color.setHSL(hue, 0.9, 0.62);
      }
    }
  });

  // выпавшее яйцо подбирается само, если подойти
  (S.world_eggs || []).forEach(function(egg){
    if (Date.now() - (P.pickAt || 0) < 1200) return;
    if (Math.hypot(P.x - egg.x, P.z - egg.z) < 2.2){
      P.pickAt = Date.now();
      api("/api/steal/eggs/pick", {id: egg.id}).then(function(res){
        toast(res.super ? "Подобрал супер-яйцо!" : "Подобрал яйцо");
        refresh();
      }).catch(function(){});
    }
  });

  // авто-взятие у гнезда
  const needBox = document.getElementById("need");
  const zNow = zoneAt(P.z);
  if (needBox){
    if (zNow && zNow.i > 0){
      const need = zNow.need;
      const ok = ((S.me && S.me.speed) || 1) >= need;
      needBox.className = "need on " + (ok ? "ok" : "bad");
      needBox.textContent = (ok ? "⚡ хватает " : "🔒 нужно ") + fmt(need);
    } else {
      needBox.className = "need";
    }
  }

  const actBtn = document.getElementById("act");
  let showAct = false;
  actMode = "";

  // стоишь на дорожке — скорость капает сама, но только после кнопки
  const adm = (CFG && CFG.admin) || {};
  const onPlain = Math.hypot(P.x - TREAD.x, P.z - TREAD.z) <
    ((CFG && CFG.world && CFG.world.train_radius) || 3.0);
  const onAdmin = ADMIN_STATE.track && Math.hypot(
    P.x - (adm.track_x || 0), P.z - (adm.track_z || 0)
  ) < (adm.track_radius || 6.0);
  if ((onPlain || onAdmin) && !ON_TREAD && !busy){
    actMode = "tread";
    showAct = true;
    actBtn.textContent = "ВСТАТЬ НА ДОРОЖКУ";
  }
  if (ON_TREAD && !busy && Date.now() - lastTrain > 1000){
    lastTrain = Date.now();
    api("/api/steal/train", {}).then(function(res){
      if (!res || !res.ok) return;
      if (S.me){
        S.me.speed = res.speed;
        S.me.trained = res.trained;
        S.me.train_rate = res.rate;
      }
      const spd = document.getElementById("spd");
      if (spd) spd.textContent = fmt(res.speed);
      updateTreadLabel();
    }).catch(function(){});
  }

  // Яйца берутся только тапом по конкретному яйцу в гнезде: кнопка
  // «взять ближайшее» была непонятной — игрок не видел, что уносит.

  // у прилавка скупщика — кнопка сдачи петов
  if (!showAct && !carrying && !busy && P.z < 8){
    const bd = Math.hypot(P.x - BUYER.x, P.z - BUYER.z);
    if (bd < 5.5){
      actMode = "sell";
      showAct = true;
      actBtn.textContent = "СКУПЩИК";
    }
  }
  actBtn.className = "act" + (showAct ? " on" : "");

  // донёс до фермы
  if (carrying && P.z < 7 && !busy) placeEgg();

  // чужие позиции: плавно тянем к последнему кадру сокета
  Object.keys(NET).forEach(function(key){
    const n = NET[key];
    n.x += (n.tx - n.x) * Math.min(1, dt * 14);
    n.z += (n.tz - n.z) * Math.min(1, dt * 14);
  });
  syncOthers();

  // сокет: 15 кадров в секунду, база не участвует
  if (ws && ws.readyState === 1 && Date.now() - lastWs > 66){
    lastWs = Date.now();
    try {
      ws.send(JSON.stringify({
        x: P.x, z: P.z, yaw: P.face, skin: currentSkin,
        outfit: currentOutfit, accessory: currentAccessory
      }));
    } catch(e){}
  }

  // позиция на сервер
  if (Date.now() - lastMoveSent > 500){
    lastMoveSent = Date.now();
    api("/api/steal/move", {x: P.x, z: P.z, yaw: P.face, skin: currentSkin,
      outfit: currentOutfit, accessory: currentAccessory,
      pets: myPetsPayload()}).catch(function(){});
  }
}

function zoneAt(z){
  if (!CFG) return 0;
  // Та же формула, что в app/steal.zone_at_z: ферма — всё до zone_start.
  if (z < CFG.world.zone_start) return 0;
  const i = Math.floor((z - CFG.world.zone_start) / CFG.world.zone_gap) + 1;
  return Math.max(1, Math.min(CFG.zones.length, i));
}

/* Кнопка у дорожки: ставит игрока ровно на неё и включает прокачку.
   Слезть можно простым движением — tick сбросит ON_TREAD. */
function stepOnTread(){
  const adm = (CFG && CFG.admin) || {};
  const onPlain = Math.hypot(P.x - TREAD.x, P.z - TREAD.z) <
    ((CFG && CFG.world && CFG.world.train_radius) || 3.0);
  const onAdmin = ADMIN_STATE.track && Math.hypot(
    P.x - (adm.track_x || 0), P.z - (adm.track_z || 0)
  ) < (adm.track_radius || 6.0);
  if (!onPlain && !onAdmin) return;
  TREAD_AT = onAdmin
    ? {x: adm.track_x || 0, z: adm.track_z || 0}
    : {x: TREAD.x, z: TREAD.z};
  P.x = TREAD_AT.x; P.z = TREAD_AT.z;
  P.vx = 0; P.vz = 0; P.y = 0; P.vy = 0;
  ON_TREAD = true;
  lastTrain = 0;
  toast("На дорожке — скорость капает сама");
  if (tg && tg.HapticFeedback) tg.HapticFeedback.impactOccurred("medium");
}

async function upgradeSpeed(){
  if (busy) return;
  const me = S.me || {};
  const price = me.next_cost || 0;
  if ((me.level || 1) >= (me.max_level || (CFG.treadmill && CFG.treadmill.levels) || 42)){
    toast("Дорожка уже максимальная");
    return;
  }
  if ((me.coins || 0) < price){
    toast("Нужно $" + cash(price) + " — у тебя $" + cash(me.coins || 0));
    return;
  }
  busy = true;
  try {
    const res = await api("/api/steal/treadmill", {});
    toast("Скорость " + fmt(res.speed) + " · уровень " + res.level);
    await refresh();
  } catch(e){
    toast(e.message);
  } finally {
    busy = false;
  }
}

async function takeEgg(index){
  if (busy || carrying) return;
  const zi = zoneAt(P.z);
  if (!zi) return;
  busy = true;
  try {
    const body = {zone: zi};
    if (index !== undefined && index !== null) body.index = Number(index);
    const res = await api("/api/steal/take", body);
    carrying = zi;
    P.grace = 1.4;              // курица просыпается не сразу
    lastTake = Date.now();
    const size = eggSizeCfg(res.size || "medium");
    const glow = eggGlowCfg(res.glow || "none");
    if (res.super){
      toast("СУПЕР-ЯЙЦО! Беги!");
    } else if (glow.id !== "none"){
      toast(size.title + " яйцо · " + glow.title.toLowerCase() + " — беги!");
    } else {
      toast(size.title + " яйцо у тебя — беги на ферму");
    }
    if (tg && tg.HapticFeedback) tg.HapticFeedback.impactOccurred("medium");
    await refresh();
  } catch(e){
    toast(e.message);
  } finally {
    busy = false;
  }
}

async function placeEgg(){
  if (busy) return;
  busy = true;
  try {
    const res = await api("/api/steal/place", {x: P.x, z: P.z});
    carrying = 0;
    if (res.caught){
      toast("Курица догнала — яйцо упало здесь, его можно подобрать");
    } else {
      toast("Яйцо на ферме — скоро вылупится");
    }
    await refresh();
  } catch(e){
    toast(e.message);
  } finally {
    busy = false;
  }
}

function dropEgg(){
  carrying = 0;
  api("/api/steal/drop", {x: P.x, z: P.z}).then(function(res){
    if (res && res.zone) toast("Яйцо упало в зоне " + res.zone + " — бери");
    refresh();
  }).catch(function(){});
}

/* ------------------------------------------------------------------ */
/* Данные и интерфейс                                                  */
/* ------------------------------------------------------------------ */
let farmSig = "";

async function refresh(){
  try {
    const data = await api("/api/steal");
    S = data;
    worldAt = Date.now();
    ADMIN_ON = !!data.admin;
    if (data.admin_state) ADMIN_STATE = data.admin_state;
    const bAdmin = document.getElementById("bAdmin");
    if (bAdmin) bAdmin.style.display = ADMIN_ON ? "" : "none";
    syncAdminTrack();
    const nextAdminSig = JSON.stringify([ADMIN_ON, ADMIN_STATE]);
    if (nextAdminSig !== adminSig){
      adminSig = nextAdminSig;
      if (ADMIN_ON && document.getElementById("sheetAdmin").className.indexOf("on") >= 0){
        renderAdmin();
      }
    }
    const eggsSig = JSON.stringify((data.world_eggs || []).map(function(e){
      return [e.id, e.size, e.glow, e.super];
    }));
    if (eggsSig !== worldEggSig){ worldEggSig = eggsSig; syncWorldEggs(); }
    if (data.born && data.born.length){
      data.born.forEach(function(card){
        toast("Вылупилась: " + card.name + (card.mutation ? " (" + card.mutation + ")" : ""));
      });
    }
    render();
    // ночь могла кончиться, пока вкладка была открыта
    showNightReport();
    const sig = JSON.stringify((S.cards || []).map(function(c){ return c.id; })) +
      "|" + JSON.stringify((S.eggs || []).map(function(e){ return e.id; })) +
      "|" + ((S.me && S.me.slots) || 10);
    if (sig !== farmSig){
      farmSig = sig;
      syncFarm();
    }
  } catch(e){
    if (e.message && e.message.indexOf("Открой") >= 0) toast(e.message);
  }
}

let worldAt = 0;
let _proj = null;
let lastTimer = 0;

/* Подписи — обычные div, спроецированные из 3D в экран: текст остаётся
   чётким на любом телефоне, а не мылом из текстуры. */
function updateLabels(){
  if (!camera) return;
  if (!_proj) _proj = new THREE.Vector3();
  const w = window.innerWidth, h = window.innerHeight;
  for (let i = 0; i < LABELS.length; i++){
    const item = LABELS[i];
    if (item.obj.visible === false){
      item.el.style.display = "none";
      continue;
    }
    _proj.setFromMatrixPosition(item.obj.matrixWorld);
    _proj.y += item.dy;
    _proj.project(camera);
    if (_proj.z > 1){
      item.el.style.display = "none";
      continue;
    }
    item.el.style.display = "block";
    item.el.style.transform = "translate(-50%,-100%) translate(" +
      ((_proj.x * 0.5 + 0.5) * w).toFixed(1) + "px," +
      ((-_proj.y * 0.5 + 0.5) * h).toFixed(1) + "px)";
  }
  updateTreadLabel();
  const plate = document.getElementById("plate");
  if (plate && player){
    _proj.setFromMatrixPosition(player.matrixWorld);
    _proj.y += 4.95;
    _proj.project(camera);
    if (_proj.z > 1){
      plate.style.display = "none";
    } else {
      plate.style.display = "block";
      plate.style.transform = "translate(-50%,-100%) translate(" +
        ((_proj.x * 0.5 + 0.5) * w).toFixed(1) + "px," +
        ((-_proj.y * 0.5 + 0.5) * h).toFixed(1) + "px)";
    }
  }
}

function renderTimer(){
  const w = S.world || {};
  const box = document.getElementById("timer");
  if (!box) return;
  const drift = worldAt ? (Date.now() - worldAt) / 1000 : 0;
  const text = document.getElementById("timerText");
  const sub = document.getElementById("timerSub");
  const bar = document.getElementById("timerBar");
  if (w.night){
    const left = Math.max(0, (w.left || 0) - drift);
    box.className = "timer night";
    text.textContent = "НОЧЬ " + Math.ceil(left) + "с";
    sub.textContent = "зоны закрыты";
    bar.style.width = Math.max(0, Math.min(100, left / 15 * 100)) + "%";
  } else {
    const left = Math.max(0, (w.next_in || 0) - drift);
    box.className = "timer";
    text.textContent = "через " + Math.ceil(left) + "с";
    sub.textContent = "до ночи";
    bar.style.width = Math.max(0, Math.min(100, left / 300 * 100)) + "%";
  }
}

function render(){
  const me = S.me || {};
  document.getElementById("spd").textContent = fmt(me.speed || 1);
  document.getElementById("coins").textContent = cash(me.coins || 0);
  document.getElementById("rate").textContent = "+$" + cash(me.income || 0) + "/с";
  document.getElementById("carry").className = "carry" + (carrying ? " on" : "");
  document.getElementById("eggDot").style.display = (S.eggs && S.eggs.length) ? "block" : "none";
  const plate = document.getElementById("plate");
  if (plate && me.name) plate.textContent = String(me.name).toUpperCase();

  const night = S.world && S.world.night;
  document.getElementById("night").className = "night" + (night ? " on" : "");
  syncNests();
  syncOthers();
  if (document.getElementById("sheetShop").className.indexOf("on") >= 0) renderShop();
  if (document.getElementById("sheetEggs").className.indexOf("on") >= 0) renderEggs();
  if (document.getElementById("sheetPets").className.indexOf("on") >= 0) renderPets();
  if (document.getElementById("sheetSkin").className.indexOf("on") >= 0){
    renderSkins();
    renderOutfits();
    renderAccessories();
  }
  if (S.me && (S.me.skin !== currentSkin || S.me.outfit !== currentOutfit ||
      S.me.accessory !== currentAccessory)){
    currentSkin = S.me.skin || "classic";
    currentOutfit = S.me.outfit || "tee";
    currentAccessory = S.me.accessory || "cap";
    rebuildAvatar();
  }
  if (S.me && (S.me.stuck || 0) > stuckLeft) stuckLeft = S.me.stuck;
  const stuckBox = document.getElementById("stuck");
  if (stuckBox){
    stuckBox.className = "stuck" + (stuckLeft > 0 ? " on" : "");
    stuckBox.textContent = "В КАПКАНЕ " + Math.ceil(stuckLeft) + "с";
  }
  syncTraps();
  renderTrapSlots();
}

function renderShop(){
  const body = document.getElementById("shopBody");
  const me = S.me || {};
  const price = (S.cfg && S.cfg.prices) || {premium_egg:99, pack:50, pack_gems:3399, hatch_all:199, hatch_one:40, mutation_up:1e9};
  const lvl = me.level || 1;
  const maxLvl = me.max_level || (S.cfg && S.cfg.treadmill && S.cfg.treadmill.levels) || 42;
  const nextCost = me.next_cost || 0;
  const slotCost = me.slot_cost || 0;
  body.innerHTML =
    '<div class="row"><div class="nm"><b>Крутое яйцо</b><span>7 петов, шанс на топ</span></div>' +
      '<button data-buy="1">' + price.premium_egg + ' 💎</button></div>' +
    '<div class="row"><div class="nm"><b>50 яиц</b><span>пачка со скидкой</span></div>' +
      '<button data-buy="50">' + price.pack_gems + ' 💎</button></div>' +
    '<div class="row"><div class="nm"><b>Беговая дорожка</b><span>ур. ' + lvl + ' из ' + maxLvl +
      (lvl >= maxLvl ? " · максимум" : " · цена " + fmt(nextCost)) + '</span></div>' +
      '<button data-tread ' + (lvl >= maxLvl ? "disabled" : "") + '>Прокачать</button></div>' +
    '<div class="row"><div class="nm"><b>Загон</b><span>слотов ' + (me.slots || 10) + ' из 20 · цена ' +
      fmt(slotCost) + '</span></div>' +
      '<button data-slot ' + ((me.slots || 10) >= 20 ? "disabled" : "") + '>Расширить</button></div>' +
    '<div class="row"><div class="nm"><b>Вылупить всё</b><span>все яйца на ферме сразу</span></div>' +
      '<button class="ghost" data-hatchall>' + price.hatch_all + ' 💎</button></div>';

  body.querySelectorAll("[data-buy]").forEach(function(btn){
    btn.onclick = async function(){
      try { await api("/api/steal/egg/buy", {count: Number(btn.dataset.buy)}); toast("Петы куплены"); await refresh(); }
      catch(e){ toast(e.message); }
    };
  });
  body.querySelectorAll("[data-tread]").forEach(function(btn){
    btn.onclick = async function(){
      try { const r = await api("/api/steal/treadmill", {}); toast("Скорость " + fmt(r.speed)); await refresh(); }
      catch(e){ toast(e.message); }
    };
  });
  body.querySelectorAll("[data-slot]").forEach(function(btn){
    btn.onclick = async function(){
      try { await api("/api/steal/slot", {}); toast("Загон расширен"); await refresh(); }
      catch(e){ toast(e.message); }
    };
  });
  body.querySelectorAll("[data-hatchall]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/egg/hatch_all", {});
        toast(res.born && res.born.length
          ? "Вылупилось: " + res.born.map(function(b){ return b.name; }).join(", ")
          : "Яйца вылуплены");
        await refresh();
      }
      catch(e){ toast(e.message); }
    };
  });
}

function renderEggs(){
  const body = document.getElementById("eggsBody");
  const eggs = S.eggs || [];
  const cards = S.cards || [];
  const me = S.me || {};
  const mutTitle = {};
  ((S.cfg && S.cfg.mutations) || []).forEach(function(m){ mutTitle[m.id] = m.title; });
  const hatchPrice = ((S.cfg && S.cfg.prices) || {}).hatch_one || 40;

  let html = "";
  if (eggs.length){
    html += '<h3>Вылупляются · одно за ' + hatchPrice + ' 💎</h3>' + eggs.map(function(egg){
      const left = Math.max(0, egg.left);
      const h = Math.floor(left / 3600), m = Math.floor(left % 3600 / 60), sec = left % 60;
      const time = h + ":" + String(m).padStart(2, "0") + ":" + String(sec).padStart(2, "0");
      const size = eggSizeCfg(egg.size || "medium");
      const glow = eggGlowCfg(egg.glow || "none");
      const tags = size.title + (glow.id !== "none" ? " · " + glow.title.toLowerCase() : "");
      const zoneTitle = ((S.cfg && S.cfg.zones && S.cfg.zones[egg.zone - 1]) || {}).title;
      return '<div class="row"><div class="nm"><b>' +
        (egg.super ? "⭐ Супер-яйцо" : "Яйцо · " + (zoneTitle || ("зона " + egg.zone))) +
        '</b><span>' + tags +
        (egg.mutation ? " · " + (mutTitle[egg.mutation] || egg.mutation) : "") +
        ' · ' + time + '</span></div>' +
        '<button class="ghost" data-hatch="' + egg.id +
        '" title="Вылупить это яйцо">' + hatchPrice + ' 💎</button></div>';
    }).join("");
  } else {
    html += '<div class="empty">Яиц нет. Укради в зоне и донеси на ферму.</div>';
  }

  if (cards.length){
    html += '<h3 style="margin-top:16px">Карты на ферме · вывод ' +
      (me.withdraw_left || 0) + ' из 5 в сутки</h3>';
    html += cards.map(function(card){
      const mut = card.mutation ? " · " + (mutTitle[card.mutation] || card.mutation) : "";
      const size = eggSizeCfg(card.size || "medium");
      const glow = eggGlowCfg(card.glow || "none");
      const tags = size.title + (glow.id !== "none" ? " · " + glow.title.toLowerCase() : "");
      return '<div class="row"><div class="nm"><b>' + card.name + '</b><span>' +
        fmt(card.income) + '/с · ' + tags + mut + '</span></div>' +
        (card.mutation ? '<button class="ghost" data-mut="' + card.id + '">Прокачать</button>' : '') +
        '<button data-out="' + card.id + '">В коллекцию</button></div>';
    }).join("");
  } else {
    html += '<h3 style="margin-top:16px">Карты на ферме</h3>' +
      '<div class="empty">Пока пусто — яйца ещё не вылупились.</div>';
  }
  body.innerHTML = html;

  body.querySelectorAll("[data-hatch]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/egg/hatch_one", {id: Number(btn.dataset.hatch)});
        toast(res.born && res.born.length
          ? "Вылупилось: " + res.born.map(function(b){ return b.name; }).join(", ")
          : "Готово");
        await refresh();
      } catch(e){ toast(e.message); }
    };
  });
  body.querySelectorAll("[data-out]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/withdraw", {ids: [Number(btn.dataset.out)]});
        toast(res.cards.length ? "Карта в коллекции" : "Не вышло");
        await refresh();
      } catch(e){ toast(e.message); }
    };
  });
  body.querySelectorAll("[data-mut]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/mutate", {id: Number(btn.dataset.mut)});
        toast(res.title);
        await refresh();
      } catch(e){ toast(e.message); }
    };
  });
}

/* Сколько дадут за пета: его доход за минуту минус комиссия скупщика. */
function sellPrice(income){
  const b = (CFG && CFG.buyer) || {};
  const sec = b.seconds || 60;
  const cut = b.commission === undefined ? 0.15 : b.commission;
  return Math.max(1, Math.round((Number(income) || 0) * sec * (1 - cut)));
}

function renderPets(){
  const body = document.getElementById("petsBody");
  const cards = S.cards || [];
  const pets = S.pets || [];
  const mutTitle = {};
  ((S.cfg && S.cfg.mutations) || []).forEach(function(m){ mutTitle[m.id] = m.title; });

  if (!cards.length && !pets.length){
    body.innerHTML = '<div class="empty">Нечего сдавать: ни карт на ферме, ни петов.</div>';
    return;
  }

  let html = "";
  if (cards.length){
    html += '<h3>Карты на ферме · ' + cards.length + '</h3>';
    html += cards.map(function(card){
      const mut = card.mutation ? " · " + (mutTitle[card.mutation] || card.mutation) : "";
      return '<div class="row"><div class="nm"><b>' + card.name + '</b><span>' +
        fmt(card.income) + '/с · зона ' + card.zone + mut + '</span></div>' +
        '<button class="ghost" data-cardsell="' + card.id + '">Сдать $' +
        cash(sellPrice(card.income)) + '</button>' +
        '<button data-out="' + card.id + '">В коллекцию</button></div>';
    }).join("");
  }

  if (pets.length){
    html += '<h3 style="margin-top:16px">Петы · ' + pets.length + '</h3>';
    const cfgPets = {};
    ((S.cfg && S.cfg.pets) || []).forEach(function(p){ cfgPets[p.id] = p; });
    // сначала те, что стоят на ферме: их и сдают чаще всего
    const sorted = pets.slice().sort(function(a, b){
      const pa = a.slot === null || a.slot === undefined ? 1 : 0;
      const pb = b.slot === null || b.slot === undefined ? 1 : 0;
      return pa - pb || a.id - b.id;
    });
    html += sorted.map(function(pet){
      const info = cfgPets[pet.pet_id] || {title: pet.pet_id, emoji: "🐾"};
      const placed = pet.slot !== null && pet.slot !== undefined;
      return '<div class="row"><div class="nm"><b>' + (info.emoji || "") + " " + (info.title || pet.pet_id) +
        '</b><span>' + (placed ? "на ферме, клетка " + (pet.slot + 1) : "в инвентаре") +
        ' · +' + fmt(pet.income) + '/с</span></div>' +
        '<button class="ghost" data-sell="' + pet.id + '">Сдать $' +
          cash(sellPrice(pet.income)) + '</button>' +
        '<button class="' + (placed ? "ghost" : "") + '" data-pet="' + pet.id + '" data-on="' +
        (placed ? "0" : "1") + '">' + (placed ? "Убрать" : "Поставить") + '</button></div>';
    }).join("");
  }

  body.innerHTML = html;

  body.querySelectorAll("[data-cardsell]").forEach(function(btn){
    btn.onclick = async function(){
      const id = Number(btn.dataset.cardsell);
      const card = cards.filter(function(c){ return c.id === id; })[0];
      const price = sellPrice(card ? card.income : 0);
      if (!confirm("Сдать карту скупщику за $" + cash(price) + "? Комиссия 15%.")) return;
      try {
        const res = await api("/api/steal/card/sell", {id: id});
        toast((res.name || "Карта") + " сдана · +$" + cash(res.price || price));
        await refresh();
      } catch(e){ toast(e.message); }
    };
  });
  body.querySelectorAll("[data-out]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/withdraw", {ids: [Number(btn.dataset.out)]});
        toast(res.cards.length ? "Карта в коллекции" : "Не вышло");
        await refresh();
      } catch(e){ toast(e.message); }
    };
  });
  body.querySelectorAll("[data-sell]").forEach(function(btn){
    btn.onclick = async function(){
      const id = Number(btn.dataset.sell);
      const pet = pets.filter(function(p){ return p.id === id; })[0];
      const price = sellPrice(pet ? pet.income : 0);
      const where = pet && pet.slot !== null && pet.slot !== undefined
        ? " Он стоит на ферме — клетка освободится." : "";
      if (!confirm("Сдать пета скупщику за $" + cash(price) + "? Комиссия 15%." + where)) return;
      try {
        const res = await api("/api/steal/pet/sell", {id: id});
        toast((res.title || "Пет") + " сдан · +$" + cash(res.price || price));
        await refresh();
      } catch(e){ toast(e.message); }
    };
  });
  body.querySelectorAll("[data-pet]").forEach(function(btn){
    btn.onclick = async function(){
      const id = Number(btn.dataset.pet);
      try {
        if (btn.dataset.on === "0"){
          await api("/api/steal/pet/pick", {id: id});
          await refresh();
          return;
        }
        placingPet = id;
        document.getElementById("sheetPets").className = "sheet";
        toast("Тапни по свободной клетке на ферме");
      } catch(e){ toast(e.message); }
    };
  });
}

function renderSkins(){
  const body = document.getElementById("skinBody");
  const list = (S.cfg && S.cfg.skins) || [];
  if (!list.length){
    body.innerHTML = '<div class="empty">Скины не загрузились.</div>';
    return;
  }
  const active = (S.me && S.me.skin) || "classic";
  body.innerHTML = list.map(function(s){
    const on = active === s.id;
    return '<div class="row"><div class="nm"><b>' + s.title + '</b><span>' +
      (s.glow ? "свечение" : "матовый") + '</span></div>' +
      '<span style="width:26px;height:26px;border-radius:8px;background:' + s.body +
      ';border:2px solid ' + s.accent + ';display:inline-block"></span>' +
      '<button class="' + (on ? "ghost" : "") + '" data-skin="' + s.id + '">' +
      (on ? "Надет" : "Надеть") + '</button></div>';
  }).join("");
  body.querySelectorAll("[data-skin]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/skin", {id: btn.dataset.skin});
        currentSkin = res.skin;
        setSkin(res.skin);
        await refresh();
        renderSkins();
        toast("Скин: " + res.title);
      } catch(e){ toast(e.message); }
    };
  });
}

function renderOutfits(){
  const body = document.getElementById("outfitBody");
  if (!body) return;
  const list = (S.cfg && S.cfg.outfits) || [];
  const active = (S.me && S.me.outfit) || "tee";
  body.innerHTML = list.map(function(o){
    const on = o.id === active;
    return '<div class="row"><div class="nm"><b>' + o.title + '</b><span>' +
      (o.stripes ? "в полоску" : "однотонная") + '</span></div>' +
      '<span style="width:26px;height:26px;border-radius:8px;background:' + o.shirt +
      ';border:3px solid ' + o.pants + ';display:inline-block"></span>' +
      '<button class="' + (on ? "ghost" : "") + '" data-outfit="' + o.id + '">' +
      (on ? "Надето" : "Надеть") + '</button></div>';
  }).join("");
  body.querySelectorAll("[data-outfit]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/outfit", {id: btn.dataset.outfit});
        currentOutfit = res.outfit;
        rebuildAvatar();
        await refresh();
        renderOutfits();
        toast("Одежда: " + res.title);
      } catch(e){ toast(e.message); }
    };
  });
}

function renderAccessories(){
  const body = document.getElementById("accBody");
  if (!body) return;
  const list = (S.cfg && S.cfg.accessories) || [];
  const active = (S.me && S.me.accessory) || "cap";
  body.innerHTML = list.map(function(a){
    const on = a.id === active;
    return '<div class="row"><div class="nm"><b>' + a.title + '</b></div>' +
      '<span style="width:26px;height:26px;border-radius:50%;background:' + a.color +
      ';display:inline-block;border:2px solid rgba(255,255,255,.5)"></span>' +
      '<button class="' + (on ? "ghost" : "") + '" data-acc="' + a.id + '">' +
      (on ? "Надет" : "Надеть") + '</button></div>';
  }).join("");
  body.querySelectorAll("[data-acc]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/accessory", {id: btn.dataset.acc});
        currentAccessory = res.accessory;
        rebuildAvatar();
        await refresh();
        renderAccessories();
      } catch(e){ toast(e.message); }
    };
  });
}

let trapMeshes = [];
let trapSig = "";

function syncTraps(){
  if (!scene) return;
  const list = S.traps || [];
  const sig = list.map(function(t){ return t.id; }).join(",");
  if (sig === trapSig) return;
  trapSig = sig;
  trapMeshes.forEach(function(m){ scene.remove(m); });
  trapMeshes = [];
  list.forEach(function(t){
    const g = new THREE.Group();
    const base = new THREE.Mesh(
      new THREE.CylinderGeometry(0.95, 1.05, 0.12, 14), zmat(0x4a4f58));
    base.position.y = 0.06;
    g.add(base);
    for (let k = 0; k < 6; k++){
      const spike = new THREE.Mesh(new THREE.ConeGeometry(0.13, 0.55, 4), zmat(0xc2c8d2));
      const a = k / 6 * Math.PI * 2;
      spike.position.set(Math.cos(a) * 0.62, 0.32, Math.sin(a) * 0.62);
      g.add(spike);
    }
    g.position.set(t.x, 0, t.z);
    scene.add(g);
    trapMeshes.push(g);
  });
}

function renderTrapSlots(){
  const me = S.me || {};
  const mine = (S.traps || []).filter(function(t){ return t.owner === me.id; }).length;
  const left = Math.max(0, 5 - mine);
  for (let i = 0; i < 5; i++){
    const el = document.getElementById("trap" + (i + 1));
    if (!el) continue;
    el.className = "slot" + (i < left ? "" : " locked");
    const badge = el.querySelector ? el.querySelector("b") : null;
    if (badge) badge.textContent = i < left ? "✓" : "0";
  }
  const club = document.getElementById("club");
  if (club){
    const near = nearestOther();
    club.className = "slot club" + (near ? "" : " locked");
  }
}

function nearestOther(){
  let best = null, bestD = 1e9;
  (S.others || []).forEach(function(o){
    const d = Math.hypot(o.x - P.x, o.z - P.z);
    if (d < bestD){ bestD = d; best = o; }
  });
  return (best && bestD <= 10) ? best : null;
}

function doJump(){
  if (stuckLeft > 0) return;
  if (P.y <= 0.01) P.vy = 10.5;
}

async function swingClub(){
  if (stuckLeft > 0) return;
  P.swing = 0.34;                 // замах виден даже если рядом никого
  const near = nearestOther();
  if (!near){
    toast("Рядом никого — бей ближе");
    return;
  }
  try {
    const res = await api("/api/steal/hit", {id: near.id});
    toast(res.dropped ? "Попал! Яйцо выпало" : "Попал, но яйца у него не было");
    refresh();
  } catch(e){ toast(e.message); }
}

async function placeTrap(){
  if (stuckLeft > 0) return;
  try {
    const res = await api("/api/steal/trap", {});
    toast("Капкан поставлен · осталось " + res.left);
    refresh();
  } catch(e){ toast(e.message); }
}

function updateTreadLabel(){
  if (!treadLabel || !S.me) return;
  treadLabel.innerHTML = "<div>БЕГОВАЯ ДОРОЖКА · ур. " +
    (S.me.level || 1) + "</div><div class=\"money\">+" +
    fmt(S.me.train_rate || 5) + "/с</div>";
}

function renderSpeed(){
  const body = document.getElementById("speedBody");
  if (!body) return;
  const me = S.me || {};
  const lvl = me.level || 1;
  const max = me.max_level || (S.cfg && S.cfg.treadmill && S.cfg.treadmill.levels) || 42;
  const speed = me.speed || 1;
  const next = me.next_cost || 0;
  const maxed = lvl >= max;
  body.innerHTML =
    '<div class="row"><div class="nm"><b>Уровень ' + lvl + ' из ' + max + '</b>' +
      '<span>скорость ' + fmt(speed) + ' · +' + fmt(me.train_rate || 5) + '/с' +
      (maxed ? '' : ' · после покупки +' + fmt((me.train_rate || 5) * 2) + '/с') +
      '</span></div></div>' +
    '<div class="row"><div class="nm"><b>' + (maxed ? 'Максимум' : 'Прокачать') + '</b>' +
      '<span>' + (maxed ? 'дальше некуда' : 'цена ' + cash(next)) + '</span></div>' +
      '<button data-tread ' + (maxed ? 'disabled' : '') + '>Купить</button></div>' +
    '<div class="empty">У тебя ' + cash(me.coins || 0) + '</div>';
  body.querySelectorAll("[data-tread]").forEach(function(btn){
    btn.onclick = async function(){
      try {
        const res = await api("/api/steal/treadmill", {});
        toast("Скорость " + fmt(res.speed) + " · ур. " + res.level);
        await refresh();
        renderSpeed();
      } catch(e){ toast(e.message); }
    };
  });
}

/* ------------------------------------------------------------------ */
/* Админ-абьюз: панель видна только тем же id, что и /admin в боте      */
/* ------------------------------------------------------------------ */

function adminLeft(item){
  const left = Math.ceil((Number(item && item.until) || 0) - Date.now() / 1000);
  return left > 0 ? left + "с" : "выкл";
}

function adminOptions(list, selected){
  return (list || []).map(function(item){
    return '<option value="' + item.id + '"' +
      (item.id === selected ? " selected" : "") + '>' + item.title + '</option>';
  }).join("");
}

function renderAdmin(){
  const body = document.getElementById("adminBody");
  if (!body || !ADMIN_ON) return;
  const cfg = S.cfg || {};
  const st = ADMIN_STATE || {};
  const zones = (cfg.zones || []).map(function(z){
    return {id: z.i, title: z.i + " · " + z.title};
  });
  const sizes = cfg.egg_sizes || [];
  const glows = cfg.egg_glows || [];
  const mutations = [{id:"", title:"без мутации"}].concat(cfg.mutations || []);
  const whereOpts = [
    {id:"ground", title:"на землю (любая точка)"},
    {id:"nest", title:"в гнездо зоны"},
    {id:"farm", title:"себе на ферму"}
  ];
  body.innerHTML =
    '<div class="row"><div class="nm"><b>Гигантская дорожка ×8</b>' +
      '<span>в центре спавна · ' + (st.track ? "ВКЛЮЧЕНА" : "выключена") + '</span></div>' +
      '<button data-adm="track" class="' + (st.track ? "ghost" : "") + '">' +
      (st.track ? "ВЫКЛ" : "ВКЛ") + '</button></div>' +

    '<div class="admin-grid">' +
      '<div><label>Доход · множитель</label><input id="admIncomeMult" type="number" min="1" max="100" value="8"></div>' +
      '<div><label>Доход · минут</label><input id="admIncomeMin" type="number" min="1" max="1440" value="30"></div>' +
      '<div><label>Редкость · множитель</label><input id="admRareMult" type="number" min="1" max="100" value="20"></div>' +
      '<div><label>Редкость · минут</label><input id="admRareMin" type="number" min="1" max="1440" value="30"></div>' +
    '</div>' +
    '<div class="row"><div class="nm"><b>Буст дохода</b><span>сейчас ×' +
      Math.round((st.income && st.income.mult) || 1) + ' · ' +
      adminLeft(st.income) + '</span></div>' +
      '<button data-adm="income">ВКЛ</button></div>' +
    '<div class="row"><div class="nm"><b>Крутые яйца</b><span>огромные и с мутациями · ×' +
      Math.round((st.rare && st.rare.mult) || 1) + ' · ' + adminLeft(st.rare) +
      '</span></div><button data-adm="rare">ВКЛ</button></div>' +
    '<div class="row"><div class="nm"><b>Сбросить всё</b><span>выключить дорожку и оба буста</span></div>' +
      '<button data-adm="reset" class="ghost">СБРОС</button></div>' +

    '<h3 style="margin:16px 0 10px">Заспавнить яйцо</h3>' +
    '<div class="admin-grid">' +
      '<div><label>Куда</label><select id="admWhere">' +
        whereOpts.map(function(o){ return '<option value="' + o.id + '">' + o.title + '</option>'; }).join("") +
      '</select></div>' +
      '<div><label>Зона</label><select id="admZone">' + adminOptions(zones, 1) + '</select></div>' +
      '<div><label>Размер</label><select id="admSize">' + adminOptions(sizes, "medium") + '</select></div>' +
      '<div><label>Свечение</label><select id="admGlow">' + adminOptions(glows, "none") + '</select></div>' +
      '<div><label>Мутация формы</label><select id="admMut">' + adminOptions(mutations, "") + '</select></div>' +
      '<div><label>Супер-яйцо</label><select id="admSuper">' +
        '<option value="0">обычное</option><option value="1">супер</option></select></div>' +
      '<div><label>X (−75…75)</label><input id="admX" type="number" value="0"></div>' +
      '<div><label>Z (0…1530)</label><input id="admZ" type="number" value="4"></div>' +
    '</div>' +
    '<label class="admin-check"><input type="checkbox" id="admInstant"> на ферме — сразу вылупиться</label>' +
    '<div class="row"><div class="nm"><b>Создать яйцо</b>' +
      '<span>любое · в любой точке мира</span></div>' +
      '<button data-adm="spawn">ЗАСПАВНИТЬ</button></div>';

  body.querySelectorAll("[data-adm]").forEach(function(btn){
    btn.onclick = async function(){
      const kind = btn.getAttribute("data-adm");
      const payload = {action: kind};
      if (kind === "track") payload.on = !ADMIN_STATE.track;
      if (kind === "income" || kind === "rare"){
        payload.mult = Number(document.getElementById("admIncomeMult").value) || 8;
        payload.minutes = Number(document.getElementById("admIncomeMin").value) || 30;
        if (kind === "rare"){
          payload.mult = Number(document.getElementById("admRareMult").value) || 20;
          payload.minutes = Number(document.getElementById("admRareMin").value) || 30;
        }
      }
      if (kind === "spawn"){
        payload.where = document.getElementById("admWhere").value;
        payload.zone = Number(document.getElementById("admZone").value) || 1;
        payload.size = document.getElementById("admSize").value;
        payload.glow = document.getElementById("admGlow").value;
        payload.mutation = document.getElementById("admMut").value;
        payload.super = document.getElementById("admSuper").value === "1";
        payload.x = Number(document.getElementById("admX").value) || 0;
        payload.z = Number(document.getElementById("admZ").value) || 0;
        payload.instant = document.getElementById("admInstant").checked;
      }
      try {
        const res = await api("/api/steal/admin", payload);
        if (res && res.admin_state) ADMIN_STATE = res.admin_state;
        adminSig = JSON.stringify([ADMIN_ON, ADMIN_STATE]);
        syncAdminTrack();
        renderAdmin();
        toast(kind === "spawn" ? "Яйцо заспавнено" : "Готово");
        await refresh();
      } catch(e){ toast(e.message || "Не вышло"); }
    };
  });
}

function bindUi(){
  document.querySelectorAll("[data-close]").forEach(function(btn){
    btn.onclick = function(){ btn.closest(".sheet").className = "sheet"; };
  });
  document.getElementById("bBack").onclick = function(){ location.href = "/hub"; };
  document.getElementById("bShop").onclick = function(){
    renderShop();
    document.getElementById("sheetShop").className = "sheet on";
  };
  document.getElementById("bEggs").onclick = function(){
    renderEggs();
    document.getElementById("sheetEggs").className = "sheet on";
  };
  document.getElementById("bPets").onclick = function(){
    renderPets();
    document.getElementById("sheetPets").className = "sheet on";
  };
  document.getElementById("bSkin").onclick = function(){
    renderSkins();
    renderOutfits();
    renderAccessories();
    document.getElementById("sheetSkin").className = "sheet on";
  };
  const bGfx = document.getElementById("bGfx");
  if (bGfx) bGfx.onclick = function(){
    renderGfx();
    document.getElementById("sheetGfx").className = "sheet on";
  };
  const sensDown = document.getElementById("sensDown");
  if (sensDown) sensDown.onclick = function(){ setLookSens(LOOK_SENS - 0.2); };
  const sensUp = document.getElementById("sensUp");
  if (sensUp) sensUp.onclick = function(){ setLookSens(LOOK_SENS + 0.2); };
  const bAdmin = document.getElementById("bAdmin");
  if (bAdmin) bAdmin.onclick = function(){
    if (!ADMIN_ON) return;
    renderAdmin();
    document.getElementById("sheetAdmin").className = "sheet on";
  };
  document.getElementById("act").onclick = function(){
    if (actMode === "tread") stepOnTread();
    else if (actMode === "sell"){
      renderPets();
      document.getElementById("sheetPets").className = "sheet on";
    }
    // яйцо берётся тапом по самой модельке в гнезде
  };
  document.getElementById("tutOk").onclick = async function(){
    document.getElementById("tut").className = "tut";
    try { await api("/api/steal/tutorial", {}); } catch(e){}
  };
  ["trap1","trap2","trap3","trap4","trap5"].forEach(function(id){
    const el = document.getElementById(id);
    if (!el) return;
    el.onclick = placeTrap;
  });
  const club = document.getElementById("club");
  if (club) club.onclick = swingClub;
  const jump = document.getElementById("jump");
  if (jump){
    jump.onclick = doJump;
    // тап срабатывает раньше click'а: во время бега второй палец должен
    // прыгать сразу, а не ждать завершения жеста
    jump.addEventListener("touchstart", function(e){
      if (e.cancelable) e.preventDefault();
      doJump();
    }, {passive: false});
  }
  const spdChip = document.getElementById("spdChip");
  if (spdChip) spdChip.onclick = function(){
    renderSpeed();
    document.getElementById("sheetSpeed").className = "sheet on";
  };
  const spdUp = document.getElementById("spdUp");
  if (spdUp) spdUp.onclick = async function(ev){
    if (ev && ev.stopPropagation) ev.stopPropagation();
    try {
      const res = await api("/api/steal/treadmill", {});
      toast("Скорость " + fmt(res.speed) + " · ур. " + res.level);
      refresh();
    } catch(e){ toast(e.message); }
  };
}

/* ------------------------------------------------------------------ */
/* Старт                                                               */
/* ------------------------------------------------------------------ */
async function boot(){
  ON_TREAD = false; TREAD_AT = null;
  const canvas = document.getElementById("gl");
  try {
    renderer = new THREE.WebGLRenderer({canvas: canvas, antialias: false, powerPreference: "high-performance"});
  } catch(e){
    document.getElementById("fallback").style.display = "flex";
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, gfxPreset().pr));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.setClearColor(0x0a1520, 1);
  if (GFX_LEVEL === "low") document.body.className += " gfx-low";
  if (GFX_LEVEL === "high") document.body.className += " gfx-high";

  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(62, window.innerWidth / window.innerHeight, 0.5, 1400);
  clock = new THREE.Clock();

  try {
    const data = await api("/api/steal");
    S = data;
    worldAt = Date.now();
    CFG = data.cfg || null;
  } catch(e){
    toast(e.message || "Не удалось загрузить");
  }
  if (!CFG){ CFG = {zones:[], world:{move_base:4, move_step:2, zone_start:24, zone_gap:32}}; }

  TREAD.x = (CFG.world && CFG.world.tread_x) || TREAD.x;
  TREAD.z = (CFG.world && CFG.world.tread_z) || TREAD.z;
  buildWorld();
  ADMIN_ON = !!S.admin;
  ADMIN_STATE = S.admin_state || ADMIN_STATE;
  const bAdmin = document.getElementById("bAdmin");
  if (bAdmin) bAdmin.style.display = ADMIN_ON ? "" : "none";
  syncAdminTrack();
  worldEggSig = JSON.stringify((S.world_eggs || []).map(function(e){
    return [e.id, e.size, e.glow, e.super];
  }));
  buildPlayer();
  currentSkin = (S.me && S.me.skin) || "classic";
  CFG.zones.forEach(function(z){
    const node = nests[z.i];
    if (node) chickens.push(node);
  });
  if (S.me && S.me.carrying) carrying = S.me.carrying;
  showNightReport();
  syncFarm();
  syncPets3D();
  syncWorldEggs();
  render();
  bindInput();
  bindUi();
  connectWs();
  if (S.me && !S.me.tutorial) document.getElementById("tut").className = "tut on";

  window.addEventListener("resize", function(){
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  setInterval(refresh, 2000);

  function loop(){
    requestAnimationFrame(loop);
    const dt = Math.min(0.05, clock.getDelta());
    tick(dt);
    updateFx(dt);
    if (adminTrackObj && adminTrackObj.visible && adminTrackObj.userData.ring){
      adminTrackObj.userData.ring.rotation.z += dt;
    }
    animateNestEggs(VFX.t.value);
    renderer.render(scene, camera);
    updateLabels();
    if (Date.now() - lastTimer > 250){
      lastTimer = Date.now();
      renderTimer();
    }
  }
  loop();
}

if (typeof THREE === "undefined"){
  document.getElementById("fallback").style.display = "flex";
} else {
  boot();
}
</script>
</body>
</html>
"""
