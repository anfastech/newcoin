// Newcoin 3D block explorer. Reads data/tip.json, data/blocks.json and
// data/block/<hash>.json (served live by contrib/explorer/relay.py, or exported).
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const short = (h) => (h ? `${h.slice(0, 8)}…${h.slice(-6)}` : "—");
  const nwc = (v) => `${Number(v).toFixed(8).replace(/\.?0+$/, "")} NWC`;
  const when = (t) => new Date(t * 1000).toLocaleString();
  const POLL_MS = 5000;
  const GAP = 2.4;
  const SIZE = 1.4;

  async function getJSON(path) {
    const r = await fetch(path, { cache: "no-store" });
    if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
    return r.json();
  }

  function el(tag, text, cls) {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    if (cls) e.className = cls;
    return e;
  }

  async function showBlock(hash) {
    const body = $("detail");
    body.replaceChildren(el("p", "Loading…", "small"));
    $("panel").hidden = false;
    try {
      const b = await getJSON(`data/block/${hash}.json`);
      const dl = el("dl");
      for (const [k, v] of [["Height", b.height], ["Hash", b.hash], ["Previous", b.previousblockhash || "— (genesis)"],
                            ["Time", when(b.time)], ["Transactions", b.nTx], ["Size", `${b.size} bytes`],
                            ["Nonce", b.nonce], ["Bits", b.bits]]) {
        dl.append(el("dt", k), el("dd", String(v)));
      }
      const txs = el("ol", undefined, "txs");
      for (const tx of b.tx) {
        const li = el("li");
        const outs = el("ul");
        for (const o of tx.outputs) outs.append(el("li", `${o.address || "(no address)"}: ${nwc(o.value)}`));
        li.append(el("code", tx.txid), outs);
        txs.append(li);
      }
      const parts = [el("h3", `Block ${b.height}`), dl, el("h4", "Transactions"), txs];
      if (b.nTx > b.tx.length) parts.push(el("p", `Showing the first ${b.tx.length} of ${b.nTx} transactions.`, "small"));
      body.replaceChildren(...parts);
    } catch (e) {
      body.replaceChildren(el("p", `Could not load block: ${e.message}`, "small"));
    }
  }
  $("close").addEventListener("click", () => { $("panel").hidden = true; });

  function renderTable(list) {
    $("list").tBodies[0].replaceChildren(...list.map((b) => {
      const a = el("a", short(b.hash));
      a.href = "#";
      a.addEventListener("click", (ev) => { ev.preventDefault(); showBlock(b.hash); });
      const cell = el("td");
      cell.append(a);
      const tr = el("tr");
      tr.append(el("td", String(b.height)), cell, el("td", when(b.time)), el("td", String(b.ntx)), el("td", short(b.miner)));
      return tr;
    }));
  }

  function webglOK() {
    try {
      const c = document.createElement("canvas");
      return !!(c.getContext("webgl") || c.getContext("experimental-webgl"));
    } catch (e) {
      return false;
    }
  }

  function makeScene() {
    if (!window.THREE || !webglOK()) {
      $("scene").hidden = true;
      $("hint").textContent = "The 3D view needs WebGL. Showing the table only.";
      return null;
    }
    const accent = new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#168052");
    const host = $("scene");
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 500);
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    host.prepend(renderer.domElement);
    scene.add(new THREE.AmbientLight(0xffffff, 0.65));
    const sun = new THREE.DirectionalLight(0xffffff, 0.8);
    sun.position.set(4, 8, 6);
    scene.add(sun);
    const box = new THREE.BoxGeometry(SIZE, SIZE, SIZE);
    const link = new THREE.BoxGeometry(GAP - SIZE, 0.12, 0.12);
    const linkMat = new THREE.MeshStandardMaterial({ color: 0x888888 });
    const meshes = new Map(); // block hash -> {cube, bar}
    let focusX = 0, offset = 0, camX = 0, hovered = null;

    function faceTexture(height) {
      const c = document.createElement("canvas");
      c.width = c.height = 128;
      const g = c.getContext("2d");
      g.fillStyle = `#${accent.getHexString()}`;
      g.fillRect(0, 0, 128, 128);
      g.fillStyle = "#ffffff";
      g.font = `bold ${Math.min(44, Math.floor(200 / (String(height).length + 1)))}px Verdana, sans-serif`;
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.fillText(`#${height}`, 64, 64);
      return new THREE.CanvasTexture(c);
    }

    function add(b, animate) {
      const cube = new THREE.Mesh(box, new THREE.MeshStandardMaterial({ map: faceTexture(b.height) }));
      cube.position.set(b.height * GAP, animate ? 5 : 0, 0);
      cube.userData = b;
      scene.add(cube);
      let bar = null;
      if (b.height > 0) {
        bar = new THREE.Mesh(link, linkMat);
        bar.position.set(b.height * GAP - GAP / 2, 0, 0);
        scene.add(bar);
      }
      meshes.set(b.hash, { cube, bar });
    }

    function remove(hash) {
      const { cube, bar } = meshes.get(hash);
      scene.remove(cube);
      cube.material.map.dispose();
      cube.material.dispose();
      if (bar) scene.remove(bar);
      meshes.delete(hash);
    }

    function update(list, animate) {
      const keep = new Set(list.map((b) => b.hash));
      for (const hash of [...meshes.keys()]) if (!keep.has(hash)) remove(hash);
      for (const b of list) if (!meshes.has(b.hash)) add(b, animate);
      if (list.length) focusX = list[0].height * GAP;
      if (!animate) camX = focusX + offset;
    }

    const ray = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const canvas = renderer.domElement;
    function pick(ev) {
      const r = canvas.getBoundingClientRect();
      pointer.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
      ray.setFromCamera(pointer, camera);
      const hit = ray.intersectObjects([...meshes.values()].map((m) => m.cube))[0];
      return hit ? hit.object.userData : null;
    }
    let dragX = null, moved = 0;
    canvas.addEventListener("pointerdown", (ev) => { dragX = ev.clientX; moved = 0; canvas.setPointerCapture(ev.pointerId); });
    canvas.addEventListener("pointermove", (ev) => {
      if (dragX !== null) {
        const dx = ev.clientX - dragX;
        dragX = ev.clientX;
        moved += Math.abs(dx);
        offset = Math.max(-meshes.size * GAP, Math.min(0, offset - dx * 0.03));
        return;
      }
      hovered = pick(ev);
      $("hover").textContent = hovered ? `#${hovered.height} ${short(hovered.hash)}` : "";
      canvas.style.cursor = hovered ? "pointer" : "grab";
    });
    canvas.addEventListener("pointerup", (ev) => {
      dragX = null;
      if (moved < 5) {
        const b = pick(ev);
        if (b) showBlock(b.hash);
      }
    });

    function resize() {
      const w = host.clientWidth, h = host.clientHeight;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }
    window.addEventListener("resize", resize);
    resize();

    (function frame() {
      requestAnimationFrame(frame);
      camX += (focusX + offset - camX) * 0.08;
      camera.position.set(camX - 3, 2.2, 7);
      camera.lookAt(camX - 1, 0, 0);
      for (const { cube } of meshes.values()) {
        cube.position.y *= 0.9;
        cube.rotation.y = cube.userData === hovered ? cube.rotation.y + 0.03 : cube.rotation.y * 0.9;
      }
      renderer.render(scene, camera);
    })();

    return { update };
  }

  const view = makeScene();
  let tipHash = null;
  async function poll() {
    try {
      const t = await getJSON("data/tip.json");
      $("status").textContent = `Height ${t.height} · tip ${short(t.hash)} · ${when(t.time)}`;
      if (t.hash === tipHash) return;
      const list = await getJSON("data/blocks.json");
      if (view) view.update(list, tipHash !== null);
      renderTable(list);
      tipHash = t.hash;
    } catch (e) {
      $("status").textContent = "No chain data yet. Run contrib/explorer/relay.py, or wait for the next export.";
    }
  }
  poll();
  setInterval(poll, POLL_MS);
})();
