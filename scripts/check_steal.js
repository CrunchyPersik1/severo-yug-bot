/* Проверка страницы «Укради яйцо» с настоящим three.js, без браузера.
 *
 *   node scripts/check_steal.js
 *
 * Поднимает DOM-заглушку, грузит three.min.js, подсовывает фейковый
 * WebGLRenderer, собирает мир и прокручивает кадры. Ловит опечатки в сцене,
 * которые `node --check` не видит: несуществующие поля, пустой мир,
 * неработающее управление.
 */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.resolve(__dirname, "..");
const page = fs.readFileSync(path.join(ROOT, "app", "steal_page.py"), "utf8");
const body = page.split('STEAL_PAGE = r"""')[1].split('"""')[0];
const scripts = body.match(/<script>([\s\S]*?)<\/script>/g) || [];
const code = scripts[scripts.length - 1].replace(/^<script>/, "").replace(/<\/script>$/, "");
const three = fs.readFileSync(path.join(ROOT, "app", "static", "vendor", "three.min.js"), "utf8");

const rafQueue = [];
const els = new Map();
function ctx2d(){
  return new Proxy({}, {get(t,p){
    if (p === "createLinearGradient" || p === "createRadialGradient") return () => ({addColorStop(){}});
    if (p === "measureText") return () => ({width: 10});
    return () => {};
  }, set(t,p,v){ t[p]=v; return true; }});
}
function glStub(){
  const t = {
    getShaderParameter: () => true, getProgramParameter: () => true,
    getAttribLocation: () => 0, getUniformLocation: () => ({}),
    createTexture: () => ({}), createFramebuffer: () => ({}), createBuffer: () => ({}),
    createShader: () => ({}), createProgram: () => ({}),
    shaderSource: () => {}, getShaderInfoLog: () => "", getProgramInfoLog: () => "",
    getExtension: () => null, getParameter: () => 4096,
    getContextAttributes: () => ({})
  };
  return new Proxy(t, {get(o,p){
    if (p in o) return o[p];
    if (typeof p === "string" && /^[A-Z][A-Z0-9_]*$/.test(p)) return 1;
    return () => {};
  }, set(o,p,v){ o[p]=v; return true; }});
}
function makeEl(tag){
  const el = {
    tagName: String(tag||"div").toUpperCase(), id:"", style:{}, dataset:{},
    innerHTML:"", textContent:"", className:"", width:0, height:0,
    clientWidth:400, clientHeight:800,
    classList:{add(){},remove(){},toggle(){},contains(){return false;}},
    getContext(kind){ return kind === "webgl" ? glStub() : ctx2d(); },
    addEventListener(){}, removeEventListener(){},
    querySelectorAll(){ return []; }, querySelector(){ return null; },
    getBoundingClientRect(){ return {left:0,top:0,width:118,height:118}; },
    appendChild(){}, remove(){}, focus(){}
  };
  return el;
}
const RAR = ["rare","superrare","epic","mythic","legendary","secret","ultimate",
             "ultra","ultra","ultra"];
/* Числа как в app/steal.py: десять зон по 300 шагов, дорожка на 39 уровней. */
const NEED = [0,700,2500,15000,250000,2500000,250000000,2500000000,
              25000000000,250000000000];
const INC = [20,250,1000,12500,1500000,150000000,600000000,2500000000,
             10000000000,100000000000];
const CH = [9,11,13,15,18,21,24,28,32,36];
const LVL = [1,11,13,15,19,23,29,33,36,39];
const GAP = 150, START = 30, ZW = 150;
const NEST = [[44,-26],[-44,-26],[46,30],[-46,30],[40,-34],
              [-40,-34],[48,24],[-48,24],[42,-20],[-42,34]];
const ZONES = RAR.map((r,i) => ({
  i: i+1, rarity: r, title: r, need: NEED[i], income: INC[i], chicken: CH[i],
  z: START + (i + 0.5) * GAP, level: LVL[i],
  nest_x: NEST[i][0], nest_z: NEST[i][1]
}));
const Z_END = START + ZONES.length * GAP;
const CFG = {
  zones: ZONES,
  world: {farm_z:0, zone_start:START, zone_gap:GAP, zone_w:ZW, z_end:Z_END, nest_eggs:5, egg_slots:3,
          farm_slots:10, farm_slots_max:20, carry:1, withdraw:5, hatch:10800,
          night_every:300, night_len:15, night_boost:25, move_base:4, move_step:2},
  mutations: [], pets: [],
  buyer: {x: 19, z: 4.5, commission: 0.15, seconds: 60},
  prices: {premium_egg:99, pack:50, pack_gems:3399, hatch_all:199, hatch_one:40, mutation_up:1e9},
  treadmill: {levels:39, first:1000, last:1e24, costs:[], speeds:[]}
};
const NESTS = {};
ZONES.forEach(z => { NESTS[String(z.i)] = 5; });
const STATE = {
  me: {coins: 12345, income: 40, speed: 1, level: 1, next_cost: 1000, max_level: 33,
       slots: 10, slot_cost: 25000, stolen: 0, caught: 0, best_card: null,
       tutorial: true, withdraw_left: 5, carrying: null},
  cards: [{id:1, card_id:"x", name:"Тест", rarity:"rare", zone:1, mutation:"huge",
           income:200, upgrades:0}],
  eggs: [{id:1, zone:1, super:false, mutation:null, left:3600}],
  pets: [], others: [], world: {night:false, left:0, next_in:120, nests:NESTS, supers:[]},
  cfg: CFG, born: []
};

let nowMs = 1000;
const sandbox = {
  console, Math, Date, JSON, parseFloat, parseInt, isNaN, isFinite, Number, String,
  Boolean, Array, Object, Map, Set, Float32Array, Float64Array, Uint8Array, Uint16Array,
  Uint32Array, Int8Array, Int16Array, Int32Array, ArrayBuffer, RegExp, Error, Promise,
  setTimeout: () => 0, clearTimeout: () => {}, setInterval: () => 0, clearInterval: () => {},
  performance: {now: () => nowMs},
  atob, btoa, Buffer,
  navigator: {userAgent: "check", language: "ru"},
  localStorage: {getItem: () => null, setItem(){}, removeItem(){}},
  document: {
    getElementById(id){
      if (!els.has(id)){ const e = makeEl("div"); e.id = id; els.set(id, e); }
      return els.get(id);
    },
    createElement(tag){ return makeEl(tag); },
    createElementNS(ns, tag){ return makeEl(tag); },
    querySelectorAll(){ return []; }, querySelector(){ return null; },
    body: {classList:{add(){},remove(){},toggle(){},contains(){return false;}}, appendChild(){}},
    addEventListener(){}, removeEventListener(){}
  },
  Image: class { constructor(){ this.complete=true; this.naturalWidth=16; this.naturalHeight=16; } },
  addEventListener(){}, removeEventListener(){},
  requestAnimationFrame(cb){ rafQueue.push(cb); return rafQueue.length; },
  innerWidth: 400, innerHeight: 800, devicePixelRatio: 2,
  location: {search:"", hash:"", pathname:"/", href:"http://localhost/"},
  fetch: () => Promise.resolve({ok:true, json: () => Promise.resolve(STATE)})
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;
sandbox.self = sandbox;
vm.createContext(sandbox);

function run(label, fn){
  try { fn(); console.log("ok   " + label); }
  catch(e){ console.log("FAIL " + label + ": " + ((e && e.stack) || e)); process.exitCode = 1; }
}

run("three.js", () => vm.runInContext(three, sandbox, {filename:"three.min.js"}));
// рендерер не нужен: проверяем сцену и логику, а не GL
sandbox.THREE.WebGLRenderer = function(){ return {
  setPixelRatio(){}, setSize(){}, setClearColor(){}, render(){}, domElement: {}
}; };
run("страница", () => vm.runInContext(code, sandbox, {filename:"steal_page.js"}));

function frames(count){
  for (let i = 0; i < count && rafQueue.length; i++){
    const cb = rafQueue.shift();
    nowMs += 16;
    try { cb(nowMs); }
    catch(e){ console.log("FAIL кадр " + (i+1) + ": " + ((e && e.stack) || e)); process.exitCode = 1; return; }
  }
  console.log("ok   кадры: " + count);
}

(async function(){
  // boot() ждёт ответа ручки — даём микрозадачам прокрутиться
  await new Promise(resolve => setTimeout(resolve, 30));
  frames(120);

  run("сцена собрана", () => {
    const info = vm.runInContext(
      "({zones: CFG ? CFG.zones.length : 0, nests: Object.keys(nests).length, " +
      "chickens: chickens.length, meshes: scene.children.length, " +
      "cards: cardMeshes.length, eggs: eggMeshes.length})", sandbox);
    console.log("     " + JSON.stringify(info));
    if (info.zones !== ZONES.length || info.nests !== ZONES.length ||
        info.chickens !== ZONES.length) throw new Error("мир неполный");
    if (info.meshes < 10) throw new Error("сцена пустая");
    if (info.cards !== 1 || info.eggs !== 1) throw new Error("ферма не собралась");
  });

  run("игрок двигается", () => {
    const before = vm.runInContext("P.z", sandbox);
    vm.runInContext("joyVec = {x:0, y:-1}", sandbox);
    frames(40);
    const after = vm.runInContext("P.z", sandbox);
    console.log("     z: " + before.toFixed(2) + " -> " + after.toFixed(2));
    if (!(after > before)) throw new Error("не бежит вперёд");
  });

  run("вправо — это вправо, а не влево", () => {
    // камера смотрит вдоль +Z: экранное «право» — это -X
    vm.runInContext(
      "P.x = 0; P.z = 30; P.vx = 0; P.vz = 0; CAM.yaw = 0; joyVec = {x:1, y:0}", sandbox);
    frames(30);
    const x = vm.runInContext("P.x", sandbox);
    console.log("     x при стике вправо: " + x.toFixed(2));
    if (!(x < -0.5)) throw new Error("стик вправо уводит влево: x=" + x.toFixed(2));
    vm.runInContext("joyVec = {x:-1, y:0}", sandbox);
    frames(30);
    const back = vm.runInContext("P.x", sandbox);
    console.log("     x при стике влево: " + back.toFixed(2));
    if (!(back > x)) throw new Error("стик влево не вернул обратно");
    vm.runInContext("joyVec = {x:0, y:0}", sandbox);
  });

  run("гнёзда синхронизированы", () => {
    const shown = vm.runInContext(
      "Object.keys(nests).map(k => nests[k].eggs.filter(e => e.visible).length).join(',')",
      sandbox);
    console.log("     яиц в гнёздах: " + shown);
    if (shown !== ZONES.map(() => 5).join(",")) throw new Error("яйца не выставились");
  });

  run("дорожка не липнет, пока не нажал кнопку", () => {
    vm.runInContext("P.x = TREAD.x + 2; P.z = TREAD.z; P.vx = 0; P.vz = 0; ON_TREAD = false;", sandbox);
    frames(10);
    const before = vm.runInContext("P.x", sandbox);
    const label = vm.runInContext("document.getElementById('act').textContent", sandbox);
    console.log("     рядом с дорожкой: x=" + before.toFixed(2) + ", кнопка='" + label + "'");
    if (Math.abs(before - (vm.runInContext("TREAD.x", sandbox) + 2)) > 0.5)
      throw new Error("игрока притянуло к дорожке без кнопки");
    if (label.indexOf("ВСТАТЬ") < 0) throw new Error("кнопки встать на дорожку нет");
    vm.runInContext("stepOnTread()", sandbox);
    frames(10);
    const after = vm.runInContext("P.x + ',' + P.z + ',' + ON_TREAD", sandbox);
    console.log("     после кнопки: " + after);
    if (after !== vm.runInContext("TREAD.x + ',' + TREAD.z + ',true'", sandbox))
      throw new Error("кнопка не поставила игрока на дорожку");
    vm.runInContext("ON_TREAD = false; TREAD_AT = null; P.x = 0; P.z = 4;", sandbox);
  });

  run("скин меняется и персонаж пересобирается", () => {
    const before = vm.runInContext("player.userData.skin", sandbox);
    vm.runInContext("setSkin('rainbow')", sandbox);
    frames(5);
    const after = vm.runInContext("player.userData.skin", sandbox);
    const parts = vm.runInContext("Object.keys(player.userData).length", sandbox);
    console.log("     скин: " + before + " -> " + after + ", частей: " + parts);
    if (after !== "rainbow") throw new Error("скин не применился");
    if (parts < 10) throw new Error("у аватара не хватает частей");
  });

  run("Тайлер собран из куртки, рубашки, джинсов и очков", () => {
    const info = vm.runInContext(
      "setSkin('tyler-durden'); ({parts: player.children.length, " +
      "skin: player.userData.skin, arms: !!player.userData.armL, " +
      "egg: !!player.userData.egg})", sandbox);
    console.log("     деталей: " + info.parts + ", скин: " + info.skin);
    if (info.skin !== "tyler-durden") throw new Error("скин не применился");
    if (info.parts < 30) throw new Error("модель Тайлера слишком простая");
    if (!info.arms || !info.egg) throw new Error("нет анимации или яйца");
    vm.runInContext("setSkin('classic')", sandbox);
  });

  run("у каждой зоны свой декор", () => {
    // декор рисуется инстансами: считаем не меши, а записи PROPS
    const info = vm.runInContext(
      "CFG.zones.map(function(z){ return PROPS.filter(function(p){ " +
      "return p.zone === z.i; }).length; })", sandbox);
    console.log("     предметов в зонах: " + info.join(","));
    if (info.some(function(n){ return n < 30; })) throw new Error("зона пустая");
    const kinds = vm.runInContext(
      "Object.keys(PROPS.reduce(function(a,p){ a[p.kind]=1; return a; }, {})).length",
      sandbox);
    console.log("     видов декора: " + kinds);
    if (kinds < 8) throw new Error("декор однообразный");
  });

  run("петы на ферме подписаны доходом", () => {
    const n = vm.runInContext("LABELS.length", sandbox);
    const html = vm.runInContext(
      "(LABELS.filter(function(l){ return l.kind === 'farm'; })[0] || {el:{innerHTML:''}}).el.innerHTML",
      sandbox);
    console.log("     подписей: " + n + " -> " + html.replace(/<[^>]+>/g, " ").trim());
    if (n < 1) throw new Error("подписей нет");
    if (html.indexOf("$") < 0) throw new Error("в подписи фермы нет дохода");
  });

  run("свежая карта видна, даже если карт больше слотов", () => {
    const n = vm.runInContext(
      "S.me.slots = 10; S.cards = Array.from({length:12}, function(_,i){" +
      "return {id:i+1, name:'Карта '+(i+1), rarity:'ultra', mutation:null, income:100};}); " +
      "syncFarm(); cardMeshes.length", sandbox);
    console.log("     фигур на ферме: " + n + " при 10 слотах и 12 картах");
    if (n < 12) throw new Error("новые карты сверх слотов не видны");
  });

  run("чувствительность камеры и чужие загоны", () => {
    const info = vm.runInContext(
      "({sens: setLookSens(2.4), pen: penFor(12345), minZ: TREAD.z})", sandbox);
    console.log("     чувствительность: " + info.sens.toFixed(1) +
      "×, загон: x=" + info.pen.x.toFixed(1) + " z=" + info.pen.z.toFixed(1));
    if (info.sens !== 2.4) throw new Error("чувствительность не задаётся");
    if (!(info.pen.z > info.minZ)) throw new Error("чужой загон за камерой");
    vm.runInContext("setLookSens(2.4); setLookSens(1)", sandbox);
  });

  run("у яиц в гнездах есть подписи примет", () => {
    const info = vm.runInContext(
      "LABELS.filter(function(l){ return l.kind === 'nest'; }).map(function(l){ " +
      "return l.el.innerHTML.replace(/<[^>]+>/g,''); })", sandbox);
    console.log("     подписей яиц: " + info.length + " -> " + info.slice(0, 3).join(" | "));
    if (info.length < 5) throw new Error("яйца в гнёздах не подписаны");
  });

  run("одно яйцо вылупляется кнопкой за 40 кристаллов", () => {
    const html = vm.runInContext(
      "S.eggs = [{id:77, zone:1, super:false, mutation:null, left:900, " +
      "size:'medium', glow:'none'}]; renderEggs(); " +
      "document.getElementById('eggsBody').innerHTML;", sandbox);
    if (html.indexOf('data-hatch="77"') < 0) throw new Error("нет кнопки на конкретном яйце");
    if (html.indexOf("40 💎") < 0) throw new Error("в кнопке нет цены 40");
  });

  run("заборы и деревья на инстансах", () => {
    const inst = vm.runInContext(
      "scene.children.filter(function(c){ return c.isInstancedMesh; }).length", sandbox);
    console.log("     InstancedMesh в сцене: " + inst);
    if (inst < 4) throw new Error("инстансов мало, всё разложено по отдельным мешам");
  });

  run("прыжок и приземление", () => {
    vm.runInContext("doJump()", sandbox);
    frames(8);
    const up = vm.runInContext("P.y", sandbox);
    frames(45);
    const down = vm.runInContext("P.y", sandbox);
    console.log("     y: " + up.toFixed(2) + " -> " + down.toFixed(2));
    if (!(up > 0.2)) throw new Error("не прыгает");
    if (down > 0.01) throw new Error("не приземлился");
  });

  run("камера наклоняется вверх и вниз", () => {
    vm.runInContext("CAM.pitch = 0.05; CAM.dist = 12", sandbox);
    frames(20);
    const low = vm.runInContext("camera.position.y", sandbox);
    vm.runInContext("CAM.pitch = 1.2", sandbox);
    frames(40);
    const high = vm.runInContext("camera.position.y", sandbox);
    console.log("     высота камеры: " + low.toFixed(2) + " -> " + high.toFixed(2));
    if (!(high > low + 2)) throw new Error("наклон не работает");
    vm.runInContext("CAM.pitch = 0.42", sandbox);
  });

  run("модель-скин собирается из файла", () => {
    const data = JSON.parse(fs.readFileSync(
      path.join(ROOT, "app", "static", "skins", "tyler.json"), "utf8"));
    sandbox.__skin = data;
    const mesh = vm.runInContext("meshFromSkinData(__skin, 0xb02020)", sandbox);
    const verts = mesh.geometry.attributes.position.count;
    const tris = mesh.geometry.index ? mesh.geometry.index.count / 3 : 0;
    console.log("     модель: " + verts + " вершин, " + tris + " треугольников");
    if (verts < 100) throw new Error("модель пустая");
  });

  run("коридор длинный, но не бесконечный", () => {
    vm.runInContext("P.z = 5000; clampPos()", sandbox);
    const far = vm.runInContext("P.z", sandbox);
    console.log("     дальний край: " + far.toFixed(1) + " (z_end " + Z_END + ")");
    if (Math.abs(far - Z_END) > 0.01) throw new Error("за коридор можно убежать: " + far);
    vm.runInContext("P.z = 120; clampPos()", sandbox);
    const back = vm.runInContext("P.z", sandbox);
    if (back !== 120) throw new Error("внутри коридора прижало: " + back);
    vm.runInContext("P.z = 4; P.x = 0", sandbox);
  });

  run("щит у каждой зоны со скоростью и скупщик на ферме", () => {
    const signs = vm.runInContext(
      "CFG.zones.map(function(z){ var g = scene.children.filter(function(c){ " +
      "return c.type === 'Group' && Math.abs(c.position.z - z.z) < 0.01; })[0]; " +
      "return g ? g.children.length : 0; })", sandbox);
    console.log("     объектов в группах зон: " + signs.join(","));
    if (signs.some(function(n){ return n < 6; })) throw new Error("не у всех зон есть щит");
    const buyer = vm.runInContext("buyerObj ? buyerObj.position.x : null", sandbox);
    console.log("     скупщик: x=" + buyer);
    if (buyer === null) throw new Error("скупщик не построен");
    const price = vm.runInContext("sellPrice(5000)", sandbox);
    console.log("     цена пета с доходом 5к: $" + price);
    if (price !== 255000) throw new Error("цена считается неверно: " + price);
  });

  run("одежда и аксессуар пересобирают персонажа", () => {
    vm.runInContext("currentOutfit = 'suit'; currentAccessory = 'crown'; rebuildAvatar()", sandbox);
    frames(3);
    const look = vm.runInContext(
      "player.userData.outfit + '/' + player.userData.accessory", sandbox);
    console.log("     облик: " + look);
    if (look !== "suit/crown") throw new Error("одежда не применилась: " + look);
  });
})();
