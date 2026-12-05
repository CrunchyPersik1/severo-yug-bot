"""Страница адвент-календаря: сетка дней и кнопка «забрать»."""

from __future__ import annotations

ADVENT_PAGE = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Адвент</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{--bg:#0a1018;--panel:#111a26;--panel2:#172230;--line:#233247;--ink:#e9f0f8;
  --muted:#93a3b8;--acc:#63a4ff;--gold:#ffd166;--ok:#4ade80}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0;background:var(--bg);color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  min-height:100vh;padding-bottom:96px}
.top{display:flex;align-items:center;gap:10px;padding:12px 14px;position:sticky;top:0;
  background:rgba(10,16,24,.92);backdrop-filter:blur(12px);border-bottom:1px solid var(--line);
  z-index:5}
.top h1{margin:0;font-size:15px;letter-spacing:.6px}
.top .back{margin-left:auto;padding:7px 11px;border-radius:10px;background:var(--panel);
  border:1px solid var(--line);color:var(--ink);font-size:12px;font-weight:800}
.wrap{padding:12px 14px}
.sub{color:var(--muted);font-size:12px;margin:0 0 12px;line-height:1.45}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.cell{position:relative;border-radius:12px;padding:9px 7px;min-height:74px;
  background:var(--panel);border:1px solid var(--line);display:flex;flex-direction:column;
  justify-content:space-between}
.cell b{font-size:11px;color:var(--muted);font-weight:800}
.cell span{font-size:10px;line-height:1.25;color:var(--ink)}
.cell.done{background:rgba(74,222,128,.10);border-color:rgba(74,222,128,.45)}
.cell.done span{color:var(--muted)}
.cell.open{border-color:rgba(255,209,102,.75);box-shadow:0 0 0 1px rgba(255,209,102,.25) inset;
  background:rgba(255,209,102,.07)}
.cell.locked{opacity:.45}
.cell.final{grid-column:span 2}
.claim{position:fixed;left:12px;right:12px;bottom:calc(14px + env(safe-area-inset-bottom));
  padding:15px;border-radius:14px;border:0;font-size:14px;font-weight:900;
  background:linear-gradient(180deg,#7fe3ff,#2f9ecb);color:#04121c;
  box-shadow:0 10px 26px -14px rgba(0,0,0,.9)}
.claim:disabled{opacity:.45}
.toast{position:fixed;left:50%;bottom:110px;transform:translateX(-50%);padding:10px 16px;
  border-radius:12px;background:rgba(10,18,28,.96);border:1px solid var(--line);
  font-size:12.5px;font-weight:700;opacity:0;transition:.2s;pointer-events:none;max-width:90vw}
.toast.on{opacity:1}
</style>
</head>
<body>
<div class="top">
  <h1>🎄 АДВЕНТ-КАЛЕНДАРЬ</h1>
  <button class="back" onclick="location.href='/hub'">← Хаб</button>
</div>
<div class="wrap">
  <p class="sub">С 4 по 31 декабря — по награде каждый день. Пропущенные дни
    не сгорают: заберёшь всё разом, когда зайдёшь.</p>
  <div class="grid" id="grid"></div>
</div>
<button class="claim" id="claim">Забрать награды</button>
<div class="toast" id="toast"></div>

<script>
"use strict";
const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg){
  try { tg.ready(); tg.expand(); } catch(e){}
  try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch(e){}
}
const HEADERS = {"X-Telegram-Init-Data": tg ? tg.initData : "", "Content-Type": "application/json"};
let S = null;

function toast(text){
  const el = document.getElementById("toast");
  el.textContent = text;
  el.className = "toast on";
  clearTimeout(el._t);
  el._t = setTimeout(function(){ el.className = "toast"; }, 2200);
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

function render(){
  const grid = document.getElementById("grid");
  grid.innerHTML = (S.days || []).map(function(d){
    const cls = "cell " + d.status + (d.day === S.total ? " final" : "");
    return '<div class="' + cls + '"><b>' + d.date + '</b><span>' + d.text + '</span></div>';
  }).join("");
  const btn = document.getElementById("claim");
  const open = S.open || 0;
  btn.disabled = open === 0;
  btn.textContent = open
    ? "Забрать " + open + " " + (open === 1 ? "награду" : "награды")
    : "На сегодня всё забрано";
}

async function load(){
  try {
    S = await api("/api/advent");
    render();
  } catch(e){ toast(e.message); }
}

async function claim(){
  const btn = document.getElementById("claim");
  btn.disabled = true;
  try {
    const res = await api("/api/advent/claim", {});
    if (!res.ok){
      toast(res.reason || "Нечего забирать");
    } else if (!res.days.length){
      toast("Сегодня уже всё забрано");
    } else {
      toast("Получено дней: " + res.days.length);
    }
    await load();
  } catch(e){
    toast(e.message);
    btn.disabled = false;
  }
}

document.getElementById("claim").onclick = claim;
load();
</script>
</body>
</html>
"""
