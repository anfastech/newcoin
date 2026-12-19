# Newcoin 3D Block Explorer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show the Newcoin chain as 3D blocks in the browser. Live from a local node, or delayed from static JSON on GitHub Pages.

**Architecture:** `contrib/explorer/relay.py` (Python stdlib) reads `newcoind` RPC with an allow-list. It serves `website/` plus JSON at `/explorer/data/...` on 127.0.0.1:9780, or exports the same JSON files for Pages. `website/explorer/` (three.js r128 from cdnjs) polls `data/tip.json` and animates new blocks.

**Tech Stack:** Python 3 stdlib (http.server, urllib, unittest), three.js r128 (UMD build), plain HTML/CSS/JS.

**Spec:** `docs/specs/2026-12-19-block-explorer-3d-design.md`

## Global Constraints

- Relay binds `127.0.0.1` only. RPC allow-list: `getblockchaininfo`, `getblockhash`, `getblock`.
- RPC auth never reaches the browser. Block hash params must match `[0-9a-f]{64}` exactly.
- Default RPC port 9732. Default relay port 9780. Window = last 100 blocks. Max 50 tx per block detail.
- Python stdlib only. three.js only from `cdnjs.cloudflare.com`.
- Page uses `website/style.css` tokens. Dark mode. Works at 360px width. No-WebGL fallback = table.
- Never run `--push` or `git push` during implementation (owner confirms publishing).

## Review Focus

1. Chain shorter than 100 blocks (only genesis): `blocks()` returns 1 entry, page renders 1 cube, no error.
2. Genesis coinbase has an OP_RETURN output with no address: miner shows `—`, reward sums correctly.
3. Node down or wrong cookie: relay answers 502 with a message, page shows "No chain data yet", polling resumes when the node is back.
4. Reorg (same height, different tip hash): page reloads the list when the tip *hash* changes, not only the height, and stale cubes are removed.
5. Path tricks on `/explorer/data/block/<x>.json` (`..`, uppercase, short hex): 400, never an RPC call.

Tests for 1, 2, 3 (502), and 5 are in Task 1. Item 4 is covered by `update()` keyed on hash plus polling on `t.hash` in Task 2 (manual check).

---

### Task 1: relay.py

**Files:**
- Create: `contrib/explorer/relay.py`
- Test: `contrib/explorer/test_relay.py`

**Interfaces:**
- Produces: HTTP `GET /explorer/data/tip.json` → `{height, hash, time}`. `GET /explorer/data/blocks.json` → `[{height, hash, time, ntx, size, miner, reward}]` newest first, ≤100. `GET /explorer/data/block/<hash>.json` → `{height, hash, previousblockhash, time, nTx, size, nonce, bits, tx:[{txid, outputs:[{address, value}]}]}`. `--export DIR` writes `DIR/tip.json`, `DIR/blocks.json`, `DIR/block/<hash>.json`.

- [ ] **Step 1: Write the failing tests** — `contrib/explorer/test_relay.py`:

```python
#!/usr/bin/env python3
# Copyright (c) 2026 The Newcoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Unit tests for relay.py. Run: python contrib/explorer/test_relay.py"""
import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import relay  # noqa: E402


def H(n):
    return f"{n:064x}"


def make_block(n):
    coinbase_out = [{"value": 0, "scriptPubKey": {"type": "nulldata"}}] if n == 0 else \
        [{"value": 0.05, "scriptPubKey": {"address": "nwc1qminer"}}, {"value": 0, "scriptPubKey": {"type": "nulldata"}}]
    return {"height": n, "hash": H(n), "previousblockhash": H(n - 1) if n else None, "time": 1797609480 + 600 * n,
            "nTx": 2, "size": 300, "nonce": 7, "bits": "1e0fffff",
            "tx": [{"txid": "c" * 64, "vout": coinbase_out},
                   {"txid": "d" * 64, "vout": [{"value": 1.5, "scriptPubKey": {"address": "NUser"}}]}]}


class FakeRpc:
    def __init__(self, height, down=False):
        self.height, self.down, self.calls = height, down, []

    def call(self, method, *params):
        if self.down:
            raise ConnectionRefusedError("node down")
        self.calls.append(method)
        if method == "getblockchaininfo":
            return {"blocks": self.height, "bestblockhash": H(self.height), "time": 1797609480 + 600 * self.height}
        if method == "getblockhash":
            return H(params[0])
        if method == "getblock":
            return make_block(int(params[0], 16))
        raise PermissionError(method)


class RelayTests(unittest.TestCase):
    def setUp(self):
        relay._summaries.clear()

    def test_tip(self):
        self.assertEqual(relay.tip(FakeRpc(3)), {"height": 3, "hash": H(3), "time": 1797609480 + 1800})

    def test_blocks_newest_first_capped_at_window(self):
        bl = relay.blocks(FakeRpc(150))
        self.assertEqual(len(bl), 100)
        self.assertEqual((bl[0]["height"], bl[-1]["height"]), (150, 51))
        self.assertEqual((bl[0]["miner"], bl[0]["reward"], bl[0]["ntx"]), ("nwc1qminer", 0.05, 2))

    def test_blocks_genesis_only(self):
        bl = relay.blocks(FakeRpc(0))
        self.assertEqual(len(bl), 1)
        self.assertEqual((bl[0]["height"], bl[0]["miner"], bl[0]["reward"]), (0, None, 0))

    def test_block_detail(self):
        d = relay.block(FakeRpc(5), H(5))
        self.assertEqual(d["previousblockhash"], H(4))
        self.assertEqual(len(d["tx"]), 2)
        self.assertEqual(d["tx"][0]["outputs"][0], {"address": "nwc1qminer", "value": 0.05})
        self.assertIsNone(d["tx"][0]["outputs"][1]["address"])

    def test_block_rejects_bad_hash_without_rpc(self):
        rpc = FakeRpc(5)
        for bad in ["zz" * 32, "abc", H(0xab).upper(), "../" + "a" * 61, H(1) + "0"]:
            with self.assertRaises(ValueError):
                relay.block(rpc, bad)
        self.assertEqual(rpc.calls, [])

    def test_rpc_allow_list(self):
        rpc = relay.Rpc("http://127.0.0.1:1/", "u:p")
        for method in ["stop", "sendtoaddress", "dumpprivkey", "setgenerate"]:
            with self.assertRaises(PermissionError):
                rpc.call(method)

    def test_cookie_auth(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / ".cookie"
            p.write_text("__cookie__:secret\n")
            self.assertEqual(relay.cookie_auth(p), "__cookie__:secret")

    def test_export_writes_files_and_prunes_stale(self):
        with tempfile.TemporaryDirectory() as d:
            out = pathlib.Path(d)
            (out / "block").mkdir()
            (out / "block" / f"{H(99)}.json").write_text("{}")
            self.assertEqual(relay.export(FakeRpc(2), out), 2)
            self.assertEqual(json.loads((out / "tip.json").read_text())["height"], 2)
            self.assertEqual(len(json.loads((out / "blocks.json").read_text())), 3)
            self.assertEqual(sorted(p.stem for p in (out / "block").glob("*.json")), [H(0), H(1), H(2)])


class HandlerTests(unittest.TestCase):
    def serve(self, rpc):
        server = relay.http.server.ThreadingHTTPServer(("127.0.0.1", 0), relay.make_handler(rpc))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def status(self, url):
        try:
            with urllib.request.urlopen(url) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""

    def test_routes(self):
        base = self.serve(FakeRpc(2))
        code, body = self.status(base + "/explorer/data/tip.json")
        self.assertEqual((code, json.loads(body)["height"]), (200, 2))
        self.assertEqual(self.status(base + f"/explorer/data/block/{H(1)}.json")[0], 200)
        self.assertEqual(self.status(base + "/explorer/data/block/ZZ.json")[0], 400)
        self.assertEqual(self.status(base + "/explorer/index.html")[0], 200)

    def test_root_redirects_to_explorer(self):
        base = self.serve(FakeRpc(2))
        with urllib.request.urlopen(base + "/") as r:
            self.assertTrue(r.url.endswith("/explorer/"))

    def test_node_down_is_502(self):
        base = self.serve(FakeRpc(2, down=True))
        self.assertEqual(self.status(base + "/explorer/data/tip.json")[0], 502)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python contrib/explorer/test_relay.py`
Expected: FAIL — `ModuleNotFoundError: No module named 'relay'`

- [ ] **Step 3: Write `contrib/explorer/relay.py`**

```python
#!/usr/bin/env python3
# Copyright (c) 2026 The Newcoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Feed the 3D block explorer (website/explorer/) from a local newcoind.

Live:   python contrib/explorer/relay.py
        then open http://127.0.0.1:9780/explorer/
Export: python contrib/explorer/relay.py --export website/explorer/data [--push] [--every 300]
        or let the node trigger it on every block:
        newcoind -blocknotify="python contrib/explorer/relay.py --export website/explorer/data --push"
"""
import argparse
import base64
import http.server
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

ALLOWED = {"getblockchaininfo", "getblockhash", "getblock"}
HEX64 = re.compile(r"[0-9a-f]{64}")
SITE = pathlib.Path(__file__).resolve().parents[2] / "website"
WINDOW = 100
TX_LIMIT = 50
_summaries = {}  # block hash -> summary; blocks never change once mined


def default_datadir():
    if sys.platform == "win32":
        return pathlib.Path(os.environ["LOCALAPPDATA"]) / "Newcoin"
    if sys.platform == "darwin":
        return pathlib.Path.home() / "Library" / "Application Support" / "Newcoin"
    return pathlib.Path.home() / ".newcoin"


def cookie_auth(path):
    return pathlib.Path(path).read_text().strip()


class Rpc:
    def __init__(self, url, auth):
        self.url = url
        self.header = "Basic " + base64.b64encode(auth.encode()).decode()

    def call(self, method, *params):
        if method not in ALLOWED:
            raise PermissionError(f"RPC {method} not allowed")
        body = json.dumps({"jsonrpc": "1.0", "id": 0, "method": method, "params": list(params)}).encode()
        req = urllib.request.Request(self.url, body, {"Authorization": self.header, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise RuntimeError("RPC auth failed (check cookie or rpcuser)") from e
            out = json.load(e)
        if out.get("error"):
            raise RuntimeError(out["error"]["message"])
        return out["result"]


def summarize(b):
    coinbase = b["tx"][0]["vout"]
    paid = [o["scriptPubKey"]["address"] for o in coinbase if "address" in o["scriptPubKey"]]
    return {"height": b["height"], "hash": b["hash"], "time": b["time"], "ntx": b["nTx"], "size": b["size"],
            "miner": paid[0] if paid else None, "reward": round(sum(o["value"] for o in coinbase), 8)}


def tip(rpc):
    info = rpc.call("getblockchaininfo")
    return {"height": info["blocks"], "hash": info["bestblockhash"], "time": info["time"]}


def blocks(rpc, window=WINDOW):
    top = rpc.call("getblockchaininfo")["blocks"]
    out = []
    for height in range(top, max(top - window, -1), -1):
        block_hash = rpc.call("getblockhash", height)
        if block_hash not in _summaries:
            _summaries[block_hash] = summarize(rpc.call("getblock", block_hash, 2))
        out.append(_summaries[block_hash])
    return out


def block(rpc, block_hash):
    if not HEX64.fullmatch(block_hash):
        raise ValueError("block hash must be 64 lowercase hex characters")
    b = rpc.call("getblock", block_hash, 2)
    detail = {k: b.get(k) for k in ("height", "hash", "previousblockhash", "time", "nTx", "size", "nonce", "bits")}
    detail["tx"] = [{"txid": t["txid"],
                     "outputs": [{"address": o["scriptPubKey"].get("address"), "value": o["value"]} for o in t["vout"]]}
                    for t in b["tx"][:TX_LIMIT]]
    return detail


def write_json(path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":")))


def export(rpc, out_dir):
    out = pathlib.Path(out_dir)
    (out / "block").mkdir(parents=True, exist_ok=True)
    recent = blocks(rpc)
    keep = set()
    for b in recent:
        path = out / "block" / f"{b['hash']}.json"
        keep.add(path.name)
        if not path.exists():
            write_json(path, block(rpc, b["hash"]))
    for old in (out / "block").glob("*.json"):
        if old.name not in keep:
            old.unlink()
    write_json(out / "blocks.json", recent)
    write_json(out / "tip.json", tip(rpc))
    return recent[0]["height"]


def push(out_dir, height):
    git = ["git", "-C", str(SITE.parent)]
    subprocess.run(git + ["add", "-A", "--", str(out_dir)], check=True)
    if subprocess.run(git + ["diff", "--cached", "--quiet", "--", str(out_dir)]).returncode == 0:
        return
    subprocess.run(git + ["commit", "-q", "-m", f"explorer: chain data at height {height}", "--", str(out_dir)], check=True)
    subprocess.run(git + ["push", "-q"], check=True)


def make_handler(rpc):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(SITE), **kwargs)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/":
                self.send_response(302)
                self.send_header("Location", "/explorer/")
                self.end_headers()
                return
            try:
                if path == "/explorer/data/tip.json":
                    return self.send_json(tip(rpc))
                if path == "/explorer/data/blocks.json":
                    return self.send_json(blocks(rpc))
                m = re.fullmatch(r"/explorer/data/block/([^/]+)\.json", path)
                if m:
                    return self.send_json(block(rpc, m.group(1)))
            except ValueError as e:
                return self.send_error(400, str(e))
            except Exception as e:
                return self.send_error(502, f"node: {e}")
            super().do_GET()

        def send_json(self, obj):
            data = json.dumps(obj, separators=(",", ":")).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    return Handler


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--datadir", type=pathlib.Path, default=default_datadir())
    p.add_argument("--cookie", type=pathlib.Path, help="RPC cookie file (default: <datadir>/.cookie)")
    p.add_argument("--rpcuser")
    p.add_argument("--rpcpassword")
    p.add_argument("--rpcport", type=int, default=9732)
    p.add_argument("--port", type=int, default=9780)
    p.add_argument("--export", metavar="DIR", type=pathlib.Path)
    p.add_argument("--push", action="store_true", help="git commit + push DIR after each export")
    p.add_argument("--every", type=int, default=0, metavar="SECONDS", help="repeat the export")
    a = p.parse_args()
    auth = f"{a.rpcuser}:{a.rpcpassword}" if a.rpcuser else cookie_auth(a.cookie or a.datadir / ".cookie")
    rpc = Rpc(f"http://127.0.0.1:{a.rpcport}/", auth)
    if a.export:
        while True:
            try:
                height = export(rpc, a.export)
                print(f"exported up to height {height}")
                if a.push:
                    push(a.export, height)
            except Exception as e:
                if not a.every:
                    raise
                print(f"export failed: {e}", file=sys.stderr)
            if not a.every:
                return
            time.sleep(a.every)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(rpc))
    print(f"Newcoin explorer: http://127.0.0.1:{a.port}/explorer/")
    server.serve_forever()


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python contrib/explorer/test_relay.py`
Expected: `test_routes` fails only until Task 2 adds `website/explorer/index.html`. All other tests pass. Ruling: `test_routes` is completed in Task 2. Then: `Ran 11 tests ... OK`.

- [ ] **Step 5: Commit**

```bash
git add contrib/explorer/relay.py contrib/explorer/test_relay.py
git commit -m "explorer: RPC relay with allow-list, live server, static export"
```

---

### Task 2: 3D page, links, acceptance

**Files:**
- Create: `website/explorer/index.html`, `website/explorer/explorer.js`, `website/explorer/explorer.css`
- Modify: `website/index.html` (nav), `README.md` (table row 14, Run step)

**Interfaces:**
- Consumes: Task 1 JSON shapes (relative paths `data/tip.json`, `data/blocks.json`, `data/block/<hash>.json`).

- [ ] **Step 1: `website/explorer/index.html`**

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Newcoin Block Explorer</title>
<link rel="stylesheet" href="../style.css">
<link rel="stylesheet" href="explorer.css">
<link rel="icon" href="../newcoin.png">
</head>
<body>
<div id="page">
  <header>
    <img src="../newcoin.png" alt="" width="64" height="64">
    <h1>Newcoin</h1>
    <p class="tag">Block Explorer</p>
  </header>
  <nav>
    <a href="../index.html">Home</a>
    <a href="../index.html#download">Download</a>
    <a href="./">Explorer</a>
    <a href="https://github.com/anfastech/bitcoin2">Source</a>
  </nav>
  <main>
    <p id="status" class="small">Loading…</p>
    <div id="scene"><p id="hover" class="small"></p></div>
    <p id="hint" class="small">Each cube is one block. Newest on the right. Drag to look back. Click a block for details.</p>
    <h2>Latest blocks</h2>
    <div class="tablewrap">
      <table id="list">
        <thead><tr><th>Height</th><th>Hash</th><th>Time</th><th>Tx</th><th>Miner</th></tr></thead>
        <tbody></tbody>
      </table>
    </div>
  </main>
  <aside id="panel" hidden>
    <button id="close" type="button" aria-label="Close">&times;</button>
    <div id="detail"></div>
  </aside>
  <footer>Data comes from a Newcoin node. This page only reads the chain.</footer>
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script src="explorer.js"></script>
</body>
</html>
```

- [ ] **Step 2: `website/explorer/explorer.css`**

```css
#scene { position: relative; height: 380px; margin-top: 12px; background: var(--box); border: 1px solid var(--border); }
#scene canvas { display: block; width: 100%; height: 100%; touch-action: none; cursor: grab; }
#hover { position: absolute; top: 8px; left: 12px; margin: 0; pointer-events: none; }
#panel { position: fixed; top: 0; right: 0; z-index: 10; width: min(380px, 100%); height: 100%; overflow-y: auto; padding: 12px 16px; background: var(--page); border-left: 1px solid var(--border); box-shadow: -4px 0 16px rgba(0, 0, 0, 0.2); }
#panel[hidden] { display: none; }
#close { float: right; font-size: 24px; line-height: 1; background: none; border: 0; color: var(--text); cursor: pointer; }
#detail dl { display: grid; grid-template-columns: max-content 1fr; gap: 4px 12px; }
#detail dt { color: var(--muted); }
#detail dd { margin: 0; overflow-wrap: anywhere; }
.txs { padding-left: 20px; font-size: 13px; }
.txs ul { padding-left: 16px; overflow-wrap: anywhere; }
.tablewrap { overflow-x: auto; }
#list { width: 100%; border-collapse: collapse; font-size: 13px; }
#list th, #list td { text-align: left; padding: 4px 8px; border-bottom: 1px solid var(--border); white-space: nowrap; }
@media (max-width: 560px) {
  #scene { height: 280px; }
  #panel { top: auto; bottom: 0; width: 100%; height: 70%; border-left: 0; border-top: 1px solid var(--border); }
}
```

- [ ] **Step 3: `website/explorer/explorer.js`**

```js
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
```

- [ ] **Step 4: Links.** In `website/index.html` nav, after the `How It Works` link, add `<a href="explorer/">Explorer</a>`. In `README.md`, add table row 14:

```
| 14 | Block explorer | none in Bitcoin Core | 3D explorer page, live from your node or static on the site | `website/explorer/`, `contrib/explorer/relay.py` |
```

And add Run step 5: `5. Watch the chain in 3D: \`python contrib/explorer/relay.py\`, then open http://127.0.0.1:9780/explorer/.`

- [ ] **Step 5: Run unit tests**

Run: `python contrib/explorer/test_relay.py`
Expected: `Ran 11 tests ... OK`

- [ ] **Step 6: Regtest acceptance** (PowerShell, from repo root)

```powershell
$d = "$env:TEMP\nwc-explorer"; New-Item -ItemType Directory -Force $d | Out-Null
Start-Process build\bin\Release\newcoind.exe "-regtest -datadir=$d" -WindowStyle Hidden
build\bin\Release\newcoin-cli.exe -regtest -datadir=$d -rpcwait createwallet w
$a = build\bin\Release\newcoin-cli.exe -regtest -datadir=$d getnewaddress
build\bin\Release\newcoin-cli.exe -regtest -datadir=$d generatetoaddress 5 $a
$relay = Start-Process python "contrib/explorer/relay.py --rpcport 18443 --cookie $d\regtest\.cookie" -PassThru -WindowStyle Hidden
(Invoke-RestMethod http://127.0.0.1:9780/explorer/data/tip.json).height
build\bin\Release\newcoin-cli.exe -regtest -datadir=$d generatetoaddress 1 $a
(Invoke-RestMethod http://127.0.0.1:9780/explorer/data/tip.json).height
(Invoke-RestMethod http://127.0.0.1:9780/explorer/data/blocks.json)[0].miner
(Invoke-WebRequest http://127.0.0.1:9780/explorer/data/block/ZZ.json -SkipHttpErrorCheck).StatusCode
```

Expected: `5`, then `6`, then a regtest address (`bcrt1…`), then `400`. Owner opens http://127.0.0.1:9780/explorer/ and sees 7 cubes. A new `generatetoaddress 1` drops in a cube within 5 s. Clicking a cube opens the panel. Then stop: `Stop-Process $relay; build\bin\Release\newcoin-cli.exe -regtest -datadir=$d stop`.

- [ ] **Step 7: Commit**

```bash
git add website/explorer website/index.html README.md
git commit -m "explorer: 3D block view page, nav link, README"
```
