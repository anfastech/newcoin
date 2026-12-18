#!/usr/bin/env python3
# Copyright (c) 2026 The Newcoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Mine a genesis block with the same layout as CreateGenesisBlock() in src/kernel/chainparams.cpp.

Usage:
  mine_genesis.py --selftest
  mine_genesis.py --message "18/Dec/2026 IF YOU CAN DREAM IT, YOU CAN DO IT" [--time UNIX] [--bits 0x1e0fffff] [--reward 5000000]
"""
import argparse
import hashlib
import struct
import sys
import time

SATOSHI_PUBKEY = "04678afdb0fe5548271967f1a67130b7105cd6a828e03909a67962e0ea1f61deb649f6bc3f4cef38c4f35504e51ec112de5c384df7ba0b8d578a4c702b6bf11d5f"
OP_CHECKSIG = b"\xac"
OP_RETURN = b"\x6a"


def sha256d(data):
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def ser_compact_size(n):
    if n < 253:
        return bytes([n])
    if n <= 0xffff:
        return b"\xfd" + struct.pack("<H", n)
    if n <= 0xffffffff:
        return b"\xfe" + struct.pack("<I", n)
    return b"\xff" + struct.pack("<Q", n)


def push_data(data):
    n = len(data)
    if n < 0x4c:
        return bytes([n]) + data
    if n <= 0xff:
        return b"\x4c" + bytes([n]) + data
    return b"\x4d" + struct.pack("<H", n) + data


def script_num(n):
    """CScriptNum::serialize for a positive integer."""
    out = bytearray()
    while n:
        out.append(n & 0xff)
        n >>= 8
    if out and out[-1] & 0x80:
        out.append(0)
    return bytes(out)


def coinbase_tx(message, output_script, reward):
    script_sig = push_data(script_num(486604799)) + push_data(script_num(4)) + push_data(message.encode())
    tx = struct.pack("<i", 1)
    tx += ser_compact_size(1) + b"\x00" * 32 + struct.pack("<I", 0xffffffff)
    tx += ser_compact_size(len(script_sig)) + script_sig + struct.pack("<I", 0xffffffff)
    tx += ser_compact_size(1) + struct.pack("<q", reward) + ser_compact_size(len(output_script)) + output_script
    tx += struct.pack("<I", 0)
    return tx


def bits_to_target(bits):
    return (bits & 0xffffff) << (8 * ((bits >> 24) - 3))


def mine(message, output_script, reward, ntime, bits, start_nonce=0):
    merkle = sha256d(coinbase_tx(message, output_script, reward))
    prefix = struct.pack("<i", 1) + b"\x00" * 32 + merkle + struct.pack("<II", ntime, bits)
    target = bits_to_target(bits)
    for nonce in range(start_nonce, 1 << 32):
        h = sha256d(prefix + struct.pack("<I", nonce))
        if int.from_bytes(h, "little") <= target:
            return nonce, h[::-1].hex(), merkle[::-1].hex()
    raise RuntimeError("nonce space exhausted; use a different --time")


def selftest():
    script = push_data(bytes.fromhex(SATOSHI_PUBKEY)) + OP_CHECKSIG
    msg = "The Times 03/Jan/2009 Chancellor on brink of second bailout for banks"
    nonce, block_hash, merkle = mine(msg, script, 50 * 10**8, 1231006505, 0x1d00ffff, start_nonce=2083236893)
    assert nonce == 2083236893, nonce
    assert block_hash == "000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f", block_hash
    assert merkle == "4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b", merkle
    print("selftest OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--message")
    parser.add_argument("--time", type=int, default=int(time.time()))
    parser.add_argument("--bits", type=lambda s: int(s, 0), default=0x1e0fffff)
    parser.add_argument("--reward", type=int, default=5_000_000)
    args = parser.parse_args()
    if args.selftest:
        selftest()
        return
    if not args.message:
        parser.error("--message is required")
    nonce, block_hash, merkle = mine(args.message, OP_RETURN, args.reward, args.time, args.bits)
    print(f"nTime  = {args.time}")
    print(f"nNonce = {nonce}")
    print(f"nBits  = {args.bits:#010x}")
    print(f"hash   = {block_hash}")
    print(f"merkle = {merkle}")


if __name__ == "__main__":
    sys.exit(main())
