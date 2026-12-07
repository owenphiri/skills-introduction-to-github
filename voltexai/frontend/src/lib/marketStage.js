// src/lib/marketStage.js — the Three.js "live market stage" for the landing page.
// A polished gold bar carrying the live XAUUSD price, a 3D candle ribbon of recent
// gold candles, and a row of 3D bars for the selected market group whose height
// and colour follow live % change. Pure Three.js; the React wrapper feeds data.
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

const UP = 0x22c55e;
const DOWN = 0xef4444;
const FLAT = 0x94a3b8;
const GOLD = 0xd4af37;

function fmtPrice(p) {
  if (p === null || p === undefined || Number.isNaN(p)) return "—";
  const dp = p >= 1000 ? 2 : p >= 10 ? 3 : 5;
  return Number(p).toLocaleString(undefined, { minimumFractionDigits: dp, maximumFractionDigits: dp });
}
const fmtPct = (c) => `${c >= 0 ? "▲ +" : "▼ "}${Number(c || 0).toFixed(2)}%`;

// A text sprite drawn on a canvas; redraw() updates it in place.
function makeLabel(width = 512, height = 160) {
  const canvas = document.createElement("canvas");
  canvas.width = width; canvas.height = height;
  const ctx = canvas.getContext("2d");
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
    map: texture, transparent: true, depthWrite: false, depthTest: false }));
  sprite.renderOrder = 10;
  sprite.scale.set(width / 160, height / 160, 1);
  sprite.redraw = (lines) => {
    ctx.clearRect(0, 0, width, height);
    const rowH = height / lines.length;
    lines.forEach((l, i) => {
      ctx.font = `${l.weight || 700} ${l.size || 54}px Inter, system-ui, sans-serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.shadowColor = "rgba(0,0,0,0.6)"; ctx.shadowBlur = 12;
      ctx.fillStyle = l.color || "#e5e7eb";
      ctx.fillText(l.text, width / 2, rowH * i + rowH / 2);
    });
    texture.needsUpdate = true;
  };
  sprite.dispose = () => { texture.dispose(); sprite.material.dispose(); };
  return sprite;
}

function goldBarGeometry() {
  // side profile of a cast ingot (wider at the base), extruded to depth
  const s = new THREE.Shape();
  s.moveTo(-1.5, 0); s.lineTo(1.5, 0); s.lineTo(1.1, 0.95); s.lineTo(-1.1, 0.95); s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: 1.5, bevelEnabled: true, bevelThickness: 0.09,
    bevelSize: 0.07, bevelSegments: 4, curveSegments: 4 });
  g.center();
  return g;
}

export function createMarketStage(host, { reducedMotion = false, onPick = null } = {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.2;
  host.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0x070b16, 18, 40);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;

  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  const camBase = new THREE.Vector3(1.2, 5.6, 15.5);
  const lookAt = new THREE.Vector3(1.2, 2.2, 0);
  camera.position.copy(camBase);

  scene.add(new THREE.AmbientLight(0xffffff, 0.35));
  const key = new THREE.DirectionalLight(0xfff2d6, 2.2);
  key.position.set(-6, 10, 8);
  scene.add(key);
  const goldLight = new THREE.SpotLight(0xffe3a3, 60, 18, Math.PI / 6, 0.5, 1.2);
  scene.add(goldLight); scene.add(goldLight.target);
  const rim = new THREE.PointLight(0x60a5fa, 30, 30);
  rim.position.set(8, 6, -6);
  scene.add(rim);

  // floor grid
  const grid = new THREE.GridHelper(40, 40, 0x334155, 0x1e293b);
  grid.material.transparent = true; grid.material.opacity = 0.35;
  scene.add(grid);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(20, 64),
    new THREE.MeshStandardMaterial({ color: 0x0b1222, metalness: 0.6, roughness: 0.35, transparent: true, opacity: 0.85 }));
  floor.rotation.x = -Math.PI / 2; floor.position.y = -0.01;
  scene.add(floor);

  // ---------------- gold bar (XAUUSD)
  const gold = new THREE.Group();
  const bar = new THREE.Mesh(goldBarGeometry(),
    new THREE.MeshStandardMaterial({ color: 0xf5c542, metalness: 1, roughness: 0.2, emissive: 0x6b4a00, emissiveIntensity: 0.45 }));
  bar.rotation.y = -0.5;
  gold.add(bar);
  const goldLabel = makeLabel(640, 220);
  goldLabel.position.set(0, 1.9, 0);
  gold.add(goldLabel);
  gold.position.set(-5.2, 1.6, 1.2);
  scene.add(gold);
  const halo = new THREE.Mesh(new THREE.RingGeometry(1.9, 2.05, 64),
    new THREE.MeshBasicMaterial({ color: GOLD, transparent: true, opacity: 0.5, side: THREE.DoubleSide }));
  halo.rotation.x = -Math.PI / 2; halo.position.set(-5.2, 0.02, 1.2);
  scene.add(halo);

  // trend particles around the gold bar
  const N = 260;
  const pPos = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    pPos[i * 3] = (Math.random() - 0.5) * 5;          // around the gold bar (see layout)
    pPos[i * 3 + 1] = Math.random() * 6;
    pPos[i * 3 + 2] = (Math.random() - 0.5) * 4;
  }
  const pGeo = new THREE.BufferGeometry();
  pGeo.setAttribute("position", new THREE.BufferAttribute(pPos, 3));
  const particles = new THREE.Points(pGeo, new THREE.PointsMaterial({
    color: 0xffd76a, size: 0.06, transparent: true, opacity: 0.8, depthWrite: false }));
  scene.add(particles);
  let trend = 1;

  // ---------------- XAUUSD candle ribbon
  const ribbon = new THREE.Group();
  ribbon.position.set(-1.4, 0, -3.6);
  scene.add(ribbon);
  const bodyGeo = new THREE.BoxGeometry(0.16, 1, 0.16);
  const wickGeo = new THREE.BoxGeometry(0.03, 1, 0.03);
  const matUp = new THREE.MeshStandardMaterial({ color: UP, emissive: UP, emissiveIntensity: 0.35, metalness: 0.2, roughness: 0.4 });
  const matDown = new THREE.MeshStandardMaterial({ color: DOWN, emissive: DOWN, emissiveIntensity: 0.35, metalness: 0.2, roughness: 0.4 });
  let candleMeshes = [];
  let trendLine = null;
  let lastCandle = null;
  let scaleY = null;
  let focusSymbol = "XAUUSD";
  let rawCandles = [];
  let rawLevels = [];
  let levelObjs = [];
  const ribbonTitle = makeLabel(900, 90);
  ribbonTitle.scale.multiplyScalar(0.75);
  ribbon.add(ribbonTitle);

  const LEVEL_COLORS = { entry: 0x60a5fa, sl: 0xef4444, tp: 0x22c55e, eq: 0xa1a1aa, liquidity: 0xf59e0b };
  const levelGeo = new THREE.BoxGeometry(1, 0.035, 0.035);
  const levelMats = Object.fromEntries(Object.entries(LEVEL_COLORS).map(([k, c]) => [k,
    new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: k === "eq" ? 0.55 : 0.9 })]));

  function clearRibbon() {
    candleMeshes.forEach((m) => ribbon.remove(m));
    candleMeshes = [];
    if (trendLine) { ribbon.remove(trendLine); trendLine.geometry.dispose(); trendLine = null; }
    levelObjs.forEach((o) => { ribbon.remove(o); if (o.isSprite) o.dispose(); });
    levelObjs = [];
  }

  function placeCandle(i, c, meshes) {
    const [body, wick] = meshes;
    const y = scaleY;
    const top = y(Math.max(c.open, c.close));
    const bot = y(Math.min(c.open, c.close));
    const h = Math.max(top - bot, 0.03);
    body.scale.y = h; body.position.set(i * 0.24, bot + h / 2, 0);
    body.material = c.close >= c.open ? matUp : matDown;
    const wh = Math.max(y(c.high) - y(c.low), 0.03);
    wick.scale.y = wh; wick.position.set(i * 0.24, y(c.low) + wh / 2, 0);
    wick.material = body.material;
  }

  function setCandles(candles, symbol) {
    if (symbol) focusSymbol = symbol;
    rawCandles = candles || [];
    build();
  }

  function setLevels(levels) {
    rawLevels = levels || [];
    build();
  }

  function build() {
    clearRibbon();
    const cs = rawCandles.slice(-44);
    if (cs.length < 2) return;
    let lo = Math.min(...cs.map((c) => c.low));
    let hi = Math.max(...cs.map((c) => c.high));
    const span0 = hi - lo || 1;
    // widen the scale to show analysis levels near price (far ones are skipped)
    const near = rawLevels.filter((l) => l.price > lo - span0 * 1.5 && l.price < hi + span0 * 1.5);
    near.forEach((l) => { lo = Math.min(lo, l.price); hi = Math.max(hi, l.price); });
    const span = hi - lo || 1;
    scaleY = (p) => 0.4 + ((p - (lo - span * 0.08)) / (span * 1.16)) * 5.2;
    cs.forEach((c, i) => {
      const meshes = [new THREE.Mesh(bodyGeo, matUp), new THREE.Mesh(wickGeo, matUp)];
      placeCandle(i, c, meshes);
      meshes.forEach((m) => ribbon.add(m));
      candleMeshes.push(...meshes);
    });
    const pts = cs.map((c, i) => new THREE.Vector3(i * 0.24, scaleY(c.close), 0.12));
    trendLine = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.LineBasicMaterial({ color: 0xffd76a, transparent: true, opacity: 0.9 }));
    ribbon.add(trendLine);
    lastCandle = { index: cs.length - 1, candle: { ...cs[cs.length - 1] } };

    // analysis levels: a glowing line across the ribbon with a tag on the right
    const width = cs.length * 0.24 + 0.6;
    near.forEach((l) => {
      const line = new THREE.Mesh(levelGeo, levelMats[l.kind] || levelMats.eq);
      line.scale.x = width;
      line.position.set(width / 2 - 0.4, scaleY(l.price), 0.2);
      const tag = makeLabel(560, 80);
      tag.scale.multiplyScalar(0.72);
      tag.position.set(width + 1.5, scaleY(l.price), 0.2);
      tag.redraw([{ text: `${l.label.replace(/ \(.*\)$/, "")} ${fmtPrice(l.price)}`, size: 42,
        color: `#${(LEVEL_COLORS[l.kind] || 0xa1a1aa).toString(16).padStart(6, "0")}` }]);
      ribbon.add(line); ribbon.add(tag);
      levelObjs.push(line, tag);
    });
    ribbonTitle.position.set(width / 2 - 0.4, 6.1, 0);
    ribbonTitle.redraw([{ text: `${focusSymbol} · 1H · Deep Analysis`, size: 46, color: "#fde68a" }]);
  }

  function tickFocus(price) {
    if (!lastCandle || !scaleY || !price) return;
    const c = lastCandle.candle;
    c.close = price; c.high = Math.max(c.high, price); c.low = Math.min(c.low, price);
    const i = lastCandle.index;
    placeCandle(i, c, [candleMeshes[i * 2], candleMeshes[i * 2 + 1]]);
  }

  // ---------------- market group bars
  const bars = new THREE.Group();
  bars.position.set(2.6, 0, 2.2);
  scene.add(bars);
  let barItems = [];        // {symbol, mesh, label, target, color}
  const barGeo = new THREE.BoxGeometry(0.9, 1, 0.9);
  barGeo.translate(0, 0.5, 0);

  function setGroup(symbols) {
    barItems.forEach((b) => { bars.remove(b.mesh); bars.remove(b.label); b.mesh.material.dispose(); b.label.dispose(); });
    const gap = symbols.length > 5 ? 1.25 : 1.5;
    barItems = symbols.map((sym, i) => {
      const mesh = new THREE.Mesh(barGeo, new THREE.MeshStandardMaterial({
        color: FLAT, metalness: 0.55, roughness: 0.25, emissive: FLAT, emissiveIntensity: 0.15 }));
      mesh.position.x = (i - (symbols.length - 1) / 2) * gap;
      mesh.scale.y = 0.001;
      const label = makeLabel(420, 170);
      label.scale.multiplyScalar(0.62);
      label.position.set(mesh.position.x, 0.8, 0);
      bars.add(mesh); bars.add(label);
      return { symbol: sym, mesh, label, target: 0.5, color: FLAT };
    });
  }

  let quotes = {};
  function setQuotes(q) {
    quotes = { ...quotes, ...q };
    const g = quotes.XAUUSD;
    if (g) {
      trend = g.change_pct >= 0 ? 1 : -1;
      goldLabel.redraw([
        { text: "XAU / USD", size: 44, color: "#facc15" },
        { text: fmtPrice(g.price), size: 74 },
        { text: fmtPct(g.change_pct), size: 46, color: g.change_pct >= 0 ? "#4ade80" : "#f87171" },
      ]);
    }
    const f = quotes[focusSymbol];
    if (f) tickFocus(f.price);
    barItems.forEach((b) => {
      const x = quotes[b.symbol];
      if (!x) return;
      const pct = Number(x.change_pct || 0);
      b.target = 0.35 + Math.min(Math.abs(pct), 4) / 4 * 4.2;
      b.color = Math.abs(pct) < 0.005 ? FLAT : pct > 0 ? UP : DOWN;
      b.mesh.material.color.setHex(b.color);
      b.mesh.material.emissive.setHex(b.color);
      b.label.redraw([
        { text: b.symbol.replace("USD", ""), size: 48 },
        { text: fmtPct(pct), size: 40, color: pct >= 0 ? "#4ade80" : "#f87171" },
      ]);
    });
  }

  // ---------------- sizing, visibility, loop
  let goldHome = new THREE.Vector3(-5.2, 1.6, 1.2);
  function layout(aspect) {
    if (aspect < 1) {          // portrait phone: gold on top, ribbon, bars in front
      goldHome = new THREE.Vector3(0, 6.6, -1);
      ribbon.position.set(-5.2, 0.6, -4.2);
      bars.position.set(0, 0, 2.6);
      lookAt.set(0, 0.6, 0);       // aim low so the scene sits above the on-screen controls
      camBase.set(0, 5.2, 0);
      const halfFov = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      camBase.z = Math.max(15.5, 6.6 / (halfFov * aspect));
    } else {
      goldHome = new THREE.Vector3(-4.6, 1.6, 1.6);
      ribbon.position.set(-2.4, 0, -3.6);
      bars.position.set(2.6, 0, 2.2);
      lookAt.set(1.2, 2.2, 0);
      camBase.set(1.2, 5.6, aspect < 1.7 ? 18.5 : 15.5);
    }
    gold.position.copy(goldHome);
    halo.position.set(goldHome.x, 0.02, goldHome.z);
    halo.visible = aspect >= 1;
    goldLabel.visible = aspect >= 1;      // the HUD chip shows the price on phones
    particles.position.set(goldHome.x, goldHome.y - 1.6, goldHome.z);
    goldLight.position.set(goldHome.x + 2, goldHome.y + 6, goldHome.z + 5);
    goldLight.target.position.copy(goldHome);
    camera.position.copy(camBase);
  }

  function resize() {
    const w = host.clientWidth || 1;
    const h = host.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    layout(camera.aspect);
  }
  const ro = new ResizeObserver(resize);
  ro.observe(host);
  resize();

  const pointer = { x: 0, y: 0 };
  const onMove = (e) => {
    const r = host.getBoundingClientRect();
    pointer.x = ((e.clientX - r.left) / r.width - 0.5) * 2;
    pointer.y = ((e.clientY - r.top) / r.height - 0.5) * 2;
  };
  host.addEventListener("pointermove", onMove);

  // click a bar to focus that market
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  function hitBar(e) {
    const r = host.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const hit = raycaster.intersectObjects(barItems.map((b) => b.mesh), false)[0];
    return hit ? barItems.find((b) => b.mesh === hit.object) : null;
  }
  const onClick = (e) => { const b = hitBar(e); if (b && onPick) onPick(b.symbol); };
  const onHover = (e) => { host.style.cursor = hitBar(e) ? "pointer" : ""; };
  host.addEventListener("click", onClick);
  host.addEventListener("pointermove", onHover);

  let visible = true;
  const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; }, { threshold: 0.05 });
  io.observe(host);

  const clock = new THREE.Clock();
  let raf = 0;
  function frame() {
    raf = requestAnimationFrame(frame);
    if (!visible || document.hidden) return;
    const dt = Math.min(clock.getDelta(), 0.05);
    const t = clock.elapsedTime;
    const motion = reducedMotion ? 0 : 1;

    bar.rotation.y = -0.5 + Math.sin(t * 0.5) * 0.35 * motion;
    gold.position.y = goldHome.y + Math.sin(t * 1.2) * 0.12 * motion;
    halo.material.opacity = 0.35 + Math.sin(t * 2) * 0.15 * motion;
    halo.scale.setScalar(1 + Math.sin(t * 2) * 0.04 * motion);

    if (motion) {
      const p = pGeo.attributes.position.array;
      for (let i = 0; i < N; i++) {
        p[i * 3 + 1] += trend * (0.012 + (i % 7) * 0.002);
        if (p[i * 3 + 1] > 6) p[i * 3 + 1] = 0;
        if (p[i * 3 + 1] < 0) p[i * 3 + 1] = 6;
      }
      pGeo.attributes.position.needsUpdate = true;
    }
    particles.material.color.setHex(trend > 0 ? 0xffd76a : 0xf87171);

    barItems.forEach((b, i) => {
      const s = b.mesh.scale.y;
      b.mesh.scale.y = s + (b.target - s) * Math.min(1, dt * 3 + (reducedMotion ? 1 : 0));
      b.mesh.rotation.y = Math.sin(t * 0.6 + i) * 0.08 * motion;
      b.label.position.y = b.mesh.scale.y + 0.75;
    });
    if (candleMeshes.length) {
      const k = candleMeshes.length - 2;
      candleMeshes[k].material.emissiveIntensity = 0.35;
      const glow = 0.35 + (Math.sin(t * 4) * 0.5 + 0.5) * 0.9 * motion;
      candleMeshes[k].scale.x = 1 + 0.25 * (glow - 0.35);
    }

    camera.position.x = camBase.x + (Math.sin(t * 0.15) * (camera.aspect < 1 ? 0.6 : 1.6) + pointer.x * 1.2) * motion;
    camera.position.y = camBase.y + (-pointer.y * 0.8) * motion;
    camera.lookAt(lookAt);
    renderer.render(scene, camera);
  }
  frame();

  return {
    setQuotes,
    setCandles,
    setLevels,
    setGroup,
    dispose() {
      cancelAnimationFrame(raf);
      ro.disconnect(); io.disconnect();
      host.removeEventListener("pointermove", onMove);
      host.removeEventListener("pointermove", onHover);
      host.removeEventListener("click", onClick);
      ribbonTitle.dispose();
      levelGeo.dispose();
      Object.values(levelMats).forEach((m) => m.dispose());
      clearRibbon();
      barItems.forEach((b) => { b.mesh.material.dispose(); b.label.dispose(); });
      goldLabel.dispose();
      [bodyGeo, wickGeo, barGeo, pGeo, bar.geometry, halo.geometry, floor.geometry].forEach((g) => g.dispose());
      [matUp, matDown, bar.material, halo.material, floor.material, particles.material, grid.material].forEach((m) => m.dispose());
      envTex.dispose(); pmrem.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}

export function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return Boolean(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl")));
  } catch { return false; }
}
