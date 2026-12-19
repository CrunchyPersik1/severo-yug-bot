"""Страница «СевероНомеров»: азартная крутка, hex-дерево и авто-режим."""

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
  /* цвета берём из темы игрока: страница не должна спорить с его оформлением */
  --n-bg:var(--bg,#0a0f17); --n-panel:var(--panel,#121a27);
  --n-panel2:var(--panel2,#182334); --n-line:var(--line,#243349);
  --n-ink:var(--ink,#eef4fc); --n-muted:var(--muted,#8fa2ba);
  --n-acc:var(--acc,#4da3ff); --n-acc2:var(--acc2,#8fd0ff);
  --n-acc-ink:var(--acc-ink,#04121f); --n-gold:var(--gold,#ffd166);
  --n-ok:#3ddc97; --n-red:#ff6b6b;
  --sp-1:4px; --sp-2:8px; --sp-3:12px; --sp-4:16px;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html{margin:0;padding:0;overflow-x:hidden}
body{margin:0;padding:0;min-height:100vh;padding-bottom:120px;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  background:var(--n-bg);color:var(--n-ink)}
button{font-family:inherit}

/* ---------- шапка ---------- */
.top{position:sticky;top:0;z-index:6;display:flex;align-items:center;justify-content:space-between;
  gap:10px;padding:11px 14px;border-bottom:1px solid var(--n-line);
  background:var(--n-bg);backdrop-filter:blur(10px)}
.brand{font-size:12.5px;font-weight:900;letter-spacing:1.6px;color:var(--n-muted);white-space:nowrap}
.brand i{color:var(--n-acc);font-style:normal;margin:0 1px}
.chip{display:inline-flex;align-items:center;gap:7px;border-radius:999px;padding:6px 12px;
  font-size:12.5px;font-weight:900;white-space:nowrap;font-variant-numeric:tabular-nums;
  color:var(--n-gold);border:1px solid var(--n-line);background:var(--n-panel)}
.chip::before{content:"◆";font-size:9px;color:var(--n-acc2)}
.wrap{max-width:560px;margin:0 auto;padding:14px 14px 0}

/* ---------- сцена ---------- */
.stage{position:relative;border-radius:20px;padding:18px 14px 14px;overflow:hidden;
  background:linear-gradient(180deg,var(--n-panel) 0%,var(--n-panel2) 100%);
  border:1px solid var(--n-line);box-shadow:0 18px 40px -26px rgba(0,0,0,.8)}
.stage::before{content:"";position:absolute;left:-25%;right:-25%;top:-70%;height:110%;pointer-events:none;
  background:radial-gradient(50% 55% at 50% 50%,var(--n-acc),transparent 72%);opacity:.13}
.stage::after{content:"";position:absolute;inset:0;pointer-events:none;opacity:.22;
  background-image:linear-gradient(var(--n-line) 1px,transparent 1px),linear-gradient(90deg,var(--n-line) 1px,transparent 1px);
  background-size:42px 42px;mask-image:linear-gradient(180deg,#000,transparent 72%)}
.stage>*{position:relative;z-index:1}
.holder{display:flex;justify-content:center;align-items:center;min-height:92px;gap:8px}
.holder.multi .plate{flex:1 1 0;max-width:none;font-size:clamp(19px,6.4vw,34px)}
.holder.multi.three .plate{font-size:clamp(16px,5.2vw,28px)}
.holder.rolling .plate{animation:plateShake .16s linear infinite alternate}
@keyframes plateShake{from{transform:translateX(-1.5px) rotate(-.35deg)}to{transform:translateX(1.5px) rotate(.35deg)}}
.holder.pop .plate{animation:platePop .46s cubic-bezier(.2,1.5,.4,1) both}
@keyframes platePop{0%{transform:scale(.86)}60%{transform:scale(1.04)}100%{transform:none}}
/* подсветка случайных символов во время крутки */
.pcode span.flash,.preg b.flash{animation:symFlash .24s ease-out}
@keyframes symFlash{
  0%{color:var(--n-acc-ink);background:var(--n-acc2);text-shadow:none;border-radius:3px}
  100%{color:inherit;background:transparent;text-shadow:none}
}
.pcode span.final,.preg b.final{color:var(--rc);text-shadow:0 0 .16em var(--rc)}

/* ---------- номер ---------- */
.plate{--rc:var(--n-acc);position:relative;display:flex;align-items:stretch;
  width:100%;max-width:330px;margin:0 auto;padding:.24em .26em .24em .36em;
  background:linear-gradient(180deg,#fff 0%,#f2f5f9 55%,#dfe6ee 100%);
  border:.085em solid #0b1017;border-radius:.34em;color:#0c1118;overflow:hidden;
  font-family:"Arial Narrow","Roboto Condensed","Helvetica Neue",Arial,sans-serif;
  font-weight:900;font-size:clamp(28px,10.4vw,46px);line-height:1;
  box-shadow:0 .16em .45em rgba(0,0,0,.5),0 0 0 .06em var(--rc),
    0 0 1em -.1em var(--rc),inset 0 .04em 0 rgba(255,255,255,.9)}
.plate.sm{font-size:17px;max-width:none;border-radius:.42em;box-shadow:0 .12em .3em rgba(0,0,0,.45),0 0 0 .06em var(--rc)}
.plate.big{font-size:clamp(34px,12vw,56px);max-width:380px}
.pcode{flex:1;min-width:0;display:flex;align-items:baseline;justify-content:center;gap:.02em;
  white-space:nowrap;transform:scaleX(.92);transform-origin:center}
.pcode span{display:inline-block;transition:color .16s,text-shadow .16s}
.pcode span.locked,.preg b.locked{color:var(--rc);text-shadow:0 0 .18em var(--rc)}
.preg{flex:0 0 auto;display:flex;flex-direction:column;align-items:center;justify-content:center;
  gap:.07em;border-left:.06em solid #0b1017;padding-left:.15em;margin-left:.1em;min-width:1.32em}
.prus{font-size:.23em;letter-spacing:.05em;font-weight:800;line-height:1}
.pflag{display:block;width:.6em;height:.36em;border-radius:.03em;border:.025em solid rgba(0,0,0,.35);
  background:linear-gradient(180deg,#fff 33.3%,#2b62c9 33.3% 66.6%,#d6383f 66.6%)}
.preg b{font-size:.6em;font-weight:900;line-height:1;letter-spacing:-.02em}
.plate.cond-new::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.5;
  background:linear-gradient(115deg,transparent 30%,rgba(255,255,255,.85) 44%,transparent 56%)}
.plate.cond-old{filter:sepia(.24) saturate(.92) brightness(.95)}
.plate.cond-shabby{filter:sepia(.42) saturate(.8) brightness(.85) contrast(.94)}
.plate.cond-shabby::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:repeating-linear-gradient(112deg,transparent 0 9px,rgba(70,50,25,.15) 9px 10px,transparent 10px 21px),
    radial-gradient(60% 52% at 14% 86%,rgba(60,40,20,.32),transparent 72%)}
.plate.cond-killed{filter:grayscale(.55) brightness(.64) contrast(.95);transform:rotate(-1.2deg)}

.meta{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:13px;flex-wrap:wrap}
.badge{display:inline-flex;align-items:center;gap:6px;padding:5px 12px;border-radius:999px;
  font-size:11.5px;font-weight:900;letter-spacing:.6px;text-transform:uppercase;
  color:var(--rc,var(--n-acc));border:1px solid var(--rc,var(--n-acc));background:var(--n-panel)}
.badge::before{content:"◆";font-size:8px}
.cond{font-size:12px;color:var(--n-muted);font-weight:700}
.price-line{margin-top:9px;text-align:center;font-size:13px;color:var(--n-muted);min-height:19px}
.price-line b{color:var(--n-gold);font-size:16px;font-weight:900;font-variant-numeric:tabular-nums}

/* результат прямо под номером — никакой модалки */
.result-actions{display:flex;gap:8px;margin-top:12px}
.result-actions button{flex:1;padding:12px 10px!important;border-radius:13px!important;
  font-size:13px!important;font-weight:900!important;border:0!important}
body .res-sell{background:linear-gradient(180deg,var(--n-acc2),var(--n-acc))!important;color:var(--n-acc-ink)!important}
body .res-keep{background:var(--n-panel2)!important;color:var(--n-ink)!important;border:1px solid var(--n-line)!important}
.result-strip{display:flex;gap:7px;margin-top:9px;overflow-x:auto;padding-bottom:3px}
.res-item{flex:0 0 132px;min-width:0;border:1px solid var(--n-line);border-radius:11px;
  padding:7px;background:var(--n-panel);display:flex;flex-direction:column;gap:5px}
.res-item .rp{font-size:11px;font-weight:900;color:var(--n-gold)}
.res-item .rs{font-size:10px;color:var(--n-muted);font-weight:700}
.res-item.done{opacity:.62}
body .res-item button{padding:5px!important;font-size:10.5px!important;border:0!important;border-radius:8px!important;
  background:var(--n-panel2)!important;color:var(--n-acc2)!important;font-weight:800!important}

body .spin{display:block;width:100%;margin-top:13px;padding:16px 14px!important;
  font-size:16px!important;font-weight:900!important;letter-spacing:.3px;
  border-radius:15px!important;border:0!important;position:relative;
  background:linear-gradient(180deg,var(--n-acc2),var(--n-acc))!important;color:var(--n-acc-ink)!important;
  box-shadow:0 10px 24px -9px var(--n-acc)!important}
body .spin:active{transform:scale(.98)!important}
body .spin:disabled{background:var(--n-panel2)!important;color:var(--n-muted)!important;box-shadow:none!important}
.pity{margin-top:9px;text-align:center;font-size:11.5px;color:var(--n-muted)}
.pity.hot{color:var(--n-gold);font-weight:800}
.auto-bar{display:flex;align-items:center;gap:9px;margin-top:10px;padding:9px 11px;
  border:1px solid var(--n-line);border-radius:12px;background:var(--n-panel)}
.auto-bar b{font-size:12px;font-weight:900;color:var(--n-acc2)}
.auto-bar span{font-size:10.5px;color:var(--n-muted);margin-left:auto}
body .auto-stop{padding:7px 12px!important;border-radius:9px!important;border:1px solid var(--n-red)!important;
  background:transparent!important;color:var(--n-red)!important;font-size:11px!important;font-weight:900!important}

/* ---------- статистика ---------- */
.stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px}
.stat{padding:10px 8px!important;text-align:center;min-width:0;border:1px solid var(--n-line);
  border-radius:13px;background:var(--n-panel)}
.stat b{display:block;font-size:15px;font-weight:900;font-variant-numeric:tabular-nums;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.stat span{display:block;margin-top:2px;font-size:10px;letter-spacing:.5px;text-transform:uppercase;
  color:var(--n-muted);font-weight:800}

/* ---------- гараж ---------- */
.garage,.tree-section,.auto-panel{margin-top:18px}
.ghead{display:flex;align-items:center;gap:8px;margin-bottom:9px}
.ghead b{font-size:15px;font-weight:900}
.ghead .cnt{font-size:12px;color:var(--n-muted);font-weight:700;font-variant-numeric:tabular-nums}
body .junk{margin-left:auto;padding:8px 11px!important;font-size:11.5px!important;border-radius:10px!important;
  background:var(--n-panel2)!important;color:var(--n-acc2)!important;border:1px solid var(--n-line)!important;box-shadow:none!important}
body .junk:disabled{color:var(--n-muted)!important}
.glist{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.glist .empty{grid-column:1/-1;padding:16px;text-align:center;border:1px dashed var(--n-line);
  border-radius:13px;color:var(--n-muted);font-size:12px}
.gcard{--rc:var(--n-acc);position:relative;min-width:0;border-radius:13px;padding:9px;
  display:flex;flex-direction:column;gap:7px;background:var(--n-panel);
  border:1px solid var(--n-line);border-color:var(--rc)}
.gcard .plate.sm{align-self:center}
.gmeta{display:flex;align-items:center;justify-content:space-between;gap:6px;min-width:0}
.grar{font-size:11px;font-weight:900;letter-spacing:.3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gcond{font-size:10.5px;color:var(--n-muted);font-weight:700;white-space:nowrap}
.gfoot{display:flex;align-items:center;justify-content:space-between;gap:6px}
.gprice{font-size:13.5px;font-weight:900;color:var(--n-gold);font-variant-numeric:tabular-nums;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
body .gsell{padding:8px 10px!important;font-size:11.5px!important;font-weight:900!important;
  border-radius:10px!important;flex:0 0 auto;border:0!important;
  background:var(--n-panel2)!important;color:var(--n-acc2)!important}

/* ---------- hex-дерево ---------- */
body.tree-mode .main-view{display:none}
.tree-view{display:none}
body.tree-mode .tree-view{display:block}
body.tree-mode .top{display:none}
.tree-view .wrap{max-width:1000px}
body .tree-open{display:block;width:100%;margin-top:12px;padding:13px 14px!important;
  border:1px solid var(--n-line)!important;border-radius:13px!important;
  background:var(--n-panel)!important;color:var(--n-ink)!important;
  font-size:13.5px!important;font-weight:900!important;text-align:left}
body .tree-open span{float:right;color:var(--n-acc2);font-size:12px}
body .tree-back{margin:2px 0 12px;padding:9px 14px!important;border-radius:10px!important;
  border:1px solid var(--n-line)!important;background:var(--n-panel)!important;
  color:var(--n-acc2)!important;font-size:12.5px!important;font-weight:900!important}
.tree-head{margin-bottom:8px}
.tree-hint{margin-top:7px;font-size:10.5px;color:var(--n-muted);text-align:center}
.tree-wrap{overflow-x:auto;overscroll-behavior-x:contain;border:1px solid var(--n-line);border-radius:16px;
  background:radial-gradient(120% 80% at 50% 0%,var(--n-panel2),var(--n-panel) 70%)}
#tree{display:block;width:100%;min-width:720px;height:auto}
.node{cursor:pointer}
.node polygon{stroke-width:2.2;transition:filter .18s,stroke-width .18s}
.node text{fill:var(--n-ink);font-size:14px;font-weight:900;text-anchor:middle;pointer-events:none}
.node text.sub{fill:var(--n-muted);font-size:11px;font-weight:700}
.node.owned polygon{fill:var(--n-acc);fill-opacity:.24;stroke:var(--n-acc)}
.node.ready polygon{fill:var(--n-panel);stroke:var(--n-acc2)}
.node.poor polygon{fill:var(--n-panel);stroke:var(--n-line)}
.node.locked polygon{fill:var(--n-panel2);stroke:var(--n-line);opacity:.62}
.node.locked text{opacity:.45}
.node.sel polygon{filter:drop-shadow(0 0 8px var(--n-acc2));stroke-width:3.4}
.tree-detail{margin-top:9px;padding:12px;border:1px solid var(--n-line);border-radius:14px;background:var(--n-panel)}
.td-top{display:flex;align-items:center;gap:8px}
.td-title{font-size:14px;font-weight:900}
.td-level{font-size:10.5px;color:var(--n-muted);font-weight:800;margin-left:auto}
.td-desc{margin-top:6px;font-size:12px;color:var(--n-muted);line-height:1.45}
body .buy{margin-top:10px;width:100%;padding:12px!important;border-radius:11px!important;
  border:0!important;font-size:13px!important;font-weight:900!important;
  background:linear-gradient(180deg,var(--n-acc2),var(--n-acc))!important;color:var(--n-acc-ink)!important}
body .buy:disabled{background:var(--n-panel2)!important;color:var(--n-muted)!important}

/* ---------- авто ---------- */
.auto-panel{padding:13px;border:1px solid var(--n-line);border-radius:15px;background:var(--n-panel)}
.auto-row{display:flex;align-items:center;gap:8px}
body .auto-toggle{padding:9px 14px!important;border-radius:10px!important;border:0!important;
  font-size:12px!important;font-weight:900!important;
  background:var(--n-panel2)!important;color:var(--n-acc2)!important}
body .auto-toggle.on{background:var(--n-acc)!important;color:var(--n-acc-ink)!important}
.auto-hint{font-size:11px;color:var(--n-muted);line-height:1.35}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin-top:11px}
body .rchip{padding:7px 10px!important;border-radius:9px!important;font-size:11px!important;
  font-weight:900!important;border:1px solid var(--n-line)!important;
  background:var(--n-panel2)!important;color:var(--n-muted)!important}
body .rchip.on{border-color:var(--n-acc)!important;color:var(--n-ink)!important}
.tiny{margin-top:8px;font-size:10.5px;color:var(--n-muted);line-height:1.4}

/* ---------- правила ---------- */
.rules{margin:18px 0 8px;border-radius:15px;border:1px solid var(--n-line);background:var(--n-panel);padding:0 13px}
.rules summary{padding:12px 0;font-weight:800;font-size:13.5px;cursor:pointer;list-style:none;
  display:flex;align-items:center;justify-content:space-between}
.rules summary::-webkit-details-marker{display:none}
.rules summary::after{content:"▾";color:var(--n-muted)}
.rules[open] summary::after{content:"▴"}
.rbody{padding:0 0 13px;font-size:12.5px;color:var(--n-muted);line-height:1.5}
.rbody h4{margin:10px 0 6px;font-size:11px;letter-spacing:1px;text-transform:uppercase}
.rline{display:flex;align-items:baseline;gap:8px;padding:4px 0;font-size:12px}
.rline i{width:8px;height:8px;border-radius:50%;flex:0 0 auto}
.rline b{color:var(--n-ink);font-weight:800;min-width:104px}
.rline span{margin-left:auto;text-align:right}
.rbody p{margin:6px 0 0}
.rbody b{color:var(--n-ink)}

/* ---------- тост ---------- */
body #toast{position:fixed;left:14px;right:14px;bottom:20px;z-index:9600;padding:12px 15px;
  border-radius:12px;background:var(--n-panel2);border:1px solid var(--n-line);color:var(--n-ink);
  font-size:13px;font-weight:700;text-align:center;opacity:0;pointer-events:none;
  transform:translateY(16px);transition:opacity .2s,transform .2s}
body #toast.on{opacity:1;transform:none}

@media (max-width:350px){
  .wrap{padding:12px 10px 0}
  .plate.sm{font-size:16px}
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

<div class="wrap main-view" id="mainView">
  <section class="stage">
    <div class="holder" id="holder">
      <div class="plate" id="plate"></div>
    </div>
    <div class="meta">
      <span class="badge" id="badge">Готовим...</span>
      <span class="cond" id="cond">крути, посмотрим что выпадет</span>
    </div>
    <div class="price-line" id="priceLine">Номер появится здесь</div>
    <div class="result-actions" id="resultActions" style="display:none">
      <button class="res-sell" id="sellNow">Продать</button>
      <button class="res-keep" id="keepNow">Оставить</button>
    </div>
    <div class="result-strip" id="resultStrip"></div>
    <button class="spin" id="spinBtn" disabled>Крутить за 1 000</button>
    <div class="pity" id="pity"></div>
    <div class="auto-bar" id="autoBar" style="display:none">
      <b>АВТО РАБОТАЕТ</b><span id="autoInfo"></span>
      <button class="auto-stop" id="autoStop">СТОП</button>
    </div>
  </section>

  <section class="stats">
    <div class="stat"><b id="stSpins">0</b><span>прокруток</span></div>
    <div class="stat"><b id="stEarned">0</b><span>заработано</span></div>
    <div class="stat"><b id="stBest">—</b><span>лучший номер</span></div>
  </section>

  <button class="tree-open" id="treeOpen">Дерево улучшений <span id="treeOpenCount"></span></button>

  <section class="garage">
    <div class="ghead">
      <b>Гараж</b>
      <span class="cnt" id="gCount">0 / 16</span>
      <button class="junk" id="junkBtn" disabled>Продать обычные</button>
    </div>
    <div class="glist" id="garage"></div>
  </section>

  <section class="auto-panel">
    <div class="ghead"><b>Автопрокрут</b><span class="cnt" id="autoState"></span></div>
    <div class="auto-row">
      <button class="auto-toggle" id="autoToggle">Включить</button>
      <span class="auto-hint" id="autoHint">Нужно улучшение «Автопрокрут» в дереве.</span>
    </div>
    <div class="chips" id="sellChips"></div>
    <div class="tiny">Нажми на редкость — авто будет сразу её продавать, остальные номера останутся в гараже. Продажа доступна после улучшения «Автопродажа».</div>
  </section>

  <details class="rules">
    <summary>Как это работает</summary>
    <div class="rbody">
      <p>Крутка стоит <b id="ruleCost">1 000</b> очков и даёт случайный российский номер.
        Чем красивее комбинация и лучше состояние — тем дороже продажа.
        Редкости тут номерные, к карточкам они отношения не имеют.</p>
      <h4>Редкости номеров</h4>
      <div id="rulesRar"></div>
      <h4>Состояние пластины</h4>
      <div id="rulesCond"></div>
      <h4>Что ценится</h4>
      <p><b>Цифры:</b> 777, 888, 666, 999, 000, 111–555, круглые 100–800, нулевые 001–009,
        007, лесенки 123… и 321…, зеркальные 101…, повторы 771 / 117 / 171.<br>
        <b>Буквы:</b> блатные серии АМР, ЕКХ, ООО, СМИ, МВД, ФСО; одинаковые ААА…ХХХ;
        зеркальные АВА; с повтором ААВ / АВВ.<br>
        <b>Регионы:</b> 777, 799, 797 — элита; 77, 97, 99 — Москва; 78, 98 — Питер;
        82, 182 — Крым; 66, 196, 16 — Екатеринбург.</p>
      <p>Если подряд выпадают только обычные номера — следующая крутка гарантированно редкая или выше. Гарантию можно ускорить улучшениями в дереве.</p>
    </div>
  </details>
</div>

<div class="tree-view" id="treeView">
  <div class="wrap">
    <button class="tree-back" id="treeBack">← Крутка</button>
    <div class="ghead tree-head"><b>Дерево улучшений</b><span class="cnt" id="treeCount"></span></div>
    <div class="tree-wrap" id="treeWrap">
      <svg id="tree" viewBox="160 85 680 615" preserveAspectRatio="xMidYMid meet" aria-label="Дерево улучшений">
        <g id="treeLinks"></g><g id="treeNodes"></g>
      </svg>
    </div>
    <div class="tree-hint">Тяни пальцем или мышью влево-вправо, чтобы посмотреть все ветви. Нажми на шестиугольник.</div>
    <div class="tree-detail" id="treeDetail"></div>
  </div>
</div>

<div id="toast"></div>

<script>
"use strict";
const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg){
  try { tg.ready(); tg.expand(); } catch(e){}
  // На десктопе этот вызов блокирует колесо мыши внутри WebApp —
  // оставляем его только там, где жест закрытия действительно нужен.
  var plat = String(tg.platform || "");
  if (/^(ios|android|unigram|iphone|ipad)$/i.test(plat)){
    try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch(e){}
  }
}
const headers = {"X-Telegram-Init-Data": tg ? tg.initData : "", "Content-Type": "application/json"};
const $ = function(id){ return document.getElementById(id); };
const S = {points:0, plates:[], slots:16, profile:{}, cfg:null, mods:{}, tree:[], owned:{},
           busy:false, shown:false, result:[], selected:null, autoEnabled:false,
           autoSell:[], autoTimer:0, autoBusy:false, raf:0};
const RND_LETTERS = "АВЕКМНОРСТУХ";
const RND_REGIONS = ["77","99","97","177","66","16","196","23","52","116","78","82","777"];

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
  var d = n % 10;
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
var toastTimer = 0;
function toast(text){
  var el = $("toast");
  el.textContent = String(text || "Ошибка");
  el.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function(){ el.classList.remove("on"); }, 2400);
}
async function api(path, body){
  var opts = {method: body === undefined ? "GET" : "POST", headers: headers};
  if (body !== undefined) opts.body = JSON.stringify(body);
  var res = await fetch(path, opts);
  var data = {};
  try { data = await res.json(); } catch(e){}
  if (!res.ok || (data && data.error)) throw new Error((data && data.error) || "Ошибка сети");
  return data || {};
}
function rar(id){
  var list = (S.cfg && S.cfg.rarities) || [];
  for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
  return {id:id, title:"Обычный", color:"#9fb0c7", pmin:0, pmax:0};
}
function cond(id){
  var list = (S.cfg && S.cfg.conditions) || [];
  for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
  return {id:id, title:"Старая", note:"", mult:1};
}

/* ---------- номер ---------- */
function symbols(p){
  var l = String(p.letters || "ААА");
  var d = String(p.digits || "000");
  return [l.charAt(0), d.charAt(0), d.charAt(1), d.charAt(2), l.charAt(1), l.charAt(2), String(p.region || "77")];
}
function plateInner(p){
  var s = symbols(p);
  return '<div class="pcode"><span>' + esc(s[0]) + '</span><span>' + esc(s[1]) + '</span>' +
    '<span>' + esc(s[2]) + '</span><span>' + esc(s[3]) + '</span>' +
    '<span>' + esc(s[4]) + '</span><span>' + esc(s[5]) + '</span></div>' +
    '<div class="preg"><span class="prus">RUS</span><i class="pflag"></i><b>' + esc(s[6]) + '</b></div>';
}
function plateHtml(p, extra){
  var r = rar(p.rarity);
  return '<div class="plate ' + (extra || "") + ' rar-' + esc(p.rarity) + ' cond-' + esc(p.condition) +
    '" style="--rc:' + esc(r.color) + '">' + plateInner(p) + '</div>';
}
function preparePlate(p){
  var el = $("plate");
  if (!el){
    $("holder").className = "holder";
    $("holder").innerHTML = "";
    var fresh = document.createElement("div");
    fresh.className = "plate";
    fresh.id = "plate";
    $("holder").appendChild(fresh);
    el = fresh;
  }
  var r = rar(p.rarity);
  el.className = "plate rar-" + p.rarity + " cond-" + p.condition;
  el.style.setProperty("--rc", r.color);
  el.innerHTML = plateInner(p);
  var spans = el.querySelectorAll(".pcode span");
  for (var i = 0; i < spans.length; i++) spans[i].setAttribute("data-i", String(i));
  el.querySelector(".preg b").setAttribute("data-i", "6");
}

function randomSymbol(i){
  if (i === 0 || i === 4 || i === 5) return RND_LETTERS.charAt(Math.floor(Math.random() * RND_LETTERS.length));
  if (i === 6) return RND_REGIONS[Math.floor(Math.random() * RND_REGIONS.length)];
  return String(Math.floor(Math.random() * 10));
}
function prepareRollPlates(list){
  var holder = $("holder");
  holder.className = "holder" + (list.length > 1 ? " multi" : "") + (list.length > 2 ? " three" : "");
  holder.innerHTML = "";
  return list.map(function(p){
    var r = rar(p.rarity);
    var el = document.createElement("div");
    el.className = "plate rar-" + p.rarity + " cond-" + p.condition;
    el.style.setProperty("--rc", r.color);
    el.innerHTML = plateInner(p);
    holder.appendChild(el);
    var nodes = [];
    for (var i = 0; i < 7; i++){
      var n = i < 6 ? el.querySelectorAll(".pcode span")[i] : el.querySelector(".preg b");
      n.setAttribute("data-i", String(i));
      n.addEventListener("animationend", function(){ this.classList.remove("flash"); });
      nodes.push(n);
    }
    return {final: symbols(p), nodes: nodes};
  });
}
/* Долгая крутка: 10–15 секунд, случайные символы вспыхивают в случайном
   порядке, а все номера крутятся одновременно. Финал — разом, с подсветкой. */
function animateReveal(targets, quick, done){
  if (S.raf) cancelAnimationFrame(S.raf);
  var list = Array.isArray(targets) && targets.length ? targets : [targets];
  var sets = prepareRollPlates(list);
  var holder = $("holder");
  var duration = quick ? 600 : Math.max(10000, Math.min(15000, 12000 * (Number(S.mods.spin_speed) || 1)));
  var last = 0, start = 0, settled = false;
  holder.classList.remove("pop");
  holder.classList.add("rolling");
  $("badge").textContent = "Крутим…";
  $("badge").style.setProperty("--rc", "var(--n-acc2)");
  $("cond").textContent = list.length > 1 ? list.length + " номера в игре…" : "символы мелькают…";
  $("priceLine").textContent = "Щас что-то крутое выпадет...";
  function frame(t){
    if (!start) start = t;
    var p = Math.min(1, (t - start) / duration);
    var delay = 45 + 420 * p * p;
    if (t - last > delay && !settled){
      last = t;
      sets.forEach(function(set){
        for (var j = 0; j < 7; j++) set.nodes[j].textContent = randomSymbol(j);
        var pick = Math.floor(Math.random() * 7);
        var node = set.nodes[pick];
        node.classList.remove("flash");
        void node.offsetWidth;
        node.classList.add("flash");
      });
    }
    if (p >= 0.93 && !settled){
      settled = true;
      sets.forEach(function(set){
        set.nodes.forEach(function(n, i){
          n.classList.remove("flash");
          n.textContent = set.final[i];
          n.classList.add("final");
        });
      });
      haptic("success");
    }
    if (p < 1){ S.raf = requestAnimationFrame(frame); return; }
    S.raf = 0;
    holder.classList.remove("rolling");
    holder.classList.remove("pop");
    void holder.offsetWidth;
    holder.classList.add("pop");
    done();
  }
  S.raf = requestAnimationFrame(frame);
}
function paintFinal(p){
  preparePlate(p);
  var r = rar(p.rarity), c = cond(p.condition);
  var badge = $("badge");
  badge.textContent = r.title;
  badge.style.setProperty("--rc", r.color);
  $("cond").textContent = c.title + " · " + c.note;
  $("priceLine").innerHTML = "Оценка: <b>" + fmt(p.price) + "</b> очк.";
}

/* ---------- результат без модалки ---------- */
function showResult(data){
  S.result = data.all_plates || (data.plates || []);
  var main = S.result[S.result.length - 1] || data.plate;
  if (main) paintFinal(main);
  var acts = $("resultActions");
  var strip = $("resultStrip");
  if (!S.result.length){ acts.style.display = "none"; strip.innerHTML = ""; return; }
  var live = S.result.filter(function(p){ return !p.sold; });
  if (live.length){
    acts.style.display = "flex";
    var top = live[live.length - 1];
    $("sellNow").textContent = "Продать за " + fmt(top.sale || top.price);
    $("sellNow").setAttribute("data-id", top.id);
    $("keepNow").onclick = function(){ acts.style.display = "none"; };
  } else acts.style.display = "none";
  strip.innerHTML = S.result.map(function(p){
    var r = rar(p.rarity);
    return '<div class="res-item' + (p.sold ? ' done' : '') + '">' + plateHtml(p, "sm") +
      '<div class="rp" style="color:' + esc(r.color) + '">' + esc(r.title) + '</div>' +
      '<div class="rp">' + fmt(p.sale || p.price) + ' очк.</div>' +
      (p.sold ? '<div class="rs">продано</div>' :
        '<button data-sell="' + p.id + '">Продать</button>') + '</div>';
  }).join("");
  strip.querySelectorAll("[data-sell]").forEach(function(b){
    b.onclick = function(){ sell(Number(b.getAttribute("data-sell"))); };
  });
}

/* ---------- рендер ---------- */
function renderSpinBtn(){
  var btn = $("spinBtn");
  var cost = (S.cfg && S.cfg.cost) || 1000;
  var count = Math.max(1, Number(S.mods.spins_per_click) || 1);
  if (S.busy || S.autoEnabled){ btn.disabled = true; btn.textContent = S.autoEnabled ? "Авто крутит…" : "Крутим…"; return; }
  if (S.plates.length >= S.slots){ btn.disabled = true; btn.textContent = "Гараж полон — продай номер"; return; }
  if (S.points < cost * count){ btn.disabled = true; btn.textContent = "Нужно " + fmt(cost * count) + " очков"; return; }
  btn.disabled = false;
  btn.textContent = "Крутить за " + fmt(cost * count) + (count > 1 ? " ×" + count : "");
}
function renderStats(){
  var pr = S.profile || {};
  $("stSpins").textContent = fmt(pr.spins || 0);
  $("stEarned").textContent = fmt(pr.earned || 0);
  var best = $("stBest");
  if (pr.best_plate){ best.textContent = pr.best_plate; best.style.color = rar(pr.best_rarity || "common").color; }
  else { best.textContent = "—"; best.style.color = ""; }
}
function renderPity(){
  var left = Number((S.profile || {}).pity_left);
  if (!isFinite(left)){ $("pity").textContent = ""; return; }
  var el = $("pity");
  if (left <= 0){
    el.textContent = "🔥 Гарантия: следующая крутка — редкая или выше";
    el.classList.add("hot");
  } else {
    el.textContent = "Гарантия редкого+ через " + left + " " + plural(left, ["крутку","крутки","круток"]);
    el.classList.remove("hot");
  }
}
function renderGarage(){
  var box = $("garage");
  $("gCount").textContent = S.plates.length + " / " + S.slots;
  var commons = S.plates.filter(function(p){ return p.rarity === "common"; }).length;
  var junk = $("junkBtn");
  junk.disabled = !commons || S.busy;
  junk.textContent = commons ? "Продать обычные (" + commons + ")" : "Продать обычные";
  if (!S.plates.length){
    box.innerHTML = '<div class="empty">Гараж пуст — крути номер за ' +
      fmt((S.cfg && S.cfg.cost) || 1000) + ' очков.</div>';
    return;
  }
  box.innerHTML = S.plates.map(function(p){
    var r = rar(p.rarity), c = cond(p.condition);
    return '<div class="gcard" style="--rc:' + esc(r.color) + '">' + plateHtml(p, "sm") +
      '<div class="gmeta"><span class="grar" style="color:' + esc(r.color) + '">' + esc(r.title) +
      '</span><span class="gcond">' + esc(c.title) + '</span></div>' +
      '<div class="gfoot"><b class="gprice">' + fmt(p.price) + '</b>' +
      '<button class="gsell" data-sell="' + p.id + '">Продать</button></div></div>';
  }).join("");
  box.querySelectorAll("[data-sell]").forEach(function(b){
    b.onclick = function(){ sell(Number(b.getAttribute("data-sell"))); };
  });
}
function renderRules(){
  var cfg = S.cfg;
  if (!cfg) return;
  $("ruleCost").textContent = fmt(cfg.cost);
  $("rulesRar").innerHTML = (cfg.rarities || []).map(function(r){
    return '<div class="rline"><i style="background:' + esc(r.color) + '"></i><b>' +
      esc(r.title) + '</b><span>от ' + fmt(r.pmin) + ' до ' + fmt(r.pmax) + ' очк.</span></div>';
  }).join("");
  $("rulesCond").innerHTML = (cfg.conditions || []).map(function(c){
    return '<div class="rline"><b>' + esc(c.title) + '</b><span>' + esc(c.note) + '</span></div>';
  }).join("");
}
function hexPoints(r){
  var out = [];
  for (var i = 0; i < 6; i++){
    var a = Math.PI / 180 * (60 * i - 90);
    out.push(Math.round(Math.cos(a) * r) + "," + Math.round(Math.sin(a) * r));
  }
  return out.join(" ");
}
function nodePos(n){
  return {x:500 + (n.q + n.r / 2) * 96, y:390 + n.r * 84};
}
function renderTree(){
  var nodes = S.tree || [];
  if (!nodes.length) return;
  var byId = {};
  nodes.forEach(function(n){ byId[n.id] = n; });
  var links = "", shapes = "";
  nodes.forEach(function(n){
    (n.requires || []).forEach(function(req){
      var from = byId[req];
      if (!from) return;
      var a = nodePos(from), b = nodePos(n);
      links += '<line x1="' + a.x + '" y1="' + a.y + '" x2="' + b.x + '" y2="' + b.y +
        '" stroke="' + esc(from.color) + '" stroke-width="2.5" opacity=".38"/>';
    });
  });
  nodes.forEach(function(n){
    var p = nodePos(n);
    var lines = String(n.short || "").split("\n");
    var txt = '';
    for (var i = 0; i < lines.length; i++){
      txt += '<text class="' + (i ? "sub" : "") + '" x="' + p.x + '" y="' +
        (p.y - (lines.length - 1) * 9 + i * 16) + '">' + esc(lines[i]) + '</text>';
    }
    if (n.cost > 0 && n.state !== "owned"){
      txt += '<text class="sub" x="' + p.x + '" y="' + (p.y + 26) + '">' + fmt(n.cost) + '</text>';
    }
    shapes += '<g class="node ' + n.state + (S.selected === n.id ? ' sel' : '') +
      '" data-id="' + esc(n.id) + '">' +
      '<polygon points="' + hexPoints(46) + '" transform="translate(' + p.x + ',' + p.y + ')" ' +
      'style="stroke:' + esc(n.color) + '"/>' + txt + '</g>';
  });
  $("treeLinks").innerHTML = links;
  $("treeNodes").innerHTML = shapes;
  $("treeNodes").querySelectorAll(".node").forEach(function(g){
    g.onclick = function(){ selectNode(g.getAttribute("data-id")); };
  });
  var owned = nodes.filter(function(n){ return n.state === "owned" && n.id !== "core"; }).length;
  $("treeCount").textContent = owned + " / " + (nodes.length - 1);
  $("treeOpenCount").textContent = owned + " / " + (nodes.length - 1);
  if (S.selected) renderDetail();
}
function selectNode(id){
  S.selected = id;
  renderTree();
}
function renderDetail(){
  var n = (S.tree || []).find(function(x){ return x.id === S.selected; });
  var box = $("treeDetail");
  if (!n){ box.innerHTML = '<div class="td-desc">Нажми на шестиугольник — тут будет описание улучшения.</div>'; return; }
  var can = n.state === "ready" && !S.busy;
  var label = n.state === "owned" ? "Куплено" :
    (n.state === "locked" ? "Сначала предыдущая ветвь" :
      (n.state === "poor" ? "Не хватает " + fmt(n.cost - S.points) + " очков" : "Купить за " + fmt(n.cost)));
  box.innerHTML = '<div class="td-top"><span class="td-title">' + esc(n.title) +
    '</span><span class="td-level">' + n.level + ' / ' + n.max_level + '</span></div>' +
    '<div class="td-desc">' + esc(n.desc) + '</div>' +
    '<button class="buy" id="buyBtn"' + (can ? '' : ' disabled') + '>' + esc(label) + '</button>';
  $("buyBtn").onclick = buyUpgrade;
}
function renderAuto(){
  var canSpin = Number((S.mods || {}).auto_unlock) > 0;
  var canSell = Number((S.mods || {}).autosell_unlock) > 0;
  var toggle = $("autoToggle");
  toggle.textContent = S.autoEnabled ? "Выключить" : "Включить";
  toggle.classList.toggle("on", S.autoEnabled);
  toggle.disabled = !canSpin;
  $("autoState").textContent = S.autoEnabled ? "работает" : (canSpin ? "выключен" : "заблокирован");
  $("autoHint").textContent = canSpin
    ? "Крутит сам, пока хватает очков и есть место в гараже."
    : "Нужно улучшение «Автопрокрут» в дереве.";
  $("autoBar").style.display = S.autoEnabled ? "flex" : "none";
  $("autoInfo").textContent = S.result.length + " последних";
  var list = (S.cfg && S.cfg.rarities) || [];
  $("sellChips").innerHTML = list.map(function(r){
    var on = S.autoSell.indexOf(r.id) >= 0;
    return '<button class="rchip' + (on ? ' on' : '') + '" data-r="' + esc(r.id) + '"' +
      (canSell ? '' : ' disabled') + '>' + esc(r.title) + (on ? ' ✓' : '') + '</button>';
  }).join("");
  $("sellChips").querySelectorAll("[data-r]").forEach(function(b){
    b.onclick = function(){ toggleSellRarity(b.getAttribute("data-r")); };
  });
}
function renderAll(){
  $("bal").textContent = fmt(S.points) + " очк.";
  renderSpinBtn(); renderStats(); renderPity(); renderGarage();
  renderTree(); renderAuto();
}

/* ---------- действия ---------- */
function applyData(d){
  if (d.balance != null) S.points = Number(d.balance) || 0;
  else if (d.points != null) S.points = Number(d.points) || 0;
  if (d.profile) S.profile = d.profile;
  if (d.plates) S.plates = d.plates;
  if (d.slots) S.slots = Number(d.slots);
  if (d.mods) S.mods = d.mods;
  if (d.owned) S.owned = d.owned;
  if (d.tree) S.tree = d.tree;
  if (d.auto_enabled !== undefined) S.autoEnabled = !!d.auto_enabled;
  if (d.auto_sell) S.autoSell = Array.isArray(d.auto_sell) ? d.auto_sell : String(d.auto_sell).split(",");
}
async function spin(){
  if (S.busy || S.autoEnabled) return;
  var cost = (S.cfg && S.cfg.cost) || 1000;
  var count = Math.max(1, Number(S.mods.spins_per_click) || 1);
  if (S.plates.length >= S.slots){ toast("Гараж полон — продай что-нибудь"); return; }
  if (S.points < cost * count){ toast("Не хватает очков"); return; }
  S.busy = true;
  renderSpinBtn();
  var data = null;
  try { data = await api("/api/numbers/spin", {}); }
  catch(e){ S.busy = false; renderAll(); toast(e.message); return; }
  applyData(data);
  var all = data.all_plates || data.plates || [];
  if (!all.length && data.plate) all = [data.plate];
  if (all.length) animateReveal(all, false, function(){
    showResult(data);
    S.busy = false;
    renderAll();
    haptic("success");
  });
  else { S.busy = false; renderAll(); }
}
async function sell(id){
  if (S.busy || !id) return;
  S.busy = true;
  try {
    var d = await api("/api/numbers/sell", {id: id});
    applyData(d);
    S.plates = S.plates.filter(function(p){ return p.id !== id; });
    S.result = S.result.filter(function(p){ return p.id !== id; });
    showResult({all_plates: S.result, profile: S.profile});
    toast("+" + fmt(d.amount) + " очков");
    haptic("success");
  } catch(e){ toast(e.message); }
  S.busy = false;
  renderAll();
}
async function sellJunk(){
  if (S.busy) return;
  S.busy = true;
  try {
    var d = await api("/api/numbers/sell_junk", {});
    S.points = Number(d.balance) || 0;
    toast("Продано " + d.sold + " шт. · +" + fmt(d.amount) + " очков");
    haptic("success");
    await load();
  } catch(e){ toast(e.message); }
  S.busy = false;
  renderAll();
}
async function buyUpgrade(){
  var id = S.selected;
  if (!id || S.busy) return;
  S.busy = true;
  try {
    var d = await api("/api/numbers/upgrade", {id: id});
    applyData(d);
    toast("Улучшение куплено!");
    haptic("success");
  } catch(e){ toast(e.message); }
  S.busy = false;
  renderAll();
}
async function toggleSellRarity(id){
  var next = S.autoSell.slice();
  var at = next.indexOf(id);
  if (at >= 0) next.splice(at, 1); else next.push(id);
  try {
    var d = await api("/api/numbers/auto", {enabled: S.autoEnabled, sell: next});
    applyData(d);
    renderAll();
  } catch(e){ toast(e.message); }
}
async function toggleAuto(){
  if (!Number((S.mods || {}).auto_unlock)){ toast("Сначала купи «Автопрокрут»"); return; }
  var want = !S.autoEnabled;
  try {
    var d = await api("/api/numbers/auto", {enabled: want, sell: S.autoSell});
    applyData(d);
    if (want) autoLoop();
    else { clearTimeout(S.autoTimer); toast("Авто выключен"); }
    renderAll();
  } catch(e){ toast(e.message); }
}
async function autoLoop(){
  clearTimeout(S.autoTimer);
  if (!S.autoEnabled || S.autoBusy){
    if (S.autoEnabled) S.autoTimer = setTimeout(autoLoop, 900);
    return;
  }
  S.autoBusy = true;
  var cost = (S.cfg && S.cfg.cost) || 1000;
  var count = Math.max(1, Number(S.mods.spins_per_click) || 1);
  if (S.points < cost * count || S.plates.length >= S.slots){
    S.autoEnabled = false;
    try { await api("/api/numbers/auto", {enabled:false, sell:S.autoSell}); } catch(e){}
    toast("Авто остановлен: мало очков или полон гараж");
    S.autoBusy = false; renderAll(); return;
  }
  try {
    var d = await api("/api/numbers/spin", {});
    applyData(d);
    var all = d.all_plates || d.plates || [];
    var target = all[all.length - 1] || d.plate;
    if (target){ paintFinal(target); showResult(d); }
    renderAll();
  } catch(e){ toast(e.message); }
  S.autoBusy = false;
  if (S.autoEnabled){
    var pause = Math.max(240, 820 * (Number(S.mods.auto_speed) || 1));
    S.autoTimer = setTimeout(autoLoop, pause);
  }
}
async function load(){
  try {
    var d = await api("/api/numbers/state");
    applyData(d);
    S.cfg = d.config || S.cfg;
    renderRules();
    if (!S.shown && d.plates && d.plates.length){
      paintFinal(d.plates[0]);
      S.shown = true;
    }
    renderAll();
    if (S.autoEnabled) autoLoop();
  } catch(e){ toast(e.message); }
}
$("spinBtn").onclick = spin;
$("junkBtn").onclick = sellJunk;
$("sellNow").onclick = function(){ sell(Number(this.getAttribute("data-id"))); };
$("autoToggle").onclick = toggleAuto;
$("autoStop").onclick = toggleAuto;
function showTreeView(on){
  document.body.classList.toggle("tree-mode", !!on);
  if (on) renderTree();
  window.scrollTo(0, 0);
}
$("treeOpen").onclick = function(){ showTreeView(true); };
$("treeBack").onclick = function(){ showTreeView(false); };
/* колесо мыши и перетаскивание — дерево шире экрана, его надо листать */
(function(){
  var tw = $("treeWrap");
  var drag = false, startX = 0, startLeft = 0;
  tw.addEventListener("wheel", function(e){
    if (tw.scrollWidth <= tw.clientWidth) return;
    if (Math.abs(e.deltaY) > Math.abs(e.deltaX)){
      tw.scrollLeft += e.deltaY;
      e.preventDefault();
    }
  }, {passive:false});
  tw.addEventListener("pointerdown", function(e){
    if (e.pointerType === "mouse" && e.button !== 0) return;
    drag = true; startX = e.clientX; startLeft = tw.scrollLeft;
    tw.setPointerCapture(e.pointerId);
  });
  tw.addEventListener("pointermove", function(e){
    if (!drag) return;
    tw.scrollLeft = startLeft - (e.clientX - startX);
  });
  tw.addEventListener("pointerup", function(){ drag = false; });
  tw.addEventListener("pointercancel", function(){ drag = false; });
})();
load();
</script>
</body>
</html>
"""
