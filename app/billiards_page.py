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
  --bg:#0d0805; --panel:#2a1a0d; --panel2:#3a2413; --line:#5b3a1d;
  --ink:#f7ead2; --muted:#b9a184; --gold:#e9b96b; --gold2:#f7dca4;
  --acc:#e9b96b; --felt:#1c6f4a; --red:#e0604c; --green:#5fce8d;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;user-select:none;
  -webkit-user-select:none;-webkit-touch-callout:none}
html,body{margin:0;height:100%;overflow:hidden;color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  overscroll-behavior:none;touch-action:none;
  background:
    radial-gradient(120% 62% at 50% -8%,rgba(255,192,118,.20),transparent 62%),
    radial-gradient(90% 46% at 50% 108%,rgba(28,111,74,.55),transparent 70%),
    linear-gradient(180deg,#1b1108,#0b0704 70%)}
#cv{position:fixed;inset:0;width:100%;height:100%;display:block;touch-action:none;
  overscroll-behavior:none}

/* ---------- общие панели ---------- */
.screen{position:fixed;inset:0;z-index:20;display:flex;flex-direction:column;
  background:rgba(9,5,2,.62);overflow:auto;
  overscroll-behavior:contain;-webkit-overflow-scrolling:touch;touch-action:pan-y;
  padding:calc(12px + env(safe-area-inset-top)) 14px calc(14px + env(safe-area-inset-bottom))}
.screen.off{display:none}
.off{display:none !important}
h1{margin:0;font-size:26px;letter-spacing:2px;font-weight:900}
.sub{margin:4px 0 0;color:var(--muted);font-size:12px;letter-spacing:.3px}
.row{display:flex;align-items:center;gap:8px}
.grow{flex:1;min-width:0}
.chip{display:flex;align-items:center;gap:6px;padding:6px 11px;border-radius:999px;
  background:linear-gradient(180deg,#3b2513,#22140a);border:1px solid rgba(233,185,107,.32);
  font-size:12px;font-weight:800;box-shadow:inset 0 1px 0 rgba(255,225,180,.14)}
.chip b{color:var(--gold);font-weight:900}
.chip.g b{color:#8fe0ff}
button{font-family:inherit;border:0;color:var(--ink);background:none;font-weight:800;
  font-size:13px;border-radius:11px;padding:12px 14px;cursor:pointer}
button:active{transform:scale(.985)}
.primary{background:linear-gradient(180deg,#f6d79a,#dda950 52%,#ab752c);
  color:#2b1a05;border:1px solid #f4d8a4;
  box-shadow:0 8px 20px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.6);
  text-shadow:0 1px 0 rgba(255,255,255,.35)}
.ghost{background:linear-gradient(180deg,rgba(92,59,29,.95),rgba(46,28,14,.95));
  border:1px solid rgba(233,185,107,.3);color:var(--ink);
  box-shadow:inset 0 1px 0 rgba(255,225,180,.12)}
.ic{width:38px;height:38px;padding:0;display:grid;place-items:center;font-size:18px;
  background:linear-gradient(180deg,#3b2513,#22140a);border:1px solid rgba(233,185,107,.3);
  border-radius:11px;color:var(--gold2)}

/* ---------- меню ---------- */
.club{position:fixed;inset:0;pointer-events:none;overflow:hidden}
.club .lamp{position:absolute;left:50%;top:-150px;transform:translateX(-50%);
  width:min(420px,86vw);height:min(420px,86vw);border-radius:50%;
  background:radial-gradient(circle,rgba(255,198,124,.26),rgba(255,178,92,.07) 48%,transparent 72%)}
.club .edge{position:absolute;left:0;right:0;bottom:0;height:15vh;
  background:
    radial-gradient(120% 90% at 50% 0%,rgba(255,205,140,.10),transparent 60%),
    linear-gradient(180deg,#14523a,#0b3325 52%,#051a13);
  box-shadow:inset 0 14px 30px rgba(0,0,0,.6)}
.club .edge:before{content:"";position:absolute;left:0;right:0;top:-11px;height:11px;
  background:linear-gradient(180deg,#6a4422,#3a2311 60%,#24140a);
  box-shadow:0 -2px 10px rgba(0,0,0,.5)}
.club .neon{position:absolute;right:12px;top:10px;font-family:Georgia,"Times New Roman",serif;
  font-style:italic;font-size:15px;letter-spacing:1px;color:#9df5c8;opacity:.5;
  text-shadow:0 0 6px rgba(110,255,190,.85),0 0 18px rgba(60,220,150,.55);transform:rotate(-5deg)}
.menu-wrap{position:relative;z-index:1;margin:auto;width:100%;max-width:430px;padding:6px 0}
.plaque{position:relative;padding:20px 16px 16px;border-radius:20px;
  background:
    linear-gradient(180deg,rgba(255,222,172,.10),transparent 26%),
    repeating-linear-gradient(92deg,rgba(0,0,0,.14) 0 2px,transparent 2px 11px),
    linear-gradient(158deg,#4d2f17,#301c0d 52%,#1f1208);
  border:1px solid #6d4720;
  box-shadow:0 26px 60px rgba(0,0,0,.65),inset 0 1px 0 rgba(255,226,180,.18),
             inset 0 -4px 0 rgba(0,0,0,.42);
  outline:2px solid rgba(233,185,107,.20);outline-offset:-9px}
.plaque .crest{width:46px;height:46px;margin:0 auto 2px;display:grid;place-items:center;
  border-radius:50%;font-size:20px;
  background:radial-gradient(circle at 34% 28%,#fff0cc,#e0ac56 58%,#9d6a24);
  color:#2b1a05;box-shadow:0 6px 14px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.6)}
.plaque h1{text-align:center;font-family:Georgia,"Times New Roman",serif;font-size:33px;
  letter-spacing:3px;margin:8px 0 0;
  background:linear-gradient(180deg,#ffeec4,#e6b465 58%,#a8742e);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  -webkit-text-fill-color:transparent;
  filter:drop-shadow(0 2px 0 rgba(0,0,0,.45))}
.orn{display:flex;align-items:center;gap:10px;margin:9px 0 15px;
  color:rgba(233,185,107,.75);font-size:9px;letter-spacing:0}
.orn:before,.orn:after{content:"";flex:1;height:1px;
  background:linear-gradient(90deg,transparent,rgba(233,185,107,.5),transparent)}
.menu-list{display:grid;gap:8px}
.mi{display:flex;align-items:center;gap:12px;padding:12px 13px;border-radius:12px;
  background:linear-gradient(180deg,rgba(0,0,0,.26),rgba(0,0,0,.42));
  border:1px solid rgba(233,185,107,.2);text-align:left;width:100%;
  box-shadow:inset 0 1px 0 rgba(255,225,180,.09)}
.mi:active{background:rgba(0,0,0,.55)}
.mi .ico{width:38px;height:38px;border-radius:10px;display:grid;place-items:center;
  font-size:18px;background:linear-gradient(180deg,#5e3c1c,#321e0d);
  border:1px solid rgba(233,185,107,.3);box-shadow:inset 0 1px 0 rgba(255,225,180,.22);
  filter:sepia(1) saturate(1.6) brightness(1.05) opacity(.92)}
.mi .tx{flex:1;min-width:0}
.mi .tx b{display:block;font-size:14.5px;font-family:Georgia,"Times New Roman",serif;
  letter-spacing:.4px;color:#fbeed6}
.mi .tx span{display:block;font-size:11px;color:var(--muted);margin-top:2px}
.mi .ar{color:rgba(233,185,107,.7);font-size:18px}
.mfoot{display:flex;gap:8px;justify-content:center;margin-top:14px}

/* ---------- ставка ---------- */
.sheet{width:100%;max-width:520px;margin:0 auto}
.sheet-h{display:flex;align-items:center;gap:10px;margin-bottom:14px}
.sheet-h b{font-size:16px;letter-spacing:.4px;font-family:Georgia,serif}
.tabs{display:flex;gap:6px;padding:5px;border-radius:14px;background:rgba(0,0,0,.42);
  border:1px solid rgba(233,185,107,.2);margin-bottom:12px}
.tabs button{flex:1;padding:10px 8px;font-size:12.5px;border-radius:10px;color:var(--muted)}
.tabs button.on{background:linear-gradient(180deg,#f3d199,#c89544);color:#2b1a05;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.5)}
.amt{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.amt button{width:44px;height:44px;padding:0;font-size:20px;
  background:linear-gradient(180deg,#3b2513,#22140a);border:1px solid rgba(233,185,107,.3)}
.amt input{flex:1;min-width:0;height:44px;border-radius:12px;
  border:1px solid rgba(233,185,107,.25);background:rgba(0,0,0,.5);color:var(--ink);
  text-align:center;font-size:19px;font-weight:900;font-family:inherit;outline:none}
.presets{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.presets button{flex:1;min-width:60px;padding:9px 6px;font-size:12px;
  background:linear-gradient(180deg,rgba(60,38,19,.95),rgba(34,20,10,.95));
  border:1px solid rgba(233,185,107,.2);color:var(--muted)}
.lvlt{font-size:11.5px;color:var(--muted);margin:12px 0 6px;letter-spacing:.6px;
  text-transform:uppercase}
.lvl{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.lvl button{padding:10px 8px;font-size:12px;
  background:linear-gradient(180deg,rgba(60,38,19,.95),rgba(34,20,10,.95));
  border:1px solid rgba(233,185,107,.2)}
.lvl button.on{background:linear-gradient(180deg,#2c7a52,#175034);border-color:rgba(120,230,170,.45)}
.lvl button i{display:block;font-style:normal;font-size:10px;color:var(--muted);margin-top:2px}
.lvl button.on i{color:#b6f0cf}
.calc{margin:14px 0;padding:12px;border-radius:14px;background:rgba(0,0,0,.42);
  border:1px solid rgba(233,185,107,.18);font-size:12px;line-height:1.6;color:var(--muted)}
.calc b{color:var(--ink)}
.calc .g{color:var(--green)}
.go{width:100%;padding:15px;font-size:15px;letter-spacing:.4px}
.cards{max-height:38vh;overflow:auto;display:grid;gap:6px;margin-bottom:6px}
.cardrow{display:flex;align-items:center;gap:10px;padding:9px 11px;border-radius:12px;
  background:rgba(0,0,0,.4);border:1px solid rgba(233,185,107,.18);text-align:left;width:100%}
.cardrow.on{border-color:rgba(233,185,107,.6);background:rgba(80,52,18,.6)}
.cardrow b{font-size:12.5px;display:block}
.cardrow span{font-size:10.5px;color:var(--muted)}
.cardrow .val{margin-left:auto;color:var(--gold);font-size:12px;font-weight:900}
.rbadge{width:6px;height:26px;border-radius:3px;background:#63a4ff}

/* ---------- комнаты ---------- */
.rooms{display:grid;gap:8px;margin-top:4px}
.roomrow{display:flex;align-items:center;gap:10px;padding:12px;border-radius:14px;
  background:rgba(0,0,0,.4);border:1px solid rgba(233,185,107,.18)}
.roomrow b{display:block;font-size:13px}
.roomrow span{font-size:11px;color:var(--muted)}
.roomrow button{padding:9px 14px;font-size:12px}
.empty{padding:22px;text-align:center;color:var(--muted);font-size:12.5px;
  border:1px dashed rgba(233,185,107,.25);border-radius:14px}

/* ---------- игра ---------- */
.hud{position:fixed;inset:0;z-index:12;pointer-events:none}
.hud > *{pointer-events:auto}
.topbar{position:absolute;left:0;right:0;top:calc(6px + env(safe-area-inset-top));
  display:flex;align-items:center;gap:6px;padding:0 8px}
.who{padding:5px 10px;border-radius:11px;background:rgba(12,7,3,.8);
  border:1px solid rgba(233,185,107,.22);min-width:0;max-width:31vw}
.who b{display:block;font-size:11.5px;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis;max-width:27vw}
.who span{font-size:10.5px;color:var(--muted)}
.who.on{border-color:rgba(233,185,107,.7);box-shadow:0 0 0 1px rgba(233,185,107,.28) inset;
  background:rgba(52,32,14,.9)}
.vs{font-size:10px;color:rgba(233,185,107,.7);font-weight:900;letter-spacing:1px}
.turn{position:absolute;left:50%;transform:translateX(-50%);
  top:calc(52px + env(safe-area-inset-top));padding:5px 13px;border-radius:999px;
  background:rgba(12,7,3,.78);border:1px solid rgba(233,185,107,.22);font-size:11px;
  font-weight:800;letter-spacing:.4px;white-space:nowrap}
.turn.mine{border-color:rgba(233,185,107,.65);color:var(--gold)}
.hint{position:absolute;left:50%;transform:translateX(-50%);
  bottom:calc(8px + env(safe-area-inset-bottom));font-size:11.5px;color:var(--muted);
  background:rgba(12,7,3,.72);padding:6px 13px;border-radius:999px;
  border:1px solid rgba(233,185,107,.18);white-space:nowrap;max-width:92vw;
  overflow:hidden;text-overflow:ellipsis}

/* ---------- обучалка ---------- */
.tut{position:fixed;left:10px;right:10px;bottom:calc(10px + env(safe-area-inset-bottom));
  z-index:14;padding:12px 13px;border-radius:16px;background:rgba(20,12,6,.96);
  border:1px solid rgba(233,185,107,.4);display:none;
  box-shadow:0 14px 30px rgba(0,0,0,.55)}
.tut.on{display:block}
.tut .t{font-size:13px;line-height:1.5;margin-bottom:10px}
.tut .b{display:flex;gap:8px}
.tut .b button{flex:1;padding:11px}

/* ---------- ожидание ---------- */
.wait{position:fixed;inset:0;z-index:16;display:none;place-items:center;
  background:rgba(6,4,2,.88);backdrop-filter:blur(3px)}
.wait.on{display:grid}
.waitbox{text-align:center;padding:24px;max-width:320px}
.waitbox b{font-size:17px;display:block;margin-bottom:6px}
.waitbox p{color:var(--muted);font-size:12.5px;margin:0 0 14px;line-height:1.5}
.code{font-size:30px;font-weight:900;letter-spacing:6px;color:var(--gold);margin-bottom:14px}
.spin{width:34px;height:34px;border-radius:50%;border:3px solid rgba(233,185,107,.2);
  border-top-color:var(--gold);margin:0 auto 14px;animation:sp 1s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}

/* ---------- итог ---------- */
.screen#resscr{background:
  radial-gradient(120% 78% at 50% 0%,#2a1a0c,#0a0604 68%),
  #080503}
.res{width:100%;max-width:440px;margin:auto;text-align:center}
.res .ttl{font-size:27px;font-weight:900;letter-spacing:2px;margin-bottom:6px;
  font-family:Georgia,serif}
.res .ttl.win{color:var(--gold)}
.res .ttl.lose{color:#f09a8c}
.res .ttl.draw{color:var(--muted)}
.res .box{margin:14px 0;padding:16px;border-radius:16px;background:rgba(0,0,0,.45);
  border:1px solid rgba(233,185,107,.2);text-align:left;font-size:13px;line-height:1.75}
.res .box .l{display:flex;justify-content:space-between;gap:10px}
.res .box .l span{color:var(--muted)}
.res .box .l b{font-weight:900}
.res .plus{color:var(--green)}
.res .minus{color:#f09a8c}
.res .b{display:flex;gap:8px;margin-top:6px}
.res .b button{flex:1;padding:14px}

/* ---------- поворот ---------- */
.rot{position:fixed;inset:0;z-index:60;display:none;place-items:center;
  background:linear-gradient(180deg,#1b1108,#080503)}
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
  background:rgba(0,0,0,.42);border:1px solid rgba(233,185,107,.18);margin-bottom:8px}
.setrow .tx{flex:1;min-width:0}
.setrow .tx b{display:block;font-size:13px}
.setrow .tx span{font-size:11px;color:var(--muted)}
.sw{width:46px;height:26px;border-radius:999px;background:#3a2a1a;position:relative;
  transition:background .18s;border:1px solid rgba(233,185,107,.22)}
.sw.on{background:linear-gradient(180deg,#2f9e57,#1d7a3f)}
.sw:after{content:"";position:absolute;top:3px;left:3px;width:20px;height:20px;
  border-radius:50%;background:#f7ead2;transition:left .18s}
.sw.on:after{left:23px}

/* ---------- тост ---------- */
#toast{position:fixed;left:50%;bottom:calc(80px + env(safe-area-inset-bottom));
  transform:translateX(-50%) translateY(20px);z-index:80;padding:10px 16px;
  border-radius:12px;background:rgba(150,40,32,.96);color:#fff;font-size:12.5px;
  font-weight:800;opacity:0;transition:opacity .2s,transform .2s;pointer-events:none;
  max-width:88vw;text-align:center}
#toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
@media (orientation:landscape){
  .menu-wrap{max-width:520px}
  .plaque h1{font-size:30px}
  .topbar .vs{font-size:9px}
  /* в горизонтали подпись хода дублирует подсказку и лезет на борт */
  .turn{display:none}
  .hint{bottom:calc(8px + env(safe-area-inset-bottom));max-width:56vw}
  .tut{left:10px;right:10px;bottom:34px}
  .tut .t{font-size:12.5px;margin-bottom:8px}
  .tut .b button{padding:9px}
  .club .edge{height:16vh}
}
@media (min-width:520px) and (orientation:landscape){
  .tut{left:50%;right:auto;transform:translateX(-50%);width:520px}
}
/* В горизонтали по высоте тесно: вывеска должна влезать целиком. */
@media (orientation:landscape) and (max-height:600px){
  .plaque{padding:11px 14px 10px;border-radius:16px}
  .plaque .crest{width:32px;height:32px;font-size:14px;margin-bottom:0}
  .plaque h1{font-size:23px;margin-top:4px;letter-spacing:2px}
  .orn{margin:5px 0 9px}
  .menu-list{gap:5px}
  .mi{padding:8px 11px}
  .mi .ico{width:30px;height:30px;font-size:14px;border-radius:8px}
  .mi .tx b{font-size:13px}
  .mi .tx span{font-size:10px}
  .mfoot{margin-top:8px}
  .mfoot .chip{padding:4px 9px;font-size:11px}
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
  <div class="hint" id="hint">Натяни кий пальцем и отпусти — удар</div>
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
  <div class="club">
    <div class="lamp"></div>
    <div class="edge"></div>
    <div class="neon">Billiards</div>
  </div>
  <div class="menu-wrap">
  <div class="plaque">
    <div class="crest">&#127921;</div>
    <h1>БИЛЬЯРД</h1>
    <div class="orn">&#9670;</div>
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
    <div class="mfoot">
      <div class="chip"><span>&#9733;</span><b id="mypoints">0</b></div>
      <div class="chip g"><span>&#9670;</span><b id="mygems">0</b></div>
    </div>
  </div>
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
/* Телефон сам закрывает мини-аппку swipe вниз. В горизонтали палец приходится
   тянуть от кия вниз — без этих вызовов он утаскивает за собой всё окно. */
function keepScreenLocked(){
  if (!tg) return;
  try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch(e){}
  try { if (tg.lockExpanded) tg.lockExpanded(); } catch(e){}
}
if (tg){
  INIT = tg.initData || "";
  try { tg.ready(); tg.expand(); } catch(e){}
  keepScreenLocked();
}
document.addEventListener("visibilitychange", function(){
  if (!document.hidden) keepScreenLocked();
});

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
  objectBalls: 15, eight: 8, solids: [1,2,3,4,5,6,7], stripes: [9,10,11,12,13,14,15],
  levels: [{id:"easy",title:"Лёгкий",card:0.05},{id:"normal",title:"Обычный",card:0.25},
           {id:"hard",title:"Сложный",card:0.5},{id:"expert",title:"Эксперт",card:1}],
  cur: {points:{min:100,max:100000,mult:2,share:1/15,loss:0.5},
        gems:{min:5,max:100,mult:1.5,share:1/20,loss:0}},
  maxShots: 60
};

var S = {
  screen: "menu",
  room: null,
  balls: [],
  aim: 0,
  pull: 0,
  busy: false,
  place: false,
  placePos: null,
  polling: false,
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
  if (inGame) layout();          // подсказка обучалки меняет отступы стола
  if (!inGame) $("tut").classList.remove("on");
  if (name === "roomscr") loadRooms();
  if (name === "menu") refreshMenu();
  requestDraw();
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
  if (cfg.balls) CFG.objectBalls = cfg.balls;
  if (cfg.eight) CFG.eight = cfg.eight;
  if (cfg.solids) CFG.solids = cfg.solids;
  if (cfg.stripes) CFG.stripes = cfg.stripes;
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
  if (room.kind !== "tutorial") S.tutStep = -1;
  S.room = room;
  S.since = room.shot_id || 0;
  syncBalls(room.balls);
  show("game");
  updateHud();
  hideWait();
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
  var win = Math.round(bet * c.mult) + Math.round(bet * c.share * CFG.objectBalls);
  var half = Math.round(Math.round(bet * c.share * CFG.objectBalls) * c.loss);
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
  S.tutStep = -1;
  api("/api/billiards/join", body).then(function(data){
    S.busy = false;
    S.room = data.room;
    S.since = data.room.shot_id || 0;
    syncBalls(data.room.balls);
    show("game");
    updateHud();
    hideWait();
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
  S.tutStep = -1;              // иначе стол останется сжатым под подсказку
  api("/api/billiards/start", body).then(function(data){
    S.busy = false;
    S.room = data.room;
    S.since = data.room.shot_id || 0;
    S.last = body;
    syncBalls(data.room.balls);
    S.aim = 0;
    S.pull = 0;
    show("game");
    updateHud();
    hideWait();
    if (data.room.status === "wait") showWait(data.room);
    else if (data.room.kind === "pvp") startPoll();
    loadState();
  }).catch(function(e){ S.busy = false; toast(e.message); });
}

function syncBalls(list){
  S.balls = (list || []).map(function(b){
    return {n: b[0], x: b[1], y: b[2], potted: !!b[3]};
  });
  syncPlacement(S.room);
  requestDraw();
}

function cueBall(){
  for (var i = 0; i < S.balls.length; i++) if (S.balls[i].n === 0) return S.balls[i];
  return null;
}

function groupOfNum(n){
  if (CFG.solids.indexOf(n) >= 0) return "solid";
  if (CFG.stripes.indexOf(n) >= 0) return "stripe";
  return "";
}
function groupName(g){ return g === "solid" ? "Сплошные" : (g === "stripe" ? "Полосатые" : "Без эмблемы"); }
function groupText(g){
  if (!g) return "эмблема не назначена";
  var left = 0;
  for (var i = 0; i < S.balls.length; i++){
    var b = S.balls[i];
    if (!b.potted && groupOfNum(b.n) === g) left++;
  }
  return groupName(g) + " · " + left + "/7";
}

/* После фола сервер помечает, чей биток ставится рукой. Клиент только
   показывает призрачный шар и отправляет координаты — физика серверная. */
function syncPlacement(room){
  var mine = !!(room && room.status === "play" && room.my_seat >= 0 &&
                room.ball_in_hand === room.my_seat);
  S.place = mine;
  if (mine){
    var cue = cueBall();
    S.placePos = cue ? [cue.x, cue.y] : [-CFG.w / 4, 0];
  } else {
    S.placePos = null;
  }
}

function canAim(){
  return S.screen === "game" && !S.busy && !S.place && S.room &&
         S.room.status === "play" && S.room.my_turn;
}
function canPlace(){
  return S.screen === "game" && !S.busy && S.place && S.room &&
         S.room.status === "play";
}
function placeValid(x, y){
  if (Math.abs(x) > CFG.w / 2 - CFG.br || Math.abs(y) > CFG.h / 2 - CFG.br) return false;
  for (var i = 0; i < CFG.pockets.length; i++){
    var px = CFG.pockets[i][0], py = CFG.pockets[i][1];
    if (Math.sqrt((x - px) * (x - px) + (y - py) * (y - py)) < CFG.pr) return false;
  }
  for (var j = 0; j < S.balls.length; j++){
    var b = S.balls[j];
    if (b.potted || b.n === 0) continue;
    if (Math.sqrt((x - b.x) * (x - b.x) + (y - b.y) * (y - b.y)) < CFG.br * 2 + 0.002) return false;
  }
  return true;
}

function updateHud(){
  var room = S.room;
  if (!room) return;
  var seats = room.seats || [];
  var me = seats[room.my_seat] || seats[0] || {name:"Ты", potted:0};
  var other = null;
  for (var i = 0; i < seats.length; i++) if (i !== room.my_seat) other = seats[i];
  $("p1n").textContent = me.name;
  $("p1s").textContent = groupText(me.group || "") + " · " + me.potted + " заб.";
  $("p2n").textContent = other ? other.name : "—";
  $("p2s").textContent = other
    ? (groupText(other.group || "") + " · " + other.potted + " заб.") : "";
  $("p1box").classList.toggle("on", !!room.my_turn || S.place);
  $("p2box").classList.toggle("on", room.status === "play" && !room.my_turn && !S.place);
  var lbl = $("turnlbl");
  var hint = $("hint");
  if (room.status === "done"){
    lbl.textContent = "Партия закончена";
    lbl.classList.remove("mine");
    hint.textContent = "";
  } else if (room.status === "wait"){
    lbl.textContent = "Ждём соперника";
    lbl.classList.remove("mine");
    hint.textContent = "Ждём соперника за столом";
  } else if (S.place){
    lbl.textContent = "Фол · шар в руку";
    lbl.classList.add("mine");
    hint.textContent = "Поставь биток пальцем и отпусти";
  } else if (room.my_turn){
    lbl.textContent = "Твой ход · удар " + (room.shots + 1);
    lbl.classList.add("mine");
    hint.textContent = me.group
      ? ("Сначала свои: " + groupName(me.group) + " · натяни кий и отпусти")
      : "Первый забитой шар даст тебе эмблему";
  } else {
    lbl.textContent = "Ход соперника";
    lbl.classList.remove("mine");
    hint.textContent = "Смотри, как бьёт соперник";
  }
}

function startPoll(){
  stopPoll();
  S.poll = setInterval(pollRoom, 1200);
  pollRoom();  // сразу после возврата в мини-аппку, не ждём тик интервала
}
/* Фоновая мини-аппка душит setInterval. Как только окно снова стало
   видимым — сразу спрашиваем сервер, не заставляя игрока делать F5. */
function wakePoll(){
  if (S.room && S.screen === "game") pollRoom();
}
document.addEventListener("visibilitychange", function(){
  if (!document.hidden) wakePoll();
});
window.addEventListener("focus", wakePoll);
function stopPoll(){
  if (S.poll){ clearInterval(S.poll); S.poll = 0; }
}

function pollRoom(){
  if (!S.room || S.screen !== "game" || S.busy || S.polling) return;
  S.polling = true;
  api("/api/billiards/state", {since: S.since}).then(function(data){
    var room = data.room;
    if (!room){
      stopPoll();
      S.room = null;
      S.place = false;
      show("menu");
      toast("Стол закрылся");
      return;
    }
    if (room.status === "wait"){
      S.room = room; S.place = false; showWait(room); updateHud(); return;
    }
    // Соперник сел — снимаем занавеску ожидания, иначе она висит до F5.
    hideWait();
    if (room.last && room.last.id > S.since){
      var shot = room.last;
      S.since = room.last.id;
      S.busy = true;
      animate(shot).then(function(){
        S.busy = false;
        S.room = room;
        syncBalls(room.balls);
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
  }).catch(function(){}).then(function(){ S.polling = false; });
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
  S.pull = 0;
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
      var notes = [];
      for (var i = 0; i < shots.length; i++){
        var sh = shots[i];
        if (sh.foul) notes.push("Фол: " + sh.foul);
        else if (sh.assign) notes.push("Эмблема: " + groupName(sh.assign));
        if (sh.respot) notes.push("Чёрная вернулась — сопернику шар в руку");
        else if (sh.eight) notes.push(sh.seat === data.room.my_seat
          ? "Восьмёрка в лузе!" : "Соперник забил восьмёрку");
      }
      if (notes.length) toast(notes.slice(0, 2).join(" · "));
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

/* Фол — шар в руку. Тащим призрачный биток по сукну и отправляем координаты
   на сервер: он один решает, можно ли там поставить шар. */
function placeBall(x, y){
  if (!canPlace() || S.busy) return;
  S.busy = true;
  api("/api/billiards/place", {x: x, y: y}).then(function(data){
    S.busy = false;
    S.room = data.room;
    syncBalls(data.room.balls);
    updateHud();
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
    var lastIdx = -1;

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
      /* кадры с сервера идут 30 в секунду, экран телефона — 60/120:
         не перерисовываем стол, пока номер кадра не сменился */
      if (idx !== lastIdx){ lastIdx = idx; applyFrame(frames[idx]); }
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
  requestDraw();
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
  requestDraw();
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
  else if (room.winner >= 0 && seats[room.winner]) sub = seats[room.winner].name + " забил восьмёрку";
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
  {t:"Это биток. Поставь палец за ним — линия покажет, куда он полетит. Веди пальцем вокруг шара, чтобы прицелиться.", k:"aim"},
  {t:"Теперь натяни кий: чем дальше тянешь палец, тем сильнее удар. Отпусти — и бьёт.", k:"power"},
  {t:"Забей шар в лузу. Первый забитой даст тебе эмблему: сплошные 1–7 или полосатые 9–15. За каждый шар капает 6,7% ставки.", k:"pot"},
  {t:"Свои семь шаров кончились — теперь можно чёрную восьмёрку. Забей её раньше или с фолом — шар вернётся на стол, а соперник поставит биток где угодно.", k:"eight"},
  {t:"Всё, ты готов. В настоящей партии соперник получит вторую эмблему, а восьмёрка решит банк.", k:"end"}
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
  if (!step){ $("tut").classList.remove("on"); $("hint").classList.remove("off"); return; }
  $("tut").classList.add("on");
  $("hint").classList.add("off");
  $("tuttext").textContent = step.t;
  $("tutnext").textContent = step.k === "end" ? "Погнали" : "Дальше";
  $("tutskip").textContent = step.k === "end" ? "В меню" : "Пропустить";
}

function tutorialAfter(room){
  var step = TUT_STEPS[S.tutStep];
  if (!step) return;
  var mine = room.seats[room.my_seat] || {potted:0};
  var eightDown = false;
  for (var i = 0; i < (room.balls || []).length; i++){
    if (room.balls[i][0] === CFG.eight && room.balls[i][3]) eightDown = true;
  }
  var next = S.tutStep;
  if (step.k === "aim" || step.k === "power") next = 2;
  else if (step.k === "pot" && mine.potted > 0) next = 3;
  else if (step.k === "eight" && eightDown) next = 4;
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
    S.tutStep = -1;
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
    'Восьмёрка: 15 шаров. Первый забитой назначает эмблему — сплошные 1–7 или ' +
    'полосатые 9–15. Свой шар забил — бьёшь дальше; фол отдаёт ход и шар в руку. ' +
    'Сначала очисти свои семь, потом <b>только законно</b> забей восьмёрку. ' +
    'Ранняя или фоловая восьмёрка не проигрывает сразу: шар возвращается на стол, ' +
    'а соперник ставит биток где угодно. Победа — <b>ставка ×2</b> плюс шары, ' +
    'проигрыш очками — половина забитого. Гемы: <b>×1,5</b> без возврата за шары. ' +
    'Карта: победа с броском возвращает две копии, иначе сгорает и даёт четверть цены очками.';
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
  keepScreenLocked();
  if (needRotate() && tg && tg.isVersionAtLeast && tg.isVersionAtLeast("8.0")){
    try { if (tg.requestFullscreen) tg.requestFullscreen(); } catch(e){}
  }
}

/* ------------------------------ канвас -------------------------------
   Раньше стол, шары и кий перерисовывались целиком каждый кадр: тени,
   24 прожилки дерева, десятки градиентов и текст на шарах — 60 раз в
   секунду. На телефоне это 5 fps. Теперь картинка статична, пока что-то
   не изменилось: комната и стол один раз рисуются в буфер (sceneBG),
   шары — в маленькие спрайты, а кадр собирается из готовых картинок.
   Кадр рисуется только по запросу requestDraw(). */
var cv = $("cv");
var ctx = cv.getContext("2d");
var W = 0, H = 0, DPR = 1;
var view = {sc:100, ox:0, oy:0, swap:false};
var sceneBG = null, clothTile = null;
var sprites = {}, spriteR = 0, spriteDPR = 0, spriteHalf = 0;
var dirty = true, rafId = 0;

function requestDraw(){
  dirty = true;
  if (!rafId) rafId = requestAnimationFrame(loop);
}
function loop(){
  rafId = 0;
  if (!dirty) return;
  dirty = false;
  draw();
}

function resize(force){
  var w = cv.clientWidth || window.innerWidth || 360;
  var h = cv.clientHeight || window.innerHeight || 640;
  var dpr = Math.min(2, window.devicePixelRatio || 1);
  /* в экономном режиме чуть меньше пикселей — на слабом экране разницы
     не видно, а заполнять память быстрее */
  if (window.__PERF && window.__PERF.lite) dpr = Math.min(dpr, 1.5);
  if (!force && w === W && h === H && dpr === DPR) return;
  W = w; H = h; DPR = dpr;
  cv.width = Math.round(W * DPR);
  cv.height = Math.round(H * DPR);
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  layout(true);
  buildScene();
  requestDraw();
}

/* В вертикали стол разворачиваем: длинная ось встаёт вдоль экрана, иначе
   на телефоне он выходит шириной в палец, а шары — с горошину. Меняем только
   проекцию, физика остаётся в метрах. */
function layout(skipBuild){
  var tut = S.tutStep >= 0 ? 92 : 0;
  var top = W > H ? 44 : 78;
  var bottom = (W > H ? 32 : 24) + tut;
  var pad = 6;
  var availW = Math.max(80, W - pad * 2);
  var availH = Math.max(80, H - top - bottom);
  var swap = W < H;
  var w = swap ? CFG.h : CFG.w;
  var h = swap ? CFG.w : CFG.h;
  var sc = Math.min(availW / (w + 0.17), availH / (h + 0.17));
  var ox = pad + (availW - w * sc) / 2;
  var oy = top + (availH - h * sc) / 2;
  var changed = (view.sc !== sc || view.ox !== ox || view.oy !== oy || view.swap !== swap);
  view.sc = sc; view.swap = swap; view.ox = ox; view.oy = oy;
  if (changed && W > 0 && !skipBuild){
    buildScene();
    requestDraw();
  }
}

function toPx(x, y){
  if (view.swap){
    return [view.ox + (y + CFG.h / 2) * view.sc,
            view.oy + (x + CFG.w / 2) * view.sc];
  }
  return [view.ox + (x + CFG.w / 2) * view.sc,
          view.oy + (y + CFG.h / 2) * view.sc];
}
function toM(px, py){
  if (view.swap){
    return [(py - view.oy) / view.sc - CFG.w / 2,
            (px - view.ox) / view.sc - CFG.h / 2];
  }
  return [(px - view.ox) / view.sc - CFG.w / 2,
          (py - view.oy) / view.sc - CFG.h / 2];
}

/* Направление в экранных пикселях: в вертикали оси меняются местами,
   поэтому считаем через проекцию, а не через угол. */
function dirPx(dx, dy){
  var a = toPx(0, 0), b = toPx(dx, dy);
  var ex = b[0] - a[0], ey = b[1] - a[1];
  var len = Math.sqrt(ex * ex + ey * ey);
  if (len < 1e-6) return [1, 0];
  return [ex / len, ey / len];
}

/* Сцена (комната + стол + лузы) собирается один раз на размер экрана.
   Всё тяжёлое — тени, прожилки, градиенты — остаётся тут, в кадре потом
   только одна картинка. Рисуем теми же функциями, временно подменив ctx. */
function buildScene(){
  if (!W || !H) return;
  var cw = Math.max(1, Math.round(W * DPR)), ch = Math.max(1, Math.round(H * DPR));
  sceneBG = document.createElement("canvas");
  sceneBG.width = cw;
  sceneBG.height = ch;
  var g = sceneBG.getContext("2d");
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  var mainCtx = ctx;
  ctx = g;
  try {
    drawRoom();
    drawTable();
  } finally {
    ctx = mainCtx;
  }
  buildSprites();
}

function drawRoom(){
  var cw = W, ch = H;

  var wall = ctx.createLinearGradient(0, 0, 0, ch);
  wall.addColorStop(0, "#24160c");
  wall.addColorStop(0.45, "#150d07");
  wall.addColorStop(1, "#080503");
  ctx.fillStyle = wall;
  ctx.fillRect(0, 0, cw, ch);

  // доски на стене
  ctx.strokeStyle = "rgba(0,0,0,.35)";
  ctx.lineWidth = 1;
  var step = Math.max(46, cw / 12);
  for (var x = step; x < cw; x += step){
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, ch); ctx.stroke();
  }
  ctx.strokeStyle = "rgba(255,200,140,.045)";
  for (var y = ch * 0.24; y < ch; y += ch * 0.27){
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(cw, y); ctx.stroke();
  }

  // свет лампы над столом
  var lamp = ctx.createRadialGradient(cw * 0.5, ch * 0.02, 8, cw * 0.5, ch * 0.36,
                                      Math.max(cw, ch) * 0.9);
  lamp.addColorStop(0, "rgba(255,203,132,.32)");
  lamp.addColorStop(0.42, "rgba(255,170,86,.09)");
  lamp.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = lamp;
  ctx.fillRect(0, 0, cw, ch);

  // виньетка
  var vig = ctx.createRadialGradient(cw / 2, ch * 0.44, Math.min(cw, ch) * 0.22,
                                     cw / 2, ch * 0.5, Math.max(cw, ch) * 0.86);
  vig.addColorStop(0, "rgba(0,0,0,0)");
  vig.addColorStop(1, "rgba(0,0,0,.6)");
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, cw, ch);
}

function clothPattern(){
  if (!clothTile){
    clothTile = document.createElement("canvas");
    clothTile.width = clothTile.height = 64;
    var n = clothTile.getContext("2d");
    n.clearRect(0, 0, 64, 64);
    // фиксированная «случайность»: текстура сукна не должна мерцать
    var seed = 1337;
    function rnd(){ seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
    for (var i = 0; i < 240; i++){
      n.fillStyle = rnd() > 0.5 ? "rgba(255,255,255,.5)" : "rgba(0,0,0,.5)";
      n.fillRect(rnd() * 64, rnd() * 64, 1, 1);
    }
  }
  try { return ctx.createPattern(clothTile, "repeat"); } catch(e){ return null; }
}

function rrect(x, y, w, h, r){
  var rr = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2);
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

var BALL_COLOR = {1:"#f0c14b",2:"#2f6fe0",3:"#d94336",4:"#7a4bd6",5:"#ef8b2c",
                  6:"#2f9e57",7:"#8a4a2b",8:"#15181d",
                  9:"#f0c14b",10:"#2f6fe0",11:"#d94336",12:"#7a4bd6",
                  13:"#ef8b2c",14:"#2f9e57",15:"#8a4a2b"};

function nearPocket(x, y){
  for (var i = 0; i < CFG.pockets.length; i++){
    var dx = x - CFG.pockets[i][0], dy = y - CFG.pockets[i][1];
    if (Math.sqrt(dx * dx + dy * dy) < CFG.pr * 0.92) return true;
  }
  return false;
}

function drawTable(){
  var sc = view.sc;
  var a = toPx(-CFG.w / 2, -CFG.h / 2);
  var b = toPx(CFG.w / 2, CFG.h / 2);
  var x0 = a[0], y0 = a[1], x1 = b[0], y1 = b[1];
  var tw = x1 - x0, th = y1 - y0;
  var rail = Math.max(11, sc * 0.075);

  // тень стола на полу
  ctx.save();
  ctx.shadowColor = "rgba(0,0,0,.75)";
  ctx.shadowBlur = Math.max(18, sc * 0.10);
  ctx.shadowOffsetY = Math.max(8, sc * 0.04);
  rrect(x0 - rail, y0 - rail, tw + rail * 2, th + rail * 2, rail * 0.95);
  ctx.fillStyle = "#1a0f07";
  ctx.fill();
  ctx.restore();

  // дерево борта
  var wood = ctx.createLinearGradient(x0, y0 - rail, x0, y1 + rail);
  wood.addColorStop(0, "#7d5229");
  wood.addColorStop(0.16, "#5b3819");
  wood.addColorStop(0.55, "#3d2410");
  wood.addColorStop(0.86, "#4b2d15");
  wood.addColorStop(1, "#221207");
  rrect(x0 - rail, y0 - rail, tw + rail * 2, th + rail * 2, rail * 0.95);
  ctx.fillStyle = wood;
  ctx.fill();

  // прожилки
  ctx.save();
  rrect(x0 - rail, y0 - rail, tw + rail * 2, th + rail * 2, rail * 0.95);
  ctx.clip();
  ctx.strokeStyle = "rgba(0,0,0,.16)";
  ctx.lineWidth = 1;
  var i;
  for (i = 0; i < 24; i++){
    var yy = y0 - rail + (th + rail * 2) * (i / 24) + ((i * 37) % 5) * 0.8;
    ctx.beginPath();
    ctx.moveTo(x0 - rail, yy);
    ctx.bezierCurveTo(x0 + tw * 0.3, yy + 3, x0 + tw * 0.6, yy - 3, x1 + rail, yy);
    ctx.stroke();
  }
  ctx.restore();

  // золотая кромка
  ctx.strokeStyle = "rgba(242,208,152,.30)";
  ctx.lineWidth = 1.4;
  rrect(x0 - rail + 1, y0 - rail + 1, tw + rail * 2 - 2, th + rail * 2 - 2, rail * 0.95);
  ctx.stroke();

  // сукно
  var felt = ctx.createLinearGradient(x0, y0, x1, y1);
  felt.addColorStop(0, "#23835c");
  felt.addColorStop(0.5, "#1b6d4a");
  felt.addColorStop(1, "#145538");
  rrect(x0, y0, tw, th, 4);
  ctx.fillStyle = felt;
  ctx.fill();

  var pat = clothPattern();
  if (pat){
    ctx.save();
    rrect(x0, y0, tw, th, 4);
    ctx.clip();
    ctx.globalAlpha = 0.10;
    ctx.fillStyle = pat;
    ctx.fillRect(x0, y0, tw, th);
    ctx.restore();
  }

  // свет сверху, тень по краям
  var glow = ctx.createRadialGradient(x0 + tw * 0.5, y0 + th * 0.26, 8,
                                      x0 + tw * 0.5, y0 + th * 0.5,
                                      Math.max(tw, th) * 0.82);
  glow.addColorStop(0, "rgba(255,255,255,.11)");
  glow.addColorStop(0.55, "rgba(255,255,255,.02)");
  glow.addColorStop(1, "rgba(0,0,0,.20)");
  ctx.fillStyle = glow;
  rrect(x0, y0, tw, th, 4);
  ctx.fill();

  var inner = Math.max(9, sc * 0.032);
  var edge = [
    [x0, y0, tw, inner, 0, y0, 0, y0 + inner],
    [x0, y1 - inner, tw, inner, 0, y1, 0, y1 - inner],
    [x0, y0, inner, th, x0, 0, x0 + inner, 0],
    [x1 - inner, y0, inner, th, x1, 0, x1 - inner, 0]
  ];
  for (i = 0; i < edge.length; i++){
    var e = edge[i];
    var gr = ctx.createLinearGradient(e[4], e[5], e[6], e[7]);
    gr.addColorStop(0, "rgba(0,0,0,.45)");
    gr.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = gr;
    ctx.fillRect(e[0], e[1], e[2], e[3]);
  }

  drawDiamonds();
  drawPockets();
}

function diamond(x, y, r){
  ctx.beginPath();
  ctx.moveTo(x, y - r);
  ctx.lineTo(x + r, y);
  ctx.lineTo(x, y + r);
  ctx.lineTo(x - r, y);
  ctx.closePath();
  ctx.fill();
}

function drawDiamonds(){
  var r = Math.max(2.2, view.sc * 0.010);
  ctx.fillStyle = "rgba(246,219,166,.55)";
  var i, p, x, y;
  for (i = 1; i <= 7; i++){
    if (i === 4) continue;
    x = -CFG.w / 2 + CFG.w * i / 8;
    p = toPx(x, -CFG.h / 2 - 0.040);
    diamond(p[0], p[1], r);
    p = toPx(x, CFG.h / 2 + 0.040);
    diamond(p[0], p[1], r);
  }
  for (i = 1; i <= 3; i++){
    y = -CFG.h / 2 + CFG.h * i / 4;
    p = toPx(-CFG.w / 2 - 0.040, y);
    diamond(p[0], p[1], r);
    p = toPx(CFG.w / 2 + 0.040, y);
    diamond(p[0], p[1], r);
  }
}

function drawPockets(){
  var r = CFG.pr * view.sc * 0.98;
  for (var i = 0; i < CFG.pockets.length; i++){
    var p = toPx(CFG.pockets[i][0], CFG.pockets[i][1]);
    // средние лузы вытянуты вдоль борта — как прорезь, а не дырка от бура
    var middle = i >= 4;
    var ang = 0;
    if (middle){
      var d = dirPx(1, 0);
      ang = Math.atan2(d[1], d[0]);
    }

    // мягкая тень на сукне вокруг лузы
    var halo = ctx.createRadialGradient(p[0], p[1], r * 0.9, p[0], p[1], r * 1.9);
    halo.addColorStop(0, "rgba(0,0,0,.26)");
    halo.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(p[0], p[1], r * 1.9, 0, Math.PI * 2);
    ctx.fill();

    ctx.save();
    ctx.translate(p[0], p[1]);
    ctx.rotate(ang);
    ctx.scale(middle ? 1.34 : 1.04, 1);

    // кожаный рант
    ctx.beginPath();
    ctx.arc(0, 0, r * 1.12, 0, Math.PI * 2);
    ctx.fillStyle = "#1b1008";
    ctx.fill();
    ctx.strokeStyle = "rgba(240,205,150,.22)";
    ctx.lineWidth = 1;
    ctx.stroke();

    var g = ctx.createRadialGradient(0, -r * 0.18, r * 0.08, 0, 0, r);
    g.addColorStop(0, "#000000");
    g.addColorStop(0.66, "#05080a");
    g.addColorStop(1, "rgba(8,16,12,.72)");
    ctx.beginPath();
    ctx.arc(0, 0, r, 0, Math.PI * 2);
    ctx.fillStyle = g;
    ctx.fill();
    ctx.restore();
  }
}

/* Шары рисуем чуть крупнее физических: на телефоне честный масштаб даёт
   горошины, на которых не видно номер. 1,28 — предел, дальше соседние шары
   начинают заметно влезать друг в друга.
   Каждый шар (тень, градиент, номер, блик) рисуется один раз в маленький
   спрайт; в кадре остаётся только drawImage — без градиентов и текста. */
function paintBall(n, px, py, r){
  // тень на сукне
  ctx.beginPath();
  ctx.ellipse(px + r * 0.16, py + r * 0.62, r * 0.94, r * 0.44, 0, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(0,0,0,.30)";
  ctx.fill();

  var base = n === 0 ? "#f8f7f2" : (BALL_COLOR[n] || "#dddddd");
  var g = ctx.createRadialGradient(px - r * 0.34, py - r * 0.40, r * 0.08,
                                   px + r * 0.10, py + r * 0.18, r * 1.16);
  g.addColorStop(0, "#ffffff");
  g.addColorStop(0.24, shade(base, 0.45));
  g.addColorStop(0.64, base);
  g.addColorStop(1, shade(base, -0.52));
  ctx.beginPath();
  ctx.arc(px, py, r, 0, Math.PI * 2);
  ctx.fillStyle = g;
  ctx.fill();

  if (CFG.stripes.indexOf(n) >= 0){
    ctx.save();
    ctx.beginPath();
    ctx.arc(px, py, r, 0, Math.PI * 2);
    ctx.clip();
    ctx.fillStyle = "#f8f7f2";
    ctx.fillRect(px - r, py - r * 0.44, r * 2, r * 0.88);
    ctx.restore();
  }

  if (n > 0){
    var dr = r * 0.60;
    ctx.beginPath();
    ctx.arc(px, py, dr, 0, Math.PI * 2);
    ctx.fillStyle = "#fbfaf5";
    ctx.fill();
    ctx.strokeStyle = "rgba(0,0,0,.18)";
    ctx.lineWidth = 0.8;
    ctx.stroke();
    ctx.fillStyle = "#16181c";
    ctx.font = "900 " + Math.max(6, Math.round(r * 1.02)) + "px -apple-system,Roboto,sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(n), px, py + r * 0.04);
  }

  // блик и ободок
  ctx.beginPath();
  ctx.arc(px - r * 0.30, py - r * 0.34, r * 0.24, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(255,255,255,.62)";
  ctx.fill();
  ctx.beginPath();
  ctx.arc(px, py, r * 0.94, Math.PI * 0.1, Math.PI * 0.62);
  ctx.strokeStyle = "rgba(255,255,255,.16)";
  ctx.lineWidth = Math.max(1, r * 0.12);
  ctx.stroke();
}

function buildSprites(){
  var r = CFG.br * view.sc * 1.28;
  if (!r || r < 1) return;
  if (sprites[0] && Math.abs(r - spriteR) < 0.2 && spriteDPR === DPR) return;
  spriteR = r; spriteDPR = DPR;
  sprites = {};
  var pad = Math.max(4, r * 0.16);
  var sidePx = Math.max(2, Math.ceil((r * 2 + pad * 2) * DPR));
  spriteHalf = sidePx / DPR / 2;
  var mainCtx = ctx;
  try {
    for (var n = 0; n <= 15; n++){
      var c = document.createElement("canvas");
      c.width = sidePx; c.height = sidePx;
      var g = c.getContext("2d");
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
      ctx = g;
      paintBall(n, spriteHalf, spriteHalf, r);
      sprites[n] = c;
    }
  } finally {
    ctx = mainCtx;
  }
}

function drawBall(ball){
  var sp = sprites[ball.n];
  if (!sp) return;
  var p = toPx(ball.x, ball.y);
  ctx.drawImage(sp, p[0] - spriteHalf, p[1] - spriteHalf, spriteHalf * 2, spriteHalf * 2);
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

function drawAim(pre, showLine){
  if (!pre) return;
  var c = toPx(pre.cue.x, pre.cue.y);
  var gp = toPx(pre.cue.x + pre.dx * pre.t, pre.cue.y + pre.dy * pre.t);
  var r = CFG.br * view.sc;

  if (showLine){
    var lg = ctx.createLinearGradient(c[0], c[1], gp[0], gp[1]);
    lg.addColorStop(0, "rgba(255,255,255,.8)");
    lg.addColorStop(1, "rgba(255,255,255,.32)");
    ctx.strokeStyle = lg;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(c[0], c[1]);
    ctx.lineTo(gp[0], gp[1]);
    ctx.stroke();

    ctx.save();
    ctx.setLineDash([3, 4]);
    ctx.beginPath();
    ctx.arc(gp[0], gp[1], r, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(255,255,255,.55)";
    ctx.lineWidth = 1.4;
    ctx.stroke();
    ctx.restore();

    if (pre.ball){
      var bp = toPx(pre.ball.x, pre.ball.y);
      var ox = bp[0] - gp[0], oy = bp[1] - gp[1];
      var len = Math.sqrt(ox * ox + oy * oy) || 1;
      ox /= len; oy /= len;
      var far = Math.min(view.sc * 0.55, Math.max(26, view.sc * 0.34));
      ctx.strokeStyle = "rgba(233,185,107,.8)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(bp[0], bp[1]);
      ctx.lineTo(bp[0] + ox * far, bp[1] + oy * far);
      ctx.stroke();
    }
  }

  drawCue(c, pre);
  drawPull(c, r, pre);
}

function drawCue(c, pre){
  var r = CFG.br * view.sc;
  var sd = dirPx(pre.dx, pre.dy);
  var dx = sd[0], dy = sd[1];
  var back = r * 1.55 + S.pull * view.sc * 0.34;
  var len = Math.max(92, view.sc * 0.95);
  var x1 = c[0] - dx * back, y1 = c[1] - dy * back;
  var x2 = c[0] - dx * (back + len), y2 = c[1] - dy * (back + len);
  var w1 = Math.max(2.2, r * 0.24);
  var w2 = Math.max(4.2, r * 0.58);

  ctx.save();
  ctx.lineCap = "round";

  // тень кия на сукне
  ctx.strokeStyle = "rgba(0,0,0,.32)";
  ctx.lineWidth = w2 + 1.5;
  ctx.beginPath();
  ctx.moveTo(x1 + 2, y1 + 3);
  ctx.lineTo(x2 + 2, y2 + 3);
  ctx.stroke();

  var grad = ctx.createLinearGradient(x1, y1, x2, y2);
  grad.addColorStop(0, "#f3e4c4");
  grad.addColorStop(0.07, "#d8b483");
  grad.addColorStop(0.32, "#a9773f");
  grad.addColorStop(0.72, "#6d4522");
  grad.addColorStop(1, "#2f1a0c");
  ctx.strokeStyle = grad;
  ctx.lineWidth = w2;
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();

  // наклейка
  ctx.strokeStyle = "#e9e2d2";
  ctx.lineWidth = w1;
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x1 - dx * r * 0.30, y1 - dy * r * 0.30);
  ctx.stroke();

  // турняк
  ctx.strokeStyle = "#15100b";
  ctx.lineWidth = w2 * 0.92;
  ctx.beginPath();
  ctx.moveTo(x2 + dx * len * 0.10, y2 + dy * len * 0.10);
  ctx.lineTo(x2, y2);
  ctx.stroke();
  ctx.restore();
}

function drawPull(c, r, pre){
  if (S.pull <= 0.01) return;
  var a0 = -Math.PI / 2;
  var col = S.pull < 0.5 ? "#6fe0a0" : (S.pull < 0.82 ? "#f2c65f" : "#ec6a52");
  var rr = r + Math.max(7, r * 0.55);

  ctx.save();
  ctx.lineCap = "round";
  ctx.lineWidth = 3.2;
  ctx.strokeStyle = "rgba(0,0,0,.40)";
  ctx.beginPath();
  ctx.arc(c[0], c[1], rr, 0, Math.PI * 2);
  ctx.stroke();
  ctx.strokeStyle = col;
  ctx.beginPath();
  ctx.arc(c[0], c[1], rr, a0, a0 + Math.PI * 2 * S.pull);
  ctx.stroke();

  // процент ставим сбоку от линии прицела, иначе он на неё наезжает
  var sd = pre ? dirPx(pre.dx, pre.dy) : [1, 0];
  var lx = c[0] - sd[1] * (rr + 12);
  var ly = c[1] + sd[0] * (rr + 12);
  var label = Math.round(S.pull * 100) + "%";
  ctx.font = "900 11px -apple-system,Roboto,sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.lineWidth = 3;
  ctx.strokeStyle = "rgba(0,0,0,.65)";
  ctx.strokeText(label, lx, ly);
  ctx.fillStyle = col;
  ctx.fillText(label, lx, ly);
  ctx.restore();
}

/* Обводим свои шары — чтобы «эмблема» читалась на столе, а не только в HUD. */
function legalTargets(){
  if (!canAim()) return [];
  var me = (S.room.seats || [])[S.room.my_seat] || {};
  var g = me.group || "";
  var left = [];
  for (var i = 0; i < S.balls.length; i++){
    var b = S.balls[i];
    if (b.potted || nearPocket(b.x, b.y)) continue;
    if (g){
      if (groupOfNum(b.n) === g) left.push(b.n);
    } else if (b.n !== CFG.eight){
      left.push(b.n);
    }
  }
  if (g && !left.length){
    for (var j = 0; j < S.balls.length; j++){
      if (S.balls[j].n === CFG.eight && !S.balls[j].potted) return [CFG.eight];
    }
  }
  return left;
}
function drawLegal(){
  var legal = legalTargets();
  if (!legal.length) return;
  var r = CFG.br * view.sc * 1.28;
  ctx.save();
  ctx.setLineDash([4, 4]);
  ctx.lineWidth = 1.6;
  ctx.strokeStyle = "rgba(247,220,164,.72)";
  for (var i = 0; i < S.balls.length; i++){
    var b = S.balls[i];
    if (b.potted || nearPocket(b.x, b.y) || legal.indexOf(b.n) < 0) continue;
    var p = toPx(b.x, b.y);
    ctx.beginPath();
    ctx.arc(p[0], p[1], r * 1.42, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.restore();
}

function draw(){
  if (!W || !H) return;
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  if (sceneBG){
    ctx.drawImage(sceneBG, 0, 0, W, H);
  } else {
    ctx.fillStyle = "#0b0704";
    ctx.fillRect(0, 0, W, H);
  }
  if (!S.balls.length) return;

  var mine = S.screen === "game" && canAim();
  if (mine){
    drawLegal();
    drawAim(aimPreview(), lsGet(LS.aim, "1") === "1");
  }

  for (var i = 0; i < S.balls.length; i++){
    var b = S.balls[i];
    if (b.potted || nearPocket(b.x, b.y)) continue;
    if (S.place && b.n === 0) continue;   // вместо него рисуем призрак под пальцем
    drawBall(b);
  }

  if (S.place && S.placePos){
    var ghost = {n:0, x:S.placePos[0], y:S.placePos[1]};
    var gp = toPx(ghost.x, ghost.y);
    ctx.save();
    ctx.globalAlpha = 0.72;
    drawBall(ghost);
    ctx.globalAlpha = 1;
    ctx.setLineDash([5, 4]);
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = placeValid(ghost.x, ghost.y) ? "#8ff0b8" : "#f09a8c";
    ctx.beginPath();
    ctx.arc(gp[0], gp[1], CFG.br * view.sc * 1.8, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }
}

/* ------------------------------- ввод -------------------------------- */
/* Управление одно: палец — это турняк кия. Ставишь его за битком, тянешь
   назад — кий отходит и набирается сила, отпускаешь — удар. Прицел берётся
   из направления «палец → биток», поэтому тянуть можно далеко и точно. */
var drag = {on:false, id:-1, x:0, y:0, pull:0, moved:0};
var placeDrag = {on:false, id:-1};

function localPoint(e){
  var rect = cv.getBoundingClientRect ? cv.getBoundingClientRect() : {left:0, top:0};
  return [(e.clientX || 0) - (rect.left || 0), (e.clientY || 0) - (rect.top || 0)];
}

function applyDrag(pt){
  var cue = cueBall();
  if (!cue || cue.potted) return;
  var c = toPx(cue.x, cue.y);
  var dx = pt[0] - c[0], dy = pt[1] - c[1];
  var d = Math.sqrt(dx * dx + dy * dy);
  if (d > 3){
    var m = toM(pt[0], pt[1]);
    S.aim = Math.atan2(cue.y - m[1], cue.x - m[0]);
  }
  var dead = Math.max(14, CFG.br * view.sc * 3.2);
  var range = Math.max(96, CFG.h * view.sc * 0.78);
  drag.pull = clamp((d - dead) / range, 0, 1);
  S.pull = drag.pull;
  requestDraw();
}

function endDrag(fire){
  if (!drag.on) return;
  drag.on = false;
  var p = drag.pull, moved = drag.moved;
  drag.pull = 0;
  S.pull = 0;
  requestDraw();
  if (fire && moved > 8 && p > 0.05 && canAim()){
    try {
      if (tg && tg.HapticFeedback) tg.HapticFeedback.impactOccurred("medium");
    } catch(e){}
    shoot(S.aim, Math.max(0.06, p));
  }
}

function applyPlace(pt){
  var m = toM(pt[0], pt[1]);
  S.placePos = [clamp(m[0], -CFG.w / 2 + CFG.br, CFG.w / 2 - CFG.br),
                clamp(m[1], -CFG.h / 2 + CFG.br, CFG.h / 2 - CFG.br)];
  requestDraw();
}

/* Подстраховка для iOS WebKit: pointer-события не всегда глушат нативный
   swipe, поэтому дополнительно режем touchmove прямо на канвасе. */
cv.addEventListener("touchmove", function(e){
  if (e.cancelable) e.preventDefault();
}, {passive:false});

cv.addEventListener("pointerdown", function(e){
  if (canPlace() && !placeDrag.on){
    placeDrag.on = true;
    placeDrag.id = e.pointerId;
    try { cv.setPointerCapture(e.pointerId); } catch(err){}
    applyPlace(localPoint(e));
    if (e.cancelable) e.preventDefault();
    return;
  }
  if (!canAim() || drag.on) return;
  drag.on = true;
  drag.id = e.pointerId;
  drag.x = e.clientX || 0;
  drag.y = e.clientY || 0;
  drag.moved = 0;
  try { cv.setPointerCapture(e.pointerId); } catch(err){}
  applyDrag(localPoint(e));
  if (e.cancelable) e.preventDefault();
});

cv.addEventListener("pointermove", function(e){
  if (placeDrag.on && e.pointerId === placeDrag.id){
    applyPlace(localPoint(e));
    if (e.cancelable) e.preventDefault();
    return;
  }
  if (!drag.on || e.pointerId !== drag.id) return;
  var mx = (e.clientX || 0) - drag.x, my = (e.clientY || 0) - drag.y;
  var md = Math.sqrt(mx * mx + my * my);
  if (md > drag.moved) drag.moved = md;
  applyDrag(localPoint(e));
  if (e.cancelable) e.preventDefault();
});

cv.addEventListener("pointerup", function(e){
  if (placeDrag.on && e.pointerId === placeDrag.id){
    placeDrag.on = false;
    if (S.placePos && placeValid(S.placePos[0], S.placePos[1])){
      try {
        if (tg && tg.HapticFeedback) tg.HapticFeedback.impactOccurred("light");
      } catch(err){}
      placeBall(S.placePos[0], S.placePos[1]);
    } else {
      toast("Там поставить нельзя");
    }
    return;
  }
  if (!drag.on || e.pointerId !== drag.id) return;
  endDrag(true);
});

cv.addEventListener("pointercancel", function(e){
  if (placeDrag.on && e.pointerId === placeDrag.id){
    placeDrag.on = false;
    return;
  }
  if (!drag.on || e.pointerId !== drag.id) return;
  endDrag(false);
});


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
  S.tutStep = -1;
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
  requestDraw();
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

/* resize на телефоне сыплется пачками (адресная строка, поворот) —
   пересобираем сцену один раз и только если размер правда изменился */
var rzT = 0;
window.addEventListener("resize", function(){
  checkRotate();
  if (rzT) clearTimeout(rzT);
  rzT = setTimeout(function(){ rzT = 0; resize(); }, 80);
});
window.addEventListener("orientationchange", function(){
  setTimeout(function(){ resize(); checkRotate(); }, 220);
});

/* ------------------------------- старт ------------------------------- */
resize(true);
checkRotate();
refreshMenu();
loadCards();
loadState();
</script>
</body>
</html>
"""
