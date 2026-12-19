"""Страница «СевероНомеров»: сцена крутки, гараж и продажа номеров."""

from __future__ import annotations

NUMBERS_PAGE = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>СевероНомера</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{
  --bg:#0a0f17; --panel:#121a27; --panel2:#182334; --line:#243349;
  --ink:#eef4fc; --muted:#8fa2ba; --acc:#4da3ff; --acc2:#ffd166; --acc-ink:#05101d;
  --ok:#3ddc97; --gold:#ffd166; --red:#ff6b6b;
  --sp-1:4px; --sp-2:8px; --sp-3:12px; --sp-4:16px; --r-1:12px; --r-2:16px;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0;overflow-x:hidden}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  background:var(--bg);color:var(--ink);min-height:100vh;padding-bottom:112px}

/* ---------- шапка ---------- */
.top{position:sticky;top:0;z-index:6;display:flex;align-items:center;justify-content:space-between;
  gap:10px;padding:12px 14px;border-bottom:1px solid var(--line);
  background:rgba(10,15,23,.92);backdrop-filter:blur(12px)}
.brand{font-size:12.5px;font-weight:800;letter-spacing:1.4px;color:var(--muted);white-space:nowrap}
.brand i{color:var(--acc);font-style:normal;margin:0 1px}
.chip{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:6px 11px;
  font-size:12.5px;font-weight:800;white-space:nowrap;font-variant-numeric:tabular-nums;
  color:var(--gold);border:1px solid rgba(255,209,102,.35);background:rgba(255,209,102,.08)}
.chip::before{content:"";width:7px;height:7px;border-radius:50%;
  background:radial-gradient(circle at 35% 30%,#fff3c4,#f2b23c);box-shadow:0 0 8px rgba(255,209,102,.7)}

.wrap{max-width:540px;margin:0 auto;padding:14px 14px 0}

/* ---------- сцена крутки ---------- */
.stage{position:relative;border-radius:22px;padding:20px 14px 15px;overflow:hidden;
  background:radial-gradient(120% 90% at 50% 0%,#1b2a40 0%,#101826 58%,#0b111b 100%);
  border:1px solid var(--line);box-shadow:0 18px 40px -24px rgba(0,0,0,.9)}
.stage::before{content:"";position:absolute;left:-20%;right:-20%;top:-45%;height:85%;pointer-events:none;
  background:radial-gradient(50% 60% at 50% 50%,rgba(77,163,255,.20),transparent 70%)}
.holder{position:relative;z-index:1;display:flex;justify-content:center;min-height:92px;align-items:center}
.holder.pop .plate{animation:platePop .42s cubic-bezier(.2,1.5,.4,1) both}
@keyframes platePop{0%{transform:scale(.86) rotate(-1.5deg)}60%{transform:scale(1.04) rotate(.4deg)}100%{transform:scale(1) rotate(0)}}

/* ---------- номерной знак ---------- */
.plate{
  --rc:#9fb0c7;
  position:relative;display:flex;align-items:stretch;
  width:100%;max-width:330px;margin:0 auto;
  padding:.24em .26em .24em .36em;
  background:linear-gradient(180deg,#ffffff 0%,#f2f5f9 55%,#dfe6ee 100%);
  border:.085em solid #0b1017;border-radius:.34em;
  color:#0c1118;overflow:hidden;
  font-family:"Arial Narrow","Roboto Condensed","Helvetica Neue",Arial,sans-serif;
  font-weight:900;font-size:clamp(28px,10.4vw,46px);line-height:1;
  box-shadow:0 .16em .45em rgba(0,0,0,.55),
             0 0 0 .055em var(--rc),
             0 0 1em -.08em var(--rc),
             inset 0 .04em 0 rgba(255,255,255,.9),
             inset 0 -.08em .12em rgba(0,0,0,.14);
  transition:box-shadow .3s ease,filter .3s ease;
}
.plate.sm{font-size:19px;max-width:none;border-radius:.42em;box-shadow:0 .14em .36em rgba(0,0,0,.5),
  0 0 0 .06em var(--rc),inset 0 .04em 0 rgba(255,255,255,.85)}
.plate.big{font-size:clamp(34px,12.4vw,56px);max-width:380px}
.pcode{flex:1;min-width:0;display:flex;align-items:baseline;justify-content:center;gap:.05em;
  white-space:nowrap;transform:scaleX(.9);transform-origin:center}
.pcode span{display:inline-block}
.pcode span:nth-child(1){margin-right:.12em}
.pcode span:nth-child(3){margin-left:.02em}
.preg{flex:0 0 auto;display:flex;flex-direction:column;align-items:center;justify-content:center;
  gap:.07em;border-left:.06em solid #0b1017;padding-left:.15em;margin-left:.1em;min-width:1.32em}
.prus{font-size:.23em;letter-spacing:.05em;font-weight:800;line-height:1}
.pflag{display:block;width:.6em;height:.36em;border-radius:.03em;border:.025em solid rgba(0,0,0,.35);
  background:linear-gradient(180deg,#ffffff 33.3%,#2b62c9 33.3% 66.6%,#d6383f 66.6%)}
.preg b{font-size:.6em;font-weight:900;line-height:1;letter-spacing:-.02em}

/* состояние пластины */
.plate.cond-new::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.5;
  background:linear-gradient(115deg,transparent 30%,rgba(255,255,255,.85) 44%,transparent 56%)}
.plate.cond-old{filter:sepia(.24) saturate(.92) brightness(.95)}
.plate.cond-shabby{filter:sepia(.42) saturate(.8) brightness(.85) contrast(.94)}
.plate.cond-shabby::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:
    repeating-linear-gradient(112deg,transparent 0 9px,rgba(70,50,25,.15) 9px 10px,transparent 10px 21px),
    radial-gradient(60% 52% at 14% 86%,rgba(60,40,20,.34),transparent 72%),
    radial-gradient(42% 42% at 88% 16%,rgba(60,40,20,.26),transparent 72%)}
.plate.cond-killed{filter:grayscale(.55) brightness(.64) contrast(.95);transform:rotate(-1.4deg)}
.plate.cond-killed::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:
    radial-gradient(38% 46% at 72% 78%,rgba(15,10,5,.55),transparent 72%),
    radial-gradient(30% 30% at 18% 22%,rgba(15,10,5,.42),transparent 70%),
    linear-gradient(118deg,transparent 46%,rgba(10,8,6,.55) 46.6%,transparent 47.4%),
    linear-gradient(64deg,transparent 63%,rgba(10,8,6,.45) 63.5%,transparent 64.3%)}
.plate.rolling{filter:blur(.6px);opacity:.94}
.plate.rolling .pcode,.plate.rolling .preg b{color:#2a3a50}

.meta{position:relative;z-index:1;display:flex;align-items:center;justify-content:center;gap:8px;
  margin-top:14px;flex-wrap:wrap}
.badge{display:inline-flex;align-items:center;gap:6px;padding:5px 12px;border-radius:999px;
  font-size:11.5px;font-weight:900;letter-spacing:.6px;text-transform:uppercase;
  color:var(--rc,#9fb0c7);border:1px solid var(--rc,#9fb0c7);background:rgba(10,16,26,.55)}
.badge::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor;
  box-shadow:0 0 8px currentColor}
.cond{font-size:12px;color:var(--muted);font-weight:700}
.price-line{position:relative;z-index:1;margin-top:10px;text-align:center;font-size:13px;color:var(--muted);min-height:19px}
.price-line b{color:var(--gold);font-size:15px;font-weight:900;font-variant-numeric:tabular-nums}

body .spin{display:block;width:100%;margin-top:14px;padding:17px 14px!important;
  font-size:16px!important;font-weight:900!important;letter-spacing:.3px;
  border-radius:16px!important;position:relative;z-index:1;
  background:linear-gradient(180deg,#ffe08f,#f2b23c 55%,#c9861c)!important;color:#231602!important;
  box-shadow:0 10px 26px -8px rgba(242,178,60,.55),inset 0 1px 0 rgba(255,255,255,.6)!important}
body .spin:active{transform:scale(.975)!important}
body .spin:disabled{background:var(--panel2)!important;color:var(--muted)!important;box-shadow:none!important}
.pity{position:relative;z-index:1;margin-top:10px;text-align:center;font-size:11.5px;color:var(--muted)}
.pity.hot{color:var(--gold);font-weight:800}

/* ---------- статистика ---------- */
.stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px}
.stat{padding:10px 8px!important;text-align:center;min-width:0}
.stat b{display:block;font-size:15px;font-weight:900;font-variant-numeric:tabular-nums;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.stat span{display:block;margin-top:2px;font-size:10px;letter-spacing:.7px;text-transform:uppercase;
  color:var(--muted);font-weight:800}

/* ---------- гараж ---------- */
.garage{margin-top:16px}
.ghead{display:flex;align-items:center;gap:8px;margin-bottom:9px}
.ghead b{font-size:15px;font-weight:900;letter-spacing:.2px}
.ghead .cnt{font-size:12px;color:var(--muted);font-weight:700;font-variant-numeric:tabular-nums}
body .junk{margin-left:auto;padding:8px 11px!important;font-size:11.5px!important;border-radius:10px!important;
  background:rgba(61,220,151,.14)!important;color:#7ff0c0!important;box-shadow:none!important;
  border:1px solid rgba(61,220,151,.4)!important}
body .junk:disabled{background:var(--panel2)!important;color:var(--muted)!important;border-color:var(--line)!important}
.glist{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.glist .empty{grid-column:1/-1}
.gcard{--rc:#9fb0c7;position:relative;min-width:0;border-radius:14px;padding:9px;
  display:flex;flex-direction:column;gap:7px;
  background:var(--panel);border:1px solid var(--line);
  box-shadow:0 0 0 1px rgba(0,0,0,0),0 8px 20px -14px rgba(0,0,0,.8);
  border-color:var(--rc)}
.gcard .plate.sm{align-self:center}
.gmeta{display:flex;align-items:center;justify-content:space-between;gap:6px;min-width:0}
.grar{font-size:11px;font-weight:900;letter-spacing:.3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gcond{font-size:10.5px;color:var(--muted);font-weight:700;white-space:nowrap}
.gfoot{display:flex;align-items:center;justify-content:space-between;gap:6px}
.gprice{font-size:13.5px;font-weight:900;color:var(--gold);font-variant-numeric:tabular-nums;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
body .gsell{padding:8px 10px!important;font-size:11.5px!important;font-weight:900!important;
  border-radius:10px!important;flex:0 0 auto;
  background:linear-gradient(180deg,#4fe3a7,#22a774)!important;color:#052318!important;box-shadow:none!important}

/* ---------- правила ---------- */
.rules{margin:16px 0 8px;border-radius:16px;border:1px solid var(--line);background:var(--panel);padding:0 14px}
.rules summary{padding:13px 0;font-weight:800;font-size:13.5px;cursor:pointer;list-style:none;
  display:flex;align-items:center;justify-content:space-between}
.rules summary::-webkit-details-marker{display:none}
.rules summary::after{content:"▾";color:var(--muted);font-size:14px}
.rules[open] summary::after{content:"▴"}
.rbody{padding:0 0 14px;font-size:12.5px;color:var(--muted);line-height:1.5}
.rbody h4{margin:10px 0 6px;font-size:11px;letter-spacing:1.1px;text-transform:uppercase;color:var(--muted)}
.rline{display:flex;align-items:baseline;gap:8px;padding:4px 0;font-size:12px}
.rline i{width:8px;height:8px;border-radius:50%;flex:0 0 auto;transform:translateY(-1px)}
.rline b{color:var(--ink);font-weight:800;min-width:104px}
.rline span{color:var(--muted);margin-left:auto;text-align:right}
.rbody p{margin:6px 0 0}
.rbody b{color:var(--ink)}

/* ---------- шторка с результатом ---------- */
.sheet{position:fixed;inset:0;z-index:9450;display:none;align-items:flex-end;justify-content:center;
  background:rgba(4,7,12,.8);padding:0}
.sheet.on{display:flex;animation:fadeIn .2s ease both}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
.sheet-box{--rc:#9fb0c7;width:100%;max-width:480px;text-align:center;position:relative;
  background:linear-gradient(180deg,#182335,#111925 60%);
  border:1px solid var(--line);border-bottom:0;border-radius:24px 24px 0 0;
  padding:20px 16px calc(20px + env(safe-area-inset-bottom));
  box-shadow:0 -18px 50px rgba(0,0,0,.6),0 0 0 1px rgba(0,0,0,0);
  animation:sheetUp .3s cubic-bezier(.2,.9,.3,1.05) both}
@keyframes sheetUp{from{transform:translateY(36px);opacity:0}to{transform:none;opacity:1}}
.sh-rarity{display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:999px;
  font-size:11px;font-weight:900;letter-spacing:1.2px;text-transform:uppercase;color:var(--rc);
  border:1px solid var(--rc);background:rgba(8,13,21,.55)}
.sh-plate{margin:14px 0 10px;display:flex;justify-content:center}
.sh-cond{font-size:12.5px;color:var(--muted);font-weight:700}
.sh-price{margin-top:10px;font-size:13px;color:var(--muted)}
.sh-price b{display:block;font-size:26px;font-weight:900;color:var(--gold);
  font-variant-numeric:tabular-nums;line-height:1.15}
.sh-pity{margin-top:8px;font-size:11.5px;color:var(--acc2);font-weight:800}
.sh-actions{display:flex;gap:8px;margin-top:16px}
.sh-actions button{flex:1;padding:15px 10px!important;font-size:13.5px!important;border-radius:14px!important}
body .sh-keep{background:var(--panel2)!important;color:var(--ink)!important;border:1px solid var(--line)!important;
  box-shadow:none!important}
body .sh-sell{background:linear-gradient(180deg,#4fe3a7,#22a774)!important;color:#052318!important;
  box-shadow:0 10px 24px -10px rgba(61,220,151,.6)!important}

/* ---------- тост ---------- */
body #toast{position:fixed;left:14px;right:14px;bottom:20px;z-index:9600;padding:12px 15px;
  border-radius:12px;background:#1b2738;border:1px solid var(--line);color:var(--ink);
  font-size:13px;font-weight:700;text-align:center;opacity:0;pointer-events:none;
  transform:translateY(16px);transition:opacity .2s,transform .2s}
body #toast.on{opacity:1;transform:none}

@media (max-width:350px){
  .wrap{padding:12px 10px 0}
  .plate.sm{font-size:16.5px}
  .stat b{font-size:13.5px}
  .stat span{font-size:9px;letter-spacing:0}
  .gfoot{flex-wrap:wrap}
  .gprice{font-size:12px}
  body .gsell{padding:6px 8px!important;font-size:10.5px!important;margin-left:auto}
  .rline b{min-width:92px}
}
</style>
</head>
<body>
<div class="top">
  <div class="brand">СЕВЕРО<i>/</i>НОМЕРА</div>
  <div class="chip" id="bal">… очк.</div>
</div>

<div class="wrap">
  <section class="stage">
    <div class="holder" id="holder">
      <div class="plate rar-secret cond-new" id="plate" style="--rc:#5ff2e0">
        <div class="pcode"><span>А</span><span>777</span><span>АА</span></div>
        <div class="preg"><span class="prus">RUS</span><i class="pflag"></i><b>77</b></div>
      </div>
    </div>
    <div class="meta">
      <span class="badge" id="badge" style="--rc:#5ff2e0">Секретный</span>
      <span class="cond" id="cond">мечта. крути свой!</span>
    </div>
    <div class="price-line" id="priceLine">А777АА 77 — пример секретного номера</div>
    <button class="spin" id="spinBtn" disabled>Крутить за 1 000</button>
    <div class="pity" id="pity"></div>
  </section>

  <section class="stats">
    <div class="stat"><b id="stSpins">0</b><span>прокруток</span></div>
    <div class="stat"><b id="stEarned">0</b><span>заработано</span></div>
    <div class="stat"><b id="stBest">—</b><span>лучший номер</span></div>
  </section>

  <section class="garage">
    <div class="ghead">
      <b>Гараж</b>
      <span class="cnt" id="gCount">0 / 16</span>
      <button class="junk" id="junkBtn" disabled>Продать обычные</button>
    </div>
    <div class="glist" id="garage"></div>
  </section>

  <details class="rules">
    <summary>Как это работает</summary>
    <div class="rbody">
      <p>Крутка стоит <b id="ruleCost">1 000</b> очков и даёт случайный российский номер.
        Номер попадает в гараж — его можно продать сразу или оставить, пока цена не понадобится.
        Редкости тут номерные, к карточкам они отношения не имеют.</p>
      <h4>Редкости</h4>
      <div id="rulesRar"></div>
      <h4>Состояние пластины</h4>
      <div id="rulesCond"></div>
      <h4>Что ценится</h4>
      <p><b>Цифры:</b> 777, 888, 666, 999, 000, 111–555, круглые 100–800, нулевые 001–009,
        007, лесенки 123… и 321…, зеркальные 101…, повторы 771 / 117 / 171.<br>
        <b>Буквы:</b> блатные серии АМР, ЕКХ, ООО, СМИ, МВД, ФСО; одинаковые ААА…ХХХ;
        зеркальные АВА; с повтором ААВ / АВВ.<br>
        <b>Регионы:</b> 777, 799, 797 — элита; 77, 97, 99, 177, 197, 199 — Москва;
        78, 98, 178, 198 — Питер; 82, 182 — Крым; 66, 196, 16 — Екатеринбург.</p>
      <p>Если десять круток подряд выпадает только «Обычный» — следующая точно будет редкой или выше.</p>
    </div>
  </details>
</div>

<div class="sheet" id="sheet">
  <div class="sheet-box" id="sheetBox">
    <div class="sh-rarity" id="shRarity">Редкий</div>
    <div class="sh-plate" id="shPlateWrap"></div>
    <div class="sh-cond" id="shCond"></div>
    <div class="sh-price" id="shPrice"></div>
    <div class="sh-pity" id="shPity" style="display:none">Сработала гарантия: 10 обычных подряд</div>
    <div class="sh-actions">
      <button class="sh-keep" id="shKeep">В гараж</button>
      <button class="sh-sell" id="shSell">Продать</button>
    </div>
  </div>
</div>

<div id="toast"></div>

<script>
"use strict";
const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg){
  try { tg.ready(); tg.expand(); } catch(e){}
  try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch(e){}
}
const headers = {"X-Telegram-Init-Data": tg ? tg.initData : "", "Content-Type": "application/json"};
const $ = function(id){ return document.getElementById(id); };
const S = {points: 0, plates: [], slots: 16, profile: {}, cfg: null,
           busy: false, sheetPlate: null, rollTimer: 0, shown: false};

function esc(s){
  return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){
    return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"}[c];
  });
}
function fmt(n){
  return String(Math.round(Number(n) || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}
function plural(n, forms){
  n = Math.abs(n) % 100;
  const d = n % 10;
  if (n > 10 && n < 20) return forms[2];
  if (d > 1 && d < 5) return forms[1];
  if (d === 1) return forms[0];
  return forms[2];
}
function haptic(kind){
  try {
    if (!tg || !tg.HapticFeedback) return;
    if (kind === "success") tg.HapticFeedback.notificationOccurred("success");
    else tg.HapticFeedback.impactOccurred(kind || "light");
  } catch(e){}
}
let toastTimer = 0;
function toast(text){
  const el = $("toast");
  el.textContent = String(text || "Ошибка");
  el.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function(){ el.classList.remove("on"); }, 2400);
}

async function api(path, body){
  const opts = {method: body === undefined ? "GET" : "POST", headers: headers};
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch(path, opts);
  let data = {};
  try { data = await res.json(); } catch(e){}
  if (!res.ok || (data && data.error)){
    throw new Error((data && data.error) || "Ошибка сети");
  }
  return data || {};
}

/* ---------- справочники из конфига ---------- */
function rar(id){
  const list = (S.cfg && S.cfg.rarities) || [];
  for (let i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
  return {id: id, title: id || "Обычный", color: "#9fb0c7", pmin: 0, pmax: 0};
}
function cond(id){
  const list = (S.cfg && S.cfg.conditions) || [];
  for (let i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
  return {id: id, title: id || "Старая", note: "", mult: 1};
}

/* ---------- номерной знак ---------- */
function plateInner(p){
  const l = String(p.letters || "ААА");
  return '<div class="pcode"><span>' + esc(l.charAt(0)) + '</span><span>' +
    esc(p.digits) + '</span><span>' + esc(l.slice(1)) + '</span></div>' +
    '<div class="preg"><span class="prus">RUS</span><i class="pflag"></i><b>' +
    esc(p.region) + '</b></div>';
}
function setPlateEl(el, p, extra){
  const r = rar(p.rarity);
  el.className = "plate" + (extra ? " " + extra : "") + " rar-" + p.rarity + " cond-" + p.condition;
  el.style.setProperty("--rc", r.color);
  el.innerHTML = plateInner(p);
}
function plateHtml(p, extra){
  const r = rar(p.rarity);
  return '<div class="plate ' + (extra || "") + ' rar-' + esc(p.rarity) + ' cond-' +
    esc(p.condition) + '" style="--rc:' + esc(r.color) + '">' + plateInner(p) + '</div>';
}

/* ---------- анимация крутки ---------- */
const RND_LETTERS = "АВЕКМНОРСТУХ";
const RND_REGIONS = ["77", "99", "97", "177", "66", "16", "196", "23", "52", "116", "78", "82", "777"];
function rndPlate(){
  let l = "";
  for (let i = 0; i < 3; i++) l += RND_LETTERS.charAt(Math.floor(Math.random() * RND_LETTERS.length));
  const d = String(Math.floor(Math.random() * 1000)).padStart(3, "0");
  return {letters: l, digits: d, region: RND_REGIONS[Math.floor(Math.random() * RND_REGIONS.length)]};
}
function startRoll(){
  const el = $("plate");
  el.className = "plate rolling";
  el.style.setProperty("--rc", "#4da3ff");
  const tick = function(){ el.innerHTML = plateInner(rndPlate()); };
  tick();
  clearInterval(S.rollTimer);
  S.rollTimer = setInterval(tick, 55);
  $("badge").textContent = "Крутим…";
  $("badge").style.removeProperty("--rc");
  $("cond").textContent = "";
  $("priceLine").textContent = "Смотрим, что достанется…";
}
function stopRoll(){
  clearInterval(S.rollTimer);
  S.rollTimer = 0;
}

function showPlate(p){
  const el = $("plate");
  setPlateEl(el, p);
  const r = rar(p.rarity), c = cond(p.condition);
  const badge = $("badge");
  badge.textContent = r.title;
  badge.style.setProperty("--rc", r.color);
  $("cond").textContent = c.title + " · " + c.note;
  $("priceLine").innerHTML = "Оценка: <b>" + fmt(p.price) + "</b> очк.";
  const holder = $("holder");
  holder.classList.remove("pop");
  void holder.offsetWidth;
  holder.classList.add("pop");
}

/* ---------- шторка результата ---------- */
function openSheet(p, pity){
  S.sheetPlate = p;
  const r = rar(p.rarity), c = cond(p.condition);
  $("sheetBox").style.setProperty("--rc", r.color);
  $("shRarity").textContent = r.title;
  $("shPlateWrap").innerHTML = plateHtml(p, "big");
  $("shCond").textContent = c.title + " · " + c.note;
  $("shPrice").innerHTML = "<b>" + fmt(p.price) + "</b> очков";
  $("shPity").style.display = pity ? "" : "none";
  $("shSell").textContent = "Продать за " + fmt(p.price);
  $("sheet").classList.add("on");
}
function closeSheet(){
  $("sheet").classList.remove("on");
  S.sheetPlate = null;
}

/* ---------- рендер ---------- */
function renderSpinBtn(){
  const btn = $("spinBtn");
  const cost = (S.cfg && S.cfg.cost) || 1000;
  if (S.busy){ btn.disabled = true; btn.textContent = "Крутим…"; return; }
  if (S.plates.length >= S.slots){
    btn.disabled = true; btn.textContent = "Гараж полон — продай номер"; return;
  }
  if (S.points < cost){
    btn.disabled = true; btn.textContent = "Нужно " + fmt(cost) + " очков"; return;
  }
  btn.disabled = false;
  btn.textContent = "Крутить за " + fmt(cost);
}
function renderStats(){
  const pr = S.profile || {};
  $("stSpins").textContent = fmt(pr.spins || 0);
  $("stEarned").textContent = fmt(pr.earned || 0);
  const best = $("stBest");
  if (pr.best_plate){
    best.textContent = pr.best_plate;
    best.style.color = rar(pr.best_rarity || "common").color;
  } else {
    best.textContent = "—";
    best.style.color = "";
  }
}
function renderPity(){
  const pr = S.profile || {};
  const el = $("pity");
  const left = Number(pr.pity_left);
  if (!isFinite(left)){ el.textContent = ""; return; }
  if (left <= 0){
    el.textContent = "🔥 Гарантия: следующая крутка — точно редкая или выше";
    el.classList.add("hot");
  } else {
    el.textContent = "Гарантия редкого+ через " + left + " " + plural(left, ["крутку", "крутки", "круток"]);
    el.classList.remove("hot");
  }
}
function renderGarage(){
  const box = $("garage");
  $("gCount").textContent = S.plates.length + " / " + S.slots;
  const commons = S.plates.filter(function(p){ return p.rarity === "common"; }).length;
  const junk = $("junkBtn");
  junk.disabled = !commons || S.busy;
  junk.textContent = commons ? "Продать обычные (" + commons + ")" : "Продать обычные";
  if (!S.plates.length){
    box.innerHTML = '<div class="empty">Гараж пуст — крути номер за ' +
      fmt((S.cfg && S.cfg.cost) || 1000) + ' очков.</div>';
    return;
  }
  box.innerHTML = S.plates.map(function(p){
    const r = rar(p.rarity), c = cond(p.condition);
    return '<div class="gcard" style="--rc:' + esc(r.color) + '">' +
      plateHtml(p, "sm") +
      '<div class="gmeta"><span class="grar" style="color:' + esc(r.color) + '">' + esc(r.title) +
      '</span><span class="gcond">' + esc(c.title) + '</span></div>' +
      '<div class="gfoot"><b class="gprice">' + fmt(p.price) + '</b>' +
      '<button class="gsell" data-sell="' + p.id + '">Продать</button></div></div>';
  }).join("");
  box.querySelectorAll("[data-sell]").forEach(function(b){
    b.onclick = function(){ sell(Number(b.getAttribute("data-sell")), false); };
  });
}
function renderRules(){
  const cfg = S.cfg;
  if (!cfg) return;
  $("ruleCost").textContent = fmt(cfg.cost);
  $("rulesRar").innerHTML = (cfg.rarities || []).map(function(r){
    return '<div class="rline"><i style="background:' + esc(r.color) + '"></i><b>' +
      esc(r.title) + '</b><span>от ' + fmt(r.pmin) + ' до ' + fmt(r.pmax) + ' очк.</span></div>';
  }).join("");
  $("rulesCond").innerHTML = (cfg.conditions || []).map(function(c){
    const mult = c.mult === 1 ? "×1" : "×" + c.mult;
    return '<div class="rline"><b>' + esc(c.title) + '</b><span>' + esc(c.note) +
      ' · ' + mult + '</span></div>';
  }).join("");
}
function renderAll(){
  $("bal").textContent = fmt(S.points) + " очк.";
  renderSpinBtn();
  renderStats();
  renderPity();
  renderGarage();
}

/* ---------- действия ---------- */
async function spin(){
  if (S.busy) return;
  const cost = (S.cfg && S.cfg.cost) || 1000;
  if (S.plates.length >= S.slots){ toast("Гараж полон — продай что-нибудь"); return; }
  if (S.points < cost){ toast("Не хватает очков"); return; }
  S.busy = true;
  renderSpinBtn();
  renderGarage();
  startRoll();
  haptic("light");
  const started = Date.now();
  let data = null;
  try {
    data = await api("/api/numbers/spin", {});
  } catch(e){
    stopRoll();
    S.busy = false;
    renderAll();
    toast(e.message);
    return;
  }
  const wait = Math.max(0, 850 - (Date.now() - started));
  setTimeout(function(){
    stopRoll();
    S.busy = false;
    S.points = Number(data.balance) || 0;
    S.profile = data.profile || S.profile;
    if (data.plate){
      S.plates.push(data.plate);
      S.plates.sort(function(a, b){ return b.price - a.price; });
      showPlate(data.plate);
      openSheet(data.plate, !!data.pity);
    }
    renderAll();
  }, wait);
}

async function sell(id, fromSheet){
  if (S.busy || !id) return;
  S.busy = true;
  try {
    const d = await api("/api/numbers/sell", {id: id});
    S.points = Number(d.balance) || 0;
    S.plates = S.plates.filter(function(p){ return p.id !== id; });
    if (fromSheet) closeSheet();
    toast("+" + fmt(d.amount) + " очков");
    haptic("success");
  } catch(e){
    toast(e.message);
  }
  S.busy = false;
  renderAll();
}

async function sellJunk(){
  if (S.busy) return;
  S.busy = true;
  try {
    const d = await api("/api/numbers/sell_junk", {});
    S.points = Number(d.balance) || 0;
    S.plates = S.plates.filter(function(p){ return p.rarity !== "common"; });
    toast("Продано " + d.sold + " шт. · +" + fmt(d.amount) + " очков");
    haptic("success");
  } catch(e){
    toast(e.message);
  }
  S.busy = false;
  renderAll();
}

async function load(){
  try {
    const d = await api("/api/numbers/state");
    S.points = Number(d.points) || 0;
    S.plates = d.plates || [];
    S.slots = Number(d.slots) || 16;
    S.profile = d.profile || {};
    S.cfg = d.config || S.cfg;
    renderRules();
    renderAll();
    if (!S.shown && S.plates.length && S.profile.best_plate){
      showPlate(S.plates[0]);
      S.shown = true;
    }
  } catch(e){
    toast(e.message);
  }
}

$("spinBtn").onclick = spin;
$("shSell").onclick = function(){ if (S.sheetPlate) sell(S.sheetPlate.id, true); };
$("shKeep").onclick = closeSheet;
$("sheet").onclick = function(e){ if (e.target === $("sheet")) closeSheet(); };
$("junkBtn").onclick = sellJunk;
load();
</script>
</body>
</html>
"""
