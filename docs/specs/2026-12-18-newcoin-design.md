# Newcoin (NWC) — Design Spec

Date: 2026-12-18
Status: Approved (design), pending spec review

## 1. Goal

Launch Newcoin, a new open-source proof-of-work cryptocurrency, on GitHub with a
downloadable Windows wallet and a simple 2010-bitcoin.org-style website.

- Hard supply: ~11,000 NWC, all mined (no premine).
- Bitcoin-style rules, plus a built-in CPU miner ("Start mining" in the wallet).
- Public code and website. **No exchange listings.**

### Success criteria

1. `newcoin-qt.exe` and `newcoind.exe` build on Windows (VS2026 + vcpkg).
2. A fresh mainnet node mines blocks from the genesis block using the built-in miner.
3. Two nodes on different machines connect, sync, and send NWC to each other.
4. A unit test proves the total subsidy over all halvings is ≤ 11,000 NWC.
5. Website is live on GitHub Pages with a download link to the GitHub release.

## 2. Base and licensing

- Base: Bitcoin Core **v32.1** (tag `v32.1`, released 2026-10-28).
- Fresh git history: the v32.1 source tree is imported as a single commit.
- License: MIT. `COPYING` and all existing copyright headers stay unchanged
  (required by the license). New files carry
  `Copyright (c) 2026 The Newcoin developers`. The README and website describe
  Newcoin only; no further attribution is required.

## 3. Branding

| Item | Value |
|---|---|
| Name / ticker | Newcoin / NWC |
| Executables | `newcoind`, `newcoin-qt`, `newcoin-cli`, `newcoin-wallet`, `newcoin-tx`, `newcoin-util` |
| Data directory (Windows) | `%LOCALAPPDATA%\Newcoin` |
| Config file | `newcoin.conf` |
| Units | NWC, mNWC, µNWC, sat |
| URI scheme | `newcoin:` |
| Icon | New simple icon (SVG source → `.ico`/`.png`) |

Scope: build target names, CMake project name, client name/version strings,
data-dir/config names, English GUI strings, units, URI scheme, icons.
Out of scope: non-English translations (left as upstream; may show "Bitcoin").

## 4. Chain parameters (mainnet)

| Parameter | Value |
|---|---|
| Genesis message (`pszTimestamp`) | `18/Dec/2026 IF YOU CAN DREAM IT, YOU CAN DO IT` (date = actual genesis mining day) |
| Genesis output | Unspendable (same as Bitcoin) |
| Genesis `nTime`, `nNonce`, hash, merkle root | Produced by a one-off genesis-mining script; hard-coded with `assert`s |
| Message start (magic) | `0xf3 0xc4 0xb9 0xd1` |
| P2P port | 9733 |
| RPC port | 9732 |
| Base58 P2PKH prefix | 53 (addresses start with `N`) |
| Base58 P2SH prefix | 58 (start with `Q`) |
| Base58 secret key prefix | 181 |
| Extended key prefixes | unchanged (`xpub`/`xprv`) |
| Bech32 HRP | `nwc` (addresses `nwc1…`) |
| Block time target | 600 s |
| Difficulty retarget | every 2016 blocks (14 days), ×4 clamp — unchanged |
| `powLimit` | `00000fffff…ff` (compact `0x1e0fffff`), ~4096× easier than Bitcoin's, so a CPU can mine early blocks |
| Soft forks (BIP34/65/66, CSV, SegWit, Taproot) | Active from block 1 |
| DNS seeds / fixed seeds | Empty at launch; users connect with `addnode` |
| Checkpoints, `assumeutxo`, `chainTxData` | Empty |
| `nMinimumChainWork`, `defaultAssumeValid` | 0 / null |

Other chains:
- **regtest**: fully upstream (magic, port, HRP `bcrt`, 50-coin subsidy) so the
  upstream functional test suite stays valid. Local-only, so no clash risk.
- **testnet3 / testnet4**: new magic bytes, seeds removed. **signet**: seeds
  removed. Ports unchanged. Not supported for users.

## 5. Emission

- New consensus parameter `Consensus::Params::nInitialSubsidy`.
  - mainnet: `5'000'000` sat (0.05 NWC)
  - regtest/test chains: `50 * COIN` (upstream value, keeps tests unchanged)
- `nSubsidyHalvingInterval` mainnet: `110'000` blocks (~2.1 years).
- `GetBlockSubsidy` = `nInitialSubsidy >> halvings`; 0 after 64 halvings.
- Resulting mainnet supply: 10,999.9912 NWC (integer halving rounding).
- `MAX_MONEY` stays at 21,000,000 × COIN. It is only a per-amount sanity bound;
  the 11,000 cap comes from the subsidy schedule. Changing it would break regtest,
  which uses the upstream 50-coin subsidy.

## 6. Built-in CPU miner

New module `src/node/internal_miner.{h,cpp}`:

```
class InternalMiner {
  Start(int threads, CScript coinbase_script);
  Stop();
  bool IsRunning();
  double HashesPerSecond();
};
```

- Owned by `NodeContext`; stopped on shutdown.
- Each thread: build a template with `node::BlockAssembler`, iterate nonce (and
  extra-nonce/time on wrap), check with `CheckProofOfWork`, submit with
  `ChainstateManager::ProcessNewBlock`.
- Template refreshed on a new tip or every 30 s.
- Default threads: 1. Max: number of logical CPUs.

RPC (in `src/rpc/mining.cpp`):
- `setgenerate <true|false> [threads] [address]` (`address` always required
  when starting; the GUI fills it from the wallet).
- `getgenerate` returns running/threads/hashrate.

GUI (`src/qt`):
- "Mining" item in the main toolbar/menu: Start/Stop button, thread spinbox,
  hashrate label. Coinbase address = new receiving address from the active wallet.

## 7. Website

- `website/index.html` + CSS, static, no JS framework.
- Layout modelled on the July 2010 bitcoin.org: header with logo, short intro,
  download box (links to the GitHub release), screenshots, "Getting started",
  "How it works", footer with license.
- All text is written new (bitcoin.org copy is not reused).
- Hosted on GitHub Pages from the `website/` directory via a GitHub Actions workflow.

## 8. Build and release

- Windows: VS2026 + vcpkg, CMake preset `vs2026-static`, per
  `doc/build-windows-msvc.md`.
- Release artifact: `newcoin-<version>-win64.zip` (`newcoin-qt.exe`,
  `newcoind.exe`, `newcoin-cli.exe`, `README`, `COPYING`) published as a GitHub release.
- Version: `1.0.0`.
- Linux/macOS builds: out of scope for v1.

## 9. Testing

Unit tests (`src/test`):
- Mainnet genesis hash and merkle root match the hard-coded values.
- Sum of `GetBlockSubsidy` over all heights is ≤ 11,000 NWC and equals
  1,099,999,120,000 sat.
- Halving boundaries: height 109,999 → 0.05 NWC, 110,000 → 0.025 NWC.
- Address encode/decode with prefixes `N`, `Q`, `nwc1`.

Functional tests (`test/functional`):
- Upstream suite passes on regtest (minus tests explicitly tied to removed
  networks, each listed with a reason).
- New `feature_internal_miner.py`: `setgenerate true 1 <addr>` mines ≥ 1 block,
  `getgenerate` reports running, `setgenerate false` stops it.

Manual acceptance:
- Mainnet node mines from genesis with the GUI "Start mining" button.
- Second node connects with `addnode=<ip>:9733`, syncs, receives a payment.

## 10. Risks (accepted)

- **51% attack**: SHA-256d with low hashrate lets anyone with rented ASICs
  rewrite the chain. Owner chose pure Bitcoin PoW anyway.
- **Slow difficulty recovery**: 2016-block retarget can stall the chain if
  hashrate drops sharply. Owner chose to keep this.
- **Name collision**: "Newcoin" may be used elsewhere; acceptable because there
  is no exchange listing.

## 11. Open questions

- ~~GitHub repo~~ decided: `anfastech/bitcoin2`.
- Public IP/VPS for the first always-on node (needed for others to connect).
