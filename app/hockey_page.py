"""Страница СЮ-Хоккея: зимняя арена, меню, карты и живой матч.

Сезонные темы сюда не внедряются — арена всегда снежная. Карточки из
инвентаря меняют только рамку, свечение и частицы; на физику они не влияют.
"""

from __future__ import annotations

HOCKEY_PAGE = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>СЮ - Хоккей</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{
  --bg:#071424; --panel:#102b45; --panel2:#173a5b; --line:#2d5d84;
  --ink:#f2f9ff; --muted:#9fc2df; --acc:#5cc8ff; --acc2:#c7ecff;
  --ice:#dff3ff; --gold:#ffd66b; --red:#ff6f7a; --green:#7be3ad;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;user-select:none;
  -webkit-user-select:none;-webkit-touch-callout:none}
html,body{margin:0;height:100%;overflow:hidden;color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  overscroll-behavior:none;touch-action:none;
  background:radial-gradient(120% 80% at 50% -10%,#143a60,transparent 62%),
             linear-gradient(180deg,#071424,#030a12 78%)}
#cv{position:fixed;inset:0;width:100%;height:100%;display:block;touch-action:none;
  overscroll-behavior:none}
.screen{position:fixed;inset:0;z-index:20;display:flex;flex-direction:column;
  padding:calc(10px + env(safe-area-inset-top)) 14px calc(12px + env(safe-area-inset-bottom));
  background:linear-gradient(180deg,rgba(4,14,25,.88),rgba(3,10,18,.94));
  overflow:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;
  touch-action:pan-y}
.screen.off,.off{display:none !important}
h1{margin:0;font-size:clamp(22px,4.2vw,34px);font-weight:900;letter-spacing:2px;
  text-align:center;background:linear-gradient(180deg,#ffffff,#bde7ff 56%,#62bdf5);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  filter:drop-shadow(0 2px 0 rgba(0,0,0,.5))}
.sub{margin:4px 0 0;color:var(--muted);font-size:12px;text-align:center}
.row{display:flex;align-items:center;gap:8px}
.grow{flex:1;min-width:0}
.wrap{width:100%;max-width:920px;margin:auto}
.panel{background:linear-gradient(180deg,rgba(23,58,91,.96),rgba(11,30,49,.96));
  border:1px solid rgba(92,200,255,.28);border-radius:16px;padding:14px;
  box-shadow:0 14px 40px rgba(0,0,0,.48),inset 0 1px 0 rgba(255,255,255,.10)}
button{font-family:inherit;border:0;color:var(--ink);background:none;font-weight:800;
  font-size:13px;border-radius:12px;padding:12px 14px;cursor:pointer;
  -webkit-tap-highlight-color:transparent}
button:active{transform:scale(.985)}
.primary{background:linear-gradient(180deg,#c9efff,#62c5f8 54%,#2d87c4);
  color:#052036;border:1px solid #c9efff;
  box-shadow:0 8px 20px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.7)}
.ghost{background:linear-gradient(180deg,#1a4165,#0d2740);
  border:1px solid rgba(92,200,255,.3);box-shadow:inset 0 1px 0 rgba(255,255,255,.08)}
.big{width:100%;padding:14px;font-size:15px;letter-spacing:.4px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.cardbtn{position:relative;display:flex;align-items:center;gap:10px;padding:10px;
  border-radius:12px;background:linear-gradient(180deg,#173a5b,#0d2740);
  border:1px solid rgba(92,200,255,.24);text-align:left;min-height:60px}
.cardbtn.sel{border-color:#7be3ff;box-shadow:0 0 0 2px rgba(123,227,255,.25),0 0 18px rgba(92,200,255,.28)}
.puck{width:42px;height:42px;flex:0 0 42px;border-radius:50%;display:grid;place-items:center;
  font-size:20px;font-weight:900;color:#06182a;overflow:hidden;
  background:radial-gradient(circle at 32% 28%,#ffffff,#cfe8fa 60%,#7fb4d8);
  border:2px solid var(--acc)}
.puck img{width:100%;height:100%;object-fit:cover}
.cardbtn .nm{font-size:13px;font-weight:800;line-height:1.2}
.cardbtn .rr{font-size:11px;color:var(--muted);margin-top:3px}
.chip{display:inline-flex;align-items:center;gap:5px;padding:5px 10px;border-radius:999px;
  background:rgba(12,34,55,.9);border:1px solid rgba(92,200,255,.28);
  font-size:12px;font-weight:800}
.chip b{color:var(--acc2)}
.list{display:flex;flex-direction:column;gap:8px;margin-top:10px}
.item{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:11px;
  background:rgba(17,46,73,.8);border:1px solid rgba(92,200,255,.16);font-size:12px}
.item .elo{margin-left:auto;color:var(--gold);font-weight:900}
.item button{padding:7px 10px;font-size:11px}
.empty{padding:22px;text-align:center;color:var(--muted);font-size:12px}

/* ---------- матч ---------- */
#hud{position:fixed;inset:0;z-index:10;pointer-events:none;display:flex;
  flex-direction:column;justify-content:space-between;
  padding:calc(8px + env(safe-area-inset-top)) 12px calc(10px + env(safe-area-inset-bottom))}
#hud.off{display:none}
.hudtop{display:flex;align-items:flex-start;justify-content:space-between;gap:8px}
.side{min-width:0;max-width:32%;display:flex;flex-direction:column;align-items:center;gap:3px}
.side .nm{font-size:11px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
  text-shadow:0 2px 6px #000}
.side .el{font-size:10px;color:var(--gold);font-weight:900}
.avatar{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;
  font-size:16px;background:#123252;border:2px solid var(--acc);overflow:hidden;
  box-shadow:0 0 12px rgba(92,200,255,.35)}
.avatar img{width:100%;height:100%;object-fit:cover}
.score{display:flex;align-items:center;gap:8px;padding:5px 14px;border-radius:999px;
  background:rgba(4,17,30,.82);border:1px solid rgba(92,200,255,.3);
  box-shadow:0 6px 18px rgba(0,0,0,.45)}
.score b{font-size:24px;font-weight:900;line-height:1}
.score i{font-style:normal;color:var(--muted);font-size:14px}
.hudbot{display:flex;align-items:flex-end;justify-content:space-between;gap:8px}
.hint{font-size:10px;color:rgba(210,236,255,.72);text-shadow:0 2px 6px #000}
.iconbtn{pointer-events:auto;width:38px;height:38px;padding:0;display:grid;place-items:center;
  font-size:15px;border-radius:11px;background:rgba(9,28,46,.85);
  border:1px solid rgba(92,200,255,.3)}
#goalFlash{position:fixed;left:50%;top:38%;transform:translate(-50%,-50%) scale(.6);
  z-index:12;font-size:clamp(30px,8vw,64px);font-weight:900;letter-spacing:4px;
  color:#fff;text-shadow:0 0 18px #5cc8ff,0 4px 0 #0b3557;opacity:0;
  pointer-events:none;transition:transform .2s,opacity .2s}
#goalFlash.on{opacity:1;transform:translate(-50%,-50%) scale(1)}

/* ---------- поворот ---------- */
#rotate{position:fixed;inset:0;z-index:60;display:none;place-items:center;
  background:radial-gradient(circle at 50% 40%,#123754,#030a12 78%);text-align:center;
  padding:24px}
#rotate.on{display:grid}
.roticon{font-size:54px;animation:rot 2s ease-in-out infinite}
@keyframes rot{0%,25%{transform:rotate(0)}60%,100%{transform:rotate(-90deg)}}
#rotate h2{margin:12px 0 4px;font-size:19px}
#rotate p{margin:0 0 18px;color:var(--muted);font-size:12px}
#toast{position:fixed;left:50%;bottom:calc(22px + env(safe-area-inset-bottom));
  transform:translate(-50%,20px);z-index:80;background:rgba(7,24,39,.96);
  border:1px solid rgba(92,200,255,.35);border-radius:12px;padding:10px 16px;
  font-size:12px;font-weight:700;opacity:0;pointer-events:none;transition:.2s}
#toast.on{opacity:1;transform:translate(-50%,0)}
@media (max-height:430px){.panel{padding:10px}.big{padding:11px}.grid2{gap:7px}}
</style>
</head>
<body>
<canvas id="cv"></canvas>

<div id="hud" class="off">
  <div class="hudtop">
    <div class="side"><div class="avatar" id="avA">🏒</div><div class="nm" id="nmA">Ты</div><div class="el" id="elA">0</div></div>
    <div class="score"><b id="scA">0</b><i>:</i><b id="scB">0</b></div>
    <div class="side"><div class="avatar" id="avB">🏒</div><div class="nm" id="nmB">Соперник</div><div class="el" id="elB">0</div></div>
  </div>
  <div class="hudbot"><div class="hint" id="hint">Тяни свою ракетку</div>
    <button class="iconbtn" id="quit">↩</button></div>
</div>
<div id="goalFlash">ГОЛ!</div>

<div class="screen" id="menu">
  <div class="wrap">
    <h1>СЮ — ХОККЕЙ</h1>
    <p class="sub">Аэрохоккей до трёх голов · рейтинг с нуля</p>
    <div class="panel" style="margin-top:12px;text-align:center">
      <div class="row" style="justify-content:center;flex-wrap:wrap;gap:6px">
        <span class="chip">ELO <b id="mElo">0</b></span>
        <span class="chip">Пик <b id="mPeak">0</b></span>
        <span class="chip">Побед <b id="mWins">0</b></span>
      </div>
      <div id="mCard" style="margin-top:10px;font-size:12px;color:var(--muted)"></div>
    </div>
    <div class="grid2" style="margin-top:12px">
      <button class="primary big" id="bTrain">Тренировка</button>
      <button class="primary big" id="bPlay">Играть · боты</button>
      <button class="ghost big" id="bOnline">Онлайн</button>
      <button class="ghost big" id="bCard">Карточка</button>
      <button class="ghost big" id="bTop">Таблица лидеров</button>
      <button class="ghost big" id="bRewards">Награды</button>
    </div>
    <div class="sub" style="margin-top:12px">Карточка влияет только на рамку и свечение. Без ставок и звуков.</div>
  </div>
</div>

<div class="screen off" id="cards">
  <div class="wrap">
    <div class="row"><button class="ghost" id="cardsBack">← Назад</button><div class="grow"></div><span class="chip">Выбери ракетку</span></div>
    <h1 style="margin-top:12px;font-size:24px">Карточки</h1>
    <p class="sub">Визуал по редкости — на игру не влияет</p>
    <div class="panel" style="margin-top:12px"><div class="grid3" id="cardGrid"></div></div>
  </div>
</div>

<div class="screen off" id="online">
  <div class="wrap">
    <div class="row"><button class="ghost" id="onBack">← Назад</button><div class="grow"></div><span class="chip" id="onElo">ELO 0</span></div>
    <h1 style="margin-top:12px;font-size:24px">Онлайн</h1>
    <p class="sub">Быстрый поиск ±150 ELO с расширением</p>
    <div class="grid2" style="margin-top:12px">
      <button class="primary big" id="bQuick">Быстрый матч</button>
      <button class="ghost big" id="bCreate">Создать комнату</button>
    </div>
    <div class="panel" style="margin-top:12px"><div id="roomList"></div></div>
  </div>
</div>

<div class="screen off" id="top">
  <div class="wrap">
    <div class="row"><button class="ghost" id="topBack">← Назад</button><div class="grow"></div><span class="chip">Топ 20</span></div>
    <h1 style="margin-top:12px;font-size:24px">Таблица лидеров</h1>
    <div class="panel" style="margin-top:12px"><div class="list" id="topList"></div></div>
  </div>
</div>

<div class="screen off" id="rewards">
  <div class="wrap">
    <div class="row"><button class="ghost" id="rwBack">← Назад</button><div class="grow"></div><span class="chip">По пику ELO</span></div>
    <h1 style="margin-top:12px;font-size:24px">Награды</h1>
    <div class="panel" style="margin-top:12px"><div class="list" id="rwList"></div></div>
  </div>
</div>

<div class="screen off" id="result">
  <div class="wrap" style="max-width:520px">
    <div class="panel" style="text-align:center">
      <h1 id="rsTitle" style="font-size:28px">Победа</h1>
      <p class="sub" id="rsScore">3 : 0</p>
      <div style="margin:16px 0"><span class="chip" style="font-size:16px;padding:9px 16px">ELO <b id="rsDelta">+16</b></span></div>
      <div id="rsRewards" class="sub" style="margin-bottom:14px"></div>
      <div class="grid2">
        <button class="primary big" id="rsAgain">Ещё раз</button>
        <button class="ghost big" id="rsMenu">В меню</button>
      </div>
    </div>
  </div>
</div>

<div id="rotate"><div>
  <div class="roticon">📱</div>
  <h2>Поверни телефон</h2>
  <p>Хоккей работает только в горизонтали</p>
  <button class="primary" id="rotok">Понятно</button>
</div></div>
<div id="toast"></div>

<script>
"use strict";
/* ===================================================================== *
 *  СЮ-Хоккей: клиент. Ракетку тащим пальцем, шайбу считает сервер.
 * ===================================================================== */

var tg = (window.Telegram && window.Telegram.WebApp) ? window.Telegram.WebApp : null;
var INIT = "";
/* Mini App сам закрывается swipe вниз. В горизонтали палец идёт от ракетки
   вниз — без блокировки он утаскивает всё окно за собой. */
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

function $(id){ return document.getElementById(id); }
function clamp(v,a,b){ return v<a?a:(v>b?b:v); }
function fmt(n){ n=Math.round(Number(n)||0); var s=String(Math.abs(n)),o="",k=0;
  for(var i=s.length-1;i>=0;i--){o=s.charAt(i)+o;k++;if(k%3===0&&i>0)o=" "+o;}
  return (n<0?"-":"")+o; }
var tt=0;
function toast(msg){ var el=$("toast"); el.textContent=String(msg||"Ошибка");
  el.classList.add("on"); if(tt)clearTimeout(tt);
  tt=setTimeout(function(){el.classList.remove("on");},2500); }

var RCOL = {
  rare:"#dfe9f5", superrare:"#63b8ff", epic:"#b57bff", mythic:"#ff6a6a",
  legendary:"#ffd45c", secret:"#8290a6", ultimate:"#5ff0ff", ultra:"#ff8ae6",
  teacher:"#c69a6b"
};
var S = {
  cfg:{}, state:null, cards:[], card:"", room:null, world:null, screenId:"",
  renderWorld:null, render:null, localTarget:null,
  ws:null, connected:false, lastGoal:-1, trail:[], flakes:[], sparks:[],
  images:{}, drag:{on:false,id:-1}, sendAt:0, quitArmed:false, aimMode:""
};

function api(path, body){
  var h={"Content-Type":"application/json"};
  if (INIT) h["X-Telegram-Init-Data"]=INIT;
  return fetch(path,{method:"POST",headers:h,body:JSON.stringify(body||{})})
    .then(function(r){return r.json().then(function(j){
      if(!r.ok || (j && j.error)) throw new Error((j&&j.error)||("HTTP "+r.status));
      return j;
    });});
}
function show(id){
  S.screenId=id;
  ["menu","cards","online","top","rewards","result"].forEach(function(k){
    var el=$(k); if(el) el.classList.toggle("off", k!==id);
  });
  $("hud").classList.toggle("off", id!=="match");
  if(id==="match") startLoop();
}
function esc(s){ return String(s==null?"":s).replace(/[&<>"]/g,function(c){
  return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"}[c]; }); }

/* ------------------------------ меню -------------------------------- */
function renderMenu(){
  var r=S.state&&S.state.rating||{};
  $("mElo").textContent=fmt(r.elo||0);
  $("mPeak").textContent=fmt(r.peak||0);
  $("mWins").textContent=fmt(r.wins||0);
  var chosen=null;
  for(var i=0;i<S.cards.length;i++) if(S.cards[i].card_id===S.card) chosen=S.cards[i];
  $("mCard").innerHTML=chosen
    ? "Ракетка: <b style='color:"+RCOL[chosen.rarity]+"'>"+esc(chosen.name)+"</b>"
    : "Ракетка: стандартная шайба (выбери карточку в инвентаре)";
  var onElo=$("onElo"); if(onElo) onElo.textContent="ELO "+fmt(r.elo||0);
}
function renderCards(){
  var box=$("cardGrid");
  if(!S.cards.length){ box.innerHTML="<div class='empty'>В инвентаре нет карточек</div>"; return; }
  box.innerHTML=S.cards.map(function(c){
    var art=c.image ? "<img src='"+esc(c.image)+"' alt=''>"
                    : esc(c.emoji||"🏒");
    return "<button class='cardbtn"+(c.card_id===S.card?" sel":"")+"' data-id='"+esc(c.card_id)+"'>"+
      "<span class='puck' style='border-color:"+RCOL[c.rarity]+"'>"+art+"</span>"+
      "<span class='grow'><span class='nm'>"+esc(c.name)+"</span>"+
      "<span class='rr' style='color:"+RCOL[c.rarity]+"'>"+esc(c.rarity_title||c.rarity)+"</span></span>"+
      "</button>";
  }).join("");
  var btns=box.querySelectorAll(".cardbtn");
  for(var i=0;i<btns.length;i++){
    btns[i].onclick=function(){
      var id=this.getAttribute("data-id");
      api("/api/hockey/card",{card_id:id}).then(function(d){
        S.card=d.card||""; renderCards(); renderMenu(); toast("Ракетка выбрана");
      }).catch(function(e){toast(e.message);});
    };
  }
}
function renderRooms(){
  var box=$("roomList"), rooms=(S.state&&S.state.rooms)||[];
  if(!rooms.length){ box.innerHTML="<div class='empty'>Открытых комнат нет — создай свою</div>"; return; }
  box.innerHTML=rooms.map(function(r){
    return "<div class='item'><span>🏒</span><span class='grow'>"+esc(r.name)+"</span>"+
      "<span class='elo'>"+fmt(r.elo)+" ELO</span>"+
      "<button class='primary' data-room='"+r.id+"'>Войти</button></div>";
  }).join("");
  var btns=box.querySelectorAll("button[data-room]");
  for(var i=0;i<btns.length;i++){
    btns[i].onclick=function(){
      var id=Number(this.getAttribute("data-room"));
      api("/api/hockey/join",{room_id:id,card_id:S.card}).then(function(d){
        S.room=d.room; startMatchView();
      }).catch(function(e){toast(e.message);});
    };
  }
}
function renderTop(){
  var list=(S.state&&S.state.top)||[];
  $("topList").innerHTML=list.length?list.map(function(p,i){
    return "<div class='item'><b style='width:26px;color:var(--muted)'>"+(i+1)+"</b>"+
      "<span class='grow'>"+esc(p.name)+"</span>"+
      "<span class='elo'>"+fmt(p.elo)+"</span></div>";
  }).join(""):"<div class='empty'>Пока никто не играл</div>";
}
function renderRewards(){
  var list=(S.state&&S.state.rewards)||[];
  $("rwList").innerHTML=list.map(function(r){
    return "<div class='item'><span>"+(r.got?"✅":"🔒")+"</span>"+
      "<span class='grow'>"+esc(r.title)+"</span>"+
      "<span class='elo'>"+fmt(r.elo)+"</span></div>";
  }).join("");
}

/* ------------------------------ матч -------------------------------- */
function loadState(){
  return api("/api/hockey/state",{}).then(function(d){
    S.state=d; S.cfg=d.config||S.cfg; S.cards=d.cards||[]; S.card=d.card||"";
    // размеры ракетки и шайбы пришли с сервера — пересобираем сцену под них
    resize();
    for(var ci=0;ci<S.cards.length;ci++){
      var c=S.cards[ci];
      if(c.image && !S.images[c.card_id]){
        var im=new Image(); im.src=c.image; S.images[c.card_id]=im;
      }
    }
    renderMenu(); renderCards(); renderRooms(); renderTop(); renderRewards();
    if(d.room && d.room.status!=="done"){
      S.room=d.room; setWorld(d.room.world); startMatchView();
    }
    return d;
  }).catch(function(e){ toast(e.message); });
}
function startMatchView(){
  show("match");
  S.render=null; S.localTarget=null; S.lastGoal=-1;
  var room=S.room||{};
  var seats=room.seats||[];
  var a=seats[0]||{}, b=seats[1]||{};
  $("nmA").textContent=a.name||"Ты"; $("nmB").textContent=b.name||"Соперник";
  $("elA").textContent=fmt(a.elo||0); $("elB").textContent=fmt(b.elo||0);
  var sc=(S.world&&S.world.score)||room.score||[0,0];
  $("scA").textContent=sc[0]||0; $("scB").textContent=sc[1]||0;
  setAvatar("avA",a); setAvatar("avB",b);
  $("hint").textContent=room.kind==="training"?"Тренировка · ELO не меняется":"Тяни ракетку по своей половине";
  S.quitArmed=false; $("quit").textContent="↩";
  connect();
}
function setAvatar(id,seat){
  var el=$(id), color=RCOL[seat.rarity||"rare"]||"#5cc8ff";
  el.style.borderColor=color; el.style.boxShadow="0 0 12px "+color+"66";
  if(seat.card_id && S.images[seat.card_id]){
    el.innerHTML="<img src='"+S.images[seat.card_id]+"' alt=''>";
  } else {
    el.textContent=(seat.bot?"🤖":"🏒");
  }
}
function connect(){
  if(S.ws){ try{S.ws.close();}catch(e){} S.ws=null; }
  if(!S.room) return;
  var proto=(location.protocol==="https:"?"wss://":"ws://");
  var url=proto+location.host+"/ws/hockey?init="+encodeURIComponent(INIT);
  if(DEV_UID_HINT) url+="&dev=1";
  var ws=new WebSocket(url);
  S.ws=ws; S.connected=false;
  ws.onopen=function(){
    S.connected=true;
    ws.send(JSON.stringify({t:"join",room:S.room.id}));
  };
  ws.onmessage=function(ev){
    var d; try{d=JSON.parse(ev.data);}catch(e){return;}
    if(d.t==="hello") return;
    if(d.t==="state"){ applyState(d.room,d.payload); return; }
    if(d.t==="left"){ show("menu"); loadState(); }
  };
  ws.onclose=function(){ S.connected=false; };
  ws.onerror=function(){ toast("Соединение потеряно"); };
}
var DEV_UID_HINT=false;
function setWorld(world){
  S.world=world||null; S.render=null; S.renderWorld=null;
  S.localTarget=null; S.trail=[]; S.lastGoal=-1;
}
function cloneWorld(w){
  if(!w) return null;
  return {
    puck:(w.puck||[]).slice(),
    paddles:(w.paddles||[]).map(function(p){return p.slice();}),
    score:(w.score||[]).slice()
  };
}
/* Сервер присылает 60 кадров/сек, а экран рисует 60 — без сглаживания
   получается «лестница». Тянем позиции к последнему кадру, но свою ракетку
   рисуем сразу по пальцу: она не должна ждать ответа от сервера. */
function blendedWorld(){
  if(!S.world) return null;
  if(!S.render){ S.render=cloneWorld(S.world); return S.render; }
  var out=S.render, fresh=S.world, k=0.62;
  function mix(a,b){ return a+(b-a)*k; }
  if(fresh.puck && out.puck && fresh.puck.length>=2 && out.puck.length>=2){
    out.puck[0]=mix(out.puck[0],fresh.puck[0]);
    out.puck[1]=mix(out.puck[1],fresh.puck[1]);
    if(fresh.puck.length>=4 && out.puck.length>=4){
      out.puck[2]=mix(out.puck[2],fresh.puck[2]);
      out.puck[3]=mix(out.puck[3],fresh.puck[3]);
    }
  }
  var mine=myIndex();
  for(var i=0;i<(fresh.paddles||[]).length;i++){
    if(!out.paddles[i]) out.paddles[i]=fresh.paddles[i].slice();
    var p=out.paddles[i], q=fresh.paddles[i];
    if(i===mine && S.localTarget){
      p[0]=S.localTarget[0]; p[1]=S.localTarget[1];
      p[2]=0; p[3]=0;
    } else {
      p[0]=mix(p[0],q[0]); p[1]=mix(p[1],q[1]);
      if(q.length>=4 && p.length>=4){ p[2]=mix(p[2],q[2]); p[3]=mix(p[3],q[3]); }
    }
  }
  out.score=(fresh.score||out.score||[0,0]).slice();
  return out;
}
function applyState(room,world){
  if(!room) return;
  S.room=room;
  S.world=world||room.world||null;
  var sc=(world&&world.score)||room.score||[0,0];
  $("scA").textContent=sc[0]||0; $("scB").textContent=sc[1]||0;
  var g=(world&&world.goal&&world.goal.tick)||0;
  if(g && g!==S.lastGoal){
    S.lastGoal=g; flashGoal(); burst((world.score&&world.score[0]||0)+":"+(world.score&&world.score[1]||0));
  }
  if(world&&world.puck&&world.puck.length>=2){
    S.trail.push([world.puck[0],world.puck[1]]);
    if(S.trail.length>14) S.trail.shift();
  }
  if(room.status==="done") showResult(room);
}
function flashGoal(){
  var el=$("goalFlash"); el.classList.add("on");
  setTimeout(function(){el.classList.remove("on");},850);
}
function showResult(room){
  var me=room.my_seat||0, seat=room.seats&&room.seats[me]||{}, opp=room.seats&&room.seats[1-me]||{};
  var score=room.score||[0,0], mine=score[me]||0, his=score[1-me]||0;
  var won=room.winner===me;
  $("rsTitle").textContent=won?"Победа":(room.winner<0?"Ничья":"Поражение");
  $("rsTitle").style.color=won?"var(--green)":(room.winner<0?"var(--muted)":"var(--red)");
  $("rsScore").textContent=mine+" : "+his+" · "+(room.finished_by==="quit"?"выход из матча":"до трёх голов");
  $("rsDelta").textContent=(seat.delta>0?"+":"")+(seat.delta||0);
  $("rsDelta").style.color=(seat.delta||0)>0?"var(--green)":"var(--red)";
  $("rsRewards").textContent=(room.kind==="training"?"Тренировка — рейтинг не тронут":
    "Соперник: "+esc(opp.name||"—")+" · "+(seat.outcome==="win"?"победа":"поражение"));
  show("result");
  loadState();
}
function begin(mode){
  api("/api/hockey/start",{mode:mode,card_id:S.card}).then(function(d){
    S.room=d.room; setWorld(d.room.world);
    startMatchView();
  }).catch(function(e){toast(e.message);});
}

/* ------------------------------ арена -------------------------------
   Каждый кадр раньше рисовал фон, лёд с тенью-размытием, разметку и
   ворота заново. Теперь статика (фон + лёд + ворота) собирается один раз
   в буфер bg, шайба — в спрайт, а кадр только переносит картинки и
   двигает снежинки. Цикл крутится лишь пока открыт матч. */
var cv=$("cv"), ctx=cv.getContext("2d"), W=0,H=0,DPR=1;
var view={sc:120,ox:0,oy:0};
var bgCanvas=null, puckSprite=null, puckHalf=0, puckR=0, puckScale=0;
var rafOn=false;
function resize(){
  DPR=Math.min(2,window.devicePixelRatio||1);
  W=cv.clientWidth||window.innerWidth||800; H=cv.clientHeight||window.innerHeight||420;
  cv.width=Math.round(W*DPR); cv.height=Math.round(H*DPR);
  ctx.setTransform(DPR,0,0,DPR,0,0);
  var cfg=S.cfg||{w:2,h:1.2};
  var pad=Math.max(6,Math.min(W,H)*0.035);
  view.sc=Math.min((W-pad*2)/(cfg.w||2),(H-pad*2)/(cfg.h||1.2));
  view.ox=(W-(cfg.w||2)*view.sc)/2;
  view.oy=(H-(cfg.h||1.2)*view.sc)/2;
  initFlakes();
  buildBg();
  buildPuck();
}
function buildBg(){
  if(!W||!H) return;
  bgCanvas=document.createElement("canvas");
  bgCanvas.width=Math.max(1,Math.round(W*DPR));
  bgCanvas.height=Math.max(1,Math.round(H*DPR));
  var g=bgCanvas.getContext("2d");
  g.setTransform(DPR,0,0,DPR,0,0);
  var main=ctx; ctx=g;
  try{
    var bg=ctx.createLinearGradient(0,0,0,H);
    bg.addColorStop(0,"#0a2038");bg.addColorStop(1,"#030c16");
    ctx.fillStyle=bg;ctx.fillRect(0,0,W,H);
    drawRink();
  } finally { ctx=main; }
}
function buildPuck(){
  var r=(S.cfg&&S.cfg.puck_r||0.042)*view.sc;
  if(!r||r<1) return;
  if(puckSprite && Math.abs(r-puckR)<0.2 && puckScale===DPR) return;
  puckR=r; puckScale=DPR;
  var pad=Math.max(3,r*0.5);
  var side=Math.max(2,Math.ceil((r*2+pad*2)*DPR));
  puckHalf=side/DPR/2;
  puckSprite=document.createElement("canvas");
  puckSprite.width=side;puckSprite.height=side;
  var g=puckSprite.getContext("2d");
  g.setTransform(DPR,0,0,DPR,0,0);
  var x=puckHalf,y=puckHalf;
  var gr=g.createRadialGradient(x-r*.3,y-r*.4,r*.15,x,y,r);
  gr.addColorStop(0,"#ffffff");gr.addColorStop(.6,"#24435c");gr.addColorStop(1,"#0a1c2c");
  g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fillStyle=gr;g.fill();
  g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.strokeStyle="rgba(180,230,255,.35)";g.lineWidth=1;g.stroke();
}
function sx(x){ return view.ox+(x+1)*view.sc; }
function sy(y){ return view.oy+(y+0.6)*view.sc; }
function toWorld(px,py){ return [(px-view.ox)/view.sc-1,(py-view.oy)/view.sc-0.6]; }
function rr(x,y,w,h,r){
  r=Math.min(r,w/2,h/2);
  ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);
  ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);
  ctx.arcTo(x,y,x+w,y,r);ctx.closePath();
}
function initFlakes(){
  S.flakes=[];
  var n=(window.__PERF&&window.__PERF.lite)?16:46;
  for(var i=0;i<n;i++) S.flakes.push({
    x:Math.random()*W,y:Math.random()*H,r:0.6+Math.random()*2.1,
    s:0.15+Math.random()*0.5,p:Math.random()*6.28
  });
}
function drawFlakes(t){
  ctx.save();
  for(var i=0;i<S.flakes.length;i++){
    var f=S.flakes[i];
    f.y+=f.s; f.x+=Math.sin(t*0.0007+f.p)*0.16;
    if(f.y>H+4){f.y=-4;f.x=Math.random()*W;}
    ctx.globalAlpha=0.22+Math.sin(t*0.001+f.p)*0.08;
    ctx.fillStyle="#ffffff";ctx.beginPath();
    ctx.arc(f.x,f.y,f.r,0,Math.PI*2);ctx.fill();
  }
  ctx.restore();
}
function drawRink(){
  var x=sx(-1),y=sy(-0.6),w=2*view.sc,h=1.2*view.sc;
  var g=ctx.createLinearGradient(x,y,x+w,y+h);
  g.addColorStop(0,"#eaf8ff");g.addColorStop(.45,"#bcdff4");g.addColorStop(1,"#8fc4e6");
  ctx.save();
  ctx.shadowColor="rgba(92,200,255,.5)";ctx.shadowBlur=28;
  rr(x,y,w,h,Math.max(16,view.sc*0.16));ctx.fillStyle=g;ctx.fill();
  ctx.restore();
  ctx.save();rr(x,y,w,h,Math.max(16,view.sc*0.16));ctx.clip();
  // ледовая «штриховка»
  ctx.globalAlpha=.08;ctx.strokeStyle="#ffffff";ctx.lineWidth=1;
  for(var i=-H;i<W+H;i+=26){ctx.beginPath();ctx.moveTo(i,0);ctx.lineTo(i-140,H);ctx.stroke();}
  ctx.globalAlpha=1;
  ctx.strokeStyle="rgba(20,80,130,.42)";ctx.lineWidth=Math.max(1.2,view.sc*.012);
  ctx.beginPath();ctx.moveTo(sx(0),y+6);ctx.lineTo(sx(0),y+h-6);ctx.stroke();
  ctx.beginPath();ctx.arc(sx(0),sy(0),view.sc*0.19,0,Math.PI*2);ctx.stroke();
  ctx.beginPath();ctx.arc(sx(0),sy(0),view.sc*0.035,0,Math.PI*2);ctx.fillStyle="rgba(20,80,130,.4)";ctx.fill();
  for(var side=0;side<2;side++){
    var gx=(side===0?x:x+w);
    ctx.beginPath();ctx.arc(gx,sy(0),view.sc*0.28,-1.15,1.15);
    if(side===1){ctx.beginPath();ctx.arc(gx,sy(0),view.sc*0.28,Math.PI-1.15,Math.PI+1.15);}
    ctx.strokeStyle="rgba(20,90,140,.36)";ctx.stroke();
  }
  ctx.restore();
  // ворота
  var gh=0.38*view.sc, gw=0.11*view.sc;
  drawGoal(x-gw,sy(0)-gh,gw,gh*2,"#5cc8ff");
  drawGoal(x+w,sy(0)-gh,gw,gh*2,"#ff9f9f");
}
function drawGoal(x,y,w,h,col){
  ctx.save();ctx.fillStyle="rgba(5,25,44,.85)";rr(x,y,w,h,4);ctx.fill();
  ctx.strokeStyle=col;ctx.lineWidth=2;ctx.stroke();
  ctx.globalAlpha=.35;ctx.fillStyle=col;
  for(var i=0;i<6;i++) ctx.fillRect(x+2,y+3+i*(h-6)/6,w-4,1);
  ctx.restore();
}
function rarityOf(seat){
  if(seat&&seat.rarity) return seat.rarity;
  var id=seat&&seat.card_id;
  for(var i=0;i<S.cards.length;i++) if(S.cards[i].card_id===id) return S.cards[i].rarity;
  return "rare";
}
function drawPaddle(pad,seat,idx,t){
  var x=sx(pad[0]),y=sy(pad[1]),r=(S.cfg.pad_r||0.085)*view.sc;
  var col=RCOL[rarityOf(seat)]||"#5cc8ff";
  var ang=Math.atan2(pad[3]||0,pad[2]||0);
  if(Math.hypot(pad[2]||0,pad[3]||0)<0.1) ang=idx===0?0:Math.PI;
  ctx.save();ctx.translate(x,y);ctx.rotate(ang*0.18);
  // мягкое свечение кольцом вместо размытия тени: оно каждый кадр
  // съедает миллисекунды на слабых телефонах
  ctx.globalAlpha=.22;ctx.beginPath();ctx.arc(0,0,r+9,0,Math.PI*2);
  ctx.fillStyle=col;ctx.fill();ctx.globalAlpha=1;
  ctx.beginPath();ctx.arc(0,0,r+4,0,Math.PI*2);
  ctx.fillStyle="rgba(6,25,43,.92)";ctx.fill();
  ctx.lineWidth=3;ctx.strokeStyle=col;ctx.stroke();
  ctx.beginPath();ctx.arc(0,0,r-1,0,Math.PI*2);ctx.clip();
  var img=S.images[seat&&seat.card_id];
  if(img && img.complete && img.naturalWidth){
    ctx.drawImage(img,-r,-r,r*2,r*2);
  } else {
    ctx.fillStyle=col;ctx.globalAlpha=.32;ctx.fillRect(-r,-r,r*2,r*2);
    ctx.globalAlpha=1;ctx.font=Math.round(r*1.1)+"px sans-serif";
    ctx.textAlign="center";ctx.textBaseline="middle";
    ctx.fillText((seat&&seat.emoji)||"🏒",0,1);
  }
  ctx.restore();
  // только визуальные частицы вокруг редких ракеток
  var rare=rarityOf(seat);
  if(rare!=="rare"){
    ctx.save();ctx.globalAlpha=.5+Math.sin(t*.005+idx)*.18;ctx.fillStyle=col;
    for(var i=0;i<3;i++){
      var a=t*.0015+i*2.094+idx;
      ctx.beginPath();ctx.arc(x+Math.cos(a)*(r+8),y+Math.sin(a)*(r+8),1.7,0,Math.PI*2);ctx.fill();
    }
    ctx.restore();
  }
}
function drawPuck(t){
  var p=(S.renderWorld||S.world)&&(S.renderWorld||S.world).puck;
  if(!p) return;
  ctx.save();
  for(var i=0;i<S.trail.length;i++){
    var q=S.trail[i],a=(i+1)/S.trail.length;
    ctx.globalAlpha=a*.22;ctx.fillStyle="#cfefff";
    ctx.beginPath();ctx.arc(sx(q[0]),sy(q[1]),(S.cfg.puck_r||0.042)*view.sc*a,0,Math.PI*2);ctx.fill();
  }
  ctx.globalAlpha=1;
  var x=sx(p[0]),y=sy(p[1]),r=(S.cfg.puck_r||0.042)*view.sc;
  if(puckSprite){
    // тень-подложка без размытия: оно каждый кадр — табу на слабом телефоне
    ctx.globalAlpha=.35;ctx.fillStyle="#001426";
    ctx.beginPath();ctx.ellipse(x,y+r*.22,r*1.04,r*.92,0,0,Math.PI*2);ctx.fill();
    ctx.globalAlpha=1;
    ctx.drawImage(puckSprite,x-puckHalf,y-puckHalf,puckHalf*2,puckHalf*2);
  } else {
    var g=ctx.createRadialGradient(x-r*.3,y-r*.4,r*.15,x,y,r);
    g.addColorStop(0,"#ffffff");g.addColorStop(.6,"#24435c");g.addColorStop(1,"#0a1c2c");
    ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=g;ctx.fill();
  }
  ctx.restore();
}
function burst(text){
  for(var i=0;i<34;i++) S.sparks.push({
    x:W/2+(Math.random()-.5)*80,y:H/2+(Math.random()-.5)*40,
    vx:(Math.random()-.5)*7,vy:(Math.random()-.5)*7-2,
    life:1,col:Math.random()<.5?"#bde7ff":"#ffffff"
  });
}
function drawSparks(){
  for(var i=S.sparks.length-1;i>=0;i--){
    var s=S.sparks[i];s.x+=s.vx;s.y+=s.vy;s.vy+=.16;s.life-=.02;
    if(s.life<=0){S.sparks.splice(i,1);continue;}
    ctx.globalAlpha=s.life;ctx.fillStyle=s.col;
    ctx.beginPath();ctx.arc(s.x,s.y,2*s.life+0.5,0,Math.PI*2);ctx.fill();
  }
  ctx.globalAlpha=1;
}
function frame(t){
  rafOn=false;
  if(S.screenId!=="match") return;   // меню и результаты — цикл спит
  if(bgCanvas) ctx.drawImage(bgCanvas,0,0,W,H);
  else { ctx.fillStyle="#04101c"; ctx.fillRect(0,0,W,H); }
  S.renderWorld=blendedWorld();
  if(S.renderWorld){
    var seats=(S.room&&S.room.seats)||[];
    var ps=S.renderWorld.paddles||[];
    for(var i=0;i<ps.length;i++) drawPaddle(ps[i],seats[i]||{},i,t);
    drawPuck(t);
  }
  drawFlakes(t);drawSparks();
  rafOn=true;
  requestAnimationFrame(frame);
}
function startLoop(){
  if(!rafOn && S.screenId==="match"){ rafOn=true; requestAnimationFrame(frame); }
}

/* --------------------------- управление ----------------------------- */
cv.addEventListener("touchmove",function(e){ if(e.cancelable)e.preventDefault(); },{passive:false});
function localPoint(e){ var r=cv.getBoundingClientRect(); return [e.clientX-r.left,e.clientY-r.top]; }
function myIndex(){ return S.room&&S.room.my_seat>=0?S.room.my_seat:0; }
function canDrag(){
  return S.ws && S.connected && S.world && S.room && S.room.status==="play";
}
function sendTarget(pt){
  var w=toWorld(pt[0],pt[1]);
  var side=myIndex(), c=hockeyClamp(side,w[0],w[1]);
  S.localTarget=c;
  var pad=S.world&&S.world.paddles&&S.world.paddles[side];
  if(pad){pad[0]=c[0];pad[1]=c[1];}
  var now=Date.now();
  if(now-S.sendAt<8) return;
  S.sendAt=now;
  try{S.ws.send(JSON.stringify({t:"paddle",x:c[0],y:c[1]}));}catch(e){}
}
function hockeyClamp(side,x,y){
  var m=0.091, hx=1, hy=0.6;
  if(side===0) x=Math.min(-m,Math.max(-hx+m,x));
  else x=Math.max(m,Math.min(hx-m,x));
  y=Math.min(hy-m,Math.max(-hy+m,y));
  return [x,y];
}
cv.addEventListener("pointerdown",function(e){
  if(!canDrag()||S.drag.on) return;
  var pt=localPoint(e), w=toWorld(pt[0],pt[1]);
  var me=myIndex();
  var pad=(S.renderWorld&&S.renderWorld.paddles&&S.renderWorld.paddles[me])
          ||(S.world&&S.world.paddles&&S.world.paddles[me]);
  if(!pad) return;
  var dist=Math.hypot(w[0]-pad[0],w[1]-pad[1]);
  if(dist>0.22) return;
  S.drag.on=true;S.drag.id=e.pointerId;
  try{cv.setPointerCapture(e.pointerId);}catch(err){}
  sendTarget(pt);
  if(e.cancelable)e.preventDefault();
});
cv.addEventListener("pointermove",function(e){
  if(!S.drag.on||e.pointerId!==S.drag.id) return;
  sendTarget(localPoint(e));
  if(e.cancelable)e.preventDefault();
});
function endDrag(){ S.drag.on=false;S.drag.id=-1; }
cv.addEventListener("pointerup",function(e){
  if(e.pointerId===S.drag.id) endDrag();
});
cv.addEventListener("pointercancel",function(e){
  if(e.pointerId===S.drag.id) endDrag();
});

/* ------------------------------ кнопки ------------------------------ */
$("bTrain").onclick=function(){begin("training");};
$("bPlay").onclick=function(){begin("bot");};
$("bOnline").onclick=function(){show("online");renderRooms();};
$("bCard").onclick=function(){show("cards");renderCards();};
$("bTop").onclick=function(){show("top");renderTop();};
$("bRewards").onclick=function(){show("rewards");renderRewards();};
$("cardsBack").onclick=function(){show("menu");};
$("onBack").onclick=function(){show("menu");};
$("topBack").onclick=function(){show("menu");};
$("rwBack").onclick=function(){show("menu");};
$("bQuick").onclick=function(){
  api("/api/hockey/match",{card_id:S.card}).then(function(d){
    S.room=d.room;setWorld(d.room.world);startMatchView();
  }).catch(function(e){toast(e.message);});
};
$("bCreate").onclick=function(){
  api("/api/hockey/start",{mode:"pvp",card_id:S.card}).then(function(d){
    S.room=d.room;setWorld(d.room.world);startMatchView();
  }).catch(function(e){toast(e.message);});
};
$("quit").onclick=function(){
  if(!S.quitArmed){ S.quitArmed=true;$("quit").textContent="?";
    setTimeout(function(){S.quitArmed=false;$("quit").textContent="↩";},3000); return; }
  api("/api/hockey/leave",{}).then(function(){
    if(S.ws){try{S.ws.close();}catch(e){}}
    show("menu");loadState();
  }).catch(function(e){toast(e.message);});
};
$("rsMenu").onclick=function(){show("menu");loadState();};
$("rsAgain").onclick=function(){
  var kind=(S.room&&S.room.kind)||"bot";
  if(kind==="pvp"){
    api("/api/hockey/match",{card_id:S.card}).then(function(d){
      S.room=d.room;setWorld(d.room.world);startMatchView();
    }).catch(function(e){toast(e.message);});
  } else begin(kind);
};
$("rotok").onclick=function(){ checkRotate(); };

function needRotate(){ return window.innerHeight>window.innerWidth; }
function checkRotate(){
  $("rotate").classList.toggle("on",needRotate());
  keepScreenLocked();
  if(!needRotate() && tg && tg.isVersionAtLeast && tg.isVersionAtLeast("8.0")){
    try{ if(tg.requestFullscreen) tg.requestFullscreen(); }catch(e){}
  }
}
window.addEventListener("resize",function(){resize();checkRotate();});
window.addEventListener("orientationchange",function(){
  setTimeout(function(){resize();checkRotate();},220);
});
resize();checkRotate();loadState();
</script>
</body>
</html>
"""
