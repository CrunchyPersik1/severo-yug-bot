"""Страница секретного босса: лобби и арена на канвасе."""

from __future__ import annotations

BOSS_PAGE = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>Санта Егор</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{--ink:#eef4ff;--muted:#9fb0c8;--bg:#080d16;--panel:#111a26;--acc:#ff5a5a;--gold:#ffd166}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;user-select:none}
html,body{margin:0;height:100%;overflow:hidden;background:var(--bg);color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
#cv{position:fixed;inset:0;display:block;touch-action:none}
.hud{position:fixed;inset:0;pointer-events:none;z-index:5}
.hud > *{pointer-events:auto}

/* визуальная новелла */
.vn{position:fixed;inset:0;z-index:15;display:flex;flex-direction:column;
  justify-content:flex-end;background:#05080e}
.vn.on{display:flex}
.vnbg{position:absolute;inset:0;background:url("/images/event/map.jpg") center/cover no-repeat;
  filter:saturate(.9) brightness(.55)}
.vndash{position:absolute;inset:0;background:linear-gradient(180deg,transparent 40%,rgba(5,8,14,.92) 78%)}
.vnface{position:absolute;left:50%;bottom:216px;transform:translateX(-50%);
  max-width:min(58vw,230px);max-height:38vh;width:auto;height:auto;
  object-fit:contain;border-radius:16px;border:2px solid rgba(255,255,255,.22);
  box-shadow:0 18px 40px rgba(0,0,0,.6);background:#0b1220}
.vnexit{position:absolute;left:10px;top:calc(10px + env(safe-area-inset-top));
  padding:8px 12px;border-radius:11px;background:rgba(10,18,28,.8);
  border:1px solid rgba(255,255,255,.2);color:var(--ink);font-size:12px;font-weight:800}
.vnbox{position:relative;margin:0 12px calc(18px + env(safe-area-inset-bottom));
  background:rgba(10,16,26,.94);border:1px solid rgba(120,160,220,.3);
  border-radius:18px;padding:14px 16px 58px}
.vnname{font-size:12px;font-weight:900;letter-spacing:.6px;color:#ffd166;margin-bottom:6px}
.vntext{font-size:14px;line-height:1.5;min-height:66px}
.vnnext{position:absolute;right:12px;bottom:12px;padding:9px 18px;border-radius:11px;
  background:linear-gradient(180deg,#7fe3ff,#2f9ecb);color:#04121c;font-weight:900;font-size:12.5px}
.lobby{position:fixed;inset:0;z-index:10;overflow:auto;padding:16px 14px 40px;
  background:radial-gradient(120% 70% at 50% 0%,#1b2338,#080d16 70%)}
.lobby h1{margin:6px 0 4px;font-size:22px;letter-spacing:1px}
.lobby p.sub{margin:0 0 14px;color:var(--muted);font-size:12.5px}
.card{background:rgba(20,30,44,.86);border:1px solid rgba(120,160,220,.22);
  border-radius:16px;padding:12px;margin-bottom:10px}
.card .top{display:flex;align-items:baseline;gap:8px}
.card b{font-size:15px}
.card .hp{color:#ff9d9d;font-size:12px;font-weight:800}
.card .rw{color:var(--gold);font-size:11.5px;margin:6px 0 10px;line-height:1.35}
.card .btns{display:flex;gap:8px}
button{font-family:inherit;border:0;border-radius:11px;padding:10px 14px;font-weight:800;
  font-size:12.5px;background:linear-gradient(180deg,#7fe3ff,#2f9ecb);color:#04121c}
button.ghost{background:rgba(120,180,255,.14);color:var(--ink);
  border:1px solid rgba(120,180,255,.3)}
button.red{background:linear-gradient(180deg,#ff8a8a,#c93636);color:#fff}
button:disabled{opacity:.45}
.rooms{margin-top:16px}
.room{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:14px;
  background:rgba(20,30,44,.72);border:1px solid rgba(120,160,220,.16);margin-bottom:8px}
.room .nm{flex:1;min-width:0}
.room .nm b{display:block;font-size:13px}
.room .nm span{font-size:11px;color:var(--muted)}

.bossbar{position:absolute;right:10px;top:calc(8px + env(safe-area-inset-top));
  width:min(72vw,300px)}
.bossbar .nm{display:flex;justify-content:space-between;gap:8px;font-size:10.5px;
  font-weight:800;margin-bottom:4px;color:#ffd9d9;white-space:nowrap}
.bossbar .bar{height:14px;border-radius:8px;background:rgba(0,0,0,.55);
  border:1px solid rgba(255,120,120,.4);overflow:hidden}
.bossbar .bar i{display:block;height:100%;width:100%;
  background:linear-gradient(90deg,#ff5a5a,#ffb37a);transition:width .15s linear}

.php{position:absolute;left:12px;bottom:calc(20px + env(safe-area-inset-bottom));
  font-weight:900;font-size:13px;color:#8dff9b}
.php .bar{width:120px;height:8px;border-radius:5px;background:rgba(0,0,0,.5);
  margin-top:4px;overflow:hidden}
.php .bar i{display:block;height:100%;background:#5ef28a;transition:width .15s}

.joy{position:absolute;left:16px;bottom:calc(74px + env(safe-area-inset-bottom));
  width:112px;height:112px;border-radius:50%;background:rgba(12,22,34,.5);
  border:1.5px solid rgba(120,180,255,.24)}
.joy i{position:absolute;left:50%;top:50%;width:48px;height:48px;margin:-24px 0 0 -24px;
  border-radius:50%;background:radial-gradient(circle at 35% 30%,#8fe6ff,#2b7fa8)}

.fire{position:absolute;right:14px;bottom:calc(96px + env(safe-area-inset-bottom));
  width:74px;height:74px;border-radius:50%;font-size:28px;
  background:radial-gradient(circle at 35% 30%,#ffe08a,#c98a1e);color:#2a1a00;
  border:3px solid rgba(255,255,255,.35);box-shadow:0 8px 20px rgba(0,0,0,.45)}
.fire:active{transform:scale(.93)}
.exit{position:absolute;left:12px;top:calc(10px + env(safe-area-inset-top));
  padding:8px 12px;border-radius:11px;background:rgba(20,30,44,.8);
  border:1px solid rgba(120,160,220,.3);color:var(--ink);font-size:12px;font-weight:800}

.over{position:fixed;inset:0;z-index:20;display:none;align-items:center;justify-content:center;
  background:rgba(4,8,14,.86);padding:24px;text-align:center}
.over.on{display:flex}
.over .box{max-width:340px;background:var(--panel);border-radius:20px;padding:22px;
  border:1px solid rgba(120,160,220,.25)}
.over h2{margin:0 0 8px;font-size:20px}
.over p{margin:0 0 14px;color:var(--muted);font-size:13px;line-height:1.5}
.toast{position:fixed;left:50%;bottom:200px;transform:translateX(-50%);padding:10px 16px;
  border-radius:12px;background:rgba(10,18,28,.95);font-size:12.5px;font-weight:700;
  opacity:0;transition:.2s;z-index:30;pointer-events:none;max-width:88vw;text-align:center}
.toast.on{opacity:1}
</style>
</head>
<body>
<canvas id="cv"></canvas>

<div class="hud" id="hud" style="display:none">
  <div class="bossbar">
    <div class="nm"><span>САНТА ЕГОР</span><span id="bossHpText">—</span></div>
    <div class="bar"><i id="bossBar"></i></div>
  </div>
  <div class="php">HP <span id="phpText">100</span><div class="bar"><i id="phpBar" style="width:100%"></i></div></div>
  <div class="joy" id="joy"><i id="knob"></i></div>
  <button class="fire" id="fire">🏹</button>
  <button class="exit" id="exit">Выйти</button>
</div>

<div class="vn" id="vn">
  <div class="vnbg"></div>
  <div class="vndash"></div>
  <button class="vnexit" id="vnExit">← В хаб</button>
  <img class="vnface" id="vnFace" src="/images/event/santa_confused.jpg" alt="">
  <div class="vnbox">
    <div class="vnname" id="vnName">Санта Егор</div>
    <div class="vntext" id="vnText"></div>
    <button class="vnnext" id="vnNext">Далее</button>
  </div>
</div>

<div class="lobby" id="lobby" style="display:none">
  <button class="ghost" id="toDungeon" style="margin-bottom:10px">← В подземелье</button>
  <h1>САНТА ЕГОР</h1>
  <p class="sub">Секретный босс. Шесть сложностей, награда за каждую — раз в сутки.
    Играть можно одному или втроём-впятером, босс от этого толще.</p>
  <div id="levels"></div>
  <div class="rooms">
    <h3 style="font-size:13px;letter-spacing:.6px;color:var(--muted);margin:16px 0 8px">ОТКРЫТЫЕ КОМНАТЫ</h3>
    <div id="rooms"></div>
  </div>
</div>

<div class="over" id="over">
  <div class="box">
    <h2 id="overTitle">—</h2>
    <p id="overText">—</p>
    <button id="overBtn">Ладно</button>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
"use strict";
const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg){
  try { tg.ready(); tg.expand(); } catch(e){}
  try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch(e){}
  try { if (tg.lockExpanded) tg.lockExpanded(); } catch(e){}
}
document.addEventListener("touchmove", function(e){
  const el = e.target;
  if (el && el.closest && el.closest(".lobby,.over")) return;
  if (e.cancelable) e.preventDefault();
}, {passive: false});

const HEADERS = {"X-Telegram-Init-Data": tg ? tg.initData : "", "Content-Type": "application/json"};
let ME_ID = 0;
try {
  ME_ID = Number((tg && tg.initDataUnsafe && tg.initDataUnsafe.user &&
    tg.initDataUnsafe.user.id) || 0);
} catch(e){}
const S = {room: null, rooms: [], cfg: null};
// Другие игроки комнаты: сервер присылает позиции в room.players.
const MATES = {};
const G = {
  on: false, t: 0, last: 0, hp: 100, arrows: [], gifts: [], elves: [],
  sled: {on: false, until: 0, vx: 0, vz: 0}, giftAngle: 0, shootAt: 0,
  elfAt: 0, sledAt: 0, hurtAt: 0, dead: false, won: false, hpShown: 1, posAt: 0,
  shake: 0, flakes: [], camX: 0, camZ: 22
};
// Камера держит середину между игроком и Сантой: иначе босс либо сидит
// на игроке, либо уезжает за край экрана и его не видно вообще.
const VIEW = {s: 0.72, target: 0.72};
function viewBounds(){
  const pts = [{x: P.x, z: P.z}, {x: BOSS.x, z: BOSS.z}];
  Object.keys(MATES).forEach(function(id){
    const m = MATES[id];
    pts.push({x: m.x, z: m.z});
  });
  let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
  pts.forEach(function(p){
    minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x);
    minZ = Math.min(minZ, p.z); maxZ = Math.max(maxZ, p.z);
  });
  return {minX: minX, maxX: maxX, minZ: minZ, maxZ: maxZ};
}
/* Масштаб подстраивается под телефон: в кадре всегда остаются игрок,
   Санта и напарники. Раньше брался минимум от h/620 и w/560 — на узком
   экране арена вылезала за края, а оказавшиеся сбоку игроки не видны. */
function layoutView(){
  const w = window.innerWidth || 390, h = window.innerHeight || 620;
  const b = viewBounds();
  const spanX = Math.max(320, b.maxX - b.minX + 320);
  const spanZ = Math.max(420, b.maxZ - b.minZ + 240);
  const hud = h < 500 ? 56 : 132;
  VIEW.target = Math.max(
    0.42, Math.min(1.05, (w - 16) / spanX, (h - hud) / spanZ)
  );
  if (!VIEW.s) VIEW.s = VIEW.target;
}
const P = {x: 0, z: 220, vx: 0, vz: 0};
// Дом Санты — у дальнего борта. Раньше он стоял в центре катка,
// то есть ровно на игроке: отсюда и «приклеился и не убежать».
const BOSS_HOME_Z = -220;
// Санта: idle → замах → рывок → передышка. Рывок в случайную сторону,
// а не в игрока: так его можно обойти, а не «точка приклеилась».
const BOSS = {
  x: 0, z: BOSS_HOME_Z, r: 52, mode: "idle", until: 0,
  dx: 0, dz: 0, dist: 0, nextDash: 9, look: 0
};
let cfg = null;
let ctx = null, cv = null, dpr = 1;

function toast(text){
  const el = document.getElementById("toast");
  el.textContent = text;
  el.className = "toast on";
  clearTimeout(el._t);
  el._t = setTimeout(function(){ el.className = "toast"; }, 2000);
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
/* Лобби                                                               */
/* ------------------------------------------------------------------ */
function renderLobby(){
  const levels = (S.cfg && S.cfg.levels) || [];
  const box = document.getElementById("levels");
  box.innerHTML = levels.map(function(l){
    return '<div class="card"><div class="top"><b>' + l.title + '</b>' +
      '<span class="hp">' + l.hp + ' hp</span></div>' +
      '<div class="rw">' + l.reward + '</div>' +
      '<div class="btns">' +
      '<button data-solo="' + l.id + '">Один</button>' +
      '<button class="ghost" data-make="' + l.id + '">Создать комнату</button>' +
      '</div></div>';
  }).join("");

  const rooms = S.rooms || [];
  document.getElementById("rooms").innerHTML = rooms.length
    ? rooms.map(function(r){
        return '<div class="room"><div class="nm"><b>' + r.title + ' · ' +
          r.hp + ' / ' + r.max_hp + ' hp</b><span>игроков ' + r.players +
          ' из ' + r.max + '</span></div>' +
          '<button data-join="' + r.id + '">Войти</button></div>';
      }).join("")
    : '<div class="room"><div class="nm"><b>Пока пусто</b>' +
      '<span>создай комнату — её увидят другие</span></div></div>';

  box.querySelectorAll("[data-solo]").forEach(function(btn){
    btn.onclick = function(){ start("solo", btn.dataset.solo); };
  });
  box.querySelectorAll("[data-make]").forEach(function(btn){
    btn.onclick = function(){ start("create", btn.dataset.make); };
  });
  document.querySelectorAll("[data-join]").forEach(function(btn){
    btn.onclick = function(){ start("join", btn.dataset.join); };
  });
}

async function start(kind, value){
  try {
    let room;
    if (kind === "solo") room = await api("/api/boss/solo", {level: value});
    else if (kind === "create") room = await api("/api/boss/create", {level: value});
    else room = await api("/api/boss/join", {id: Number(value)});
    if (!room || !room.id) throw new Error("Комната не открылась");
    S.room = room;
    enterArena();
  } catch(e){ toast(e.message); }
}

async function refresh(){
  try {
    const data = await api("/api/boss");
    S.rooms = data.rooms || [];
    S.cfg = data.cfg || S.cfg;
    if (data.room){
      S.room = data.room;
      syncMates();
      if (data.room.status === "win" && !G.won) win(data.room);
    } else if (G.on){
      leaveArena();
    }
    if (!G.on) renderLobby();
  } catch(e){}
}

/* ------------------------------------------------------------------ */
/* Напарники по комнате                                                */
/* ------------------------------------------------------------------ */
const MATE_COLORS = ["#ffd166", "#8de2a0", "#c79bff", "#ff9d7a", "#7fe3ff"];
function syncMates(){
  const list = (S.room && S.room.players) || [];
  const seen = {};
  list.forEach(function(p, i){
    const id = Number(p.id);
    if (!id || id === ME_ID) return;
    seen[id] = true;
    const old = MATES[id];
    MATES[id] = {
      x: old ? old.x : (Number(p.x) || 0),
      z: old ? old.z : (Number(p.z) || 0),
      tx: Number(p.x) || 0,
      tz: Number(p.z) || 0,
      name: String(p.name || "игрок").slice(0, 14),
      color: old ? old.color : MATE_COLORS[i % MATE_COLORS.length],
      seen: Date.now()
    };
  });
  Object.keys(MATES).forEach(function(id){
    if (!seen[id]) delete MATES[id];
  });
}
function tickMates(dt){
  Object.keys(MATES).forEach(function(id){
    const m = MATES[id];
    const k = Math.min(1, dt * 7);
    m.x += (m.tx - m.x) * k;
    m.z += (m.tz - m.z) * k;
  });
}

/* ------------------------------------------------------------------ */
/* Арена                                                               */
/* ------------------------------------------------------------------ */
function enterArena(){
  document.getElementById("lobby").style.display = "none";
  document.getElementById("hud").style.display = "block";
  G.on = true; G.dead = false; G.won = false; G.hp = 100; G.t = 0;
  G.arrows = []; G.elves = []; G.gifts = []; G.shake = 0;
  G.sled = {on: false, until: 0, vx: 0, vz: 0};
  G.elfAt = 3; G.sledAt = 14; G.shootAt = 0; G.hurtAt = 0;
  P.x = 0; P.z = 220; P.vx = 0; P.vz = 0;
  Object.keys(MATES).forEach(function(id){ delete MATES[id]; });
  syncMates();
  G.camX = 0; G.camZ = 22; VIEW.s = 0; layoutView();
  BOSS.x = 0; BOSS.z = BOSS_HOME_Z; BOSS.mode = "idle"; BOSS.until = 0;
  BOSS.dx = 0; BOSS.dz = 0; BOSS.dist = 0; BOSS.nextDash = 8; BOSS.look = 0;
  cfg = S.cfg;
  setupGifts();
  buildArena();
  makeFlakes();
  updateHpBars();
}

function leaveArena(){
  G.on = false;
  document.getElementById("hud").style.display = "none";
  document.getElementById("lobby").style.display = "block";
  renderLobby();
}

function setupGifts(){
  G.gifts = [];
  for (let i = 0; i < 4; i++){
    G.gifts.push({a: i / 4 * Math.PI * 2, r: 172, cd: 0});
  }
}

// Замах: выбираем случайную сторону и длину до борта. Игрок видит коридор
// и успевает сойти с него — раньше сани ехали ровно в игрока, и это было
// непроходимо. Угол случайный, но всегда вниз по катку: иначе Санта бьётся
// в борт у себя же на глазах и половина рывков пропадает.
function startWindup(){
  const a = Math.PI / 2 + (Math.random() - 0.5) * 2.5;
  BOSS.dx = Math.cos(a);
  BOSS.dz = Math.sin(a);
  const lim = 430 - BOSS.r;
  let dist = 560;
  if (BOSS.dx > 1e-4) dist = Math.min(dist, (lim - BOSS.x) / BOSS.dx);
  if (BOSS.dx < -1e-4) dist = Math.min(dist, (-lim - BOSS.x) / BOSS.dx);
  if (BOSS.dz > 1e-4) dist = Math.min(dist, (lim - BOSS.z) / BOSS.dz);
  if (BOSS.dz < -1e-4) dist = Math.min(dist, (-lim - BOSS.z) / BOSS.dz);
  BOSS.dist = Math.max(220, Math.min(640, dist));
  BOSS.mode = "windup";
  BOSS.until = G.t + 0.9;
}

/* ------------------------------------------------------------------ */
/* Фон арены: рисуем один раз в буфер и потом просто переносим          */
/* ------------------------------------------------------------------ */
const ARENA_PAD = 620;
let arenaBG = null;
let vignette = null;

function buildArena(){
  const size = ARENA_PAD * 2;
  arenaBG = document.createElement("canvas");
  arenaBG.width = size;
  arenaBG.height = size;
  const g = arenaBG.getContext("2d");
  const c = ARENA_PAD;
  const half = 430;

  function rink(ctx2, pad, radius){
    ctx2.beginPath();
    if (ctx2.roundRect) ctx2.roundRect(c - half + pad, c - half + pad,
                                      (half - pad) * 2, (half - pad) * 2, radius);
    else ctx2.rect(c - half + pad, c - half + pad, (half - pad) * 2, (half - pad) * 2);
  }

  // снег вокруг катка
  const grad = g.createLinearGradient(0, 0, 0, size);
  grad.addColorStop(0, "#dce9f8");
  grad.addColorStop(0.45, "#cddff2");
  grad.addColorStop(1, "#b7cfe8");
  g.fillStyle = grad;
  g.fillRect(0, 0, size, size);

  // лёд: ровный, светлее снега — каток видно сразу
  const ice = g.createLinearGradient(c, c - half, c, c + half);
  ice.addColorStop(0, "#eaf5ff");
  ice.addColorStop(0.5, "#dcebfb");
  ice.addColorStop(1, "#c9dff6");
  g.fillStyle = ice;
  rink(g, 0, 30);
  g.fill();

  // разметка: центральный круг, синие линии, красная
  g.save();
  rink(g, 0, 30);
  g.clip();
  g.strokeStyle = "rgba(206,86,92,.30)";
  g.lineWidth = 5;
  g.beginPath(); g.arc(c, c, 112, 0, 7); g.stroke();
  g.beginPath(); g.arc(c, c, 15, 0, 7); g.stroke();
  g.fillStyle = "rgba(86,140,214,.14)";
  g.fillRect(c - half, c - 158, half * 2, 18);
  g.fillRect(c - half, c + 140, half * 2, 18);
  g.fillStyle = "rgba(206,86,92,.16)";
  g.fillRect(c - half, c - 3, half * 2, 6);
  // дуги у ворот
  g.strokeStyle = "rgba(206,86,92,.22)";
  g.lineWidth = 4;
  g.beginPath(); g.arc(c, c - half + 6, 150, 0, Math.PI); g.stroke();
  g.beginPath(); g.arc(c, c + half - 6, 150, Math.PI, Math.PI * 2); g.stroke();
  g.restore();

  // царапины от коньков
  g.save();
  rink(g, 0, 30);
  g.clip();
  g.strokeStyle = "rgba(255,255,255,.6)";
  g.lineWidth = 1;
  for (let i = 0; i < 130; i++){
    const x = c + (Math.random() - 0.5) * 840;
    const z = c + (Math.random() - 0.5) * 840;
    const len = 26 + Math.random() * 90;
    const a = Math.random() * Math.PI * 2;
    g.globalAlpha = 0.1 + Math.random() * 0.3;
    g.beginPath();
    g.moveTo(x, z);
    g.lineTo(x + Math.cos(a) * len, z + Math.sin(a) * len);
    g.stroke();
  }
  g.globalAlpha = 1;
  // лёгкий блик по льду — слабый, иначе выжигает середину
  const sheen = g.createRadialGradient(c - 170, c - 220, 30, c, c, 620);
  sheen.addColorStop(0, "rgba(255,255,255,.16)");
  sheen.addColorStop(0.55, "rgba(255,255,255,.04)");
  sheen.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = sheen;
  g.fillRect(0, 0, size, size);
  g.restore();

  // позёмка и крупинки — только по снегу, чтобы лёд не «рябил»
  g.strokeStyle = "rgba(255,255,255,.55)";
  g.lineWidth = 1;
  for (let i = 0; i < 200; i++){
    const x = Math.random() * size;
    const z = Math.random() * size;
    if (Math.abs(x - c) < half + 6 && Math.abs(z - c) < half + 6) continue;
    const len = 20 + Math.random() * 60;
    g.globalAlpha = 0.1 + Math.random() * 0.25;
    g.beginPath();
    g.moveTo(x, z);
    g.lineTo(x + len, z - len * 0.18);
    g.stroke();
  }
  g.globalAlpha = 1;
  for (let i = 0; i < 2600; i++){
    const x = Math.random() * size;
    const z = Math.random() * size;
    if (Math.abs(x - c) < half + 6 && Math.abs(z - c) < half + 6) continue;
    const a = Math.random();
    g.fillStyle = a > 0.55
      ? "rgba(255,255,255," + (0.3 + a * 0.5).toFixed(2) + ")"
      : "rgba(150,180,215," + (0.08 + a * 0.2).toFixed(2) + ")";
    g.fillRect(x, z, 1 + (a > 0.9 ? 1 : 0), 1 + (a > 0.9 ? 1 : 0));
  }

  // сугробы вдоль борта
  for (let i = 0; i < 30; i++){
    const side = i % 4;
    const t = (Math.random() - 0.5) * 960;
    const off = half + 26 + Math.random() * 40;
    let x = c + t, z = c + off;
    if (side === 1){ x = c + t; z = c - off; }
    if (side === 2){ x = c - off; z = c + t; }
    if (side === 3){ x = c + off; z = c + t; }
    const r = 42 + Math.random() * 46;
    g.fillStyle = "rgba(255,255,255,.95)";
    g.beginPath();
    g.ellipse(x, z, r, r * 0.5, 0, 0, 7);
    g.fill();
    g.fillStyle = "rgba(160,190,224,.4)";
    g.beginPath();
    g.ellipse(x, z + r * 0.22, r * 0.86, r * 0.28, 0, 0, 7);
    g.fill();
  }

  // ёлки в глубине
  for (let i = 0; i < 30; i++){
    const side = i % 4;
    const t = (Math.random() - 0.5) * 1020;
    const off = half + 92 + Math.random() * 90;
    let x = c + t, z = c + off;
    if (side === 1){ x = c + t; z = c - off; }
    if (side === 2){ x = c - off; z = c + t; }
    if (side === 3){ x = c + off; z = c + t; }
    if (x < 8 || z < 8 || x > size - 8 || z > size - 8) continue;
    const h = 52 + Math.random() * 40;
    g.fillStyle = "rgba(30,70,58,.25)";
    g.beginPath(); g.ellipse(x, z + 4, h * 0.4, h * 0.12, 0, 0, 7); g.fill();
    g.fillStyle = "#2f6350";
    g.beginPath();
    g.moveTo(x, z - h);
    g.lineTo(x + h * 0.44, z);
    g.lineTo(x - h * 0.44, z);
    g.closePath();
    g.fill();
    g.fillStyle = "rgba(255,255,255,.88)";
    g.beginPath();
    g.moveTo(x, z - h);
    g.lineTo(x + h * 0.22, z - h * 0.52);
    g.lineTo(x - h * 0.22, z - h * 0.52);
    g.closePath();
    g.fill();
  }

  // борт: тёмная внешняя кромка + светлый бортик сверху
  g.strokeStyle = "rgba(58,96,140,.35)";
  g.lineWidth = 18;
  rink(g, -6, 34);
  g.stroke();
  g.strokeStyle = "#8fb4d8";
  g.lineWidth = 9;
  rink(g, 0, 30);
  g.stroke();
  g.strokeStyle = "rgba(255,255,255,.85)";
  g.lineWidth = 2;
  g.setLineDash([18, 16]);
  rink(g, 8, 24);
  g.stroke();
  g.setLineDash([]);
}

function makeFlakes(){
  G.flakes = [];
  const n = 46;
  for (let i = 0; i < n; i++){
    G.flakes.push({
      x: Math.random(), y: Math.random(),
      r: 1 + Math.random() * 2.4,
      sp: 0.02 + Math.random() * 0.05,
      ph: Math.random() * 6.28
    });
  }
}

function shoot(){
  if (!G.on || G.dead || G.won) return;
  if (G.t < G.shootAt) return;
  G.shootAt = G.t + 0.4;
  G.arrows.push({x: P.x, z: P.z, t: 0});
}

function bossHp(){
  return S.room ? S.room.hp : 0;
}

function updateHpBars(){
  const hp = bossHp();
  const max = (S.room && S.room.max_hp) || 1;
  const pct = Math.max(0, Math.min(100, hp / max * 100));
  document.getElementById("bossBar").style.width = pct + "%";
  document.getElementById("bossHpText").textContent = Math.max(0, hp) + " / " + max;
  document.getElementById("phpText").textContent = Math.max(0, Math.round(G.hp));
  document.getElementById("phpBar").style.width = Math.max(0, G.hp) + "%";
}

function win(room){
  if (G.won) return;
  G.won = true;
  const level = ((S.cfg && S.cfg.levels) || []).filter(function(l){
    return S.room && l.id === S.room.level;
  })[0];
  showOver("ПОБЕДА", "Санта повержен. Награда выдана, если сегодня за этот "
    + "уровень ты её ещё не получал." + (level ? " Ждём: " + level.reward : ""));
}

function lose(){
  if (G.dead) return;
  G.dead = true;
  showOver("ПОРАЖЕНИЕ", "Санта тебя укатал. Попыток неограниченно — заходи снова.");
}

function showOver(title, text){
  document.getElementById("overTitle").textContent = title;
  document.getElementById("overText").textContent = text;
  document.getElementById("over").className = "over on";
}

function damage(amount){
  if (G.dead || G.won) return;
  G.hp -= amount;
  G.hurtAt = 0.35;
  if (G.hp <= 0){
    G.hp = 0;
    lose();
  }
  updateHpBars();
}

/* ------------------------------------------------------------------ */
/* Управление                                                          */
/* ------------------------------------------------------------------ */
const joy = {x: 0, y: 0};
function bindInput(){
  const el = document.getElementById("joy");
  const knob = document.getElementById("knob");
  let id = null, cx = 0, cy = 0;

  function down(e){
    const t = e.changedTouches ? e.changedTouches[0] : e;
    id = e.changedTouches ? t.identifier : "m";
    const r = el.getBoundingClientRect();
    cx = r.left + r.width / 2;
    cy = r.top + r.height / 2;
    move(e);
  }
  function move(e){
    if (id === null) return;
    let t = e;
    if (e.changedTouches){
      t = null;
      for (let i = 0; i < e.changedTouches.length; i++){
        if (e.changedTouches[i].identifier === id) t = e.changedTouches[i];
      }
      if (!t) return;
    }
    const dx = t.clientX - cx, dy = t.clientY - cy;
    const len = Math.hypot(dx, dy) || 1;
    const max = 40;
    const k = Math.min(1, max / len);
    joy.x = dx * k / max;
    joy.y = dy * k / max;
    knob.style.transform = "translate(" + (joy.x * max) + "px," + (joy.y * max) + "px)";
    if (e.cancelable) e.preventDefault();
  }
  function up(){
    id = null; joy.x = 0; joy.y = 0;
    knob.style.transform = "translate(0,0)";
  }
  el.addEventListener("touchstart", down, {passive: false});
  el.addEventListener("touchmove", move, {passive: false});
  el.addEventListener("touchend", up);
  el.addEventListener("touchcancel", up);
  el.addEventListener("mousedown", down);
  window.addEventListener("mousemove", function(e){ if (id === "m") move(e); });
  window.addEventListener("mouseup", function(){ if (id === "m") up(); });
  window.addEventListener("keydown", function(e){ KEYS[e.key.toLowerCase()] = true; });
  window.addEventListener("keyup", function(e){ KEYS[e.key.toLowerCase()] = false; });
}
const KEYS = {};
const IMG = {};
// Спрайт-листы: у героя кадр 32x32, у эльфа 160x144. Без нарезки
// на экран вываливался весь лист — та самая «линия рыцарей».
const HERO_FRAME = 32;
const ELF_W = 160, ELF_H = 144;
function loadImg(key, src){
  const im = new Image();
  im.src = src;
  IMG[key] = im;
}
loadImg("hero", "/images/arena/hero_knight_idle.png");
loadImg("elf", "/images/event/elf_walk.png");

function input(){
  let x = joy.x, y = joy.y;
  if (KEYS.w || KEYS["ц"]) y = -1;
  if (KEYS.s || KEYS["ы"]) y = 1;
  if (KEYS.a || KEYS["ф"]) x = -1;
  if (KEYS.d || KEYS["в"]) x = 1;
  const len = Math.hypot(x, y);
  if (len > 1){ x /= len; y /= len; }
  return {x: x, y: y};
}

/* ------------------------------------------------------------------ */
/* Цикл                                                                */
/* ------------------------------------------------------------------ */
function tick(dt){
  if (!G.on || G.dead || G.won) return;
  G.t += dt;
  if (G.hurtAt > 0) G.hurtAt -= dt;

  // камера держит всех: игрока, Санту и напарников по комнате
  tickMates(dt);
  layoutView();
  VIEW.s += (VIEW.target - VIEW.s) * Math.min(1, dt * 4);
  const b = viewBounds();
  const tx = (b.minX + b.maxX) / 2;
  const tz = (b.minZ + b.maxZ) / 2;
  G.camX += (tx - G.camX) * Math.min(1, dt * 5);
  G.camZ += (tz - G.camZ) * Math.min(1, dt * 5);

  const inp = input();
  const speed = 250;
  P.vx += (inp.x * speed - P.vx) * Math.min(1, dt * 12);
  P.vz += (inp.y * speed - P.vz) * Math.min(1, dt * 12);
  P.x += P.vx * dt;
  P.z += P.vz * dt;
  const lim = 430;
  P.x = Math.max(-lim, Math.min(lim, P.x));
  P.z = Math.max(-lim, Math.min(lim, P.z));

  // Санта: замах → рывок в случайную сторону → передышка.
  // Направление выбирается кубиком, а не по игроку: увернуться можно,
  // просто сойдя с размеченной дорожки.
  if (G.shake > 0) G.shake = Math.max(0, G.shake - dt * 2.4);
  if (BOSS.mode === "idle"){
    BOSS.x += (0 - BOSS.x) * Math.min(1, dt * 1.8);
    BOSS.z += (BOSS_HOME_Z - BOSS.z) * Math.min(1, dt * 1.8);
    BOSS.look += dt;
    if (G.t > BOSS.nextDash) startWindup();
  } else if (BOSS.mode === "windup"){
    if (G.t > BOSS.until){
      BOSS.mode = "dash";
      BOSS.until = G.t + Math.max(0.28, BOSS.dist / 900);
      G.shake = 0.5;
    }
  } else if (BOSS.mode === "dash"){
    const sp = 900;
    BOSS.x += BOSS.dx * sp * dt;
    BOSS.z += BOSS.dz * sp * dt;
    const lim2 = 430 - BOSS.r;
    if (Math.abs(BOSS.x) > lim2){ BOSS.x = Math.sign(BOSS.x) * lim2; BOSS.mode = "rest"; BOSS.until = G.t + 0.7; }
    if (Math.abs(BOSS.z) > lim2){ BOSS.z = Math.sign(BOSS.z) * lim2; BOSS.mode = "rest"; BOSS.until = G.t + 0.7; }
    if (Math.hypot(P.x - BOSS.x, P.z - BOSS.z) < BOSS.r + 16 && G.hurtAt <= 0){
      damage((cfg && cfg.damage && cfg.damage.sled) || 75);
      G.shake = 1;
    }
    if (G.t > BOSS.until){ BOSS.mode = "rest"; BOSS.until = G.t + 0.75; }
  } else {
    // передышка: сани вязнут, босс медленно встаёт на место
    BOSS.x += (0 - BOSS.x) * Math.min(1, dt * 0.6);
    BOSS.z += (BOSS_HOME_Z - BOSS.z) * Math.min(1, dt * 0.6);
    if (G.t > BOSS.until){
      BOSS.mode = "idle";
      BOSS.nextDash = G.t + 4.5 + Math.random() * 3.5;
    }
  }

  // подарки-спиннер
  G.giftAngle += dt * 1.1;
  G.gifts.forEach(function(g, i){
    if (g.cd > 0) g.cd -= dt;
    const a = G.giftAngle + i / 4 * Math.PI * 2;
    g.x = BOSS.x + Math.cos(a) * g.r;
    g.y = BOSS.z + Math.sin(a) * g.r;
    if (g.cd <= 0 && BOSS.mode !== "dash" &&
        Math.hypot(P.x - g.x, P.z - g.y) < 22){
      g.cd = 1.4;
      damage((cfg && cfg.damage && cfg.damage.gift) || 50);
    }
  });

  // эльфы: выходят по одному и идут к игроку, но с ограниченным поворотом —
  // от них можно уйти по дуге, а не «приклеились и догоняют»
  if (G.t > G.elfAt && G.elves.length < 3){
    G.elfAt = G.t + 8;
    const a = Math.random() * Math.PI * 2;
    G.elves.push({x: Math.cos(a) * 330, z: Math.sin(a) * 330, cd: 0, ang: a + Math.PI});
  }
  G.elves.forEach(function(e){
    if (e.cd > 0) e.cd -= dt;
    const d = Math.hypot(P.x - e.x, P.z - e.z);
    if (d < 360 && d > 1){
      const want = Math.atan2(P.z - e.z, P.x - e.x);
      let diff = want - e.ang;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      e.ang += Math.max(-2.4 * dt, Math.min(2.4 * dt, diff));
      const sp = 165;
      e.x += Math.cos(e.ang) * sp * dt;
      e.z += Math.sin(e.ang) * sp * dt;
    }
    if (e.cd <= 0 && Math.hypot(P.x - e.x, P.z - e.z) < 24){
      e.cd = 0.7;
      damage((cfg && cfg.damage && cfg.damage.elf) || 5);
    }
  });


  G.arrows.forEach(function(a){ a.t += dt; });
  const landed = G.arrows.filter(function(a){ return a.t >= 0.45; });
  G.arrows = G.arrows.filter(function(a){ return a.t < 0.45; });
  if (landed.length){
    api("/api/boss/hit", {damage: 75}).then(function(res){
      if (!res) return;
      if (S.room) S.room.hp = res.hp;
      updateHpBars();
      if (res.status === "win") win(S.room);
    }).catch(function(){});
  }

  if (Date.now() - G.posAt > 300){
    G.posAt = Date.now();
    api("/api/boss/pos", {x: P.x, z: P.z}).catch(function(){});
  }
}

/* ------------------------------------------------------------------ */
/* Рисование                                                           */
/* ------------------------------------------------------------------ */
function drawSanta(bx, bz, r){
  ctx.save();
  if (G.hurtAt > 0) ctx.globalAlpha = 0.8 + Math.sin(G.t * 40) * 0.2;

  const sled = BOSS.mode === "dash" || BOSS.mode === "rest";
  if (sled){
    ctx.strokeStyle = "#b9c9da";
    ctx.lineWidth = 6;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(bx - r * 1.55, bz + r * 1.02);
    ctx.lineTo(bx + r * 1.55, bz + r * 1.02);
    ctx.moveTo(bx - r * 1.55, bz + r * 0.74);
    ctx.lineTo(bx + r * 1.55, bz + r * 0.74);
    ctx.stroke();
    ctx.fillStyle = "#8d1d1d";
    ctx.beginPath();
    ctx.ellipse(bx, bz + r * 0.64, r * 1.52, r * 0.5, 0, 0, 7);
    ctx.fill();
    ctx.fillStyle = "#ffd166";
    ctx.fillRect(bx - r * 1.52, bz + r * 0.56, r * 3.04, 6);
  }

  // тень
  ctx.fillStyle = "rgba(20,35,55,.18)";
  ctx.beginPath();
  ctx.ellipse(bx, bz + r * 0.92, r * 0.95, r * 0.3, 0, 0, 7);
  ctx.fill();

  // шуба
  const coat = ctx.createLinearGradient(bx, bz - r, bx, bz + r);
  coat.addColorStop(0, "#e0473c");
  coat.addColorStop(1, "#a8221c");
  ctx.fillStyle = coat;
  ctx.beginPath();
  ctx.moveTo(bx - r * 0.78, bz + r * 0.9);
  ctx.quadraticCurveTo(bx - r * 1.02, bz - r * 0.1, bx - r * 0.5, bz - r * 0.55);
  ctx.lineTo(bx + r * 0.5, bz - r * 0.55);
  ctx.quadraticCurveTo(bx + r * 1.02, bz - r * 0.1, bx + r * 0.78, bz + r * 0.9);
  ctx.closePath();
  ctx.fill();

  // меховая оторочка снизу и по центру
  ctx.fillStyle = "#f7fbff";
  ctx.beginPath();
  ctx.ellipse(bx, bz + r * 0.88, r * 0.8, r * 0.22, 0, 0, 7);
  ctx.fill();
  ctx.fillRect(bx - r * 0.09, bz - r * 0.5, r * 0.18, r * 1.36);
  // ремень
  ctx.fillStyle = "#3a2a1c";
  ctx.fillRect(bx - r * 0.7, bz + r * 0.24, r * 1.4, r * 0.2);
  ctx.fillStyle = "#ffd166";
  ctx.fillRect(bx - r * 0.14, bz + r * 0.24, r * 0.28, r * 0.2);

  // руки
  ctx.fillStyle = "#c9302a";
  ctx.beginPath();
  ctx.ellipse(bx - r * 0.86, bz + r * 0.18, r * 0.2, r * 0.34, -0.4, 0, 7);
  ctx.fill();
  ctx.beginPath();
  ctx.ellipse(bx + r * 0.86, bz + r * 0.18, r * 0.2, r * 0.34, 0.4, 0, 7);
  ctx.fill();

  // борода
  ctx.fillStyle = "#f7fbff";
  ctx.beginPath();
  ctx.moveTo(bx - r * 0.52, bz - r * 0.42);
  ctx.quadraticCurveTo(bx, bz + r * 0.5, bx + r * 0.52, bz - r * 0.42);
  ctx.quadraticCurveTo(bx, bz - r * 0.1, bx - r * 0.52, bz - r * 0.42);
  ctx.fill();

  // лицо
  ctx.fillStyle = "#f3c9a4";
  ctx.beginPath();
  ctx.arc(bx, bz - r * 0.56, r * 0.34, 0, 7);
  ctx.fill();
  // щёки
  ctx.fillStyle = "rgba(230,120,110,.55)";
  ctx.beginPath(); ctx.arc(bx - r * 0.2, bz - r * 0.48, r * 0.1, 0, 7); ctx.fill();
  ctx.beginPath(); ctx.arc(bx + r * 0.2, bz - r * 0.48, r * 0.1, 0, 7); ctx.fill();
  // глаза
  ctx.fillStyle = "#1f2430";
  ctx.beginPath(); ctx.arc(bx - r * 0.13, bz - r * 0.6, r * 0.055, 0, 7); ctx.fill();
  ctx.beginPath(); ctx.arc(bx + r * 0.13, bz - r * 0.6, r * 0.055, 0, 7); ctx.fill();

  // шапка
  ctx.fillStyle = "#d63b32";
  ctx.beginPath();
  ctx.moveTo(bx - r * 0.46, bz - r * 0.74);
  ctx.quadraticCurveTo(bx + r * 0.1, bz - r * 1.5, bx + r * 0.52, bz - r * 0.78);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = "#f7fbff";
  ctx.beginPath();
  ctx.ellipse(bx, bz - r * 0.74, r * 0.5, r * 0.12, 0, 0, 7);
  ctx.fill();
  ctx.beginPath();
  ctx.arc(bx + r * 0.56, bz - r * 1.18, r * 0.16, 0, 7);
  ctx.fill();

  ctx.restore();
}

function draw(){
  if (!ctx) return;
  const w = window.innerWidth, h = window.innerHeight;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  // тряска при рывке и попадании
  let shakeX = 0, shakeY = 0;
  if (G.shake > 0){
    shakeX = (Math.random() - 0.5) * 10 * G.shake;
    shakeY = (Math.random() - 0.5) * 10 * G.shake;
  }
  const camX = G.camX - shakeX, camZ = G.camZ - shakeY;

  // весь мир рисуем в мировых координатах: трансформация сама делает
  // и масштаб, и сдвиг камеры — спрайты остаются одного размера
  ctx.fillStyle = "#b7cfe8";
  ctx.fillRect(0, 0, w, h);
  ctx.save();
  ctx.translate(w / 2, h / 2);
  ctx.scale(VIEW.s, VIEW.s);
  ctx.translate(-camX, -camZ);
  function sx(x){ return x; }
  function sy(z){ return z; }

  // фон арены: один раз нарисованный буфер, просто переносим
  if (arenaBG){
    ctx.drawImage(arenaBG, -ARENA_PAD, -ARENA_PAD);
  }

  // замах: размеченный коридор, чтобы рывок можно было прочитать
  if (BOSS.mode === "windup"){
    const a = Math.atan2(BOSS.dz, BOSS.dx);
    const bx = sx(BOSS.x), bz = sy(BOSS.z);
    const pulse = 0.22 + Math.abs(Math.sin(G.t * 9)) * 0.18;
    ctx.save();
    ctx.translate(bx, bz);
    ctx.rotate(a);
    const grad = ctx.createLinearGradient(0, 0, BOSS.dist, 0);
    grad.addColorStop(0, "rgba(228,62,54," + (pulse + 0.2) + ")");
    grad.addColorStop(0.7, "rgba(228,62,54," + (pulse * 0.5) + ")");
    grad.addColorStop(1, "rgba(228,62,54,0)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, -BOSS.r, BOSS.dist, BOSS.r * 2);
    ctx.strokeStyle = "rgba(196,44,40,.8)";
    ctx.lineWidth = 2.5;
    ctx.setLineDash([10, 8]);
    ctx.beginPath();
    ctx.moveTo(0, -BOSS.r); ctx.lineTo(BOSS.dist, -BOSS.r);
    ctx.moveTo(0, BOSS.r); ctx.lineTo(BOSS.dist, BOSS.r);
    ctx.stroke();
    ctx.restore();
  }

  drawSanta(sx(BOSS.x), sy(BOSS.z), BOSS.r);

  // подарки: коробка с крышкой и бантом
  G.gifts.forEach(function(g){
    const gs = 22;
    const gx = sx(g.x), gz = sy(g.y);
    ctx.fillStyle = "rgba(20,35,55,.18)";
    ctx.beginPath(); ctx.ellipse(gx, gz + gs * 0.62, gs * 0.55, gs * 0.24, 0, 0, 7); ctx.fill();
    ctx.fillStyle = "#e8503f";
    ctx.fillRect(gx - gs / 2, gz - gs / 2 + 4, gs, gs - 4);
    ctx.fillStyle = "#ff6b5a";
    ctx.fillRect(gx - gs / 2 - 1, gz - gs / 2, gs + 2, 5);
    ctx.fillStyle = "#ffe9a8";
    ctx.fillRect(gx - 2, gz - gs / 2, 4, gs);
    ctx.beginPath();
    ctx.arc(gx - 4, gz - gs / 2 - 1, 3.2, 0, 7);
    ctx.arc(gx + 4, gz - gs / 2 - 1, 3.2, 0, 7);
    ctx.fill();
  });

  // эльфы: спрайт из первой части ивента, ростом почти с игрока
  const elf = IMG.elf;
  G.elves.forEach(function(e){
    const ex = sx(e.x), ez = sy(e.z);
    ctx.fillStyle = "rgba(20,30,45,.16)";
    ctx.beginPath(); ctx.ellipse(ex, ez + 4, 18, 7, 0, 0, 7); ctx.fill();
    if (elf && elf.complete && elf.width){
      const eh = 106, ew = eh * (ELF_W / ELF_H);
      const frame = Math.floor(G.t * 6) % 8;
      ctx.drawImage(elf, frame * ELF_W, 0, ELF_W, ELF_H,
                    ex - ew / 2, ez - eh + 12, ew, eh);
    } else {
      ctx.fillStyle = "#3fbf74";
      ctx.beginPath(); ctx.arc(ex, ez - 26, 26, 0, Math.PI * 2); ctx.fill();
    }
  });

  // стрелы — светящиеся шарики, а не линии
  G.arrows.forEach(function(a){
    const k = Math.min(1, a.t / 0.45);
    const ax = sx(a.x + (BOSS.x - a.x) * k);
    const az = sy(a.z + (BOSS.z - a.z) * k);
    const r = 7;
    const g = ctx.createRadialGradient(ax - 2, az - 2, 1, ax, az, r * 2.2);
    g.addColorStop(0, "rgba(255,255,255,.95)");
    g.addColorStop(0.35, "rgba(255,226,140,.95)");
    g.addColorStop(1, "rgba(255,180,60,0)");
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(ax, az, r * 2.2, 0, 7); ctx.fill();
    ctx.fillStyle = "#fff6d8";
    ctx.beginPath(); ctx.arc(ax, az, r * 0.7, 0, 7); ctx.fill();
  });

  // напарники: те же позиции, что присылает сервер в room.players
  Object.keys(MATES).forEach(function(id){
    const m = MATES[id];
    const mx = sx(m.x), mz = sy(m.z);
    ctx.fillStyle = "rgba(20,30,45,.18)";
    ctx.beginPath(); ctx.ellipse(mx, mz + 4, 18, 7, 0, 0, 7); ctx.fill();
    const heroMate = IMG.hero;
    if (heroMate && heroMate.complete && heroMate.width){
      ctx.save();
      ctx.globalAlpha = 0.92;
      ctx.drawImage(heroMate, 0, 0, HERO_FRAME, HERO_FRAME,
                    mx - 49 / 2, mz - 98 + 12, 49, 98);
      ctx.restore();
    } else {
      ctx.fillStyle = m.color;
      ctx.beginPath();
      ctx.roundRect ? ctx.roundRect(mx - 12, mz - 32, 24, 28, 8)
                    : ctx.rect(mx - 12, mz - 32, 24, 28);
      ctx.fill();
      ctx.fillStyle = "#f3c9a4";
      ctx.beginPath(); ctx.arc(mx, mz - 41, 10, 0, 7); ctx.fill();
    }
    ctx.font = "700 11px sans-serif";
    ctx.textAlign = "center";
    ctx.fillStyle = "#0a1420";
    ctx.fillText(m.name, mx + 1, mz - 52);
    ctx.fillStyle = m.color;
    ctx.fillText(m.name, mx, mz - 53);
  });

  // игрок
  const px = sx(P.x), pz = sy(P.z);
  ctx.fillStyle = "rgba(20,30,45,.18)";
  ctx.beginPath(); ctx.ellipse(px, pz + 4, 20, 8, 0, 0, 7); ctx.fill();
  const hero = IMG.hero;
  if (hero && hero.complete && hero.width){
    const hh = 98, hw = hh * (HERO_FRAME / HERO_FRAME);
    ctx.save();
    if (G.hurtAt > 0){ ctx.globalAlpha = 0.55 + Math.sin(G.t * 40) * 0.25; }
    ctx.drawImage(hero, 0, 0, HERO_FRAME, HERO_FRAME,
                  px - hw / 2, pz - hh + 12, hw, hh);
    ctx.restore();
  } else {
    const col = G.hurtAt > 0 ? "#ff8a8a" : "#4fb6e8";
    ctx.fillStyle = col;
    ctx.beginPath();
    ctx.roundRect ? ctx.roundRect(px - 13, pz - 34, 26, 30, 8)
                  : ctx.rect(px - 13, pz - 34, 26, 30);
    ctx.fill();
    ctx.fillStyle = "#f3c9a4";
    ctx.beginPath(); ctx.arc(px, pz - 44, 11, 0, 7); ctx.fill();
  }

  ctx.restore();

  // снег поверх: медленные хлопья, дешёвые
  ctx.fillStyle = "rgba(255,255,255,.75)";
  for (let i = 0; i < G.flakes.length; i++){
    const f = G.flakes[i];
    const fy = ((f.y + G.t * f.sp) % 1) * h;
    const fx = (f.x * w + Math.sin(G.t * 0.6 + f.ph) * 14) % w;
    ctx.beginPath();
    ctx.arc(fx < 0 ? fx + w : fx, fy, f.r, 0, 7);
    ctx.fill();
  }

  // виньетка
  if (!vignette){
    vignette = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.35,
                                        w / 2, h / 2, Math.max(w, h) * 0.78);
    vignette.addColorStop(0, "rgba(10,20,35,0)");
    vignette.addColorStop(1, "rgba(10,20,35,.45)");
  }
  ctx.fillStyle = vignette;
  ctx.fillRect(0, 0, w, h);
}

/* ------------------------------------------------------------------ */
/* Старт                                                               */
/* ------------------------------------------------------------------ */
/* ------------------------------------------------------------------ */
/* Визуальная новелла                                                  */
/* ------------------------------------------------------------------ */
const VN = [
  {who: "Санта Егор", face: "/images/event/santa_confused.jpg",
   text: "Эльфы совсем плохи. Амиры разбежались по локациям, подарки не собраны, сани не заводятся."},
  {who: "Санта Егор", face: "/images/event/santa_confused.jpg",
   text: "Я держался сколько мог. Но в этом году всё пошло не так — и я знаю, с чьего совета."},
  {who: "Ты", face: "/images/event/elf_confused.jpg",
   text: "Я же хотел как лучше..."},
  {who: "Санта Егор", face: "/images/event/santa_sad.jpg",
   text: "Как лучше?! Ты сказал «расслабься, успеется». Эльфы поверили. Я поверил."},
  {who: "Эльф Амир", face: "/images/event/elf_sad.jpg",
   text: "Нам правда плохо... мы не успеваем собрать подарки до утра."},
  {who: "Санта Егор", face: "/images/event/santa_angry.jpg",
   text: "Хватит. Раз ты такой советчик — докажи делом. Шесть кругов, и не смей просить пощады."}
];
let vnAt = 0;

function showVnLine(){
  const line = VN[vnAt] || VN[VN.length - 1];
  document.getElementById("vnName").textContent = line.who;
  document.getElementById("vnText").textContent = line.text;
  document.getElementById("vnFace").src = line.face;
  document.getElementById("vnNext").textContent =
    vnAt >= VN.length - 1 ? "Начать" : "Далее";
}

function vnNext(){
  vnAt += 1;
  if (vnAt >= VN.length){
    document.getElementById("vn").style.display = "none";
    document.getElementById("lobby").style.display = "block";
    renderLobby();
    return;
  }
  showVnLine();
}

function boot(){
  cv = document.getElementById("cv");
  dpr = Math.min(2, window.devicePixelRatio || 1);
  cv.width = window.innerWidth * dpr;
  cv.height = window.innerHeight * dpr;
  ctx = cv.getContext("2d");
  function resize(){
    dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.width = window.innerWidth * dpr;
    cv.height = window.innerHeight * dpr;
    vignette = null;
    layoutView();
    VIEW.s = VIEW.target;   // при повороте экрана не тянем анимацию масштаба
    try { if (tg && tg.lockExpanded) tg.lockExpanded(); } catch(e){}
  }
  window.addEventListener("resize", resize);
  window.addEventListener("orientationchange", resize);
  bindInput();
  cv.addEventListener("pointerdown", function(e){
    if (!G.on || G.dead || G.won) return;
    // экран → мир с учётом масштаба и камеры: иначе попадание по эльфу
    // работало только в центре и только при масштабе 1
    const wx = (e.clientX - window.innerWidth / 2) / VIEW.s + G.camX;
    const wz = (e.clientY - window.innerHeight / 2) / VIEW.s + G.camZ;
    let hit = -1, best = 62;
    G.elves.forEach(function(el, i){
      const d = Math.hypot(wx - el.x, wz - el.z);
      if (d < best){ best = d; hit = i; }
    });
    if (hit >= 0){
      G.elves.splice(hit, 1);
      toast("Эльф получил по шапке");
    }
  });
  document.getElementById("vnNext").onclick = vnNext;
  document.getElementById("vnExit").onclick = function(){ location.href = "/hub"; };
  showVnLine();
  document.getElementById("toDungeon").onclick = function(){
    api("/api/boss/leave", {}).catch(function(){});
    location.href = "/proto_dungeon";
  };
  const fire = document.getElementById("fire");
  if (fire){
    fire.onclick = shoot;
    fire.addEventListener("touchstart", function(e){
      if (e.cancelable) e.preventDefault();
      shoot();
    }, {passive: false});
  }
  document.getElementById("exit").onclick = function(){
    api("/api/boss/leave", {}).catch(function(){});
    leaveArena();
  };
  document.getElementById("overBtn").onclick = function(){
    document.getElementById("over").className = "over";
    api("/api/boss/leave", {}).catch(function(){});
    leaveArena();
  };
  refresh();
  setInterval(refresh, 700);
  setInterval(function(){
    if (G.on) updateHpBars();
  }, 200);

  let last = 0;
  function loop(ts){
    requestAnimationFrame(loop);
    const dt = Math.min(0.05, last ? (ts - last) / 1000 : 0.016);
    last = ts;
    // в лобби и новелле арена не нужна: не жжём кадры впустую
    if (!G.on) return;
    tick(dt);
    draw();
  }
  requestAnimationFrame(loop);
}
boot();
</script>
</body>
</html>
"""
