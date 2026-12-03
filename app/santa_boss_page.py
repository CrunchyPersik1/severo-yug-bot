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

.bossbar{position:absolute;left:50%;top:calc(8px + env(safe-area-inset-top));
  transform:translateX(-50%);width:min(62vw,300px)}
.bossbar .nm{display:flex;justify-content:space-between;font-size:11px;font-weight:800;
  margin-bottom:4px;color:#ffd9d9}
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
}
document.addEventListener("touchmove", function(e){
  const el = e.target;
  if (el && el.closest && el.closest(".lobby,.over")) return;
  if (e.cancelable) e.preventDefault();
}, {passive: false});

const HEADERS = {"X-Telegram-Init-Data": tg ? tg.initData : "", "Content-Type": "application/json"};
const S = {room: null, rooms: [], cfg: null};
const G = {
  on: false, t: 0, last: 0, hp: 100, arrows: [], gifts: [], elves: [],
  sled: {on: false, until: 0, vx: 0, vz: 0}, giftAngle: 0, shootAt: 0,
  elfAt: 0, sledAt: 0, hurtAt: 0, dead: false, won: false, hpShown: 1, posAt: 0
};
const P = {x: 0, z: 8, vx: 0, vz: 0};
const BOSS = {x: 0, z: -6, r: 46, tx: 0, tz: -6};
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
      if (data.room.status === "win" && !G.won) win(data.room);
    } else if (G.on){
      leaveArena();
    }
    if (!G.on) renderLobby();
  } catch(e){}
}

/* ------------------------------------------------------------------ */
/* Арена                                                               */
/* ------------------------------------------------------------------ */
function enterArena(){
  document.getElementById("lobby").style.display = "none";
  document.getElementById("hud").style.display = "block";
  G.on = true; G.dead = false; G.won = false; G.hp = 100; G.t = 0;
  G.arrows = []; G.elves = []; G.gifts = [];
  G.sled = {on: false, until: 0, vx: 0, vz: 0};
  G.elfAt = 3; G.sledAt = 14; G.shootAt = 0; G.hurtAt = 0;
  P.x = 0; P.z = 10; P.vx = 0; P.vz = 0;
  cfg = S.cfg;
  setupGifts();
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

  const inp = input();
  const speed = 250;
  P.vx += (inp.x * speed - P.vx) * Math.min(1, dt * 12);
  P.vz += (inp.y * speed - P.vz) * Math.min(1, dt * 12);
  P.x += P.vx * dt;
  P.z += P.vz * dt;
  const lim = 430;
  P.x = Math.max(-lim, Math.min(lim, P.x));
  P.z = Math.max(-lim, Math.min(lim, P.z));

  // сани: 10 секунд гоняет по арене
  if (G.sled.on){
    if (G.t > G.sled.until){
      G.sled.on = false;
      G.sledAt = G.t + 18;
    } else {
      const dx = P.x - BOSS.x, dz = P.z - BOSS.z;
      const len = Math.hypot(dx, dz) || 1;
      const sp = 420;
      BOSS.x += dx / len * sp * dt;
      BOSS.z += dz / len * sp * dt;
      if (Math.hypot(P.x - BOSS.x, P.z - BOSS.z) < BOSS.r + 14 && G.hurtAt <= 0){
        damage((cfg && cfg.damage && cfg.damage.sled) || 75);
      }
    }
  } else {
    if (G.t > G.sledAt){
      G.sled.on = true;
      G.sled.until = G.t + 10;
      toast("Санта едет на санях — уходи с дороги");
    }
    // вне саней босс плавно возвращается в центр
    BOSS.x += (0 - BOSS.x) * Math.min(1, dt * 2);
    BOSS.z += (-6 - BOSS.z) * Math.min(1, dt * 2);
  }

  // подарки-спиннер
  G.giftAngle += dt * 1.1;
  G.gifts.forEach(function(g, i){
    if (g.cd > 0) g.cd -= dt;
    const a = G.giftAngle + i / 4 * Math.PI * 2;
    g.x = BOSS.x + Math.cos(a) * g.r;
    g.y = BOSS.z + Math.sin(a) * g.r;
    if (g.cd <= 0 && !G.sled.on &&
        Math.hypot(P.x - g.x, P.z - g.y) < 20){
      g.cd = 1.4;
      damage((cfg && cfg.damage && cfg.damage.gift) || 50);
    }
  });

  // эльфы
  if (G.t > G.elfAt && G.elves.length < 3){
    G.elfAt = G.t + 9;
    const a = Math.random() * Math.PI * 2;
    G.elves.push({
      x: Math.cos(a) * 330,
      z: Math.sin(a) * 330,
      cd: 0
    });
  }
  G.elves.forEach(function(e){
    if (e.cd > 0) e.cd -= dt;
    const d = Math.hypot(P.x - e.x, P.z - e.z);
    if (d < 340){
      const sp = 210;
      e.x += (P.x - e.x) / (d || 1) * sp * dt;
      e.z += (P.z - e.z) / (d || 1) * sp * dt;
    }
    if (e.cd <= 0 && Math.hypot(P.x - e.x, P.z - e.z) < 18){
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
  if (G.hurtAt > 0){ ctx.globalAlpha = 0.75 + Math.sin(G.t * 40) * 0.25; }

  if (G.sled.on){
    ctx.fillStyle = "#7d1616";
    ctx.beginPath();
    ctx.ellipse(bx, bz + r * 0.75, r * 1.55, r * 0.42, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#ffd166";
    ctx.fillRect(bx - r * 1.55, bz + r * 0.62, r * 3.1, 7);
    ctx.fillStyle = "#f4f7fb";
    ctx.fillRect(bx - r * 1.55, bz + r * 0.9, r * 3.1, 5);
  }

  ctx.fillStyle = "#d63b32";
  ctx.beginPath(); ctx.arc(bx, bz + r * 0.12, r, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#f7fbff";
  ctx.beginPath(); ctx.arc(bx, bz + r * 0.62, r * 0.92, 0.12 * Math.PI, 0.88 * Math.PI);
  ctx.fill();

  ctx.fillStyle = "#d63b32";
  ctx.beginPath(); ctx.arc(bx - r * 0.98, bz + r * 0.18, r * 0.24, 0, 7); ctx.fill();
  ctx.beginPath(); ctx.arc(bx + r * 0.98, bz + r * 0.18, r * 0.24, 0, 7); ctx.fill();

  ctx.fillStyle = "#f2c9a0";
  ctx.beginPath(); ctx.arc(bx, bz - r * 0.42, r * 0.6, 0, Math.PI * 2); ctx.fill();

  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.arc(bx, bz - r * 0.2, r * 0.62, 0.08 * Math.PI, 0.92 * Math.PI);
  ctx.fill();

  ctx.fillStyle = "#d63b32";
  ctx.beginPath();
  ctx.moveTo(bx - r * 0.72, bz - r * 0.72);
  ctx.lineTo(bx + r * 0.08, bz - r * 1.6);
  ctx.lineTo(bx + r * 0.74, bz - r * 0.72);
  ctx.closePath(); ctx.fill();
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(bx - r * 0.8, bz - r * 0.82, r * 1.6, r * 0.16);
  ctx.beginPath(); ctx.arc(bx + r * 0.1, bz - r * 1.66, r * 0.19, 0, 7); ctx.fill();

  ctx.fillStyle = "#22262e";
  ctx.beginPath(); ctx.arc(bx - r * 0.2, bz - r * 0.52, r * 0.075, 0, 7); ctx.fill();
  ctx.beginPath(); ctx.arc(bx + r * 0.2, bz - r * 0.52, r * 0.075, 0, 7); ctx.fill();
  ctx.fillStyle = "#e07b6a";
  ctx.beginPath(); ctx.arc(bx, bz - r * 0.36, r * 0.1, 0, 7); ctx.fill();

  ctx.globalAlpha = 1;
}

function draw(){
  if (!ctx) return;
  const w = window.innerWidth, h = window.innerHeight;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const camX = P.x, camZ = P.z;
  function sx(x){ return w / 2 + (x - camX); }
  function sy(z){ return h / 2 + (z - camZ); }

  // снежная арена: шахматные плиты, как пол в подземелье
  const tile = 72;
  const ox = ((camX % tile) + tile) % tile;
  const oz = ((camZ % tile) + tile) % tile;
  for (let x = -tile; x < w + tile; x += tile){
    for (let z = -tile; z < h + tile; z += tile){
      const i = Math.round((x - w / 2 + ox) / tile);
      const j = Math.round((z - h / 2 + oz) / tile);
      ctx.fillStyle = ((i + j) & 1) ? "#e9f1fa" : "#dce7f3";
      ctx.fillRect(x, z, tile, tile);
    }
  }
  ctx.strokeStyle = "rgba(90,120,160,.18)";
  ctx.lineWidth = 2;
  ctx.strokeRect(sx(-430), sy(-430), 860, 860);

  drawSanta(sx(BOSS.x), sy(BOSS.z), BOSS.r);

  // подарки
  G.gifts.forEach(function(g){
    const gs = 16;
    ctx.fillStyle = "#ffd166";
    ctx.fillRect(sx(g.x) - gs / 2, sy(g.y) - gs / 2, gs, gs);
    ctx.fillStyle = "#c93636";
    ctx.fillRect(sx(g.x) - 2.5, sy(g.y) - gs / 2, 5, gs);
    ctx.fillRect(sx(g.x) - gs / 2, sy(g.y) - 2.5, gs, 5);
  });

  // эльфы: спрайт из первой части ивента
  const elf = IMG.elf;
  G.elves.forEach(function(e){
    const ex = sx(e.x), ez = sy(e.z);
    if (elf && elf.complete && elf.width){
      const eh = 54, ew = eh * (ELF_W / ELF_H);
      const frame = Math.floor(G.t * 6) % 8;
      ctx.drawImage(elf, frame * ELF_W, 0, ELF_W, ELF_H,
                    ex - ew / 2, ez - eh + 8, ew, eh);
    } else {
      ctx.fillStyle = "#5ef28a";
      ctx.beginPath(); ctx.arc(ex, ez, 13, 0, Math.PI * 2); ctx.fill();
    }
  });

  // стрелы
  ctx.strokeStyle = "#ffe6a8";
  ctx.lineWidth = 3;
  G.arrows.forEach(function(a){
    const k = Math.min(1, a.t / 0.45);
    const x1 = sx(a.x), y1 = sy(a.z);
    const x2 = sx(a.x + (BOSS.x - a.x) * k), y2 = sy(a.z + (BOSS.z - a.z) * k);
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  });

  // игрок: спрайт из подземелья, кружок только если картинка не пришла
  const px = sx(P.x), pz = sy(P.z);
  const hero = IMG.hero;
  if (hero && hero.complete && hero.width){
    const hh = 64, hw = hh * (HERO_FRAME / HERO_FRAME);
    ctx.save();
    if (G.hurtAt > 0){ ctx.globalAlpha = 0.6; }
    ctx.drawImage(hero, 0, 0, HERO_FRAME, HERO_FRAME,
                  px - hw / 2, pz - hh + 10, hw, hh);
    ctx.restore();
  } else {
    ctx.fillStyle = G.hurtAt > 0 ? "#ff8a8a" : "#5ad2ff";
    ctx.beginPath(); ctx.arc(px, pz, 15, 0, Math.PI * 2); ctx.fill();
  }
  ctx.strokeStyle = "rgba(255,230,168,.85)";
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(px, pz, 24, -0.5, 0.5); ctx.stroke();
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
  window.addEventListener("resize", function(){
    cv.width = window.innerWidth * dpr;
    cv.height = window.innerHeight * dpr;
  });
  bindInput();
  cv.addEventListener("pointerdown", function(e){
    if (!G.on || G.dead || G.won) return;
    const wx = e.clientX - window.innerWidth / 2 + P.x;
    const wz = e.clientY - window.innerHeight / 2 + P.z;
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
