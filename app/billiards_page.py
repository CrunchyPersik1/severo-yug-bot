"""Страница бильярда: меню, ставка, стол и обучалка.

Стол рисуется на канвасе сверху вниз: так на телефоне видно всю партию без
прокрутки. Физику считает сервер, страница только проигрывает кадры, которые
он прислал, — иначе в игре на деньги любой мог бы подвинуть шары у себя.
"""

from __future__ import annotations

BILLIARDS_PAGE = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>Бильярд</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{
  --bg:#070c13; --panel:#0f1824; --panel2:#16222f; --line:#22303f;
  --ink:#eaf2ff; --muted:#8ea2bd; --gold:#ffcb6b; --acc:#63a4ff;
  --felt:#1a6b46; --red:#ff6b6b; --green:#57d68a;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;user-select:none}
html,body{margin:0;height:100%;overflow:hidden;background:var(--bg);color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
#cv{position:fixed;inset:0;width:100%;height:100%;display:block;touch-action:none}

/* ---------- общие панели ---------- */
.screen{position:fixed;inset:0;z-index:20;display:flex;flex-direction:column;
  background:radial-gradient(120% 80% at 50% 0%,#152232,#060a11 72%);
  padding:calc(12px + env(safe-area-inset-top)) 14px calc(14px + env(safe-area-inset-bottom));
  overflow:auto}
.screen.off{display:none}
.off{display:none !important}
h1{margin:0;font-size:26px;letter-spacing:3px;font-weight:900}
.sub{margin:4px 0 0;color:var(--muted);font-size:12px;letter-spacing:.4px}
.row{display:flex;align-items:center;gap:8px}
.grow{flex:1;min-width:0}
.chip{display:flex;align-items:center;gap:6px;padding:6px 10px;border-radius:999px;
  background:rgba(20,32,46,.9);border:1px solid var(--line);font-size:12px;font-weight:800}
.chip b{color:var(--gold);font-weight:900}
.chip.g b{color:#8fe0ff}
button{font-family:inherit;border:0;color:var(--ink);background:none;font-weight:800;
  font-size:13px;border-radius:12px;padding:12px 14px;cursor:pointer}
button:active{transform:scale(.985)}
.primary{background:linear-gradient(180deg,#ffd98a,#e8a63a);color:#2a1a04;
  box-shadow:0 8px 20px rgba(232,166,58,.25)}
.ghost{background:rgba(120,180,255,.12);border:1px solid rgba(120,180,255,.28)}
.ic{width:38px;height:38px;padding:0;display:grid;place-items:center;font-size:18px;
  background:rgba(20,32,46,.9);border:1px solid var(--line);border-radius:11px}

/* ---------- меню ---------- */
.mhead{display:flex;flex-direction:column;align-items:stretch;gap:10px;margin-bottom:16px}
.mhead .row{justify-content:flex-start}
.screen > *{min-width:0}
.hero{position:relative;border-radius:20px;padding:18px 16px;margin-bottom:14px;
  background:linear-gradient(160deg,#124b33,#0b2a1e 60%,#0a1620);
  border:1px solid rgba(87,214,138,.22);overflow:hidden}
.hero:after{content:"";position:absolute;right:-30px;top:-40px;width:170px;height:170px;
  border-radius:50%;background:radial-gradient(circle,rgba(255,203,107,.22),transparent 68%)}
.hero .big{font-size:30px;font-weight:900;letter-spacing:4px;line-height:1}
.hero .nine{display:inline-grid;place-items:center;width:34px;height:34px;border-radius:50%;
  background:radial-gradient(circle at 34% 30%,#fff5cc,#e8b93a 62%,#a67c14);
  color:#221802;font-weight:900;font-size:16px;margin-right:10px;vertical-align:middle;
  box-shadow:0 4px 10px rgba(0,0,0,.4)}
.hero .tag{margin-top:10px;font-size:12px;color:#bfe6cf;line-height:1.45}
.menu-list{display:grid;gap:9px}
.mi{display:flex;align-items:center;gap:12px;padding:14px;border-radius:16px;
  background:linear-gradient(180deg,rgba(22,34,47,.95),rgba(14,22,31,.95));
  border:1px solid var(--line);text-align:left;width:100%}
.mi .ico{width:42px;height:42px;border-radius:13px;display:grid;place-items:center;
  font-size:20px;background:rgba(99,164,255,.12);border:1px solid rgba(99,164,255,.24)}
.mi .tx{flex:1;min-width:0}
.mi .tx b{display:block;font-size:14.5px}
.mi .tx span{display:block;font-size:11.5px;color:var(--muted);margin-top:2px}
.mi .ar{color:var(--muted);font-size:18px}
.mi.gold .ico{background:rgba(255,203,107,.12);border-color:rgba(255,203,107,.28)}

/* ---------- ставка ---------- */
.sheet{width:100%;max-width:520px;margin:0 auto}
.sheet-h{display:flex;align-items:center;gap:10px;margin-bottom:14px}
.sheet-h b{font-size:16px;letter-spacing:.4px}
.tabs{display:flex;gap:6px;padding:5px;border-radius:14px;background:rgba(12,20,28,.9);
  border:1px solid var(--line);margin-bottom:12px}
.tabs button{flex:1;padding:10px 8px;font-size:12.5px;border-radius:10px;color:var(--muted)}
.tabs button.on{background:linear-gradient(180deg,#2b3d52,#1b2836);color:var(--ink);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.08)}
.amt{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.amt button{width:44px;height:44px;padding:0;font-size:20px;background:rgba(99,164,255,.12);
  border:1px solid rgba(99,164,255,.24)}
.amt input{flex:1;min-width:0;height:44px;border-radius:12px;border:1px solid var(--line);
  background:rgba(8,14,20,.9);color:var(--ink);text-align:center;font-size:19px;
  font-weight:900;font-family:inherit;outline:none}
.presets{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.presets button{flex:1;min-width:60px;padding:9px 6px;font-size:12px;background:rgba(20,32,46,.9);
  border:1px solid var(--line);color:var(--muted)}
.lvlt{font-size:11.5px;color:var(--muted);margin:12px 0 6px;letter-spacing:.6px;
  text-transform:uppercase}
.lvl{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.lvl button{padding:10px 8px;font-size:12px;background:rgba(20,32,46,.9);border:1px solid var(--line)}
.lvl button.on{background:linear-gradient(180deg,#1d5a3e,#123c2a);border-color:rgba(87,214,138,.4)}
.lvl button i{display:block;font-style:normal;font-size:10px;color:var(--muted);margin-top:2px}
.lvl button.on i{color:#a8e8c3}
.calc{margin:14px 0;padding:12px;border-radius:14px;background:rgba(12,20,28,.85);
  border:1px solid var(--line);font-size:12px;line-height:1.6;color:var(--muted)}
.calc b{color:var(--ink)}
.calc .g{color:var(--green)}
.go{width:100%;padding:15px;font-size:15px;letter-spacing:.4px}
.cards{max-height:38vh;overflow:auto;display:grid;gap:6px;margin-bottom:6px}
.cardrow{display:flex;align-items:center;gap:10px;padding:9px 11px;border-radius:12px;
  background:rgba(20,32,46,.9);border:1px solid var(--line);text-align:left;width:100%}
.cardrow.on{border-color:rgba(255,203,107,.55);background:rgba(60,44,16,.6)}
.cardrow b{font-size:12.5px;display:block}
.cardrow span{font-size:10.5px;color:var(--muted)}
.cardrow .val{margin-left:auto;color:var(--gold);font-size:12px;font-weight:900}
.rbadge{width:6px;height:26px;border-radius:3px;background:#63a4ff}

/* ---------- комнаты ---------- */
.rooms{display:grid;gap:8px;margin-top:4px}
.roomrow{display:flex;align-items:center;gap:10px;padding:12px;border-radius:14px;
  background:rgba(20,32,46,.9);border:1px solid var(--line)}
.roomrow b{display:block;font-size:13px}
.roomrow span{font-size:11px;color:var(--muted)}
.roomrow button{padding:9px 14px;font-size:12px}
.empty{padding:22px;text-align:center;color:var(--muted);font-size:12.5px;
  border:1px dashed var(--line);border-radius:14px}

/* ---------- игра ---------- */
.hud{position:fixed;inset:0;z-index:12;pointer-events:none}
.hud > *{pointer-events:auto}
.topbar{position:absolute;left:0;right:0;top:calc(6px + env(safe-area-inset-top));
  display:flex;align-items:center;gap:8px;padding:0 10px}
.who{padding:5px 10px;border-radius:11px;background:rgba(8,14,20,.78);
  border:1px solid var(--line);min-width:0;max-width:34vw}
.who b{display:block;font-size:11.5px;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis;max-width:30vw}
.who span{font-size:10.5px;color:var(--muted)}
.who.on{border-color:rgba(255,203,107,.6);box-shadow:0 0 0 1px rgba(255,203,107,.25) inset}
.vs{font-size:10px;color:var(--muted);font-weight:900;letter-spacing:1px}
.turn{position:absolute;left:50%;transform:translateX(-50%);
  top:calc(52px + env(safe-area-inset-top));padding:6px 14px;border-radius:999px;
  background:rgba(8,14,20,.8);border:1px solid var(--line);font-size:11.5px;
  font-weight:800;letter-spacing:.5px;white-space:nowrap}
.turn.mine{border-color:rgba(255,203,107,.6);color:var(--gold)}
.power{position:absolute;right:10px;top:50%;transform:translateY(-50%);
  width:46px;height:56vh;max-height:340px;display:flex;flex-direction:column;
  align-items:center;gap:6px}
.track{flex:1;width:18px;border-radius:9px;background:rgba(8,14,20,.85);
  border:1px solid var(--line);position:relative;overflow:hidden;touch-action:none}
.track i{position:absolute;left:0;right:0;bottom:0;height:0%;
  background:linear-gradient(0deg,#57d68a,#ffcb6b 55%,#ff6b6b);border-radius:9px}
.pval{font-size:10.5px;font-weight:900;color:var(--gold)}
.hint{position:absolute;left:50%;transform:translateX(-50%);
  bottom:calc(12px + env(safe-area-inset-bottom));font-size:11.5px;color:var(--muted);
  background:rgba(8,14,20,.72);padding:6px 12px;border-radius:999px;border:1px solid var(--line);
  white-space:nowrap;max-width:92vw;overflow:hidden;text-overflow:ellipsis}

/* ---------- обучалка ---------- */
.tut{position:fixed;left:10px;right:10px;bottom:calc(10px + env(safe-area-inset-bottom));
  z-index:14;padding:13px 14px;border-radius:16px;background:rgba(9,16,24,.94);
  border:1px solid rgba(255,203,107,.35);display:none}
.tut.on{display:block}
.tut .t{font-size:13px;line-height:1.5;margin-bottom:10px}
.tut .b{display:flex;gap:8px}
.tut .b button{flex:1;padding:11px}

/* ---------- ожидание ---------- */
.wait{position:fixed;inset:0;z-index:16;display:none;place-items:center;
  background:rgba(4,8,13,.86);backdrop-filter:blur(3px)}
.wait.on{display:grid}
.waitbox{text-align:center;padding:24px;max-width:320px}
.waitbox b{font-size:17px;display:block;margin-bottom:6px}
.waitbox p{color:var(--muted);font-size:12.5px;margin:0 0 14px;line-height:1.5}
.code{font-size:30px;font-weight:900;letter-spacing:6px;color:var(--gold);margin-bottom:14px}
.spin{width:34px;height:34px;border-radius:50%;border:3px solid rgba(255,203,107,.2);
  border-top-color:var(--gold);margin:0 auto 14px;animation:sp 1s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}

/* ---------- итог ---------- */
.res{width:100%;max-width:440px;margin:auto;text-align:center}
.res .ttl{font-size:26px;font-weight:900;letter-spacing:2px;margin-bottom:6px}
.res .ttl.win{color:var(--gold)}
.res .ttl.lose{color:#ff8d8d}
.res .ttl.draw{color:var(--muted)}
.res .box{margin:14px 0;padding:16px;border-radius:18px;background:rgba(12,20,28,.9);
  border:1px solid var(--line);text-align:left;font-size:13px;line-height:1.75}
.res .box .l{display:flex;justify-content:space-between;gap:10px}
.res .box .l span{color:var(--muted)}
.res .box .l b{font-weight:900}
.res .plus{color:var(--green)}
.res .minus{color:#ff8d8d}
.res .b{display:flex;gap:8px;margin-top:6px}
.res .b button{flex:1;padding:14px}

/* ---------- поворот ---------- */
.rot{position:fixed;inset:0;z-index:60;display:none;place-items:center;
  background:linear-gradient(180deg,#0b1622,#05090f)}
.rot.on{display:grid}
.rotbox{text-align:center;padding:24px;max-width:330px}
.phone{width:66px;height:110px;border-radius:12px;border:3px solid var(--gold);
  margin:0 auto 20px;position:relative;animation:rot 2.2s ease-in-out infinite}
.phone:after{content:"";position:absolute;left:50%;bottom:6px;width:20px;height:3px;
  border-radius:2px;background:var(--gold);transform:translateX(-50%)}
@keyframes rot{0%,20%{transform:rotate(0)}55%,100%{transform:rotate(-90deg)}}
.rotbox b{display:block;font-size:17px;margin-bottom:8px}
.rotbox p{color:var(--muted);font-size:12.5px;line-height:1.5;margin:0 0 16px}
.rotbox button{width:100%;margin-top:6px}

/* ---------- настройки ---------- */
.setrow{display:flex;align-items:center;gap:12px;padding:14px;border-radius:14px;
  background:rgba(20,32,46,.9);border:1px solid var(--line);margin-bottom:8px}
.setrow .tx{flex:1;min-width:0}
.setrow .tx b{display:block;font-size:13px}
.setrow .tx span{font-size:11px;color:var(--muted)}
.sw{width:46px;height:26px;border-radius:999px;background:#243343;position:relative;
  transition:background .18s}
.sw.on{background:#2f9e57}
.sw:after{content:"";position:absolute;top:3px;left:3px;width:20px;height:20px;
  border-radius:50%;background:#eaf2ff;transition:left .18s}
.sw.on:after{left:23px}

/* ---------- тост ---------- */
#toast{position:fixed;left:50%;bottom:calc(80px + env(safe-area-inset-bottom));
  transform:translateX(-50%) translateY(20px);z-index:80;padding:10px 16px;
  border-radius:12px;background:rgba(180,40,40,.95);color:#fff;font-size:12.5px;
  font-weight:800;opacity:0;transition:opacity .2s,transform .2s;pointer-events:none;
  max-width:88vw;text-align:center}
#toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
@media (orientation:landscape){
  .topbar{left:8px;right:auto;top:8px;bottom:8px;flex-direction:column;
    align-items:stretch;width:116px;gap:6px}
  .topbar .ic{width:100%;height:34px}
  .topbar .vs{text-align:center;font-size:9px}
  .who{max-width:none;padding:5px 8px}
  .who b{max-width:none;font-size:11px}
  .turn{left:8px;right:auto;top:auto;bottom:52px;transform:none;width:116px;
    text-align:center;font-size:10px;padding:6px 4px;white-space:normal;line-height:1.35}
  .hint{bottom:8px;max-width:60vw}
  .power{right:8px;height:66vh;max-height:340px}
  .tut{left:128px;right:64px;bottom:10px}
  .tut .t{font-size:12.5px;margin-bottom:8px}
  .tut .b button{padding:9px}
}
</style>
</head>
<body>
<canvas id="cv"></canvas>

<div class="hud off" id="hud">
  <div class="topbar">
    <button class="ic" id="backbtn">&#8249;</button>
    <div class="who" id="p1box"><b id="p1n">Ты</b><span id="p1s">0 шаров</span></div>
    <div class="vs">VS</div>
    <div class="who" id="p2box"><b id="p2n">Бот</b><span id="p2s">0 шаров</span></div>
    <div class="grow"></div>
    <button class="ic" id="gearbtn">&#9881;</button>
  </div>
  <div class="turn" id="turnlbl">Твой ход</div>
  <div class="power">
    <div class="track" id="track"><i id="fill"></i></div>
    <div class="pval" id="pval">0%</div>
  </div>
  <div class="hint" id="hint">Веди пальцем по столу — прицел пойдёт за ним</div>
</div>

<div class="tut" id="tut">
  <div class="t" id="tuttext"></div>
  <div class="b">
    <button class="ghost" id="tutskip">Пропустить</button>
    <button class="primary" id="tutnext">Дальше</button>
  </div>
</div>

<div class="wait" id="wait">
  <div class="waitbox">
    <div class="spin"></div>
    <b>Ждём соперника</b>
    <p>Стол виден всем в списке. Как только кто-то сядет — начнём.</p>
    <div class="code" id="waitcode">0000</div>
    <button class="ghost" id="cancelwait">Отменить и вернуть ставку</button>
  </div>
</div>

<div class="screen" id="menu">
  <div class="mhead">
    <div>
      <h1>БИЛЬЯРД</h1>
      <p class="sub">девятка · партия против банка</p>
    </div>
    <div class="row">
      <div class="chip"><span>&#9733;</span><b id="mypoints">0</b></div>
      <div class="chip g"><span>&#9670;</span><b id="mygems">0</b></div>
    </div>
  </div>
  <div class="hero">
    <div class="big"><span class="nine">9</span>ДЕВЯТКА</div>
    <div class="tag">Кто забил девятку — тот и забрал банк. За каждый забитый шар капает
      11,1% ставки, победа возвращает ставку вдвойне.</div>
  </div>
  <div class="menu-list">
    <button class="mi gold" id="tutbtn">
      <div class="ico">&#127891;</div>
      <div class="tx"><b>Обучалка</b><span>бесплатный стол, бот подскажет</span></div>
      <div class="ar">&#8250;</div>
    </button>
    <button class="mi" id="botbtn">
      <div class="ico">&#129302;</div>
      <div class="tx"><b>Играть с ботом</b><span>четыре сложности, ставка любая</span></div>
      <div class="ar">&#8250;</div>
    </button>
    <button class="mi" id="pvpbtn">
      <div class="ico">&#128101;</div>
      <div class="tx"><b>Стол на двоих</b><span>создай — и жди, кто сядет</span></div>
      <div class="ar">&#8250;</div>
    </button>
    <button class="mi" id="setbtn">
      <div class="ico">&#9881;</div>
      <div class="tx"><b>Настройки</b><span>поворот экрана и правила</span></div>
      <div class="ar">&#8250;</div>
    </button>
  </div>
</div>

<div class="screen off" id="betscr">
  <div class="sheet">
    <div class="sheet-h">
      <button class="ic" id="betback">&#8249;</button>
      <b id="bettitle">Ставка</b>
    </div>
    <div class="tabs" id="curtabs"></div>
    <div id="betbody"></div>
    <div class="lvlt" id="lvltitle">Сложность бота</div>
    <div class="lvl" id="lvlbody"></div>
    <div class="calc" id="calc"></div>
    <button class="primary go" id="startbtn">Начать партию</button>
  </div>
</div>

<div class="screen off" id="roomscr">
  <div class="sheet">
    <div class="sheet-h">
      <button class="ic" id="roomback">&#8249;</button>
      <b>Столы на двоих</b>
    </div>
    <button class="primary go" id="newroom">Создать свой стол</button>
    <div class="lvlt">Открытые столы</div>
    <div class="rooms" id="roomslist"></div>
  </div>
</div>

<div class="screen off" id="resscr">
  <div class="res">
    <div class="ttl" id="restitle">Победа</div>
    <p class="sub" id="ressub">партия закончена</p>
    <div class="box" id="resbody"></div>
    <div class="b">
      <button class="ghost" id="resmenu">В меню</button>
      <button class="primary" id="resagain">Ещё партия</button>
    </div>
  </div>
</div>

<div class="screen off" id="setscr">
  <div class="sheet">
    <div class="sheet-h">
      <button class="ic" id="setback">&#8249;</button>
      <b>Настройки</b>
    </div>
    <div class="setrow">
      <div class="tx"><b>Спрашивать про поворот</b><span>просить положить телефон боком</span></div>
      <div class="sw on" id="swland"></div>
    </div>
    <div class="setrow">
      <div class="tx"><b>Показывать подсказки</b><span>линия прицела и гость шара</span></div>
      <div class="sw on" id="swaim"></div>
    </div>
    <div class="calc" id="rules"></div>
    <button class="ghost go" id="resettut">Пройти обучалку заново</button>
  </div>
</div>

<div class="rot" id="rotate">
  <div class="rotbox">
    <div class="phone"></div>
    <b>Переверни телефон</b>
    <p>Так видно весь стол и удобнее целиться. Если не хочется — можно играть
      и в вертикали.</p>
    <button class="primary" id="rotok">Уже перевернул</button>
    <button class="ghost" id="rotoff">Играть в вертикали</button>
  </div>
</div>

<div id="toast"></div>

<script>
"use strict";
/* ===================================================================== *
 *  Бильярд: клиент. Физику не считаем — проигрываем кадры с сервера.
 * ===================================================================== */

var tg = (window.Telegram && window.Telegram.WebApp) ? window.Telegram.WebApp : null;
var INIT = "";
if (tg){
  INIT = tg.initData || "";
  try { tg.ready(); tg.expand(); } catch(e){}
}

/* ------------------------------ утилиты ------------------------------ */
function $(id){ return document.getElementById(id); }
function clamp(v, a, b){ return v < a ? a : (v > b ? b : v); }
function fmt(n){
  n = Math.round(Number(n) || 0);
  var s = String(Math.abs(n)), out = "", k = 0;
  for (var i = s.length - 1; i >= 0; i--){
    out = s.charAt(i) + out;
    k++;
    if (k % 3 === 0 && i > 0) out = " " + out;
  }
  return (n < 0 ? "-" : "") + out;
}
function pct(v){ return Math.round(v * 100) + "%"; }
var toastTimer = 0;
function toast(text){
  var el = $("toast");
  el.textContent = String(text || "Ошибка");
  el.classList.add("on");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(function(){ el.classList.remove("on"); }, 2600);
}

/* ------------------------------- API -------------------------------- */
function api(path, body){
  return fetch(path, {
    method: "POST",
    headers: {"Content-Type": "application/json", "X-Telegram-Init-Data": INIT},
    body: JSON.stringify(body || {})
  }).then(function(r){
    return r.json().catch(function(){ return {}; }).then(function(data){
      if (!r.ok || (data && data.error)){
        throw new Error((data && data.error) || ("Ошибка " + r.status));
      }
      return data || {};
    });
  });
}

/* ------------------------------ состояние ---------------------------- */
var CFG = {
  w: 2.2, h: 1.1, br: 0.028, pr: 0.056,
  pockets: [[-1.1,-0.55],[-1.1,0.55],[1.1,-0.55],[1.1,0.55],[0,-0.55],[0,0.55]],
  levels: [{id:"easy",title:"Лёгкий",card:0.05},{id:"normal",title:"Обычный",card:0.25},
           {id:"hard",title:"Сложный",card:0.5},{id:"expert",title:"Эксперт",card:1}],
  cur: {points:{min:100,max:100000,mult:2,share:1/9,loss:0.5},
        gems:{min:5,max:100,mult:1.5,share:1/12,loss:0}},
  maxShots: 40
};

var S = {
  screen: "menu",
  room: null,
  balls: [],
  aim: 0,
  power: 0,
  busy: false,
  since: 0,
  points: 0,
  gems: 0,
  cards: [],
  bet: {cur:"points", amount:100, card:"", level:"normal", mode:"bot"},
  last: null,
  tutStep: -1,
  poll: 0
};

var LS = {
  land: "bl_land",
  aim: "bl_aim",
  tut: "bl_tut"
};
function lsGet(k, def){
  try { var v = localStorage.getItem(k); return v === null ? def : v; } catch(e){ return def; }
}
function lsSet(k, v){ try { localStorage.setItem(k, String(v)); } catch(e){} }

/* ------------------------------- экраны ------------------------------ */
function show(name){
  S.screen = name;
  var list = ["menu","betscr","roomscr","resscr","setscr"];
  for (var i = 0; i < list.length; i++){
    var el = $(list[i]);
    if (el) el.classList.toggle("off", list[i] !== name);
  }
  var inGame = (name === "game");
  $("hud").classList.toggle("off", !inGame);
  if (!inGame) $("tut").classList.remove("on");
  if (name === "roomscr") loadRooms();
  if (name === "menu") refreshMenu();
}

/* -------------------------------- меню ------------------------------- */
function refreshMenu(){
  $("mypoints").textContent = fmt(S.points);
  $("mygems").textContent = fmt(S.gems);
}

function loadState(silent){
  return api("/api/billiards/state", {since: -1}).then(function(data){
    if (data.config) applyConfig(data.config);
    S.points = data.points || 0;
    S.gems = data.gems || 0;
    refreshMenu();
    // silent — только обновить баланс, не трогая экран (после партии)
    if (!silent && data.room){
      resumeRoom(data.room);
    }
    return data;
  }).catch(function(e){ if (!silent) toast(e.message); });
}

function applyConfig(cfg){
  if (!cfg) return;
  if (cfg.table){
    CFG.w = cfg.table.w; CFG.h = cfg.table.h;
    CFG.br = cfg.table.ball_r; CFG.pr = cfg.table.pocket_r;
    CFG.pockets = cfg.table.pockets;
  }
  if (cfg.max_shots) CFG.maxShots = cfg.max_shots;
  if (cfg.currencies){
    for (var i = 0; i < cfg.currencies.length; i++){
      var c = cfg.currencies[i];
      CFG.cur[c.id] = {min:c.min_bet, max:c.max_bet, mult:c.win_mult,
                       share:c.ball_share, loss:c.loss_share};
    }
  }
  if (cfg.levels){
    CFG.levels = [];
    for (var j = 0; j < cfg.levels.length; j++){
      CFG.levels.push({id:cfg.levels[j].id, title:cfg.levels[j].title,
                       card:cfg.levels[j].card});
    }
  }
}

function resumeRoom(room){
  S.room = room;
  S.since = room.shot_id || 0;
  syncBalls(room.balls);
  show("game");
  updateHud();
  if (room.status === "wait") showWait(room);
  else if (room.status === "done") showResult(room);
  else if (room.kind === "pvp") startPoll();
}

/* ------------------------------- ставка ------------------------------ */
function openBet(mode){
  S.bet.mode = mode;
  $("bettitle").textContent = mode === "pvp" ? "Стол на двоих" : "Партия с ботом";
  $("lvltitle").classList.toggle("off", mode !== "bot");
  $("lvlbody").classList.toggle("off", mode !== "bot");
  if (mode === "pvp") $("lvlbody").classList.add("off");
  renderBet();
  show("betscr");
}

function renderBet(){
  var cur = S.bet.cur;
  var tabs = $("curtabs");
  var html = "";
  var names = [["points","Очки"],["gems","Гемы"],["card","Карта"]];
  for (var i = 0; i < names.length; i++){
    html += '<button data-cur="' + names[i][0] + '"' +
            (cur === names[i][0] ? ' class="on"' : "") + '>' + names[i][1] + '</button>';
  }
  tabs.innerHTML = html;
  tabs.querySelectorAll("button").forEach(function(b){
    b.onclick = function(){ S.bet.cur = b.getAttribute("data-cur"); renderBet(); };
  });

  var body = $("betbody");
  if (cur === "card") body.innerHTML = renderCards();
  else body.innerHTML = renderAmount();

  if (cur === "card") wireCards(); else wireAmount();

  $("lvlbody").innerHTML = CFG.levels.map(function(l){
    return '<button data-lvl="' + l.id + '"' + (S.bet.level === l.id ? ' class="on"' : "") +
           '>' + l.title + '<i>карта ×2: ' + pct(l.card) + '</i></button>';
  }).join("");
  $("lvlbody").querySelectorAll("button").forEach(function(b){
    b.onclick = function(){ S.bet.level = b.getAttribute("data-lvl"); renderBet(); };
  });

  $("calc").innerHTML = calcText();
}

function renderAmount(){
  var c = CFG.cur[S.bet.cur] || CFG.cur.points;
  var amount = clamp(S.bet.amount, c.min, c.max);
  S.bet.amount = amount;
  var presets = [c.min, c.min * 5, Math.round(c.max / 5), Math.round(c.max / 2)];
  var html = '<div class="amt">' +
    '<button data-step="-1">&#8722;</button>' +
    '<input id="amt" inputmode="numeric" value="' + amount + '">' +
    '<button data-step="1">+</button></div><div class="presets">';
  for (var i = 0; i < presets.length; i++){
    var v = clamp(Math.round(presets[i]), c.min, c.max);
    html += '<button data-set="' + v + '">' + fmt(v) + '</button>';
  }
  html += '</div>';
  return html;
}

function wireAmount(){
  var c = CFG.cur[S.bet.cur] || CFG.cur.points;
  var input = $("amt");
  if (input){
    input.oninput = function(){
      var v = parseInt(String(input.value).replace(/[^0-9]/g, ""), 10);
      if (!isNaN(v)) S.bet.amount = clamp(v, 0, c.max);
    };
    input.onblur = function(){ S.bet.amount = clamp(S.bet.amount || c.min, c.min, c.max); };
  }
  $("betbody").querySelectorAll("[data-step]").forEach(function(b){
    b.onclick = function(){
      var step = Math.round(c.max / 20) || 1;
      S.bet.amount = clamp(S.bet.amount + step * Number(b.getAttribute("data-step")),
                           c.min, c.max);
      renderBet();
    };
  });
  $("betbody").querySelectorAll("[data-set]").forEach(function(b){
    b.onclick = function(){
      S.bet.amount = Number(b.getAttribute("data-set"));
      renderBet();
    };
  });
}

function renderCards(){
  if (!S.cards.length){
    return '<div class="empty">Карт нет — сходи в кейсы или на рынок.</div>';
  }
  var html = '<div class="cards">';
  for (var i = 0; i < S.cards.length; i++){
    var card = S.cards[i];
    html += '<button class="cardrow' + (S.bet.card === card.card_id ? " on" : "") +
            '" data-card="' + card.card_id + '">' +
            '<span class="rbadge"></span><span><b>' + card.name + '</b>' +
            '<span>' + card.rarity + ' · ×' + card.count + '</span></span>' +
            '<span class="val">' + fmt(card.value) + '</span></button>';
  }
  html += '</div>';
  return html;
}

function wireCards(){
  $("betbody").querySelectorAll("[data-card]").forEach(function(b){
    b.onclick = function(){
      S.bet.card = b.getAttribute("data-card");
      renderBet();
    };
  });
}

function calcText(){
  var cur = S.bet.cur;
  var lvl = null;
  for (var i = 0; i < CFG.levels.length; i++){
    if (CFG.levels[i].id === S.bet.level) lvl = CFG.levels[i];
  }
  if (cur === "card"){
    var card = null;
    for (var j = 0; j < S.cards.length; j++){
      if (S.cards[j].card_id === S.bet.card) card = S.cards[j];
    }
    var chance = (lvl ? lvl.card : 0.25) * rarityFactor(card ? card.rarity : "rare");
    return 'Победа: с шансом <b>' + pct(chance) + '</b> карта вернётся двумя копиями, ' +
           'иначе сгорит и останется <b>' + (card ? fmt(Math.round(card.value * 0.25)) : 0) +
           '</b> очков утешительных. Проигрыш — карта сгорает.';
  }
  var c = CFG.cur[cur] || CFG.cur.points;
  var bet = S.bet.amount;
  var win = Math.round(bet * c.mult) + Math.round(bet * c.share * 9);
  var half = Math.round(Math.round(bet * c.share * 9) * c.loss);
  return 'За каждый забитый шар: <b>' + fmt(Math.round(bet * c.share)) + '</b>. ' +
         'Победа: <b class="g">+' + fmt(win) + '</b> (ставка ×' + c.mult + ' и все шары). ' +
         'Проигрыш: <b>' + (half ? "+" + fmt(half) : "0") + '</b>.';
}

var RARITY = {rare:1, superrare:0.9, epic:0.8, mythic:0.65, legendary:0.5,
              secret:0.35, ultimate:0.2, ultra:0.1};
function rarityFactor(r){ return RARITY[r] === undefined ? 0.5 : RARITY[r]; }

function loadCards(){
  return api("/api/billiards/cards", {}).then(function(data){
    S.cards = data.cards || [];
    if (!S.bet.card && S.cards.length) S.bet.card = S.cards[0].card_id;
  }).catch(function(e){ toast(e.message); });
}

/* ------------------------------- столы ------------------------------- */
function loadRooms(){
  return api("/api/billiards/state", {since: -1}).then(function(data){
    if (data.config) applyConfig(data.config);
    S.points = data.points || 0;
    S.gems = data.gems || 0;
    var list = data.rooms || [];
    var el = $("roomslist");
    if (!list.length){
      el.innerHTML = '<div class="empty">Пока никто не сел за стол. Создай свой — ' +
                     'его увидят все.</div>';
      return;
    }
    el.innerHTML = list.map(function(r){
      var what = r.bet_kind === "card"
        ? ("карта · " + fmt(r.card_value))
        : (fmt(r.bet) + (r.bet_kind === "gems" ? " гемов" : " очков"));
      return '<div class="roomrow"><div class="grow"><b>' + r.host + '</b>' +
             '<span>ставка: ' + what + '</span></div>' +
             '<button class="primary" data-join="' + r.id + '">Сесть</button></div>';
    }).join("");
    el.querySelectorAll("[data-join]").forEach(function(b){
      b.onclick = function(){ joinRoom(Number(b.getAttribute("data-join"))); };
    });
  }).catch(function(e){ toast(e.message); });
}

function joinRoom(id){
  var cur = S.bet.cur === "card" ? "points" : S.bet.cur;
  var c = CFG.cur[cur] || CFG.cur.points;
  var body = {room_id: id, currency: cur, bet: clamp(S.bet.amount, c.min, c.max)};
  S.busy = true;
  api("/api/billiards/join", body).then(function(data){
    S.busy = false;
    S.room = data.room;
    S.since = data.room.shot_id || 0;
    syncBalls(data.room.balls);
    show("game");
    updateHud();
    startPoll();
  }).catch(function(e){ S.busy = false; toast(e.message); });
}

/* ------------------------------- партия ------------------------------ */
function startMatch(){
  if (S.busy) return;
  var cur = S.bet.cur;
  var body = {mode: S.bet.mode, level: S.bet.level, currency: cur};
  if (cur === "card"){
    if (!S.bet.card){ toast("Выбери карту"); return; }
    body.card_id = S.bet.card;
  } else {
    var c = CFG.cur[cur] || CFG.cur.points;
    body.bet = clamp(S.bet.amount || c.min, c.min, c.max);
  }
  S.busy = true;
  api("/api/billiards/start", body).then(function(data){
    S.busy = false;
    S.room = data.room;
    S.since = data.room.shot_id || 0;
    S.last = body;
    syncBalls(data.room.balls);
    S.aim = 0;
    S.power = 0;
    updatePower();
    show("game");
    updateHud();
    if (data.room.status === "wait") showWait(data.room);
    else if (data.room.kind === "pvp") startPoll();
    loadState();
  }).catch(function(e){ S.busy = false; toast(e.message); });
}

function syncBalls(list){
  S.balls = (list || []).map(function(b){
    return {n: b[0], x: b[1], y: b[2], potted: !!b[3]};
  });
}

function cueBall(){
  for (var i = 0; i < S.balls.length; i++) if (S.balls[i].n === 0) return S.balls[i];
  return null;
}

function canAim(){
  return S.screen === "game" && !S.busy && S.room && S.room.status === "play" &&
         S.room.my_turn;
}

function updateHud(){
  var room = S.room;
  if (!room) return;
  var seats = room.seats || [];
  var me = seats[room.my_seat] || seats[0] || {name:"Ты", potted:0};
  var other = null;
  for (var i = 0; i < seats.length; i++) if (i !== room.my_seat) other = seats[i];
  $("p1n").textContent = me.name;
  $("p1s").textContent = me.potted + " шаров";
  $("p2n").textContent = other ? other.name : "—";
  $("p2s").textContent = other ? (other.potted + " шаров") : "";
  $("p1box").classList.toggle("on", !!room.my_turn);
  $("p2box").classList.toggle("on", room.status === "play" && !room.my_turn);
  var lbl = $("turnlbl");
  if (room.status === "done"){
    lbl.textContent = "Партия закончена";
    lbl.classList.remove("mine");
  } else if (room.status === "wait"){
    lbl.textContent = "Ждём соперника";
    lbl.classList.remove("mine");
  } else if (room.my_turn){
    lbl.textContent = "Твой ход · удар " + (Math.floor(room.shots / 2) + 1);
    lbl.classList.add("mine");
  } else {
    lbl.textContent = "Ход соперника";
    lbl.classList.remove("mine");
  }
  $("hint").textContent = room.my_turn
    ? "Веди пальцем по столу — прицел. Сила — ползунок справа"
    : "Смотри, как бьёт соперник";
}

function startPoll(){
  stopPoll();
  S.poll = setInterval(pollRoom, 1500);
}
function stopPoll(){
  if (S.poll){ clearInterval(S.poll); S.poll = 0; }
}

function pollRoom(){
  if (!S.room || S.screen !== "game" || S.busy) return;
  api("/api/billiards/state", {since: S.since}).then(function(data){
    var room = data.room;
    if (!room){
      stopPoll();
      S.room = null;
      show("menu");
      toast("Стол закрылся");
      return;
    }
    if (room.status === "wait"){ S.room = room; updateHud(); return; }
    if (room.last && room.last.id > S.since){
      var shot = room.last;
      S.since = room.last.id;
      S.busy = true;
      animate(shot).then(function(){
        syncBalls(room.balls);
        S.busy = false;
        S.room = room;
        S.since = room.shot_id || S.since;
        updateHud();
        if (room.status === "done") showResult(room);
      });
      return;
    }
    S.room = room;
    S.since = room.shot_id || S.since;
    updateHud();
    if (room.status === "done") showResult(room);
  }).catch(function(){});
}

function showWait(room){
  $("waitcode").textContent = String(room.id);
  $("wait").classList.add("on");
  if (room.kind === "pvp") startPoll();
}
function hideWait(){ $("wait").classList.remove("on"); }

/* ------------------------------ стрельба ----------------------------- */
function shoot(angle, power){
  if (!canAim() || S.busy) return;
  S.busy = true;
  S.power = 0;
  updatePower();
  api("/api/billiards/shot", {angle: angle, power: power}).then(function(data){
    var shots = data.shots || [];
    var chain = Promise.resolve();
    shots.forEach(function(shot){
      chain = chain.then(function(){ return animate(shot); });
    });
    return chain.then(function(){
      S.busy = false;
      S.room = data.room;
      S.since = data.room.shot_id || 0;
      syncBalls(data.room.balls);
      updateHud();
      if (data.room.kind === "tutorial") tutorialAfter(data.room);
      if (data.room.status === "done"){
        showResult(data.room);
        loadState(true);      // обновить баланс после выплаты
      }
    });
  }).catch(function(e){
    S.busy = false;
    toast(e.message);
  });
}

function animate(shot){
  return new Promise(function(resolve){
    var frames = shot.frames || [];
    if (!frames.length){ resolve(); return; }
    var total = shot.seconds || frames.length / 30;
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    var done = false;
    var guard = 0;

    function finish(){
      if (done) return;
      done = true;
      if (guard) clearTimeout(guard);
      applyFrame(frames[frames.length - 1]);
      if (shot.final) applyFinal(shot);
      resolve();
    }

    function step(){
      if (done) return;
      var now = (window.performance && performance.now) ? performance.now() : Date.now();
      var el = now - t0;
      var idx = Math.floor((el / 1000) / (total / frames.length));
      if (idx >= frames.length) idx = frames.length - 1;
      if (idx < 0) idx = 0;
      applyFrame(frames[idx]);
      if (el / 1000 >= total){ finish(); return; }
      requestAnimationFrame(step);
    }

    // страховка: если кадры не идут (фон, троттлинг), партия не должна висеть
    guard = setTimeout(finish, (total + 1.2) * 1000);
    requestAnimationFrame(step);
  });
}

function applyFrame(frame){
  for (var i = 0; i < frame.length && i < S.balls.length; i++){
    S.balls[i].x = frame[i][0];
    S.balls[i].y = frame[i][1];
  }
}

function applyFinal(shot){
  var final = shot.final || [];
  for (var i = 0; i < final.length && i < S.balls.length; i++){
    S.balls[i].x = final[i][0];
    S.balls[i].y = final[i][1];
  }
  var potted = shot.potted || [];
  for (var j = 0; j < S.balls.length; j++){
    if (potted.indexOf(S.balls[j].n) >= 0) S.balls[j].potted = true;
  }
}

/* ------------------------------- итог -------------------------------- */
function showResult(room){
  stopPoll();
  hideWait();
  var seats = room.seats || [];
  var mine = seats[room.my_seat] || seats[0];
  var won = room.winner === room.my_seat;
  var draw = room.winner === -2;
  var title = $("restitle");
  title.textContent = draw ? "Ничья" : (won ? "Победа" : "Поражение");
  title.className = "ttl " + (draw ? "draw" : (won ? "win" : "lose"));

  var sub = "партия закончена";
  if (room.kind === "tutorial") sub = "обучалка пройдена";
  else if (room.winner >= 0 && seats[room.winner]) sub = seats[room.winner].name + " забрал девятку";
  $("ressub").textContent = sub;

  var lines = [];
  lines.push('<div class="l"><span>Забито шаров</span><b>' + (mine ? mine.potted : 0) +
             '</b></div>');
  if (mine && mine.bet_kind === "card"){
    if (mine.outcome === "double"){
      lines.push('<div class="l"><span>Карта</span><b class="plus">×2 — две копии</b></div>');
    } else if (mine.payout > 0){
      lines.push('<div class="l"><span>Карта сгорела</span><b class="plus">+' +
                 fmt(mine.payout) + ' очков</b></div>');
    } else if (mine.outcome === "refund"){
      lines.push('<div class="l"><span>Карта</span><b>вернулась</b></div>');
    } else {
      lines.push('<div class="l"><span>Карта</span><b class="minus">сгорела</b></div>');
    }
  } else if (mine && mine.bet_kind !== "none"){
    var net = (mine.payout || 0) - (mine.bet || 0);
    lines.push('<div class="l"><span>Ставка</span><b>' + fmt(mine.bet) +
               (mine.bet_kind === "gems" ? " гемов" : " очков") + '</b></div>');
    lines.push('<div class="l"><span>Выплата</span><b>' + fmt(mine.payout || 0) + '</b></div>');
    lines.push('<div class="l"><span>Итог</span><b class="' + (net >= 0 ? "plus" : "minus") +
               '">' + (net >= 0 ? "+" : "") + fmt(net) + '</b></div>');
  }
  if (room.kind !== "tutorial"){
    lines.push('<div class="l"><span>Ударов в партии</span><b>' + (room.shots || 0) + '</b></div>');
  }
  $("resbody").innerHTML = lines.join("");

  var again = $("resagain");
  if (room.kind === "tutorial"){
    again.textContent = "Ещё раз";
  } else {
    again.textContent = "Ещё партия";
  }
  show("resscr");
}

/* ------------------------------ обучалка ----------------------------- */
var TUT_STEPS = [
  {t:"Это биток. Веди пальцем по столу — прицел пойдёт за пальцем, а линия покажет, куда полетит шар.", k:"aim"},
  {t:"Сила — ползунок справа. Веди вверх и отпусти: чем выше, тем сильнее удар.", k:"power"},
  {t:"Забей шар в лузу. За каждый забитый капает 11,1% ставки — даже если партию проиграешь.", k:"pot"},
  {t:"Девятка решает всё: кто её забил, тот и забрал банк. Доведи её до лузы.", k:"nine"},
  {t:"Всё, ты готов. В настоящей партии то же самое, только на деньги.", k:"end"}
];

function tutorialStart(){
  hideWait();
  api("/api/billiards/tutorial", {}).then(function(data){
    S.room = data.room;
    S.since = 0;
    S.tutStep = 0;
    syncBalls(data.room.balls);
    S.aim = 0;
    show("game");
    updateHud();
    renderTut();
  }).catch(function(e){ toast(e.message); });
}

function renderTut(){
  var step = TUT_STEPS[S.tutStep];
  layout();
  if (!step){ $("tut").classList.remove("on"); return; }
  $("tut").classList.add("on");
  $("tuttext").textContent = step.t;
  $("tutnext").textContent = step.k === "end" ? "Погнали" : "Дальше";
  $("tutskip").textContent = step.k === "end" ? "В меню" : "Пропустить";
}

function tutorialAfter(room){
  var step = TUT_STEPS[S.tutStep];
  if (!step) return;
  var mine = room.seats[room.my_seat] || {potted:0};
  var nineDown = false;
  for (var i = 0; i < (room.balls || []).length; i++){
    if (room.balls[i][0] === 9 && room.balls[i][3]) nineDown = true;
  }
  var next = S.tutStep;
  if (step.k === "aim" || step.k === "power") next = 2;
  else if (step.k === "pot" && mine.potted > 0) next = 3;
  else if (step.k === "nine" && nineDown) next = 4;
  if (next !== S.tutStep){
    S.tutStep = next;
    renderTut();
  }
  if (room.status === "done" && S.tutStep < 4){
    setTimeout(function(){
      if (S.screen !== "game" || !S.room || S.room.kind !== "tutorial") return;
      api("/api/billiards/leave", {}).then(function(){ tutorialStart(); });
    }, 900);
  }
}

function tutorialNext(){
  var step = TUT_STEPS[S.tutStep];
  if (!step) return;
  if (step.k === "end"){
    lsSet(LS.tut, "1");
    api("/api/billiards/leave", {}).then(function(){ S.room = null; show("menu"); });
    return;
  }
  S.tutStep = Math.min(TUT_STEPS.length - 1, S.tutStep + 1);
  renderTut();
}

/* ------------------------------- настройки --------------------------- */
function openSet(){
  $("swland").classList.toggle("on", lsGet(LS.land, "1") === "1");
  $("swaim").classList.toggle("on", lsGet(LS.aim, "1") === "1");
  $("rules").innerHTML =
    'Правила: девять шаров, бьют по очереди. Победа — <b>ставка ×2</b> плюс шары. ' +
    'Проигрыш очками — половина от забитого. Гемы: <b>×1,5</b> и без возврата за шары, ' +
    'иначе экономика лопнет. Карта: победа с броском возвращает две копии, ' +
    'иначе сгорает и даёт четверть цены очками.';
  show("setscr");
}

/* ------------------------------ поворот ------------------------------ */
function needRotate(){
  if (lsGet(LS.land, "1") !== "1") return false;
  var w = window.innerWidth || 0, h = window.innerHeight || 0;
  return h > w;
}
function checkRotate(){
  var el = $("rotate");
  if (!el) return;
  el.classList.toggle("on", needRotate());
  if (needRotate() && tg && tg.isVersionAtLeast && tg.isVersionAtLeast("8.0")){
    try { if (tg.requestFullscreen) tg.requestFullscreen(); } catch(e){}
  }
}

/* ------------------------------ канвас ------------------------------- */
var cv = $("cv");
var ctx = cv.getContext("2d");
var W = 0, H = 0, DPR = 1;
var view = {sc: 100, ox: 0, oy: 0};

function resize(){
  DPR = Math.min(2, window.devicePixelRatio || 1);
  W = cv.clientWidth || window.innerWidth || 360;
  H = cv.clientHeight || window.innerHeight || 640;
  cv.width = Math.round(W * DPR);
  cv.height = Math.round(H * DPR);
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  layout();
}

function layout(){
  var land = W / H > 1.55;
  var tut = S.tutStep >= 0 ? 104 : 0;     // место под подсказку обучалки
  var sc;
  if (land){
    // слева колонка игроков, справа ползунок силы — стол в середине
    var left = 132, right = 62, top = 10, bottom = 36 + tut;
    sc = Math.min((W - left - right) / (CFG.w + 0.11),
                  (H - top - bottom) / (CFG.h + 0.11));
    view.sc = sc;
    view.ox = left + ((W - left - right) - CFG.w * sc) / 2;
    view.oy = top + ((H - top - bottom) - CFG.h * sc) / 2;
    return;
  }
  var pad = Math.max(14, Math.min(26, Math.min(W, H) * 0.05));
  var top2 = 92, bottom2 = 40 + tut, right2 = 48;
  sc = Math.min((W - pad * 2 - right2) / (CFG.w + 0.11),
                (H - top2 - bottom2) / (CFG.h + 0.11));
  view.sc = sc;
  view.ox = pad + ((W - pad * 2 - right2) - CFG.w * sc) / 2;
  var free = (H - top2 - bottom2) - CFG.h * sc;
  view.oy = top2 + Math.max(0, free / 2);
}

function toPx(x, y){
  return [view.ox + (x + CFG.w / 2) * view.sc, view.oy + (y + CFG.h / 2) * view.sc];
}
function toM(px, py){
  return [(px - view.ox) / view.sc - CFG.w / 2, (py - view.oy) / view.sc - CFG.h / 2];
}

function rrect(x, y, w, h, r){
  var rr = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.lineTo(x + w - rr, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
  ctx.lineTo(x + w, y + h - rr);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
  ctx.lineTo(x + rr, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
  ctx.lineTo(x, y + rr);
  ctx.quadraticCurveTo(x, y, x + rr, y);
  ctx.closePath();
}

var BALL_COLOR = {1:"#f2c14e",2:"#2f6fe0",3:"#d94336",4:"#7a4bd6",5:"#ef8b2c",
                  6:"#2f9e57",7:"#8a4a2b",8:"#15181d",9:"#f2c14e"};

function nearPocket(x, y){
  for (var i = 0; i < CFG.pockets.length; i++){
    var dx = x - CFG.pockets[i][0], dy = y - CFG.pockets[i][1];
    if (Math.sqrt(dx * dx + dy * dy) < CFG.pr * 0.92) return true;
  }
  return false;
}

function drawTable(){
  var sc = view.sc;
  var p0 = toPx(-CFG.w / 2, -CFG.h / 2);
  var p1 = toPx(CFG.w / 2, CFG.h / 2);
  var x0 = p0[0], y0 = p0[1], x1 = p1[0], y1 = p1[1];
  var rail = Math.max(9, sc * 0.055);

  ctx.save();
  ctx.shadowColor = "rgba(0,0,0,.7)";
  ctx.shadowBlur = 26;
  ctx.shadowOffsetY = 12;
  rrect(x0 - rail, y0 - rail, (x1 - x0) + rail * 2, (y1 - y0) + rail * 2, rail * 0.8);
  ctx.fillStyle = "#1b120b";
  ctx.fill();
  ctx.restore();

  var wood = ctx.createLinearGradient(x0, y0 - rail, x0, y1 + rail);
  wood.addColorStop(0, "#6b4526");
  wood.addColorStop(0.35, "#4a2d18");
  wood.addColorStop(0.62, "#3a2312");
  wood.addColorStop(1, "#25150a");
  rrect(x0 - rail, y0 - rail, (x1 - x0) + rail * 2, (y1 - y0) + rail * 2, rail * 0.8);
  ctx.fillStyle = wood;
  ctx.fill();
  ctx.strokeStyle = "rgba(255,205,140,.18)";
  ctx.lineWidth = 1.2;
  ctx.stroke();

  var felt = ctx.createLinearGradient(x0, y0, x1, y1);
  felt.addColorStop(0, "#1f7f52");
  felt.addColorStop(0.45, "#1a6b46");
  felt.addColorStop(1, "#135436");
  ctx.fillStyle = felt;
  rrect(x0 - 2, y0 - 2, (x1 - x0) + 4, (y1 - y0) + 4, 5);
  ctx.fill();

  var vig = ctx.createRadialGradient((x0 + x1) / 2, (y0 + y1) / 2, sc * 0.2,
                                     (x0 + x1) / 2, (y0 + y1) / 2, sc * 1.15);
  vig.addColorStop(0, "rgba(255,255,255,.06)");
  vig.addColorStop(0.6, "rgba(0,0,0,0)");
  vig.addColorStop(1, "rgba(0,0,0,.35)");
  ctx.fillStyle = vig;
  ctx.fillRect(x0, y0, x1 - x0, y1 - y0);

  drawDiamonds(x0, y0, x1, y1, rail);
  drawPockets();
}

function drawDiamonds(x0, y0, x1, y1, rail){
  ctx.fillStyle = "rgba(255,225,180,.5)";
  var i, t, px, py;
  for (i = 1; i <= 7; i++){
    if (i === 4) continue;
    t = i / 8;
    px = x0 + (x1 - x0) * t;
    ctx.beginPath(); ctx.arc(px, y0 - rail * 0.5, 1.6, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(px, y1 + rail * 0.5, 1.6, 0, Math.PI * 2); ctx.fill();
  }
  for (i = 1; i <= 3; i++){
    t = i / 4;
    py = y0 + (y1 - y0) * t;
    ctx.beginPath(); ctx.arc(x0 - rail * 0.5, py, 1.6, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(x1 + rail * 0.5, py, 1.6, 0, Math.PI * 2); ctx.fill();
  }
}

function drawPockets(){
  var r = CFG.pr * view.sc * 1.45;
  for (var i = 0; i < CFG.pockets.length; i++){
    var p = toPx(CFG.pockets[i][0], CFG.pockets[i][1]);
    var g = ctx.createRadialGradient(p[0], p[1], r * 0.15, p[0], p[1], r);
    g.addColorStop(0, "#000000");
    g.addColorStop(0.72, "#05080b");
    g.addColorStop(1, "rgba(4,8,10,.15)");
    ctx.beginPath();
    ctx.arc(p[0], p[1], r, 0, Math.PI * 2);
    ctx.fillStyle = g;
    ctx.fill();
    ctx.beginPath();
    ctx.arc(p[0], p[1], r * 0.98, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(255,205,140,.16)";
    ctx.lineWidth = 1.4;
    ctx.stroke();
  }
}

function drawBall(ball){
  var r = CFG.br * view.sc;
  var p = toPx(ball.x, ball.y);
  var px = p[0], py = p[1];
  ctx.beginPath();
  ctx.ellipse(px, py + r * 0.7, r * 0.95, r * 0.42, 0, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(0,0,0,.35)";
  ctx.fill();

  var base = ball.n === 0 ? "#f7f7f2" : (BALL_COLOR[ball.n] || "#dddddd");
  var g = ctx.createRadialGradient(px - r * 0.36, py - r * 0.4, r * 0.12,
                                   px, py, r * 1.06);
  g.addColorStop(0, ball.n === 0 ? "#ffffff" : "#ffffff");
  g.addColorStop(0.28, base);
  g.addColorStop(1, shade(base, -0.45));
  ctx.beginPath();
  ctx.arc(px, py, r, 0, Math.PI * 2);
  ctx.fillStyle = g;
  ctx.fill();

  if (ball.n === 9){
    ctx.save();
    ctx.beginPath();
    ctx.arc(px, py, r, 0, Math.PI * 2);
    ctx.clip();
    ctx.fillStyle = "#f7f7f2";
    ctx.fillRect(px - r, py - r * 0.42, r * 2, r * 0.84);
    ctx.restore();
  }

  if (ball.n > 0){
    var dr = r * 0.56;
    ctx.beginPath();
    ctx.arc(px, py, dr, 0, Math.PI * 2);
    ctx.fillStyle = "#fbfbf7";
    ctx.fill();
    ctx.fillStyle = "#16181c";
    ctx.font = "900 " + Math.max(6, Math.round(r * 1.02)) + "px -apple-system,Roboto,sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(ball.n), px, py + 0.5);
  }
  ctx.beginPath();
  ctx.arc(px - r * 0.3, py - r * 0.34, r * 0.22, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(255,255,255,.55)";
  ctx.fill();
}

function shade(hex, k){
  var h = String(hex).replace("#", "");
  if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
  var r = parseInt(h.substr(0, 2), 16);
  var g = parseInt(h.substr(2, 2), 16);
  var b = parseInt(h.substr(4, 2), 16);
  if (k < 0){ r = Math.round(r * (1 + k)); g = Math.round(g * (1 + k)); b = Math.round(b * (1 + k)); }
  else { r = Math.round(r + (255 - r) * k); g = Math.round(g + (255 - g) * k); b = Math.round(b + (255 - b) * k); }
  return "rgb(" + r + "," + g + "," + b + ")";
}

function aimPreview(){
  var cue = cueBall();
  if (!cue || cue.potted) return null;
  var dx = Math.cos(S.aim), dy = Math.sin(S.aim);
  var best = null, i;
  for (i = 0; i < S.balls.length; i++){
    var b = S.balls[i];
    if (b.potted || b.n === 0) continue;
    var ex = b.x - cue.x, ey = b.y - cue.y;
    var proj = ex * dx + ey * dy;
    if (proj <= 0) continue;
    var perp2 = ex * ex + ey * ey - proj * proj;
    var rr = 4 * CFG.br * CFG.br;
    if (perp2 > rr) continue;
    var t = proj - Math.sqrt(rr - perp2);
    if (t < 0) continue;
    if (!best || t < best.t) best = {t: t, ball: b};
  }
  var hw = CFG.w / 2 - CFG.br, hh = CFG.h / 2 - CFG.br;
  var tw = Infinity;
  if (dx > 1e-6) tw = Math.min(tw, (hw - cue.x) / dx);
  if (dx < -1e-6) tw = Math.min(tw, (-hw - cue.x) / dx);
  if (dy > 1e-6) tw = Math.min(tw, (hh - cue.y) / dy);
  if (dy < -1e-6) tw = Math.min(tw, (-hh - cue.y) / dy);
  var hit = best && best.t <= tw ? best : null;
  return {cue: cue, dx: dx, dy: dy, t: hit ? hit.t : tw, ball: hit ? hit.ball : null};
}

function drawAim(){
  var pre = aimPreview();
  if (!pre) return;
  var c = toPx(pre.cue.x, pre.cue.y);
  var gx = pre.cue.x + pre.dx * pre.t;
  var gy = pre.cue.y + pre.dy * pre.t;
  var gp = toPx(gx, gy);
  var r = CFG.br * view.sc;

  ctx.save();
  ctx.setLineDash([6, 7]);
  ctx.lineWidth = 1.6;
  ctx.strokeStyle = "rgba(255,255,255,.55)";
  ctx.beginPath();
  ctx.moveTo(c[0], c[1]);
  ctx.lineTo(gp[0], gp[1]);
  ctx.stroke();
  ctx.restore();

  if (pre.ball){
    ctx.beginPath();
    ctx.arc(gp[0], gp[1], r, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(255,255,255,.45)";
    ctx.lineWidth = 1.2;
    ctx.stroke();

    var bp = toPx(pre.ball.x, pre.ball.y);
    var ox = bp[0] - gp[0], oy = bp[1] - gp[1];
    var len = Math.sqrt(ox * ox + oy * oy) || 1;
    ox /= len; oy /= len;
    ctx.save();
    ctx.strokeStyle = "rgba(255,203,107,.8)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(bp[0], bp[1]);
    ctx.lineTo(bp[0] + ox * scLen(0.34), bp[1] + oy * scLen(0.34));
    ctx.stroke();
    ctx.restore();
  }

  drawCue(c, pre.dx, pre.dy);
}

function scLen(meters){ return meters * view.sc; }

function drawCue(c, dx, dy){
  var r = CFG.br * view.sc;
  var pull = 6 + S.power * Math.min(W, H) * 0.11;
  var back = r * 1.4 + pull;
  var len = Math.max(70, view.sc * 0.85);
  var x1 = c[0] - dx * back, y1 = c[1] - dy * back;
  var x2 = c[0] - dx * (back + len), y2 = c[1] - dy * (back + len);
  var w1 = Math.max(2.2, r * 0.28), w2 = Math.max(4, r * 0.62);

  ctx.save();
  ctx.lineCap = "round";
  ctx.strokeStyle = "rgba(0,0,0,.35)";
  ctx.lineWidth = w2 + 2;
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();

  var grad = ctx.createLinearGradient(x1, y1, x2, y2);
  grad.addColorStop(0, "#f0e2c8");
  grad.addColorStop(0.08, "#c9a06a");
  grad.addColorStop(0.5, "#8a5c33");
  grad.addColorStop(1, "#4a2c14");
  ctx.strokeStyle = grad;
  ctx.lineWidth = w2;
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();

  ctx.strokeStyle = "#1b1b1f";
  ctx.lineWidth = w1;
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x1 - dx * r * 0.34, y1 - dy * r * 0.34);
  ctx.stroke();
  ctx.restore();
}

function draw(){
  ctx.clearRect(0, 0, W, H);
  var bg = ctx.createRadialGradient(W / 2, H * 0.32, 30, W / 2, H * 0.5, Math.max(W, H) * 0.9);
  bg.addColorStop(0, "#13202e");
  bg.addColorStop(1, "#05090f");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  if (!S.balls.length) return;
  drawTable();

  if (S.screen === "game" && canAim() && lsGet(LS.aim, "1") === "1") drawAim();

  for (var i = 0; i < S.balls.length; i++){
    var b = S.balls[i];
    if (b.potted) continue;
    if (nearPocket(b.x, b.y)) continue;
    drawBall(b);
  }
}

function loop(){ draw(); requestAnimationFrame(loop); }

/* ------------------------------- ввод -------------------------------- */
function localPoint(e){
  var rect = cv.getBoundingClientRect ? cv.getBoundingClientRect() : {left:0, top:0};
  var cx = (e && e.clientX) || 0, cy = (e && e.clientY) || 0;
  if (e && e.touches && e.touches[0]){ cx = e.touches[0].clientX; cy = e.touches[0].clientY; }
  return [cx - (rect.left || 0), cy - (rect.top || 0)];
}

var aiming = false;
cv.addEventListener("pointerdown", function(e){
  if (!canAim()) return;
  aiming = true;
  aimAt(localPoint(e));
  e.preventDefault && e.preventDefault();
});
cv.addEventListener("pointermove", function(e){
  if (!aiming || !canAim()) return;
  aimAt(localPoint(e));
  e.preventDefault && e.preventDefault();
});
cv.addEventListener("pointerup", function(){ aiming = false; });
cv.addEventListener("pointercancel", function(){ aiming = false; });

function aimAt(pt){
  var cue = cueBall();
  if (!cue) return;
  var c = toPx(cue.x, cue.y);
  var dx = pt[0] - c[0], dy = pt[1] - c[1];
  if (Math.sqrt(dx * dx + dy * dy) < 4) return;
  S.aim = Math.atan2(dy, dx);
}

var metering = false;
function setPowerFrom(e){
  var track = $("track");
  var rect = track.getBoundingClientRect ? track.getBoundingClientRect() : {top:0, height:118};
  var pt = localPoint(e);
  var h = rect.height || 118;
  S.power = clamp(1 - (pt[1] - (rect.top || 0)) / h, 0, 1);
  updatePower();
}
function updatePower(){
  $("fill").style.height = Math.round(S.power * 100) + "%";
  $("pval").textContent = Math.round(S.power * 100) + "%";
}

var trackEl = $("track");
trackEl.addEventListener("pointerdown", function(e){
  if (!canAim()) return;
  metering = true;
  setPowerFrom(e);
  e.preventDefault && e.preventDefault();
});
trackEl.addEventListener("pointermove", function(e){
  if (!metering) return;
  setPowerFrom(e);
  e.preventDefault && e.preventDefault();
});
trackEl.addEventListener("pointerup", function(e){
  if (!metering) return;
  metering = false;
  setPowerFrom(e);
  if (S.power > 0.05 && canAim()) shoot(S.aim, Math.max(0.08, S.power));
  else { S.power = 0; updatePower(); }
});
trackEl.addEventListener("pointercancel", function(){ metering = false; });

/* ------------------------------ кнопки ------------------------------- */
$("tutbtn").onclick = function(){ tutorialStart(); };
$("botbtn").onclick = function(){ openBet("bot"); };
$("pvpbtn").onclick = function(){ show("roomscr"); };
$("setbtn").onclick = function(){ openSet(); };
$("betback").onclick = function(){ show("menu"); };
$("roomback").onclick = function(){ show("menu"); };
$("setback").onclick = function(){ show("menu"); };
$("newroom").onclick = function(){ openBet("pvp"); };
$("startbtn").onclick = function(){ startMatch(); };
$("backbtn").onclick = function(){
  if (!S.room) { show("menu"); return; }
  if (S.room.status === "done" || S.room.kind === "tutorial"){
    api("/api/billiards/leave", {}).then(function(){
      S.room = null; stopPoll(); hideWait(); show("menu");
    });
    return;
  }
  if (window.confirm("Выйти из партии? Ставка сгорит.")){
    api("/api/billiards/leave", {}).then(function(){
      S.room = null; stopPoll(); hideWait(); show("menu");
    });
  }
};
$("gearbtn").onclick = function(){ openSet(); };
$("cancelwait").onclick = function(){
  api("/api/billiards/leave", {}).then(function(){
    S.room = null; stopPoll(); hideWait(); show("menu");
  });
};
$("tutnext").onclick = function(){ tutorialNext(); };
$("tutskip").onclick = function(){
  lsSet(LS.tut, "1");
  api("/api/billiards/leave", {}).then(function(){
    S.room = null; stopPoll(); show("menu");
  });
};
$("resmenu").onclick = function(){
  api("/api/billiards/leave", {}).then(function(){
    S.room = null; stopPoll(); show("menu");
  });
};
$("resagain").onclick = function(){
  var last = S.last || {};
  api("/api/billiards/leave", {}).then(function(){
    S.room = null;
    S.bet.mode = last.mode || "bot";
    S.bet.cur = last.currency || "points";
    if (last.bet) S.bet.amount = last.bet;
    if (last.card_id) S.bet.card = last.card_id;
    if (last.level) S.bet.level = last.level;
    if (last.mode === "pvp"){ show("roomscr"); return; }
    startMatch();
  });
};
$("swland").onclick = function(){
  var on = $("swland").classList.contains("on");
  lsSet(LS.land, on ? "0" : "1");
  $("swland").classList.toggle("on", !on);
  checkRotate();
};
$("swaim").onclick = function(){
  var on = $("swaim").classList.contains("on");
  lsSet(LS.aim, on ? "0" : "1");
  $("swaim").classList.toggle("on", !on);
};
$("resettut").onclick = function(){
  lsSet(LS.tut, "0");
  toast("Обучалка снова доступна");
};
$("rotok").onclick = function(){ checkRotate(); };
$("rotoff").onclick = function(){
  lsSet(LS.land, "0");
  checkRotate();
};

window.addEventListener("resize", function(){ resize(); checkRotate(); });
window.addEventListener("orientationchange", function(){
  setTimeout(function(){ resize(); checkRotate(); }, 220);
});

/* ------------------------------- старт ------------------------------- */
resize();
checkRotate();
refreshMenu();
loadCards();
loadState();
requestAnimationFrame(loop);
</script>
</body>
</html>
"""
