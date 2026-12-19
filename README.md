# Newcoin (NWC)

Newcoin is a small research copy of Bitcoin. It runs the real Bitcoin Core
v32.1 code with a handful of deliberate changes, so you can see which parts of
Bitcoin define *the coin* and which parts are just the machine that runs it.

- Total supply: about **11,000 NWC**, all mined (no premine)
- Block reward: 0.05 NWC, halving every 110,000 blocks (about 2 years)
- Block time: 10 minutes, SHA-256 proof of work, same rules as Bitcoin
- Built-in CPU miner: **Window → Mining** in the wallet, or `newcoin-cli setgenerate true 1 <address>`
- Genesis message: `18/Dec/2026 IF YOU CAN DREAM IT, YOU CAN DO IT`

> Research and learning project. Not an investment. A new SHA-256 chain with
> little hash power can be taken over by anyone renting Bitcoin ASIC miners.

## What we changed from Bitcoin (and where)

Everything not listed here is unchanged Bitcoin Core v32.1.

| # | Change | Bitcoin | Newcoin | Where in the code |
|---|---|---|---|---|
| 1 | Starting block reward | 50 BTC | 0.05 NWC | `src/kernel/chainparams.cpp` (`CMainParams`: `nInitialSubsidy`), new field in `src/consensus/params.h` |
| 2 | Halving interval | 210,000 blocks (~4 yr) | 110,000 blocks (~2 yr) | `src/kernel/chainparams.cpp` (`nSubsidyHalvingInterval`) |
| 3 | Reward formula | hard-coded `50 * COIN` | reads `nInitialSubsidy` | `src/validation.cpp` (`GetBlockSubsidy`) |
| 4 | Total supply | 20,999,999.9769 BTC | 10,999.9912 NWC | follows from 1–3; proven in `src/test/validation_tests.cpp` (`newcoin_supply_cap_test`) |
| 5 | Genesis block | "The Times 03/Jan/2009 Chancellor on brink of second bailout for banks" | "18/Dec/2026 IF YOU CAN DREAM IT, YOU CAN DO IT" | `src/kernel/chainparams.cpp` (`CreateNewcoinGenesisBlock`); mined with `contrib/devtools/mine_genesis.py`, values in `docs/genesis.txt` |
| 6 | Starting difficulty (`powLimit`) | `00000000ffff…` | `00000fffff…` (about 4096× easier) | `src/kernel/chainparams.cpp` — lets a normal CPU mine the first blocks |
| 7 | Network magic bytes | `f9 be b4 d9` | `f3 c4 b9 d1` | `src/kernel/chainparams.cpp` (`pchMessageStart`) — nodes of the two coins ignore each other |
| 8 | Ports | P2P 8333, RPC 8332 | P2P 9733, RPC 9732 | `src/kernel/chainparams.cpp`, `src/chainparamsbase.cpp` |
| 9 | Addresses | `1…`, `3…`, `bc1…` | `N…`, `Q…`, `nwc1…` | `src/kernel/chainparams.cpp` (`base58Prefixes`, `bech32_hrp`) |
| 10 | Soft forks (BIP34/65/66, CSV, SegWit, Taproot) | activated over years | active from block 1 | `src/kernel/chainparams.cpp` |
| 11 | Seeds, checkpoints, assume-valid, assumeutxo | real Bitcoin history | empty (new chain) | `src/kernel/chainparams.cpp` |
| 12 | Built-in miner | removed from Bitcoin in 2016 (v0.13) | back: `setgenerate` / `getgenerate` RPC + GUI window | `src/node/internal_miner.{h,cpp}`, `src/rpc/mining.cpp`, `src/qt/miningdialog.{h,cpp}` |
| 13 | Names | `bitcoind`, `bitcoin-qt`, `bitcoin.conf`, `Bitcoin` data folder | `newcoind`, `newcoin-qt`, `newcoin.conf`, `Newcoin` data folder | `CMakeLists.txt`, `src/CMakeLists.txt`, `src/common/args.cpp`, GUI strings via `contrib/devtools/rebrand.py` |
| 14 | Block explorer | none in Bitcoin Core | 3D explorer page, live from your node or static on the site (updated by `-blocknotify`) | `website/explorer/`, `contrib/explorer/relay.py` |

Total consensus change: about 20 lines. Everything else is identity (so the two
networks never mix) or user features (the miner).

## What we learned

1. **The coin is a few constants.** Bitcoin's monetary policy is
   `GetBlockSubsidy()` in `src/validation.cpp`: a starting reward shifted right
   once per halving. "21 million" is not written anywhere. It is the sum of
   that series. Change two numbers and you get 11,000.
2. **The genesis block is hard-coded, not mined at startup.** Every node builds
   block 0 from the same message, time and nonce, then `assert`s its hash. If one
   byte differs, the node refuses to start. Satoshi's newspaper headline proves
   the chain did not exist before 3 Jan 2009. Our message plays the same role.
3. **Mining is only a hash search.** Find a nonce so that
   `SHA256(SHA256(header)) ≤ target`. `mine_genesis.py` does it in about 40
   lines of Python and reproduces Satoshi's genesis hash exactly.
4. **Network identity is four bytes.** The magic bytes at the start of every
   message decide which network a node belongs to. Changing them plus the port
   makes a separate coin that shares no peers with Bitcoin.
5. **Addresses are just a version byte plus a checksum.** Changing one prefix
   byte turns `1…` into `N…`. The keys and cryptography stay the same.
6. **Difficulty starts at a constant and adjusts every 2016 blocks.** A new
   chain must start easy (`powLimit`) or nobody could find block 1. Bitcoin can
   only adjust 4× per 2016 blocks, so a young chain with unstable hash power can
   stall. This is why many altcoins changed the retarget algorithm.
7. **Security comes from hash power, not code.** Identical code with a tiny
   amount of mining is easy to attack. Bitcoin's real defence is the energy
   spent on it.
8. **Satoshi's CPU miner was removed for a reason.** Once GPUs and ASICs took
   over, CPU mining on Bitcoin became pointless. On a new chain with low
   difficulty it works again, which is why it is back here.
9. **Old Bitcoin cannot join today's network.** The 2010 v0.3.2 client used IRC
   to find peers, and a 2013 database limit stops it at block ~225,000. The
   protocol has changed in small steps for 17 years.

## Download

Windows builds: see [Releases](https://github.com/anfastech/bitcoin2/releases).

## Run

1. Unzip and start `newcoin-qt.exe`.
2. Create a wallet: File → Create wallet.
3. Connect to a node: add `addnode=<ip>:9733` to `%LOCALAPPDATA%\Newcoin\newcoin.conf`.
4. Window → Mining → Start mining.
5. Watch the chain in 3D: `python contrib/explorer/relay.py`, then open http://127.0.0.1:9780/explorer/.
   To publish on the site after every block, start the node with
   `-blocknotify="python contrib/explorer/relay.py --export website/explorer/data --push"`.

## Build from source (Windows)

Visual Studio 2026 (C++ workload), CMake ≥ 4.2 and vcpkg (`VCPKG_ROOT` set):

```powershell
cmake -B build --preset vs2026-static
cmake --build build --config Release
build\bin\Release\test_bitcoin.exe --run_test=newcoin_params_tests,validation_tests
python build\test\functional\test_runner.py feature_internal_miner.py
```

Design notes: `docs/specs/2026-12-18-newcoin-design.md`, `docs/plans/2026-12-18-newcoin.md`.

## License

MIT — see [COPYING](COPYING).
