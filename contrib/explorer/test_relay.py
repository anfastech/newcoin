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
