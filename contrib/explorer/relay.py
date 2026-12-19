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
