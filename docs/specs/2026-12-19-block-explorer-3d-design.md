# Newcoin 3D Block Explorer — Design

Date: 2026-12-19. Status: draft for owner review.

## Goal

Show the Newcoin chain as a 3D row of blocks in the browser (three.js). New
blocks slide in as they are mined. Click a block to see its details. Used for
experiments (live, local) and on the public site (delayed, static).

## Modes (hybrid)

| Mode | Data source | Delay | Where |
|---|---|---|---|
| Live local | `relay.py` on the owner's PC reads `newcoind` RPC, serves JSON on `http://127.0.0.1:9780` | ~2 s | `http://127.0.0.1:9780/` |
| Public | `relay.py --export` writes `website/explorer/data/*.json`, commits + pushes | ~5 min | GitHub Pages `/explorer/` |

The page is the same file in both modes. It reads `data/` relative to itself. In
live mode the relay serves the page and answers `data/` from RPC.

## Components

1. `contrib/explorer/relay.py` — Python 3 standard library only.
   - Reads RPC credentials from the node's `.cookie` file (default datadir) or
     `--rpcuser/--rpcpassword`; RPC port 9732.
   - Serves `website/explorer/` static files and these JSON endpoints:
     - `data/tip.json` → `{height, hash, time}`
     - `data/blocks.json` → last 100 blocks: `{height, hash, time, ntx, size, miner, reward}`
     - `data/block/<hash>.json` → header fields + tx list `{txid, outputs:[{address, value}]}` (first 50 tx)
   - Binds `127.0.0.1` only. Never exposes RPC itself. Read-only RPCs only:
     `getblockchaininfo`, `getblockhash`, `getblock` (verbosity 2).
   - `--export DIR` writes the same JSON files once (last 100 blocks) and exits;
     `--push` then runs `git add/commit/push` for that dir. Loop every 300 s with
     `--every 300`.
2. `website/explorer/index.html` + `explorer.js` — three.js from cdnjs.
   - Blocks are boxes in a line, newest at the right; camera follows the tip.
   - Polls `data/tip.json` every 5 s; on a new height fetches `blocks.json` and
     animates the new box in.
   - Label on each box: height. Hover: short hash. Click: side panel with hash,
     previous hash, time, tx count, miner address, reward, tx list.
   - Uses the site's colours (`style.css` tokens); dark mode; works at phone
     width (panel becomes a bottom sheet); no WebGL → plain table fallback.
3. Link "Explorer" in `website/index.html` nav. README row in "What we changed".

## Data shown

- Block: height, hash (block ID), prevhash, time, tx count, size, nonce, bits.
- Miner: address of the coinbase output (`N…`/`Q…`/`nwc1…`), reward in NWC.
- Transactions: txid, output addresses and values. Public keys are not shown:
  outputs hold key hashes (addresses); keys appear only when spent.

## Security

- Relay binds 127.0.0.1, read-only RPC allow-list, cookie auth never sent to
  the browser. Hash params validated as 64 hex chars before use.
- Public site is static JSON; it cannot affect the chain.

## Testing

- `contrib/explorer/test_relay.py`: unittest with a fake RPC — JSON shape,
  hash validation (rejects non-hex), allow-list (no other RPC method callable),
  export writes expected files.
- Manual: run node + relay, mine with `setgenerate`, block appears within 5 s.

## Out of scope

Search, address balances, mempool view, websockets, hosting on a VPS.
