#!/usr/bin/env python3
# Copyright (c) 2026 The Newcoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Test the built-in CPU miner (setgenerate / getgenerate RPCs)."""
import os
import time

from test_framework.test_framework import BitcoinTestFramework
from test_framework.util import assert_equal, assert_raises_rpc_error


class InternalMinerTest(BitcoinTestFramework):
    def set_test_params(self):
        self.num_nodes = 1

    def run_test(self):
        node = self.nodes[0]
        addr = node.get_deterministic_priv_key().address
        max_threads = os.cpu_count() or 1

        self.log.info("Miner is off by default")
        assert_equal(node.getgenerate()["generate"], False)

        self.log.info("Invalid input is rejected")
        assert_raises_rpc_error(-5, "Invalid address", node.setgenerate, True, 1, "notanaddress")
        assert_raises_rpc_error(-8, "address is required", node.setgenerate, True, 1)
        assert_raises_rpc_error(-8, "threads must be between 1 and", node.setgenerate, True, 0, addr)
        assert_raises_rpc_error(-8, "threads must be between 1 and", node.setgenerate, True, max_threads + 1, addr)
        assert_equal(node.getgenerate()["generate"], False)

        self.log.info("Mining produces blocks paying the given address")
        start = node.getblockcount()
        node.setgenerate(True, 1, addr)
        self.wait_until(lambda: node.getblockcount() >= start + 3)
        info = node.getgenerate()
        assert_equal(info["generate"], True)
        assert_equal(info["threads"], 1)
        assert info["blocks_found"] >= 3
        coinbase = node.getblock(node.getbestblockhash(), 2)["tx"][0]
        assert_equal(coinbase["vout"][0]["scriptPubKey"]["address"], addr)

        self.log.info("Starting again replaces the running miner")
        threads = min(2, max_threads)
        node.setgenerate(True, threads, addr)
        assert_equal(node.getgenerate()["threads"], threads)

        self.log.info("Stopping is idempotent and really stops")
        node.setgenerate(False)
        node.setgenerate(False)
        assert_equal(node.getgenerate()["generate"], False)
        height = node.getblockcount()
        time.sleep(2)
        assert_equal(node.getblockcount(), height)

        self.log.info("Node shuts down cleanly while mining")
        node.setgenerate(True, 1, addr)
        self.stop_node(0)


if __name__ == "__main__":
    InternalMinerTest(__file__).main()
